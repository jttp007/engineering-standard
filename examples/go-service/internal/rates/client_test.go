package rates_test

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"sync"
	"testing"
	"time"

	"example.com/engineering-standard/go-service/internal/rates"
)

func upstream(t *testing.T, handler http.HandlerFunc) *url.URL {
	t.Helper()
	srv := httptest.NewServer(handler)
	t.Cleanup(srv.Close)
	u, err := url.Parse(srv.URL + "/base/")
	if err != nil {
		t.Fatal(err)
	}
	return u
}

func TestOnlyCurrencyCodesReachTheUpstreamPath(t *testing.T) {
	t.Parallel()
	var mu sync.Mutex
	var paths []string
	base := upstream(t, func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		paths = append(paths, r.URL.EscapedPath())
		_, _ = io.WriteString(w, `{"rate":2}`)
	})
	client := rates.New(base, time.Second)
	if rate, err := client.Rate(context.Background(), "EUR"); err != nil || rate != 2 {
		t.Fatalf("rate %v, err %v", rate, err)
	}
	for _, bad := range []string{"../../admin", "EU/R", "eur", "EURO", "EU%", ""} {
		if _, err := client.Rate(context.Background(), bad); err == nil || errors.Is(err, rates.ErrUpstream) {
			t.Errorf("%q: err = %v", bad, err)
		}
	}
	mu.Lock()
	defer mu.Unlock()
	if len(paths) != 1 || paths[0] != "/base/rates/EUR" {
		t.Fatalf("upstream paths = %q", paths)
	}
}

// Why the client checks the code: url.JoinPath treats its arguments as path
// text, not as single segments.
func TestJoinPathResolvesDotSegmentsInItsArguments(t *testing.T) {
	t.Parallel()
	base, _ := url.Parse("https://rates.example/base/")
	if got := base.JoinPath("rates", "../../admin").String(); got != "https://rates.example/admin" {
		t.Fatalf("JoinPath = %s", got)
	}
	if got := base.JoinPath("rates", "a/b").String(); got != "https://rates.example/base/rates/a/b" {
		t.Fatalf("JoinPath = %s", got)
	}
}

func TestRateBounds(t *testing.T) {
	t.Parallel()
	for body, wantErr := range map[string]bool{
		`{"rate":0.0001}`:  false,
		`{"rate":1000000}`: false,
		`{"rate":1000001}`: true,
		`{"rate":0}`:       true,
		`{"rate":null}`:    true,
		`[]`:               true,
	} {
		base := upstream(t, func(w http.ResponseWriter, _ *http.Request) { _, _ = io.WriteString(w, body) })
		_, err := rates.New(base, time.Second).Rate(context.Background(), "EUR")
		if (err != nil) != wantErr || (err != nil && !errors.Is(err, rates.ErrUpstream)) {
			t.Errorf("%s: err = %v", body, err)
		}
	}
}

// Only a 200 is an answer, even when another status carries a valid body.
func TestOnlyA200IsAnAnswer(t *testing.T) {
	t.Parallel()
	for _, status := range []int{http.StatusCreated, http.StatusNoContent, http.StatusFound, http.StatusNotFound, http.StatusTooManyRequests} {
		base := upstream(t, func(w http.ResponseWriter, _ *http.Request) {
			w.Header().Set("Location", "/elsewhere")
			w.WriteHeader(status)
			_, _ = io.WriteString(w, `{"rate":2}`)
		})
		if _, err := rates.New(base, time.Second).Rate(context.Background(), "EUR"); !errors.Is(err, rates.ErrUpstream) {
			t.Errorf("status %d: err = %v", status, err)
		}
	}
}

func TestResponseSizeLimitIsExact(t *testing.T) {
	t.Parallel()
	pad := func(n int) string {
		body := `{"rate":1,"p":"`
		for len(body) < n-2 {
			body += "x"
		}
		return body + `"}`
	}
	for size, wantErr := range map[int]bool{rates.MaxResponseBytes: false, rates.MaxResponseBytes + 1: true} {
		body := pad(size)
		base := upstream(t, func(w http.ResponseWriter, _ *http.Request) { _, _ = io.WriteString(w, body) })
		_, err := rates.New(base, time.Second).Rate(context.Background(), "EUR")
		if (err != nil) != wantErr {
			t.Errorf("%d bytes: err = %v", len(body), err)
		}
	}
}

func TestDeadlineAndCallerCancellationAreTold(t *testing.T) {
	t.Parallel()
	base := upstream(t, func(_ http.ResponseWriter, r *http.Request) { <-r.Context().Done() })
	client := rates.New(base, 200*time.Millisecond)

	_, err := client.Rate(context.Background(), "EUR")
	if !errors.Is(err, rates.ErrTimeout) || errors.Is(err, rates.ErrClientGone) {
		t.Fatalf("deadline: %v", err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer cancel()
	_, err = client.Rate(ctx, "EUR")
	if !errors.Is(err, rates.ErrClientGone) || errors.Is(err, rates.ErrTimeout) {
		t.Fatalf("caller gone: %v", err)
	}
	// The deadline covers the body too, not just the headers.
	slowBody := upstream(t, func(w http.ResponseWriter, r *http.Request) {
		_, _ = io.WriteString(w, `{"rate":`)
		_ = http.NewResponseController(w).Flush()
		<-r.Context().Done()
	})
	if _, err := rates.New(slowBody, 200*time.Millisecond).Rate(context.Background(), "EUR"); !errors.Is(err, rates.ErrTimeout) {
		t.Fatalf("slow body: %v", err)
	}
}

func TestAnUnreachableUpstreamIsAnUpstreamError(t *testing.T) {
	t.Parallel()
	srv := httptest.NewServer(http.NotFoundHandler())
	base, _ := url.Parse(srv.URL + "/")
	srv.Close()
	_, err := rates.New(base, time.Second).Rate(context.Background(), "EUR")
	if !errors.Is(err, rates.ErrUpstream) {
		t.Fatalf("err = %v", err)
	}
}

// The anti-pattern: http.DefaultClient has no timeout and follows up to 10
// redirects, wherever they point.
func TestTheDefaultClientFollowsRedirectsAndHasNoTimeout(t *testing.T) {
	t.Parallel()
	if http.DefaultClient.Timeout != 0 {
		t.Fatalf("DefaultClient.Timeout = %v", http.DefaultClient.Timeout)
	}
	base := upstream(t, func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/elsewhere" {
			_, _ = io.WriteString(w, `{"rate":2}`)
			return
		}
		http.Redirect(w, r, "/elsewhere", http.StatusFound)
	})
	resp, err := http.DefaultClient.Get(base.JoinPath("rates", "EUR").String())
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if resp.StatusCode != http.StatusOK || resp.Request.URL.Path != "/elsewhere" {
		t.Fatalf("status %d at %s", resp.StatusCode, resp.Request.URL)
	}
	if _, err := rates.New(base, time.Second).Rate(context.Background(), "EUR"); !errors.Is(err, rates.ErrUpstream) {
		t.Fatalf("the service's client: %v", err)
	}
}
