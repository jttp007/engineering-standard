package langdemo

import (
	"context"
	"encoding/json"
	"errors"
	"math"
	"net/http"
	"net/http/httptest"
	"os"
	"reflect"
	"strings"
	"testing"
	"time"
)

type vector struct {
	Name  string `json:"name"`
	Input any    `json:"input"`
	OK    bool   `json:"ok"`
	Value *struct {
		Email       string  `json:"email"`
		Role        string  `json:"role"`
		DisplayName *string `json:"displayName"`
	} `json:"value"`
	Errors []FieldError `json:"errors"`
}

func TestSharedVectors(t *testing.T) {
	data, err := os.ReadFile("../vectors/create-user.json")
	if err != nil {
		t.Fatal(err)
	}
	var vectors []vector
	if err := json.Unmarshal(data, &vectors); err != nil {
		t.Fatal(err)
	}
	if len(vectors) < 26 {
		t.Fatalf("expected the shared vectors, got %d", len(vectors))
	}
	for _, v := range vectors {
		t.Run(v.Name, func(t *testing.T) {
			got, errs := ParseCreateUser(v.Input)
			if v.OK {
				if errs != nil || got == nil {
					t.Fatalf("expected success, got %v", errs)
				}
				if got.Email != v.Value.Email || got.Role != v.Value.Role || !reflect.DeepEqual(got.DisplayName, v.Value.DisplayName) {
					t.Fatalf("got %+v want %+v", got, v.Value)
				}
				return
			}
			if got != nil || !reflect.DeepEqual(errs, v.Errors) {
				t.Fatalf("got %v want %v", errs, v.Errors)
			}
		})
	}
}

func serve(t *testing.T, h http.HandlerFunc) *httptest.Server {
	t.Helper()
	s := httptest.NewServer(h)
	t.Cleanup(s.Close)
	return s
}

func TestFetchJSONReturnsDecodedBody(t *testing.T) {
	s := serve(t, func(w http.ResponseWriter, _ *http.Request) { _, _ = w.Write([]byte(`{"a":1}`)) })
	v, err := FetchJSON(context.Background(), s.Client(), s.URL, time.Second, 100)
	if err != nil || !reflect.DeepEqual(v, map[string]any{"a": float64(1)}) {
		t.Fatalf("got %v, %v", v, err)
	}
}

func TestFetchJSONAcceptsTheLargestLimit(t *testing.T) {
	s := serve(t, func(w http.ResponseWriter, _ *http.Request) { _, _ = w.Write([]byte(`{"a":1}`)) })
	if _, err := FetchJSON(context.Background(), s.Client(), s.URL, time.Second, math.MaxInt64); err != nil {
		t.Fatalf("MaxInt64 limit: %v", err)
	}
}

func TestFetchJSONRejectsOversizedBody(t *testing.T) {
	s := serve(t, func(w http.ResponseWriter, _ *http.Request) { _, _ = w.Write([]byte(strings.Repeat("x", 500))) })
	_, err := FetchJSON(context.Background(), s.Client(), s.URL, time.Second, 10)
	if !errors.Is(err, ErrTooLarge) {
		t.Fatalf("want ErrTooLarge, got %v", err)
	}
}

func TestFetchJSONRejectsErrorStatusAndRedirects(t *testing.T) {
	s := serve(t, func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/redirect" {
			http.Redirect(w, r, "/ok", http.StatusFound)
			return
		}
		w.WriteHeader(http.StatusServiceUnavailable)
	})
	if _, err := FetchJSON(context.Background(), s.Client(), s.URL, time.Second, 10); err == nil || !strings.Contains(err.Error(), "503") {
		t.Fatalf("want 503 error, got %v", err)
	}
	if _, err := FetchJSON(context.Background(), s.Client(), s.URL+"/redirect", time.Second, 10); err == nil || !strings.Contains(err.Error(), "302") {
		t.Fatalf("redirect must not be followed, got %v", err)
	}
}

func TestFetchJSONHonorsTheDeadline(t *testing.T) {
	release := make(chan struct{})
	s := serve(t, func(w http.ResponseWriter, _ *http.Request) { <-release })
	defer close(release)
	start := time.Now()
	_, err := FetchJSON(context.Background(), s.Client(), s.URL, 50*time.Millisecond, 10)
	if !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("want deadline exceeded, got %v", err)
	}
	if time.Since(start) > 2*time.Second {
		t.Fatal("deadline was not enforced promptly")
	}
}

func TestLengthIsCountedInRunesNotBytes(t *testing.T) {
	name := strings.Repeat("é", 80) // 160 bytes, 80 runes
	_, errs := ParseCreateUser(map[string]any{"email": "a@b.co", "displayName": name})
	if errs != nil {
		t.Fatalf("80 runes must be accepted, got %v", errs)
	}
}

func TestFetchJSONStopsReadingAnEndlessBody(t *testing.T) {
	s := serve(t, func(w http.ResponseWriter, r *http.Request) {
		chunk := []byte(strings.Repeat("x", 1024))
		for r.Context().Err() == nil {
			if _, err := w.Write(chunk); err != nil {
				return
			}
		}
	})
	_, err := FetchJSON(context.Background(), s.Client(), s.URL, 5*time.Second, 4096)
	if !errors.Is(err, ErrTooLarge) {
		t.Fatalf("want ErrTooLarge from a bounded read, got %v", err)
	}
}
