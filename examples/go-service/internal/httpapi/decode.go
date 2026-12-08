package httpapi

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"maps"
	"mime"
	"net/http"
	"net/url"
	"os"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"unicode/utf8"
)

// readJSONBody returns the request body, or the status to answer with. The
// body is read only after authentication, and never past limit bytes.
func readJSONBody(w http.ResponseWriter, r *http.Request, limit int64) ([]byte, int) {
	mediaType, _, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
	if err != nil || mediaType != "application/json" {
		return nil, http.StatusUnsupportedMediaType
	}
	// net/http never decompresses request bodies; refuse them explicitly
	// rather than parse compressed bytes as JSON.
	if enc := r.Header.Get("Content-Encoding"); enc != "" && !strings.EqualFold(enc, "identity") {
		return nil, http.StatusUnsupportedMediaType
	}
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, limit))
	var tooLarge *http.MaxBytesError
	switch {
	case errors.As(err, &tooLarge):
		return nil, http.StatusRequestEntityTooLarge
	case errors.Is(err, os.ErrDeadlineExceeded):
		// The server's ReadTimeout ended a slow upload.
		return nil, http.StatusRequestTimeout
	case err != nil:
		return nil, http.StatusBadRequest
	}
	return body, 0
}

type createProject struct {
	Name        string
	BudgetCents int64
}

var integerLiteral = regexp.MustCompile(`^-?(0|[1-9][0-9]{0,15})$`)

func isNull(raw json.RawMessage) bool {
	return string(bytes.TrimSpace(raw)) == "null"
}

// parseCreateProject is strict: unknown fields (mass assignment), null,
// strings for numbers, fractions, and booleans are rejected. Malformed JSON,
// including trailing data, is a 400; a well-formed body that breaks the
// schema is a 422 that lists every problem.
func parseCreateProject(body []byte) (createProject, int, []FieldError) {
	if !json.Valid(body) {
		return createProject{}, http.StatusBadRequest, nil
	}
	fields, isObject, duplicate := objectMembers(body)
	switch {
	case duplicate:
		return createProject{}, http.StatusBadRequest, nil
	case !isObject:
		return createProject{}, http.StatusUnprocessableEntity,
			[]FieldError{{Pointer: "", Detail: "must be a JSON object"}}
	}

	var in createProject
	var errs []FieldError
	switch raw, ok := fields["name"]; {
	case !ok:
		errs = append(errs, FieldError{pointer("name"), "is required"})
	case isNull(raw) || json.Unmarshal(raw, &in.Name) != nil:
		errs = append(errs, FieldError{pointer("name"), "must be a string"})
	default:
		in.Name = strings.TrimSpace(in.Name)
		if n := utf8.RuneCountInString(in.Name); n < 1 || n > 100 {
			errs = append(errs, FieldError{pointer("name"), "must be 1 to 100 characters"})
		}
	}
	switch raw, ok := fields["budgetCents"]; {
	case !ok:
		errs = append(errs, FieldError{pointer("budgetCents"), "is required"})
	case !integerLiteral.Match(bytes.TrimSpace(raw)):
		errs = append(errs, FieldError{pointer("budgetCents"), "must be an integer"})
	default:
		n, err := strconv.ParseInt(string(bytes.TrimSpace(raw)), 10, 64)
		if err != nil || n < 0 || n > 1_000_000_000 {
			errs = append(errs, FieldError{pointer("budgetCents"), "must be between 0 and 1000000000"})
		}
		in.BudgetCents = n
	}
	for _, key := range slices.Sorted(maps.Keys(fields)) {
		if key != "name" && key != "budgetCents" {
			errs = append(errs, FieldError{pointer(key), "is not allowed"})
		}
	}
	if len(errs) > 0 {
		return createProject{}, http.StatusUnprocessableEntity, errs
	}
	return in, 0, nil
}

// objectMembers splits a valid JSON document into the members of its
// top-level object. It reports isObject false for any other value, and
// duplicate true when a name appears twice (after unescaping). The v1
// encoding/json API keeps the last duplicate, so a proxy or another parser
// that keeps the first would see a different request.
func objectMembers(body []byte) (fields map[string]json.RawMessage, isObject, duplicate bool) {
	dec := json.NewDecoder(bytes.NewReader(body))
	if tok, err := dec.Token(); err != nil || tok != json.Delim('{') {
		return nil, false, false
	}
	fields = map[string]json.RawMessage{}
	for dec.More() {
		tok, err := dec.Token()
		if err != nil {
			return nil, false, false
		}
		name, _ := tok.(string)
		var raw json.RawMessage
		if err := dec.Decode(&raw); err != nil {
			return nil, false, false
		}
		if _, seen := fields[name]; seen {
			return nil, true, true
		}
		fields[name] = raw
	}
	return fields, true, false
}

// Currencies the budget endpoint converts to.
var Currencies = []string{"EUR", "GBP", "JPY"}

// parseBudgetQuery accepts exactly one currency parameter and nothing else.
func parseBudgetQuery(rawQuery string) (string, int, []FieldError) {
	values, err := url.ParseQuery(rawQuery)
	if err != nil {
		return "", http.StatusBadRequest, nil
	}
	var errs []FieldError
	currency := values["currency"]
	switch {
	case len(currency) != 1:
		errs = append(errs, FieldError{pointer("currency"), "must be given once"})
	case !slices.Contains(Currencies, currency[0]):
		errs = append(errs, FieldError{pointer("currency"), "must be one of " + strings.Join(Currencies, ", ")})
	}
	for _, key := range slices.Sorted(maps.Keys(values)) {
		if key != "currency" {
			errs = append(errs, FieldError{pointer(key), "is not allowed"})
		}
	}
	if len(errs) > 0 {
		return "", http.StatusUnprocessableEntity, errs
	}
	return currency[0], 0, nil
}
