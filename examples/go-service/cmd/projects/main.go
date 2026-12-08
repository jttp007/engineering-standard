// Command projects runs the projects API.
package main

import (
	"context"
	"errors"
	"io"
	"log/slog"
	"net"
	"os"
	"os/signal"
	"sync/atomic"
	"syscall"

	"example.com/engineering-standard/go-service/internal/config"
	"example.com/engineering-standard/go-service/internal/httpapi"
	"example.com/engineering-standard/go-service/internal/projects"
	"example.com/engineering-standard/go-service/internal/rates"
	"example.com/engineering-standard/go-service/internal/server"
)

func main() {
	newStore := func() *projects.Store { return projects.NewStore(10_000) }
	os.Exit(run(context.Background(), os.Getenv, os.Stdout, newStore))
}

// run is main without the process exit, so tests can drive it. newStore
// opens the store (in a real service, the database pool) once the
// configuration is known to be valid; run closes it after the HTTP server
// has drained.
func run(ctx context.Context, getenv func(string) string, stdout io.Writer, newStore func() *projects.Store) int {
	logger := slog.New(slog.NewJSONHandler(stdout, nil))
	cfg, err := config.Load(getenv)
	if err != nil {
		var cfgErr *config.Error
		if errors.As(err, &cfgErr) {
			// Names the variables, never their values.
			logger.Error("invalid configuration", "variables", cfgErr.Variables)
		}
		return 1
	}

	ctx, stop := signal.NotifyContext(ctx, syscall.SIGTERM, os.Interrupt)
	defer stop()

	store := newStore()
	var ready atomic.Bool
	srv := server.New(httpapi.NewHandler(httpapi.Config{
		Tokens:         cfg.Tokens,
		Store:          store,
		Rates:          rates.New(cfg.RatesURL, cfg.UpstreamTimeout),
		BodyLimitBytes: cfg.BodyLimitBytes,
		Logger:         logger,
		Ready:          ready.Load,
	}), server.Production, logger)

	ln, err := net.Listen("tcp", cfg.Addr)
	if err != nil {
		logger.Error("listen failed", "error", err.Error())
		store.Close()
		return 1
	}
	serveErr := make(chan error, 1)
	go func() { serveErr <- srv.Serve(ln) }()
	ready.Store(true)
	logger.Info("listening", "addr", ln.Addr().String())

	select {
	case <-ctx.Done():
	case err := <-serveErr:
		logger.Error("server stopped", "error", err.Error())
		store.Close()
		return 1
	}
	// Restore default signal handling: a second SIGTERM or Ctrl-C ends the
	// process at once.
	stop()
	ready.Store(false)
	logger.Info("shutting down", "graceMs", cfg.ShutdownGrace.Milliseconds())
	forced, err := srv.Drain(cfg.ShutdownGrace)
	// Close dependencies only after the HTTP server has drained.
	store.Close()
	if err != nil {
		logger.Error("shutdown failed", "error", err.Error())
		return 1
	}
	if forced {
		logger.Warn("stopped", "forced", true)
	} else {
		logger.Info("stopped", "forced", false)
	}
	return 0
}
