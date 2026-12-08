// Package config reads and validates the service's environment variables.
package config

import (
	"net"
	"net/url"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"time"

	"example.com/engineering-standard/go-service/internal/auth"
	"example.com/engineering-standard/go-service/internal/projects"
)

// Config is the validated configuration.
type Config struct {
	Addr            string
	RatesURL        *url.URL
	Tokens          auth.Tokens
	UpstreamTimeout time.Duration
	BodyLimitBytes  int64
	ShutdownGrace   time.Duration
}

// Error names the variables that are wrong; never their values, which may be
// secret.
type Error struct {
	Variables []string
}

func (e *Error) Error() string {
	return "invalid configuration: " + strings.Join(e.Variables, ", ")
}

var (
	digits     = regexp.MustCompile(`^[0-9]{1,9}$`)
	tokenEntry = regexp.MustCompile(`^([a-z0-9-]{1,40}):([a-z0-9-]{1,40}):([0-9a-f]{64})$`)
	loopback   = []string{"localhost", "127.0.0.1", "::1"}
)

// Load validates every variable and reports all the bad ones at once.
// getenv returns "" for a variable that is not set, as os.Getenv does.
func Load(getenv func(string) string) (Config, error) {
	var bad []string
	check := func(name string, ok bool) {
		if !ok {
			bad = append(bad, name)
		}
	}

	port, ok := integer(getenv("PORT"), 0, 65_535, -1)
	check("PORT", ok)
	host := getenv("HOST")
	if host == "" {
		host = "127.0.0.1"
	}
	ratesURL, ok := upstreamURL(getenv("RATES_URL"))
	check("RATES_URL", ok)
	tokens, ok := tokenTable(getenv("API_TOKENS"))
	check("API_TOKENS", ok)
	timeoutMS, ok := integer(getenv("UPSTREAM_TIMEOUT_MS"), 50, 30_000, 2_000)
	check("UPSTREAM_TIMEOUT_MS", ok)
	bodyLimit, ok := integer(getenv("BODY_LIMIT_BYTES"), 1, 1<<20, 16<<10)
	check("BODY_LIMIT_BYTES", ok)
	graceMS, ok := integer(getenv("SHUTDOWN_GRACE_MS"), 100, 120_000, 10_000)
	check("SHUTDOWN_GRACE_MS", ok)

	if len(bad) > 0 {
		slices.Sort(bad)
		return Config{}, &Error{Variables: bad}
	}
	return Config{
		Addr:            net.JoinHostPort(host, strconv.Itoa(port)),
		RatesURL:        ratesURL,
		Tokens:          tokens,
		UpstreamTimeout: time.Duration(timeoutMS) * time.Millisecond,
		BodyLimitBytes:  int64(bodyLimit),
		ShutdownGrace:   time.Duration(graceMS) * time.Millisecond,
	}, nil
}

// integer parses a decimal in [lo, hi]. An empty value gives def, and a
// negative def means the variable is required.
func integer(value string, lo, hi, def int) (int, bool) {
	if value == "" {
		return def, def >= 0
	}
	if !digits.MatchString(value) {
		return 0, false
	}
	n, err := strconv.Atoi(value)
	return n, err == nil && n >= lo && n <= hi
}

// upstreamURL accepts https, or http only for a loopback host, without
// credentials, and makes sure the path ends with a slash.
func upstreamURL(value string) (*url.URL, bool) {
	u, err := url.Parse(value)
	if err != nil || u.Host == "" || u.User != nil || u.RawQuery != "" || u.Fragment != "" {
		return nil, false
	}
	switch u.Scheme {
	case "https":
	case "http":
		if !slices.Contains(loopback, u.Hostname()) {
			return nil, false
		}
	default:
		return nil, false
	}
	if !strings.HasSuffix(u.Path, "/") {
		u.Path += "/"
	}
	return u, true
}

// tokenTable parses "tenant:user:sha256hex" entries separated by commas.
func tokenTable(value string) (auth.Tokens, bool) {
	tokens := auth.Tokens{}
	for entry := range strings.SplitSeq(value, ",") {
		if entry == "" {
			continue
		}
		match := tokenEntry.FindStringSubmatch(entry)
		if match == nil {
			return nil, false
		}
		tokens[match[3]] = projects.Identity{TenantID: match[1], UserID: match[2]}
	}
	return tokens, len(tokens) >= 1 && len(tokens) <= 1_000
}
