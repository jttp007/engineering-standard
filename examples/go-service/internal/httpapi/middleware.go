package httpapi

import (
	"context"
	"crypto/rand"
	"fmt"
	"log/slog"
	"net/http"
	"regexp"
	"runtime/debug"
	"time"

	"example.com/engineering-standard/go-service/internal/auth"
	"example.com/engineering-standard/go-service/internal/projects"
)

type (
	requestIDKey struct{}
	identityKey  struct{}
)

var safeRequestID = regexp.MustCompile(`^[A-Za-z0-9._-]{1,64}$`)

func requestIDFrom(ctx context.Context) string {
	id, _ := ctx.Value(requestIDKey{}).(string)
	return id
}

// identityFrom panics when a handler that needs an identity was registered
// as public: that is a programming error, and the recovery middleware turns
// it into a logged 500.
func identityFrom(ctx context.Context) projects.Identity {
	identity, ok := ctx.Value(identityKey{}).(projects.Identity)
	if !ok {
		panic("route registered without authentication")
	}
	return identity
}

// statusRecorder remembers the status for the access log. Unwrap lets
// http.ResponseController reach the underlying writer.
type statusRecorder struct {
	http.ResponseWriter
	status int
}

func (r *statusRecorder) WriteHeader(code int) {
	if r.status == 0 && code >= 200 {
		r.status = code
	}
	r.ResponseWriter.WriteHeader(code)
}

func (r *statusRecorder) Write(b []byte) (int, error) {
	if r.status == 0 {
		r.status = http.StatusOK
	}
	return r.ResponseWriter.Write(b)
}

func (r *statusRecorder) Unwrap() http.ResponseWriter {
	return r.ResponseWriter
}

// observe assigns the request ID, recovers panics, and writes one access log
// entry per request. It logs the matched route pattern, not the URL, because
// query strings can carry secrets.
func observe(logger *slog.Logger, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		started := time.Now()
		id := r.Header.Get("X-Request-Id")
		if !safeRequestID.MatchString(id) {
			id = rand.Text()
		}
		r = r.WithContext(context.WithValue(r.Context(), requestIDKey{}, id))
		w.Header().Set("X-Request-Id", id)
		rec := &statusRecorder{ResponseWriter: w}
		aborted := false
		defer func() {
			if v := recover(); v != nil {
				if v == http.ErrAbortHandler {
					panic(v)
				}
				logger.ErrorContext(r.Context(), "unhandled panic",
					"requestId", id, "method", r.Method, "route", r.Pattern,
					"panic", fmt.Sprint(v), "stack", string(debug.Stack()))
				if rec.status == 0 {
					writeProblem(rec, r, http.StatusInternalServerError, nil)
				} else {
					// Too late for a problem body: abort so the client sees a
					// broken response, not a complete-looking one.
					aborted = true
				}
			}
			route := r.Pattern
			if route == "" {
				route = "unmatched"
			}
			logger.InfoContext(r.Context(), "request",
				"requestId", id, "method", r.Method, "route", route,
				"status", rec.status, "durationMs", time.Since(started).Milliseconds(),
				"canceled", r.Context().Err() != nil)
			if aborted {
				panic(http.ErrAbortHandler)
			}
		}()
		next.ServeHTTP(rec, r)
	})
}

// securityHeaders is set before anything else runs, so errors get them too.
func securityHeaders(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("X-Frame-Options", "DENY")
		h.Set("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
		h.Set("Referrer-Policy", "no-referrer")
		h.Set("Cache-Control", "no-store")
		next.ServeHTTP(w, r)
	})
}

func requireBearer(tokens auth.Tokens, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		identity, ok := auth.Authenticate(r.Header.Get("Authorization"), tokens)
		if !ok {
			w.Header().Set("WWW-Authenticate", `Bearer realm="api"`)
			writeProblem(w, r, http.StatusUnauthorized, nil)
			return
		}
		next.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), identityKey{}, identity)))
	})
}
