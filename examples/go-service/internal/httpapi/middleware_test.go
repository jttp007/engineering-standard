package httpapi

import (
	"bytes"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
)

// lockedBuffer is written by the server's goroutines and read by the test.
type lockedBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *lockedBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *lockedBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

func TestPanicAfterTheHeadersAbortsTheResponse(t *testing.T) {
	t.Parallel()
	var logs lockedBuffer
	srv := httptest.NewUnstartedServer(observe(slog.New(slog.NewJSONHandler(&logs, nil)),
		http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			// No Content-Length: the response is chunked, so only the abort
			// tells the client that the body is incomplete.
			w.WriteHeader(http.StatusOK)
			_, _ = io.WriteString(w, "partial")
			// The status recorder unwraps, so the flush reaches the connection
			// and the client really has the headers before the panic.
			if err := http.NewResponseController(w).Flush(); err != nil {
				panic(err)
			}
			panic("half-way failure")
		})))
	// net/http logs the aborted handler itself; keep the test output clean.
	srv.Config.ErrorLog = slog.NewLogLogger(slog.DiscardHandler, slog.LevelError)
	srv.Start()
	defer srv.Close()

	resp, err := http.Get(srv.URL)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if _, err := io.ReadAll(resp.Body); err == nil {
		t.Fatal("the client read a complete-looking response")
	}
	if !strings.Contains(logs.String(), `"msg":"unhandled panic"`) || !strings.Contains(logs.String(), `"status":200`) {
		t.Fatalf("logs:\n%s", logs.String())
	}
}

func TestErrAbortHandlerIsPassedThroughWithoutAnErrorLog(t *testing.T) {
	t.Parallel()
	var logs lockedBuffer
	handler := observe(slog.New(slog.NewJSONHandler(&logs, nil)),
		http.HandlerFunc(func(http.ResponseWriter, *http.Request) { panic(http.ErrAbortHandler) }))
	defer func() {
		if v := recover(); v != http.ErrAbortHandler {
			t.Fatalf("recovered %v, want http.ErrAbortHandler", v)
		}
		if strings.Contains(logs.String(), "unhandled panic") {
			t.Fatalf("logged as an error:\n%s", logs.String())
		}
	}()
	handler.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/", nil))
}

func TestPointerEscaping(t *testing.T) {
	t.Parallel()
	for in, want := range map[string]string{"a": "/a", "a/b": "/a~1b", "m~n": "/m~0n", "~1": "/~01", "": "/"} {
		if got := pointer(in); got != want {
			t.Errorf("pointer(%q) = %q, want %q", in, got, want)
		}
	}
	if got := pointer(); got != "" {
		t.Errorf("pointer() = %q", got)
	}
}
