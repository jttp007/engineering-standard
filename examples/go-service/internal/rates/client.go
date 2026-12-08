// Package rates calls the exchange-rate service.
package rates

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"regexp"
	"time"
)

var (
	// ErrTimeout means the upstream did not answer within the deadline.
	ErrTimeout = errors.New("upstream did not answer in time")
	// ErrUpstream means the upstream failed or broke its contract.
	ErrUpstream = errors.New("upstream failed")
	// ErrClientGone means the caller's context ended first: nobody is waiting.
	ErrClientGone = errors.New("client went away")
)

// MaxResponseBytes caps the upstream body the client will read.
const MaxResponseBytes = 16 << 10

var errDeadline = errors.New("upstream deadline")

// url.JoinPath does not escape its elements: "/" starts a new segment and
// ".." is resolved, so only ISO 4217-shaped codes reach the URL.
var currencyCode = regexp.MustCompile(`^[A-Z]{3}$`)

// Client calls the exchange-rate service with one deadline for the whole call.
type Client struct {
	base    *url.URL
	timeout time.Duration
	http    *http.Client
}

// New returns a client for the service at base. The base URL must end with a
// slash.
func New(base *url.URL, timeout time.Duration) *Client {
	transport := http.DefaultTransport.(*http.Transport).Clone()
	transport.MaxIdleConnsPerHost = 16
	transport.MaxConnsPerHost = 64
	return &Client{
		base:    base,
		timeout: timeout,
		http: &http.Client{
			Transport: transport,
			// A redirect is a contract violation: the 3xx itself is returned and
			// rejected, and the Location is never requested.
			CheckRedirect: func(*http.Request, []*http.Request) error {
				return http.ErrUseLastResponse
			},
		},
	}
}

// Rate returns the exchange rate for currency. The deadline covers
// connecting, the headers, and the body; ctx is the caller's request context,
// so a client that disconnects cancels the call.
func (c *Client) Rate(ctx context.Context, currency string) (float64, error) {
	if !currencyCode.MatchString(currency) {
		return 0, fmt.Errorf("invalid currency code %q", currency)
	}
	ctx, cancel := context.WithTimeoutCause(ctx, c.timeout, errDeadline)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, c.base.JoinPath("rates", currency).String(), nil)
	if err != nil {
		return 0, fmt.Errorf("%w: %w", ErrUpstream, err)
	}
	req.Header.Set("Accept", "application/json")
	resp, err := c.http.Do(req)
	if err != nil {
		return 0, classify(ctx, err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return 0, fmt.Errorf("%w: status %d", ErrUpstream, resp.StatusCode)
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, MaxResponseBytes+1))
	if err != nil {
		return 0, classify(ctx, err)
	}
	if len(body) > MaxResponseBytes {
		return 0, fmt.Errorf("%w: response larger than %d bytes", ErrUpstream, MaxResponseBytes)
	}
	var payload struct {
		Rate *float64 `json:"rate"`
	}
	if err := json.Unmarshal(body, &payload); err != nil || payload.Rate == nil ||
		*payload.Rate <= 0 || *payload.Rate > 1_000_000 {
		return 0, fmt.Errorf("%w: response did not match the contract", ErrUpstream)
	}
	return *payload.Rate, nil
}

func classify(ctx context.Context, err error) error {
	switch {
	case errors.Is(context.Cause(ctx), errDeadline):
		return fmt.Errorf("%w: %w", ErrTimeout, err)
	case ctx.Err() != nil:
		return fmt.Errorf("%w: %w", ErrClientGone, err)
	default:
		return fmt.Errorf("%w: %w", ErrUpstream, err)
	}
}
