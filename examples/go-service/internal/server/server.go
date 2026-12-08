// Package server configures net/http's server limits and graceful shutdown.
package server

import (
	"context"
	"errors"
	"log/slog"
	"net"
	"net/http"
	"time"
)

// Limits are the server settings that the zero value of http.Server leaves
// unbounded.
type Limits struct {
	// ReadHeaderTimeout bounds reading the request line and headers, which
	// is what a slowloris client stretches out. A connection that sends
	// nothing is closed after it too.
	ReadHeaderTimeout time.Duration
	// ReadTimeout bounds reading the whole request, body included.
	ReadTimeout time.Duration
	// WriteTimeout bounds the time from the end of the request headers to
	// the end of the response.
	WriteTimeout time.Duration
	// IdleTimeout closes keep-alive connections that wait this long for the
	// next request. Keep it above the load balancer's idle timeout, so the
	// balancer closes first and never reuses a connection the server is
	// closing.
	IdleTimeout time.Duration
	// MaxHeaderBytes caps the request line and headers. net/http allows
	// 4096 bytes more than this before it answers 431.
	MaxHeaderBytes int
}

// Production is what the service runs with.
var Production = Limits{
	ReadHeaderTimeout: 10 * time.Second,
	ReadTimeout:       30 * time.Second,
	WriteTimeout:      30 * time.Second,
	IdleTimeout:       65 * time.Second,
	MaxHeaderBytes:    16 << 10,
}

// ErrGraceExpired is the cause of the request contexts that Drain cancels.
var ErrGraceExpired = errors.New("shutdown grace period expired")

// Server is an http.Server with every limit set and a two-stage shutdown.
type Server struct {
	*http.Server
	cancelRequests context.CancelCauseFunc
}

// New returns a server for handler. Server errors (failed TLS handshakes,
// accept errors) go to logger at warning level.
func New(handler http.Handler, limits Limits, logger *slog.Logger) *Server {
	base, cancel := context.WithCancelCause(context.Background())
	return &Server{
		Server: &http.Server{
			Handler:           handler,
			ReadHeaderTimeout: limits.ReadHeaderTimeout,
			ReadTimeout:       limits.ReadTimeout,
			WriteTimeout:      limits.WriteTimeout,
			IdleTimeout:       limits.IdleTimeout,
			MaxHeaderBytes:    limits.MaxHeaderBytes,
			ErrorLog:          slog.NewLogLogger(logger.Handler(), slog.LevelWarn),
			// Every request context derives from base, so Drain can cancel
			// the work of requests it cuts off.
			BaseContext: func(net.Listener) context.Context { return base },
		},
		cancelRequests: cancel,
	}
}

// Drain stops accepting connections and lets in-flight requests finish:
// their responses carry Connection: close, and idle connections are closed.
// A connection that has not sent a request yet counts as idle only after it
// is 5 seconds old, so it can hold Drain for up to about 5 seconds. If
// requests are still running when grace runs out, Drain cancels their
// contexts and closes every connection, and reports forced. Handlers that
// ignore their context may still be running when it returns.
func (s *Server) Drain(grace time.Duration) (forced bool, err error) {
	ctx, cancel := context.WithTimeout(context.Background(), grace)
	defer cancel()
	err = s.Shutdown(ctx)
	if errors.Is(err, context.DeadlineExceeded) {
		s.cancelRequests(ErrGraceExpired)
		return true, s.Close()
	}
	s.cancelRequests(nil)
	return false, err
}
