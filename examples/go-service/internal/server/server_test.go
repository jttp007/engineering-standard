package server_test

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net"
	"net/http"
	"strings"
	"testing"
	"time"

	"example.com/engineering-standard/go-service/internal/server"
)

var testLimits = server.Limits{
	ReadHeaderTimeout: 300 * time.Millisecond,
	ReadTimeout:       600 * time.Millisecond,
	WriteTimeout:      2 * time.Second,
	IdleTimeout:       500 * time.Millisecond,
	MaxHeaderBytes:    16 << 10,
}

// start serves handler on a loopback port with limits.
func start(t *testing.T, handler http.Handler, limits server.Limits) (*server.Server, string) {
	t.Helper()
	srv := server.New(handler, limits, slog.New(slog.DiscardHandler))
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	go func() { _ = srv.Serve(ln) }()
	t.Cleanup(func() { _ = srv.Close() })
	return srv, ln.Addr().String()
}

func dial(t *testing.T, addr string) net.Conn {
	t.Helper()
	conn, err := net.Dial("tcp", addr)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = conn.Close() })
	return conn
}

// closedWithin reads from conn until the server closes it, and fails if
// that takes longer than limit. It returns what the server sent.
func closedWithin(t *testing.T, conn net.Conn, limit time.Duration) (string, time.Duration) {
	t.Helper()
	started := time.Now()
	_ = conn.SetReadDeadline(started.Add(limit))
	data, err := io.ReadAll(conn)
	if err != nil {
		t.Fatalf("connection still open after %v: %v", limit, err)
	}
	return string(data), time.Since(started)
}

var ok = http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
	_, _ = io.WriteString(w, "ok")
})

func TestProductionLimitsAreSetExplicitly(t *testing.T) {
	t.Parallel()
	p := server.Production
	if p.ReadHeaderTimeout <= 0 || p.ReadTimeout <= 0 || p.WriteTimeout <= 0 || p.IdleTimeout <= 0 || p.MaxHeaderBytes <= 0 {
		t.Fatalf("a production limit is unset: %+v", p)
	}
	// Above common load balancer idle timeouts (60 s), so the balancer
	// closes idle connections first.
	if p.IdleTimeout <= 60*time.Second {
		t.Fatalf("IdleTimeout %v is not above 60s", p.IdleTimeout)
	}
	srv := server.New(ok, p, slog.New(slog.DiscardHandler))
	if srv.ReadHeaderTimeout != p.ReadHeaderTimeout || srv.ReadTimeout != p.ReadTimeout ||
		srv.WriteTimeout != p.WriteTimeout || srv.IdleTimeout != p.IdleTimeout ||
		srv.MaxHeaderBytes != p.MaxHeaderBytes || srv.ErrorLog == nil || srv.BaseContext == nil {
		t.Fatalf("server = %+v", srv.Server)
	}
}

func TestSlowHeadersAreCutOff(t *testing.T) {
	t.Parallel()
	_, addr := start(t, ok, testLimits)
	conn := dial(t, addr)
	fmt.Fprint(conn, "GET / HTTP/1.1\r\nHost: test\r\nX-Slow: 1\r\n")
	sent, took := closedWithin(t, conn, 2*time.Second)
	// net/http closes the connection without a 408.
	if sent != "" || took < 200*time.Millisecond {
		t.Fatalf("got %q after %v", sent, took)
	}
}

func TestAConnectionThatSendsNothingIsClosed(t *testing.T) {
	t.Parallel()
	_, addr := start(t, ok, testLimits)
	if sent, _ := closedWithin(t, dial(t, addr), 2*time.Second); sent != "" {
		t.Fatalf("got %q", sent)
	}
}

// The anti-pattern: the zero value of http.Server has no timeouts, so a
// slowloris client holds a connection (and a goroutine) for as long as it
// likes.
func TestZeroValueServerKeepsASlowlorisConnectionOpen(t *testing.T) {
	t.Parallel()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	srv := &http.Server{Handler: ok}
	go func() { _ = srv.Serve(ln) }()
	defer srv.Close()
	conn := dial(t, ln.Addr().String())
	fmt.Fprint(conn, "GET / HTTP/1.1\r\nHost: test\r\n")
	_ = conn.SetReadDeadline(time.Now().Add(time.Second))
	_, err = conn.Read(make([]byte, 1))
	var netErr net.Error
	if !errors.As(err, &netErr) || !netErr.Timeout() {
		t.Fatalf("read = %v, want our own timeout while the server keeps waiting", err)
	}
}

func TestASlowBodyIsCutOffByTheReadTimeout(t *testing.T) {
	t.Parallel()
	readErr := make(chan error, 1)
	_, addr := start(t, http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		_, err := io.ReadAll(r.Body)
		readErr <- err
	}), testLimits)
	conn := dial(t, addr)
	fmt.Fprint(conn, "POST / HTTP/1.1\r\nHost: test\r\nContent-Length: 100\r\n\r\n0123456789")
	select {
	case err := <-readErr:
		var netErr net.Error
		if !errors.As(err, &netErr) || !netErr.Timeout() {
			t.Fatalf("body read error = %v", err)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("the handler is still reading the body")
	}
}

func TestOversizedHeadersAre431(t *testing.T) {
	t.Parallel()
	_, addr := start(t, ok, testLimits)
	conn := dial(t, addr)
	// MaxHeaderBytes plus the 4096 bytes net/http allows on top of it.
	fmt.Fprintf(conn, "GET / HTTP/1.1\r\nHost: test\r\nX-Big: %s\r\n\r\n", strings.Repeat("a", 21<<10))
	resp, err := http.ReadResponse(bufio.NewReader(conn), nil)
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if resp.StatusCode != http.StatusRequestHeaderFieldsTooLarge {
		t.Fatalf("status %d", resp.StatusCode)
	}
}

func TestAnIdleKeepAliveConnectionIsClosed(t *testing.T) {
	t.Parallel()
	// A long ReadTimeout: net/http would use it for idle connections if
	// IdleTimeout were zero.
	limits := testLimits
	limits.ReadTimeout = 5 * time.Second
	_, addr := start(t, ok, limits)
	conn := dial(t, addr)
	reader := bufio.NewReader(conn)
	fmt.Fprint(conn, "GET / HTTP/1.1\r\nHost: test\r\n\r\n")
	resp, err := http.ReadResponse(reader, nil)
	if err != nil {
		t.Fatal(err)
	}
	_, _ = io.Copy(io.Discard, resp.Body)
	resp.Body.Close()
	if resp.Close {
		t.Fatal("the first response closed the connection")
	}
	started := time.Now()
	_ = conn.SetReadDeadline(started.Add(2 * time.Second))
	if _, err := reader.ReadByte(); !errors.Is(err, io.EOF) {
		t.Fatalf("read = %v, want EOF", err)
	}
	if took := time.Since(started); took < 400*time.Millisecond || took > 1500*time.Millisecond {
		t.Fatalf("closed after %v, want about 500ms", took)
	}
}

// WriteTimeout does not stop the handler, but a response that misses it is
// dropped and the connection closed.
func TestAResponseAfterTheWriteTimeoutIsDropped(t *testing.T) {
	t.Parallel()
	limits := testLimits
	limits.WriteTimeout = 300 * time.Millisecond
	_, addr := start(t, http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		time.Sleep(600 * time.Millisecond)
		_, _ = io.WriteString(w, "too late")
	}), limits)
	if got := <-send(t, addr); got.err == nil {
		t.Fatalf("the client got a response: %d %q", got.resp.StatusCode, got.body)
	}
}

type result struct {
	resp *http.Response
	body string
	err  error
}

// send writes one request on its own connection and reads the response in
// the background.
func send(t *testing.T, addr string) <-chan result {
	t.Helper()
	conn := dial(t, addr)
	fmt.Fprint(conn, "GET / HTTP/1.1\r\nHost: test\r\n\r\n")
	out := make(chan result, 1)
	go func() {
		resp, err := http.ReadResponse(bufio.NewReader(conn), nil)
		if err != nil {
			out <- result{err: err}
			return
		}
		body, err := io.ReadAll(resp.Body)
		out <- result{resp: resp, body: string(body), err: err}
	}()
	return out
}

func TestDrainFinishesInFlightRequestsAndRefusesNewConnections(t *testing.T) {
	t.Parallel()
	entered := make(chan struct{}, 1)
	srv, addr := start(t, http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		entered <- struct{}{}
		time.Sleep(300 * time.Millisecond)
		_, _ = io.WriteString(w, "finished")
	}), server.Production)
	// An idle keep-alive connection must not hold the drain.
	idle := dial(t, addr)
	fmt.Fprint(idle, "GET /warm HTTP/1.1\r\nHost: test\r\n\r\n")
	<-entered
	if _, err := http.ReadResponse(bufio.NewReader(idle), nil); err != nil {
		t.Fatal(err)
	}

	inFlight := send(t, addr)
	<-entered
	started := time.Now()
	drained := make(chan bool, 1)
	go func() {
		forced, err := srv.Drain(5 * time.Second)
		if err != nil {
			t.Error(err)
		}
		drained <- forced
	}()
	time.Sleep(50 * time.Millisecond)
	if conn, err := net.Dial("tcp", addr); err == nil {
		conn.Close()
		t.Fatal("a new connection was accepted during the drain")
	}
	got := <-inFlight
	if got.err != nil || got.body != "finished" || !got.resp.Close {
		t.Fatalf("in-flight request: %+v", got)
	}
	if forced := <-drained; forced {
		t.Fatal("the drain was forced")
	}
	if took := time.Since(started); took > 2*time.Second {
		t.Fatalf("drain took %v", took)
	}
}

func TestDrainWaitsForAResponseThatIsAlreadyStreaming(t *testing.T) {
	t.Parallel()
	firstChunk := make(chan struct{})
	srv, addr := start(t, http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = io.WriteString(w, "first,")
		_ = http.NewResponseController(w).Flush()
		close(firstChunk)
		time.Sleep(300 * time.Millisecond)
		_, _ = io.WriteString(w, "second")
	}), server.Production)
	streaming := send(t, addr)
	<-firstChunk
	forced, err := srv.Drain(5 * time.Second)
	if err != nil || forced {
		t.Fatalf("drain: forced %v, err %v", forced, err)
	}
	if got := <-streaming; got.err != nil || got.body != "first,second" {
		t.Fatalf("streamed response: %+v", got)
	}
}

// net/http counts a connection that has not sent a request as idle only once
// it is 5 seconds old, so a pre-opened connection (a browser preconnect, a
// proxy's spare connection) holds the drain for about 5 seconds.
func TestANeverUsedConnectionHoldsTheDrainForAboutFiveSeconds(t *testing.T) {
	t.Parallel()
	srv, addr := start(t, ok, server.Production)
	unused := dial(t, addr)
	time.Sleep(50 * time.Millisecond)
	started := time.Now()
	forced, err := srv.Drain(10 * time.Second)
	took := time.Since(started)
	if err != nil || forced {
		t.Fatalf("drain: forced %v, err %v", forced, err)
	}
	if took < 4*time.Second || took > 8*time.Second {
		t.Fatalf("drain took %v, want about 5s", took)
	}
	if sent, _ := closedWithin(t, unused, time.Second); sent != "" {
		t.Fatalf("got %q", sent)
	}
}

// With a grace period shorter than that, the same connection makes the drain
// look like a failure.
func TestAGraceShorterThanFiveSecondsIsForcedByANeverUsedConnection(t *testing.T) {
	t.Parallel()
	srv, addr := start(t, ok, server.Production)
	dial(t, addr)
	time.Sleep(50 * time.Millisecond)
	forced, err := srv.Drain(time.Second)
	if err != nil || !forced {
		t.Fatalf("drain: forced %v, err %v", forced, err)
	}
}

func TestRequestsStillRunningAfterTheGraceAreCancelled(t *testing.T) {
	t.Parallel()
	cause := make(chan error, 1)
	entered := make(chan struct{})
	srv, addr := start(t, http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		close(entered)
		<-r.Context().Done()
		cause <- context.Cause(r.Context())
	}), server.Production)
	stuck := send(t, addr)
	<-entered
	started := time.Now()
	forced, err := srv.Drain(300 * time.Millisecond)
	if err != nil || !forced {
		t.Fatalf("drain: forced %v, err %v", forced, err)
	}
	if took := time.Since(started); took > 2*time.Second {
		t.Fatalf("drain took %v", took)
	}
	select {
	case got := <-cause:
		if !errors.Is(got, server.ErrGraceExpired) {
			t.Fatalf("handler context cause = %v", got)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("the handler's context was not cancelled")
	}
	if got := <-stuck; got.err == nil {
		t.Fatalf("the client got a response: %+v", got)
	}
}
