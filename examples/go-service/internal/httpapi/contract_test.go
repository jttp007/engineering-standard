package httpapi_test

import (
	"bytes"
	"compress/gzip"
	"context"
	"encoding/json"
	"errors"
	"io"
	"maps"
	"net/http"
	"slices"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"example.com/engineering-standard/go-service/internal/httpapi"
)

const wellFormedID = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

func TestLivenessIsPublic(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	r := a.do(http.MethodGet, "/health/live", "")
	if r.status != http.StatusOK || r.json(t)["status"] != "ok" {
		t.Fatalf("liveness: %d %s", r.status, r.body)
	}
}

func TestEveryRouteOutsideThePublicListRequiresAToken(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	var public, checked []string
	for _, route := range httpapi.Routes() {
		if route.Public {
			public = append(public, route.Method+" "+route.Pattern)
			continue
		}
		path := strings.ReplaceAll(route.Pattern, "{id}", wellFormedID)
		if path == "/" {
			path = "/no-such-route"
		}
		methods := []string{route.Method}
		if route.Method == "" {
			methods = []string{http.MethodGet, http.MethodPost, http.MethodDelete}
		}
		for _, method := range methods {
			r := a.do(method, path, "")
			r.problem(t, http.StatusUnauthorized)
			if got := r.header.Get("WWW-Authenticate"); !strings.HasPrefix(got, "Bearer ") {
				t.Errorf("%s %s: WWW-Authenticate = %q", method, path, got)
			}
			checked = append(checked, method+" "+path)
		}
	}
	// Adding a public route must be a deliberate change to this list.
	if want := []string{"GET /health/live", "GET /health/ready"}; !slices.Equal(public, want) {
		t.Fatalf("public routes = %v, want %v", public, want)
	}
	if len(checked) < 6 {
		t.Fatalf("only %d protected routes checked: %v", len(checked), checked)
	}
}

func TestUnauthorizedIsAProblemWithABearerChallenge(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	for name, header := range map[string]string{
		"missing":        "",
		"unknown token":  "Bearer unknown-token-0123456789abcdef",
		"basic scheme":   "Basic dGVuYW50LWE6c2VjcmV0",
		"too short":      "Bearer short",
		"lowercase":      "bearer " + tokenA,
		"trailing value": "Bearer " + tokenA + " extra",
	} {
		r := a.do(http.MethodGet, "/projects/"+wellFormedID, "", "Authorization", header)
		r.problem(t, http.StatusUnauthorized)
		if got := r.header.Get("WWW-Authenticate"); got != `Bearer realm="api"` {
			t.Errorf("%s: WWW-Authenticate = %q", name, got)
		}
	}
}

func TestCreateReturnsLocationAndOnlyPublicFields(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	r := a.do(http.MethodPost, "/projects", `{"name":"  Apollo  ","budgetCents":1200}`, "token", tokenA)
	if r.status != http.StatusCreated {
		t.Fatalf("status %d: %s", r.status, r.body)
	}
	body := r.json(t)
	if keys := slices.Sorted(maps.Keys(body)); !slices.Equal(keys, []string{"budgetCents", "id", "name"}) {
		t.Fatalf("fields = %v", keys)
	}
	if body["name"] != "Apollo" || body["budgetCents"] != float64(1200) {
		t.Fatalf("body = %v", body)
	}
	if got := r.header.Get("Location"); got != "/projects/"+body["id"].(string) {
		t.Fatalf("Location = %q", got)
	}
	// Another user in the same tenant can read it.
	again := a.do(http.MethodGet, r.header.Get("Location"), "", "token", tokenA2)
	if again.status != http.StatusOK || !bytes.Equal(again.body, r.body) {
		t.Fatalf("read back: %d %s", again.status, again.body)
	}
}

func TestCreateRejectsWhatTheSchemaDoesNotAllow(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	cases := map[string]struct {
		body     string
		pointers []string
	}{
		"mass assignment":  {`{"name":"x","budgetCents":1,"tenantId":"tenant-b"}`, []string{"/tenantId"}},
		"string number":    {`{"name":"x","budgetCents":"100"}`, []string{"/budgetCents"}},
		"fraction":         {`{"name":"x","budgetCents":1.5}`, []string{"/budgetCents"}},
		"integral float":   {`{"name":"x","budgetCents":5.0}`, []string{"/budgetCents"}},
		"exponent":         {`{"name":"x","budgetCents":1e3}`, []string{"/budgetCents"}},
		"boolean":          {`{"name":"x","budgetCents":true}`, []string{"/budgetCents"}},
		"null number":      {`{"name":"x","budgetCents":null}`, []string{"/budgetCents"}},
		"negative":         {`{"name":"x","budgetCents":-1}`, []string{"/budgetCents"}},
		"too large":        {`{"name":"x","budgetCents":1000000001}`, []string{"/budgetCents"}},
		"null name":        {`{"name":null,"budgetCents":1}`, []string{"/name"}},
		"number name":      {`{"name":7,"budgetCents":1}`, []string{"/name"}},
		"blank name":       {`{"name":"   ","budgetCents":1}`, []string{"/name"}},
		"long name":        {`{"name":"` + strings.Repeat("é", 101) + `","budgetCents":1}`, []string{"/name"}},
		"missing fields":   {`{}`, []string{"/name", "/budgetCents"}},
		"escaped pointer":  {`{"name":"x","budgetCents":1,"a/b~c":1}`, []string{"/a~1b~0c"}},
		"array":            {`[]`, []string{""}},
		"null body":        {`null`, []string{""}},
		"every error kind": {`{"name":1,"budgetCents":"1","x":1,"y":2}`, []string{"/name", "/budgetCents", "/x", "/y"}},
	}
	for name, tc := range cases {
		r := a.do(http.MethodPost, "/projects", tc.body, "token", tokenA)
		p := r.problem(t, http.StatusUnprocessableEntity)
		if got := pointers(p); !slices.Equal(got, tc.pointers) {
			t.Errorf("%s: pointers = %q, want %q", name, got, tc.pointers)
		}
		if p["title"] != "Unprocessable Content" {
			t.Errorf("%s: title %v", name, p["title"])
		}
	}
	// The messages say what is wrong with the type, not just where.
	for body, want := range map[string]string{
		`{"name":null,"budgetCents":1}`:  "must be a string",
		`{"name":"x","budgetCents":5.0}`: "must be an integer",
		`{"name":"x","budgetCents":"5"}`: "must be an integer",
		`{"name":"x","budgetCents":-1}`:  "must be between 0 and 1000000000",
	} {
		p := a.do(http.MethodPost, "/projects", body, "token", tokenA).problem(t, http.StatusUnprocessableEntity)
		if detail := p["errors"].([]any)[0].(map[string]any)["detail"]; detail != want {
			t.Errorf("%s: detail %q, want %q", body, detail, want)
		}
	}
	// "name" is exactly 100 characters (not bytes) at the limit.
	if r := a.do(http.MethodPost, "/projects", `{"name":"`+strings.Repeat("é", 100)+`","budgetCents":0}`, "token", tokenA); r.status != http.StatusCreated {
		t.Fatalf("100 characters: %d %s", r.status, r.body)
	}
}

func TestFieldErrorsAreCapped(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{bodyLimit: 4096})
	fields := map[string]int{}
	for i := range 30 {
		fields["extra"+string(rune('a'+i%26))+string(rune('a'+i/26))] = i
	}
	body, _ := json.Marshal(fields)
	p := a.do(http.MethodPost, "/projects", string(body), "token", tokenA).problem(t, http.StatusUnprocessableEntity)
	if n := len(pointers(p)); n != 20 {
		t.Fatalf("%d field errors, want 20", n)
	}
}

func TestErrorsNeverEchoTheSubmittedValue(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	for _, body := range []string{
		`{"name":["SECRET-1"],"budgetCents":"SECRET-2","role":"SECRET-3"}`,
		`{"name":"SECRET-4","budgetCents":`,
		`{"name":"SECRET-5","budgetCents":1} {"SECRET-6":1}`,
	} {
		r := a.do(http.MethodPost, "/projects", body, "token", tokenA)
		if r.status != http.StatusUnprocessableEntity && r.status != http.StatusBadRequest {
			t.Fatalf("%s: status %d", body, r.status)
		}
		if bytes.Contains(r.body, []byte("SECRET")) {
			t.Fatalf("response echoes the input: %s", r.body)
		}
	}
}

func TestMalformedJSONIsABadRequest(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	for _, body := range []string{
		`{"name":"x","budgetCents":1} {}`,
		`{"name":"x","budgetCents":1`,
		`{'name':'x'}`,
		// Duplicate names, including one spelled with an escape.
		`{"name":"x","budgetCents":1,"budgetCents":2}`,
		`{"name":"x","budgetCents":1,"\u006eame":"y"}`,
	} {
		a.do(http.MethodPost, "/projects", body, "token", tokenA).problem(t, http.StatusBadRequest)
	}
}

func TestBodyOverTheLimitIs413(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{bodyLimit: 1024})
	big := `{"name":"` + strings.Repeat("x", 2000) + `","budgetCents":1}`
	if p := a.do(http.MethodPost, "/projects", big, "token", tokenA).problem(t, http.StatusRequestEntityTooLarge); p["title"] != "Content Too Large" {
		t.Fatalf("title %v", p["title"])
	}
	// Anonymous clients are refused before the body is read.
	a.do(http.MethodPost, "/projects", big).problem(t, http.StatusUnauthorized)
}

func TestOnlyUncompressedJSONIsAccepted(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	valid := `{"name":"x","budgetCents":1}`
	a.do(http.MethodPost, "/projects", valid, "token", tokenA, "Content-Type", "text/plain").
		problem(t, http.StatusUnsupportedMediaType)
	a.do(http.MethodPost, "/projects", valid, "token", tokenA, "Content-Type", "application/json-seq").
		problem(t, http.StatusUnsupportedMediaType)
	a.do(http.MethodPost, "/projects", valid, "token", tokenA, "Content-Type", "application/merge-patch+json").
		problem(t, http.StatusUnsupportedMediaType)
	var gz bytes.Buffer
	w := gzip.NewWriter(&gz)
	_, _ = io.WriteString(w, valid)
	_ = w.Close()
	a.do(http.MethodPost, "/projects", gz.String(), "token", tokenA, "Content-Encoding", "gzip").
		problem(t, http.StatusUnsupportedMediaType)
	if r := a.do(http.MethodPost, "/projects", valid, "token", tokenA, "Content-Type", "application/json; charset=utf-8"); r.status != http.StatusCreated {
		t.Fatalf("charset parameter: %d", r.status)
	}
}

func TestNotFoundLooksTheSameForOtherTenantsMissingAndMalformedIDs(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	id := a.create(tokenA, "Apollo", 100)
	strip := func(r response) map[string]any {
		p := r.problem(t, http.StatusNotFound)
		delete(p, "requestId")
		return p
	}
	want := strip(a.do(http.MethodGet, "/projects/"+id, "", "token", tokenB))
	for _, path := range []string{
		"/projects/" + wellFormedID,
		"/projects/not-an-id",
		"/projects/" + strings.ToLower(id),
		"/projects/" + id + "/budget?currency=EUR",
	} {
		token := tokenB
		if path == "/projects/"+strings.ToLower(id) {
			token = tokenA
		}
		if got := strip(a.do(http.MethodGet, path, "", "token", token)); !maps.Equal(got, want) {
			t.Fatalf("%s: %v, want %v", path, got, want)
		}
	}
}

func TestUnknownRoutesAreProblems(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	id := a.create(tokenA, "Apollo", 100)
	a.do(http.MethodGet, "/admin", "", "token", tokenA).problem(t, http.StatusNotFound)
	a.do(http.MethodDelete, "/projects/"+id, "", "token", tokenA).problem(t, http.StatusNotFound)
	a.do(http.MethodGet, "/admin", "").problem(t, http.StatusUnauthorized)
}

func TestSecurityHeadersOnSuccessAndErrors(t *testing.T) {
	t.Parallel()
	failing := rateFunc(func(context.Context, string) (float64, error) { return 0, errors.New("boom") })
	a := newAPI(t, options{rates: failing})
	id := a.create(tokenA, "Apollo", 100)
	for name, r := range map[string]response{
		"200": a.do(http.MethodGet, "/health/live", ""),
		"401": a.do(http.MethodGet, "/projects/"+id, ""),
		"403": a.do(http.MethodPost, "/projects", `{}`, "token", tokenA, "Sec-Fetch-Site", "cross-site"),
		"404": a.do(http.MethodGet, "/nope", "", "token", tokenA),
		"500": a.do(http.MethodGet, "/projects/"+id+"/budget?currency=EUR", "", "token", tokenA),
	} {
		if r.status != map[string]int{"200": 200, "401": 401, "403": 403, "404": 404, "500": 500}[name] {
			t.Fatalf("%s: status %d", name, r.status)
		}
		for header, want := range map[string]string{
			"Content-Security-Policy":   "default-src 'none'; frame-ancestors 'none'",
			"X-Content-Type-Options":    "nosniff",
			"X-Frame-Options":           "DENY",
			"Strict-Transport-Security": "max-age=31536000; includeSubDomains",
			"Cache-Control":             "no-store",
		} {
			if got := r.header.Get(header); got != want {
				t.Errorf("%s: %s = %q, want %q", name, header, got, want)
			}
		}
		if r.header.Get("Server") != "" || r.header.Get("X-Powered-By") != "" {
			t.Errorf("%s: server identification headers %v", name, r.header)
		}
	}
}

func TestRequestIDIsReusedOnlyWhenSafe(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	r := a.do(http.MethodGet, "/nope", "", "X-Request-Id", "edge-123.abc_D")
	if r.header.Get("X-Request-Id") != "edge-123.abc_D" || r.json(t)["requestId"] != "edge-123.abc_D" {
		t.Fatalf("safe ID not reused: %v %s", r.header, r.body)
	}
	for _, unsafe := range []string{"has space", "<script>", strings.Repeat("a", 65), "aé"} {
		r := a.do(http.MethodGet, "/nope", "", "X-Request-Id", unsafe)
		got := r.header.Get("X-Request-Id")
		if got == unsafe || len(got) != 26 || r.json(t)["requestId"] != got {
			t.Fatalf("unsafe ID %q: got %q, body %s", unsafe, got, r.body)
		}
	}
}

func TestBudgetQueryIsStrict(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	id := a.create(tokenA, "Apollo", 100)
	path := "/projects/" + id + "/budget"
	for query, want := range map[string][]string{
		"":                           {"/currency"},
		"?currency=USD":              {"/currency"},
		"?currency=eur":              {"/currency"},
		"?currency=EUR&currency=GBP": {"/currency"},
		"?currency=EUR&debug=1":      {"/debug"},
	} {
		p := a.do(http.MethodGet, path+query, "", "token", tokenA).problem(t, http.StatusUnprocessableEntity)
		if got := pointers(p); !slices.Equal(got, want) {
			t.Errorf("%q: pointers %q, want %q", query, got, want)
		}
	}
	a.do(http.MethodGet, path+"?currency=%zz", "", "token", tokenA).problem(t, http.StatusBadRequest)
}

func TestBudgetIsConverted(t *testing.T) {
	t.Parallel()
	var gotPath, gotAccept atomic.Value
	a := newAPI(t, options{upstream: func(w http.ResponseWriter, r *http.Request) {
		gotPath.Store(r.URL.Path)
		gotAccept.Store(r.Header.Get("Accept"))
		rateHandler(`{"rate":0.5,"source":"ignored"}`)(w, r)
	}})
	id := a.create(tokenA, "Apollo", 1001)
	r := a.do(http.MethodGet, "/projects/"+id+"/budget?currency=EUR", "", "token", tokenA)
	if r.status != http.StatusOK {
		t.Fatalf("status %d: %s", r.status, r.body)
	}
	body := r.json(t)
	if body["currency"] != "EUR" || body["amountMinor"] != float64(501) {
		t.Fatalf("body = %v", body)
	}
	if gotPath.Load() != "/rates/EUR" || gotAccept.Load() != "application/json" {
		t.Fatalf("upstream saw %v %v", gotPath.Load(), gotAccept.Load())
	}
}

func TestUpstreamThatNeverAnswersIs504AndTheCallIsCancelled(t *testing.T) {
	t.Parallel()
	cancelled := make(chan struct{})
	a := newAPI(t, options{upstreamTimeout: 300 * time.Millisecond, upstream: func(_ http.ResponseWriter, r *http.Request) {
		<-r.Context().Done()
		close(cancelled)
	}})
	id := a.create(tokenA, "Apollo", 100)
	started := time.Now()
	a.do(http.MethodGet, "/projects/"+id+"/budget?currency=EUR", "", "token", tokenA).problem(t, http.StatusGatewayTimeout)
	if took := time.Since(started); took < 300*time.Millisecond || took > 2*time.Second {
		t.Fatalf("504 after %v, want about 300ms", took)
	}
	select {
	case <-cancelled:
	case <-time.After(2 * time.Second):
		t.Fatal("the outbound request was not cancelled")
	}
}

func TestUpstreamFailuresAre502AndLoggedButNotQuoted(t *testing.T) {
	t.Parallel()
	var followed atomic.Bool
	cases := map[string]http.HandlerFunc{
		"500": func(w http.ResponseWriter, _ *http.Request) {
			http.Error(w, "SECRET upstream stack trace", http.StatusInternalServerError)
		},
		"404 with a valid body": func(w http.ResponseWriter, _ *http.Request) {
			w.WriteHeader(http.StatusNotFound)
			_, _ = io.WriteString(w, `{"rate":0.5}`)
		},
		"wrong type":    rateHandler(`{"rate":"SECRET"}`),
		"negative rate": rateHandler(`{"rate":-1}`),
		"missing rate":  rateHandler(`{"value":0.5}`),
		"not JSON":      rateHandler(`SECRET <html>`),
		"too large":     rateHandler(`{"rate":0.5,"pad":"` + strings.Repeat("x", 100_000) + `"}`),
		// The target would have answered 200: following it would succeed.
		"redirect": func(w http.ResponseWriter, r *http.Request) {
			if strings.HasPrefix(r.URL.Path, "/elsewhere") {
				followed.Store(true)
				rateHandler(`{"rate":0.5}`)(w, r)
				return
			}
			http.Redirect(w, r, "/elsewhere/rates/EUR", http.StatusFound)
		},
	}
	for name, upstream := range cases {
		a := newAPI(t, options{upstream: upstream})
		id := a.create(tokenA, "Apollo", 100)
		r := a.do(http.MethodGet, "/projects/"+id+"/budget?currency=EUR", "", "token", tokenA)
		r.problem(t, http.StatusBadGateway)
		if bytes.Contains(r.body, []byte("SECRET")) || bytes.Contains(r.body, []byte("upstream")) {
			t.Errorf("%s: response quotes the upstream: %s", name, r.body)
		}
		if entries := a.logs.waitForMessage(t, "upstream error"); entries[0]["level"] != "WARN" {
			t.Errorf("%s: log entry %v", name, entries[0])
		}
	}
	if followed.Load() {
		t.Fatal("the client followed a redirect")
	}
}

func TestClientDisconnectCancelsTheUpstreamCallQuietly(t *testing.T) {
	t.Parallel()
	cancelled := make(chan struct{})
	a := newAPI(t, options{upstreamTimeout: 5 * time.Second, upstream: func(_ http.ResponseWriter, r *http.Request) {
		<-r.Context().Done()
		close(cancelled)
	}})
	id := a.create(tokenA, "Apollo", 100)
	ctx, cancel := context.WithTimeout(context.Background(), 200*time.Millisecond)
	defer cancel()
	req, _ := http.NewRequestWithContext(ctx, http.MethodGet, a.url+"/projects/"+id+"/budget?currency=EUR", nil)
	req.Header.Set("Authorization", "Bearer "+tokenA)
	if _, err := http.DefaultClient.Do(req); !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("client error = %v", err)
	}
	select {
	case <-cancelled:
	case <-time.After(2 * time.Second):
		t.Fatal("the upstream call outlived the client")
	}
	deadline := time.Now().Add(2 * time.Second)
	for {
		var budget map[string]any
		for _, e := range a.logs.withMessage(t, "request") {
			if e["route"] == "GET /projects/{id}/budget" {
				budget = e
			}
		}
		if budget != nil {
			if budget["canceled"] != true {
				t.Fatalf("access log = %v", budget)
			}
			break
		}
		if time.Now().After(deadline) {
			t.Fatalf("no access log entry:\n%s", a.logs.String())
		}
		time.Sleep(10 * time.Millisecond)
	}
	for _, e := range a.logs.entries(t) {
		if e["level"] != "INFO" {
			t.Fatalf("a client disconnect was logged as a problem: %v", e)
		}
	}
}

type rateFunc func(context.Context, string) (float64, error)

func (f rateFunc) Rate(ctx context.Context, currency string) (float64, error) {
	return f(ctx, currency)
}

func TestUnexpectedErrorsAreABare500WithTheDetailOnlyInTheLog(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{rates: rateFunc(func(context.Context, string) (float64, error) {
		panic("SECRET panic detail")
	})})
	id := a.create(tokenA, "Apollo", 100)

	r := a.do(http.MethodGet, "/projects/"+id+"/budget?currency=EUR", "", "token", tokenA)
	p := r.problem(t, http.StatusInternalServerError)
	if bytes.Contains(r.body, []byte("SECRET")) || p["errors"] != nil {
		t.Fatalf("500 leaks detail: %s", r.body)
	}
	panicked := a.logs.waitForMessage(t, "unhandled panic")[0]
	if panicked["panic"] != "SECRET panic detail" || !strings.Contains(panicked["stack"].(string), "projectBudget") ||
		panicked["route"] != "GET /projects/{id}/budget" || panicked["requestId"] != p["requestId"] {
		t.Fatalf("panic log = %v", panicked)
	}

	a.store.Close()
	r = a.do(http.MethodGet, "/projects/"+id, "", "token", tokenA)
	r.problem(t, http.StatusInternalServerError)
	if bytes.Contains(r.body, []byte("closed")) {
		t.Fatalf("500 leaks detail: %s", r.body)
	}
	if failed := a.logs.waitForMessage(t, "unhandled error")[0]; failed["error"] != "project store is closed" {
		t.Fatalf("error log = %v", failed)
	}
}

func TestCrossSiteWritesAreRefusedBeforeTheHandlerRuns(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	valid := `{"name":"x","budgetCents":1}`
	for name, headers := range map[string][]string{
		"cross-site":     {"Sec-Fetch-Site", "cross-site"},
		"same-site":      {"Sec-Fetch-Site", "same-site"},
		"foreign origin": {"Origin", "https://attacker.example"},
	} {
		r := a.do(http.MethodPost, "/projects", valid, append([]string{"token", tokenA}, headers...)...)
		if r.status != http.StatusForbidden {
			t.Fatalf("%s: status %d", name, r.status)
		}
		r.problem(t, http.StatusForbidden)
	}
	if r := a.do(http.MethodGet, "/projects/"+wellFormedID, "", "token", tokenA, "Sec-Fetch-Site", "cross-site"); r.status != http.StatusNotFound {
		t.Fatalf("safe methods are not checked: %d", r.status)
	}
	for _, headers := range [][]string{
		{"Sec-Fetch-Site", "same-origin"},
		{"Sec-Fetch-Site", "none"},
		{},
	} {
		if r := a.do(http.MethodPost, "/projects", valid, append([]string{"token", tokenA}, headers...)...); r.status != http.StatusCreated {
			t.Fatalf("%v: %d %s", headers, r.status, r.body)
		}
	}
	// Three refused, three created: the refused requests never reached the store.
	created := 0
	for _, e := range a.logs.withMessage(t, "request") {
		if e["status"] == float64(201) {
			created++
		}
	}
	if created != 3 {
		t.Fatalf("%d projects created, want 3", created)
	}
}

func TestAccessLogUsesTheRoutePatternNotTheURL(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	id := a.create(tokenA, "Apollo", 100)
	a.do(http.MethodGet, "/projects/"+id+"/budget?currency=EUR&api_key=SECRET", "", "token", tokenA)
	a.logs.waitForMessage(t, "request")
	time.Sleep(50 * time.Millisecond)
	if strings.Contains(a.logs.String(), "SECRET") || strings.Contains(a.logs.String(), id) {
		t.Fatalf("logs contain the URL:\n%s", a.logs.String())
	}
	var routes []string
	for _, e := range a.logs.withMessage(t, "request") {
		routes = append(routes, e["route"].(string))
	}
	if !slices.Contains(routes, "GET /projects/{id}/budget") {
		t.Fatalf("routes = %v", routes)
	}
}

func TestReadinessFollowsTheProcessButLivenessDoesNot(t *testing.T) {
	t.Parallel()
	a := newAPI(t, options{})
	if r := a.do(http.MethodGet, "/health/ready", ""); r.status != http.StatusOK {
		t.Fatalf("ready: %d", r.status)
	}
	a.ready.Store(false)
	a.do(http.MethodGet, "/health/ready", "").problem(t, http.StatusServiceUnavailable)
	if r := a.do(http.MethodGet, "/health/live", ""); r.status != http.StatusOK {
		t.Fatalf("live while not ready: %d", r.status)
	}
}
