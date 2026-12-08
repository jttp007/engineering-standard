package config_test

import (
	"errors"
	"fmt"
	"slices"
	"strings"
	"testing"
	"time"

	"example.com/engineering-standard/go-service/internal/auth"
	"example.com/engineering-standard/go-service/internal/config"
	"example.com/engineering-standard/go-service/internal/projects"
)

var digest = auth.HashToken("tenant-a-token-0123456789abcdef")

func env(overrides map[string]string) func(string) string {
	values := map[string]string{
		"PORT":       "8080",
		"RATES_URL":  "https://rates.example/v1",
		"API_TOKENS": "tenant-a:alice:" + digest,
	}
	for k, v := range overrides {
		values[k] = v
	}
	return func(name string) string { return values[name] }
}

func TestDefaults(t *testing.T) {
	cfg, err := config.Load(env(nil))
	if err != nil {
		t.Fatal(err)
	}
	if cfg.Addr != "127.0.0.1:8080" || cfg.UpstreamTimeout != 2*time.Second ||
		cfg.BodyLimitBytes != 16<<10 || cfg.ShutdownGrace != 10*time.Second {
		t.Fatalf("defaults = %+v", cfg)
	}
	// The base URL gets a trailing slash, so relative paths stay under it.
	if cfg.RatesURL.String() != "https://rates.example/v1/" {
		t.Fatalf("RatesURL = %s", cfg.RatesURL)
	}
	if cfg.Tokens[digest] != (projects.Identity{TenantID: "tenant-a", UserID: "alice"}) || len(cfg.Tokens) != 1 {
		t.Fatalf("tokens = %v", cfg.Tokens)
	}
}

func TestOverrides(t *testing.T) {
	cfg, err := config.Load(env(map[string]string{
		"HOST": "::1", "PORT": "0", "UPSTREAM_TIMEOUT_MS": "50", "BODY_LIMIT_BYTES": "1048576",
		"SHUTDOWN_GRACE_MS": "120000", "API_TOKENS": "a:b:" + digest + ",,c:d:" + strings.Repeat("0", 64),
	}))
	if err != nil {
		t.Fatal(err)
	}
	if cfg.Addr != "[::1]:0" || cfg.UpstreamTimeout != 50*time.Millisecond || cfg.BodyLimitBytes != 1<<20 ||
		cfg.ShutdownGrace != 2*time.Minute || len(cfg.Tokens) != 2 {
		t.Fatalf("config = %+v", cfg)
	}
}

func TestPlainHTTPIsAllowedOnlyForLoopback(t *testing.T) {
	for url, valid := range map[string]bool{
		"http://127.0.0.1:9000":         true,
		"http://localhost:9000/":        true,
		"http://[::1]:9000":             true,
		"http://rates.example":          false,
		"http://127.0.0.1.nip.io":       false,
		"https://user:pw@rates.example": false,
		"https://rates.example/?k=v":    false,
		"ftp://rates.example":           false,
		"/relative":                     false,
		"":                              false,
	} {
		_, err := config.Load(env(map[string]string{"RATES_URL": url}))
		if (err == nil) != valid {
			t.Errorf("RATES_URL=%q: err = %v, want valid %v", url, err, valid)
		}
	}
}

func TestEveryBadVariableIsNamedButNoValueIsShown(t *testing.T) {
	secret := "https://admin:SECRET@rates.example"
	_, err := config.Load(env(map[string]string{
		"PORT": "65536", "RATES_URL": secret, "API_TOKENS": "SECRET-token",
		"UPSTREAM_TIMEOUT_MS": "49", "BODY_LIMIT_BYTES": "0", "SHUTDOWN_GRACE_MS": "1e4",
	}))
	var cfgErr *config.Error
	if !errors.As(err, &cfgErr) {
		t.Fatalf("err = %v", err)
	}
	want := []string{"API_TOKENS", "BODY_LIMIT_BYTES", "PORT", "RATES_URL", "SHUTDOWN_GRACE_MS", "UPSTREAM_TIMEOUT_MS"}
	if !slices.Equal(cfgErr.Variables, want) {
		t.Fatalf("variables = %v, want %v", cfgErr.Variables, want)
	}
	if strings.Contains(err.Error(), "SECRET") || err.Error() != "invalid configuration: "+strings.Join(want, ", ") {
		t.Fatalf("message = %q", err.Error())
	}
}

func TestRequiredVariablesAndRanges(t *testing.T) {
	for name, overrides := range map[string]map[string]string{
		"PORT":                {"PORT": ""},
		"API_TOKENS":          {"API_TOKENS": ""},
		"API_TOKENS ":         {"API_TOKENS": "tenant-a:alice:" + strings.ToUpper(digest)},
		"API_TOKENS  ":        {"API_TOKENS": "Tenant:alice:" + digest},
		"PORT ":               {"PORT": "-1"},
		"PORT  ":              {"PORT": " 80"},
		"UPSTREAM_TIMEOUT_MS": {"UPSTREAM_TIMEOUT_MS": "30001"},
		"SHUTDOWN_GRACE_MS":   {"SHUTDOWN_GRACE_MS": "99"},
		"BODY_LIMIT_BYTES":    {"BODY_LIMIT_BYTES": "1048577"},
	} {
		_, err := config.Load(env(overrides))
		var cfgErr *config.Error
		if !errors.As(err, &cfgErr) || !slices.Equal(cfgErr.Variables, []string{strings.TrimSpace(name)}) {
			t.Errorf("%s: err = %v", name, err)
		}
	}
	tokensFor := func(n int) string {
		entries := make([]string, n)
		for i := range entries {
			entries[i] = fmt.Sprintf("t:u:%064x", i)
		}
		return strings.Join(entries, ",")
	}
	if _, err := config.Load(env(map[string]string{"API_TOKENS": tokensFor(1000)})); err != nil {
		t.Fatalf("1000 tokens: %v", err)
	}
	if _, err := config.Load(env(map[string]string{"API_TOKENS": tokensFor(1001)})); err == nil {
		t.Fatal("1001 tokens were accepted")
	}
}
