package httpapi_test

import (
	"bufio"
	"bytes"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"example.com/engineering-standard/go-service/internal/auth"
	"example.com/engineering-standard/go-service/internal/httpapi"
	"example.com/engineering-standard/go-service/internal/projects"
	"example.com/engineering-standard/go-service/internal/rates"
)

const (
	tokenA  = "tenant-a-token-0123456789abcdef"
	tokenA2 = "tenant-a-second-user-0123456789"
	tokenB  = "tenant-b-token-0123456789abcdef"
)

var tokens = auth.Tokens{
	auth.HashToken(tokenA):  {TenantID: "tenant-a", UserID: "alice"},
	auth.HashToken(tokenA2): {TenantID: "tenant-a", UserID: "amir"},
	auth.HashToken(tokenB):  {TenantID: "tenant-b", UserID: "bo"},
}

// logBuffer collects JSON log lines from several goroutines.
type logBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *logBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *logBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

func (b *logBuffer) entries(t *testing.T) []map[string]any {
	t.Helper()
	var out []map[string]any
	sc := bufio.NewScanner(strings.NewReader(b.String()))
	sc.Buffer(make([]byte, 0, 64<<10), 1<<20)
	for sc.Scan() {
		var entry map[string]any
		if err := json.Unmarshal(sc.Bytes(), &entry); err != nil {
			t.Fatalf("log line is not JSON: %q", sc.Text())
		}
		out = append(out, entry)
	}
	return out
}

func (b *logBuffer) withMessage(t *testing.T, msg string) []map[string]any {
	t.Helper()
	var out []map[string]any
	for _, e := range b.entries(t) {
		if e["msg"] == msg {
			out = append(out, e)
		}
	}
	return out
}

// waitForMessage polls until an entry with msg is logged: the access log is
// written after the response, so a client can see the response first.
func (b *logBuffer) waitForMessage(t *testing.T, msg string) []map[string]any {
	t.Helper()
	deadline := time.Now().Add(2 * time.Second)
	for {
		if found := b.withMessage(t, msg); len(found) > 0 {
			return found
		}
		if time.Now().After(deadline) {
			t.Fatalf("no %q log entry; logs:\n%s", msg, b.String())
		}
		time.Sleep(10 * time.Millisecond)
	}
}

type options struct {
	upstream        http.HandlerFunc
	rates           httpapi.RateSource
	upstreamTimeout time.Duration
	bodyLimit       int64
}

type testAPI struct {
	t     *testing.T
	url   string
	store *projects.Store
	logs  *logBuffer
	ready *atomic.Bool
}

func rateHandler(body string) http.HandlerFunc {
	return func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_, _ = io.WriteString(w, body)
	}
}

func newAPI(t *testing.T, opts options) *testAPI {
	t.Helper()
	if opts.upstream == nil {
		opts.upstream = rateHandler(`{"rate":0.5}`)
	}
	if opts.upstreamTimeout == 0 {
		opts.upstreamTimeout = 300 * time.Millisecond
	}
	if opts.bodyLimit == 0 {
		opts.bodyLimit = 1024
	}
	upstream := httptest.NewServer(opts.upstream)
	t.Cleanup(upstream.Close)
	if opts.rates == nil {
		base, err := url.Parse(upstream.URL + "/")
		if err != nil {
			t.Fatal(err)
		}
		opts.rates = rates.New(base, opts.upstreamTimeout)
	}
	a := &testAPI{t: t, store: projects.NewStore(100), logs: &logBuffer{}, ready: &atomic.Bool{}}
	a.ready.Store(true)
	srv := httptest.NewServer(httpapi.NewHandler(httpapi.Config{
		Tokens:         tokens,
		Store:          a.store,
		Rates:          opts.rates,
		BodyLimitBytes: opts.bodyLimit,
		Logger:         slog.New(slog.NewJSONHandler(a.logs, nil)),
		Ready:          a.ready.Load,
	}))
	t.Cleanup(srv.Close)
	a.url = srv.URL
	return a
}

type response struct {
	status int
	header http.Header
	body   []byte
}

func (r response) json(t *testing.T) map[string]any {
	t.Helper()
	var v map[string]any
	if err := json.Unmarshal(r.body, &v); err != nil {
		t.Fatalf("body is not a JSON object: %q", r.body)
	}
	return v
}

// problem checks the problem details content type, status, and title, and
// returns the decoded body.
func (r response) problem(t *testing.T, status int) map[string]any {
	t.Helper()
	if r.status != status {
		t.Fatalf("status = %d, want %d; body %s", r.status, status, r.body)
	}
	if ct := r.header.Get("Content-Type"); ct != "application/problem+json" {
		t.Fatalf("Content-Type = %q, want application/problem+json", ct)
	}
	p := r.json(t)
	if p["status"] != float64(status) || p["type"] != "about:blank" || p["title"] == "" {
		t.Fatalf("problem body = %v", p)
	}
	return p
}

// pointers returns the JSON Pointers of a problem's field errors.
func pointers(p map[string]any) []string {
	var out []string
	errs, _ := p["errors"].([]any)
	for _, e := range errs {
		out = append(out, e.(map[string]any)["pointer"].(string))
	}
	return out
}

// do sends a request. headers are name/value pairs; "token" is shorthand for
// a bearer Authorization header.
func (a *testAPI) do(method, path, body string, headers ...string) response {
	a.t.Helper()
	var reader io.Reader
	if body != "" {
		reader = strings.NewReader(body)
	}
	req, err := http.NewRequest(method, a.url+path, reader)
	if err != nil {
		a.t.Fatal(err)
	}
	if body != "" {
		req.Header.Set("Content-Type", "application/json")
	}
	for i := 0; i+1 < len(headers); i += 2 {
		if headers[i] == "token" {
			req.Header.Set("Authorization", "Bearer "+headers[i+1])
			continue
		}
		req.Header.Set(headers[i], headers[i+1])
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		a.t.Fatal(err)
	}
	defer resp.Body.Close()
	data, err := io.ReadAll(resp.Body)
	if err != nil {
		a.t.Fatal(err)
	}
	return response{status: resp.StatusCode, header: resp.Header, body: data}
}

// create makes a project as the holder of token and returns its ID.
func (a *testAPI) create(token, name string, budget int) string {
	a.t.Helper()
	body, _ := json.Marshal(map[string]any{"name": name, "budgetCents": budget})
	r := a.do(http.MethodPost, "/projects", string(body), "token", token)
	if r.status != http.StatusCreated {
		a.t.Fatalf("create: status %d, body %s", r.status, r.body)
	}
	return r.json(a.t)["id"].(string)
}
