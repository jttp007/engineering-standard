// Package httpapi is the HTTP transport for the projects API.
package httpapi

import (
	"context"
	"errors"
	"log/slog"
	"math"
	"net/http"

	"example.com/engineering-standard/go-service/internal/auth"
	"example.com/engineering-standard/go-service/internal/projects"
	"example.com/engineering-standard/go-service/internal/rates"
)

// RateSource returns exchange rates; *rates.Client implements it.
type RateSource interface {
	Rate(ctx context.Context, currency string) (float64, error)
}

// Config holds the handler's dependencies.
type Config struct {
	Tokens         auth.Tokens
	Store          *projects.Store
	Rates          RateSource
	BodyLimitBytes int64
	Logger         *slog.Logger
	// Ready reports whether the process should receive traffic.
	Ready func() bool
}

// Route is one registered route. An empty Method matches every method.
type Route struct {
	Method  string
	Pattern string
	Public  bool
}

type route struct {
	Route
	handler http.HandlerFunc
}

type handlers struct {
	cfg Config
}

func (h *handlers) routes() []route {
	return []route{
		{Route{http.MethodGet, "/health/live", true}, h.live},
		{Route{http.MethodGet, "/health/ready", true}, h.ready},
		{Route{http.MethodPost, "/projects", false}, h.createProject},
		{Route{http.MethodGet, "/projects/{id}", false}, h.getProject},
		{Route{http.MethodGet, "/projects/{id}/budget", false}, h.projectBudget},
		// Everything else is a 404 problem, and only for authenticated
		// callers: anonymous clients learn nothing about the routes.
		{Route{"", "/", false}, h.notFound},
	}
}

// Routes lists every registered route, so a test can check that each one
// that is not public requires a token.
func Routes() []Route {
	var list []Route
	for _, r := range (&handlers{}).routes() {
		list = append(list, r.Route)
	}
	return list
}

// NewHandler returns the API with its middleware. From the outside in: the
// access log, request ID, and panic recovery; security headers; cross-origin
// (CSRF) protection; then the routes, each wrapped in bearer authentication
// unless it is public.
func NewHandler(cfg Config) http.Handler {
	h := &handlers{cfg: cfg}
	mux := http.NewServeMux()
	for _, r := range h.routes() {
		var handler http.Handler = r.handler
		if !r.Public {
			handler = requireBearer(cfg.Tokens, handler)
		}
		pattern := r.Pattern
		if r.Method != "" {
			pattern = r.Method + " " + r.Pattern
		}
		mux.Handle(pattern, handler)
	}
	csrf := http.NewCrossOriginProtection()
	csrf.SetDenyHandler(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		writeProblem(w, r, http.StatusForbidden, nil)
	}))
	return observe(cfg.Logger, securityHeaders(csrf.Handler(mux)))
}

// fail logs an unexpected error and answers with a bare 500.
func (h *handlers) fail(w http.ResponseWriter, r *http.Request, err error) {
	h.cfg.Logger.ErrorContext(r.Context(), "unhandled error",
		"requestId", requestIDFrom(r.Context()), "method", r.Method, "route", r.Pattern, "error", err.Error())
	writeProblem(w, r, http.StatusInternalServerError, nil)
}

func (h *handlers) live(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, "application/json", map[string]string{"status": "ok"})
}

func (h *handlers) ready(w http.ResponseWriter, r *http.Request) {
	if !h.cfg.Ready() {
		writeProblem(w, r, http.StatusServiceUnavailable, nil)
		return
	}
	writeJSON(w, http.StatusOK, "application/json", map[string]string{"status": "ready"})
}

func (h *handlers) notFound(w http.ResponseWriter, r *http.Request) {
	writeProblem(w, r, http.StatusNotFound, nil)
}

func (h *handlers) createProject(w http.ResponseWriter, r *http.Request) {
	identity := identityFrom(r.Context())
	body, status := readJSONBody(w, r, h.cfg.BodyLimitBytes)
	if status != 0 {
		writeProblem(w, r, status, nil)
		return
	}
	in, status, errs := parseCreateProject(body)
	if status != 0 {
		writeProblem(w, r, status, errs)
		return
	}
	project, err := h.cfg.Store.Create(identity, in.Name, in.BudgetCents)
	if err != nil {
		h.fail(w, r, err)
		return
	}
	w.Header().Set("Location", "/projects/"+project.ID)
	writeJSON(w, http.StatusCreated, "application/json", project.View())
}

// findProject looks the project up within the caller's tenant. A malformed
// ID, a missing project, and another tenant's project are all "not found".
func (h *handlers) findProject(r *http.Request) (projects.Project, bool, error) {
	id := r.PathValue("id")
	if !projects.ValidID(id) {
		return projects.Project{}, false, nil
	}
	return h.cfg.Store.FindForTenant(identityFrom(r.Context()).TenantID, id)
}

func (h *handlers) getProject(w http.ResponseWriter, r *http.Request) {
	project, ok, err := h.findProject(r)
	switch {
	case err != nil:
		h.fail(w, r, err)
	case !ok:
		writeProblem(w, r, http.StatusNotFound, nil)
	default:
		writeJSON(w, http.StatusOK, "application/json", project.View())
	}
}

type budgetView struct {
	Currency    string `json:"currency"`
	AmountMinor int64  `json:"amountMinor"`
}

func (h *handlers) projectBudget(w http.ResponseWriter, r *http.Request) {
	currency, status, errs := parseBudgetQuery(r.URL.RawQuery)
	if status != 0 {
		writeProblem(w, r, status, errs)
		return
	}
	project, ok, err := h.findProject(r)
	if err != nil {
		h.fail(w, r, err)
		return
	}
	if !ok {
		writeProblem(w, r, http.StatusNotFound, nil)
		return
	}
	// The request context ends when the client disconnects, so the outbound
	// call stops too.
	rate, err := h.cfg.Rates.Rate(r.Context(), currency)
	switch {
	case errors.Is(err, rates.ErrClientGone):
		return // Nobody is waiting for the answer.
	case errors.Is(err, rates.ErrTimeout):
		h.cfg.Logger.WarnContext(r.Context(), "upstream timeout", "requestId", requestIDFrom(r.Context()))
		writeProblem(w, r, http.StatusGatewayTimeout, nil)
		return
	case errors.Is(err, rates.ErrUpstream):
		// Logged for operators; the client gets no upstream detail.
		h.cfg.Logger.WarnContext(r.Context(), "upstream error",
			"requestId", requestIDFrom(r.Context()), "error", err.Error())
		writeProblem(w, r, http.StatusBadGateway, nil)
		return
	case err != nil:
		h.fail(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, "application/json", budgetView{
		Currency:    currency,
		AmountMinor: int64(math.Round(float64(project.BudgetCents) * rate)),
	})
}
