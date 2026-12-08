package httpapi

import (
	"encoding/json"
	"net/http"
	"strings"
)

const problemContentType = "application/problem+json"

// FieldError points at one invalid field. It carries the location and a
// fixed message only: the submitted value is never copied into a response.
type FieldError struct {
	// Pointer is an RFC 6901 JSON Pointer into the request body or query.
	Pointer string `json:"pointer"`
	Detail  string `json:"detail"`
}

// Problem is an RFC 9457 problem details body.
type Problem struct {
	Type      string       `json:"type"`
	Title     string       `json:"title"`
	Status    int          `json:"status"`
	Errors    []FieldError `json:"errors,omitempty"`
	RequestID string       `json:"requestId,omitempty"`
}

// RFC 9110 names where net/http still uses the older ones.
var titles = map[int]string{
	http.StatusRequestEntityTooLarge: "Content Too Large",
	http.StatusUnprocessableEntity:   "Unprocessable Content",
}

const maxFieldErrors = 20

func writeProblem(w http.ResponseWriter, r *http.Request, status int, errs []FieldError) {
	title, ok := titles[status]
	if !ok {
		title = http.StatusText(status)
	}
	if len(errs) > maxFieldErrors {
		errs = errs[:maxFieldErrors]
	}
	writeJSON(w, status, problemContentType, Problem{
		Type:      "about:blank",
		Title:     title,
		Status:    status,
		Errors:    errs,
		RequestID: requestIDFrom(r.Context()),
	})
}

func writeJSON(w http.ResponseWriter, status int, contentType string, body any) {
	w.Header().Set("Content-Type", contentType)
	w.WriteHeader(status)
	// The status line is already sent; an encoding error here can only be a
	// broken connection.
	_ = json.NewEncoder(w).Encode(body)
}

var pointerEscaper = strings.NewReplacer("~", "~0", "/", "~1")

// pointer builds a JSON Pointer from unescaped reference tokens.
func pointer(tokens ...string) string {
	var b strings.Builder
	for _, token := range tokens {
		b.WriteByte('/')
		b.WriteString(pointerEscaper.Replace(token))
	}
	return b.String()
}
