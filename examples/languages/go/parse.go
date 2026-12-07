// Package langdemo shows boundary validation, bounded I/O, and error handling in Go.
package langdemo

import (
	"sort"
	"strings"
	"unicode"
	"unicode/utf8"
)

// FieldError identifies one invalid field and a stable machine-readable code.
type FieldError struct {
	Field string `json:"field"`
	Code  string `json:"code"`
}

// CreateUser is the validated result. DisplayName is nil when absent.
type CreateUser struct {
	Email       string
	Role        string
	DisplayName *string
}

var knownFields = map[string]struct{}{"email": {}, "role": {}, "displayName": {}}

func hasControl(s string) bool {
	for _, r := range s {
		if unicode.Is(unicode.Cc, r) {
			return true
		}
	}
	return false
}

func hasSpace(s string) bool {
	for _, r := range s {
		if unicode.IsSpace(r) {
			return true
		}
	}
	return false
}

func parseEmail(raw any, present bool) (string, *FieldError) {
	if !present {
		return "", &FieldError{"email", "required"}
	}
	s, ok := raw.(string)
	if !ok {
		return "", &FieldError{"email", "invalid_email"}
	}
	email := strings.TrimSpace(s)
	n := utf8.RuneCountInString(email)
	at := strings.IndexByte(email, '@')
	valid := n >= 3 && n <= 254 &&
		at > 0 && at == strings.LastIndexByte(email, '@') && at < len(email)-1 &&
		!hasSpace(email) && !hasControl(email) &&
		strings.Contains(email[at+1:], ".") && !strings.HasSuffix(email, ".")
	if !valid {
		return "", &FieldError{"email", "invalid_email"}
	}
	return email, nil
}

func parseDisplayName(raw any, present bool) (*string, *FieldError) {
	if !present {
		return nil, nil
	}
	s, ok := raw.(string)
	if !ok {
		return nil, &FieldError{"displayName", "invalid_type"}
	}
	name := strings.TrimSpace(s)
	switch {
	case name == "":
		return nil, &FieldError{"displayName", "required"}
	case hasControl(name):
		return nil, &FieldError{"displayName", "invalid_characters"}
	case utf8.RuneCountInString(name) > 80: // len(name) would count bytes
		return nil, &FieldError{"displayName", "too_long"}
	}
	return &name, nil
}

// ParseCreateUser validates untrusted decoded JSON (the result of json.Unmarshal into any).
// It returns either a value or a non-empty, deterministically ordered error list.
func ParseCreateUser(input any) (*CreateUser, []FieldError) {
	obj, ok := input.(map[string]any)
	if !ok {
		return nil, []FieldError{{"$", "not_object"}}
	}
	var errs []FieldError

	rawEmail, hasEmail := obj["email"]
	email, e := parseEmail(rawEmail, hasEmail)
	if e != nil {
		errs = append(errs, *e)
	}

	role := "member"
	if rawRole, has := obj["role"]; has {
		if s, isStr := rawRole.(string); isStr && (s == "member" || s == "viewer") {
			role = s
		} else {
			errs = append(errs, FieldError{"role", "invalid_role"})
		}
	}

	rawName, hasName := obj["displayName"]
	name, e := parseDisplayName(rawName, hasName)
	if e != nil {
		errs = append(errs, *e)
	}

	var unknown []string
	for k := range obj {
		if _, known := knownFields[k]; !known {
			unknown = append(unknown, k)
		}
	}
	sort.Strings(unknown)
	for _, k := range unknown {
		errs = append(errs, FieldError{k, "unknown_field"})
	}

	if len(errs) > 0 {
		return nil, errs
	}
	return &CreateUser{Email: email, Role: role, DisplayName: name}, nil
}
