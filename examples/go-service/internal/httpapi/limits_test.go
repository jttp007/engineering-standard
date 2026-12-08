package httpapi_test

import (
	"bufio"
	"fmt"
	"log/slog"
	"net"
	"net/http"
	"testing"
	"time"

	"example.com/engineering-standard/go-service/internal/httpapi"
	"example.com/engineering-standard/go-service/internal/projects"
	"example.com/engineering-standard/go-service/internal/server"
)

// The server's ReadTimeout ends a slow upload; the handler answers 408 and
// the connection is closed.
func TestSlowUploadIsA408(t *testing.T) {
	t.Parallel()
	srv := server.New(httpapi.NewHandler(httpapi.Config{
		Tokens:         tokens,
		Store:          projects.NewStore(10),
		BodyLimitBytes: 1024,
		Logger:         slog.New(slog.DiscardHandler),
		Ready:          func() bool { return true },
	}), server.Limits{
		ReadHeaderTimeout: 300 * time.Millisecond,
		ReadTimeout:       500 * time.Millisecond,
		WriteTimeout:      2 * time.Second,
		IdleTimeout:       time.Second,
		MaxHeaderBytes:    16 << 10,
	}, slog.New(slog.DiscardHandler))
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	go func() { _ = srv.Serve(ln) }()
	defer srv.Close()

	conn, err := net.Dial("tcp", ln.Addr().String())
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	started := time.Now()
	fmt.Fprintf(conn, "POST /projects HTTP/1.1\r\nHost: test\r\nAuthorization: Bearer %s\r\n"+
		"Content-Type: application/json\r\nContent-Length: 100\r\n\r\n{\"name\":", tokenA)
	_ = conn.SetReadDeadline(time.Now().Add(3 * time.Second))
	resp, err := http.ReadResponse(bufio.NewReader(conn), nil)
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if resp.StatusCode != http.StatusRequestTimeout || !resp.Close {
		t.Fatalf("status %d, close %v", resp.StatusCode, resp.Close)
	}
	if took := time.Since(started); took < 400*time.Millisecond || took > 2*time.Second {
		t.Fatalf("answered after %v, want about 500ms", took)
	}
}
