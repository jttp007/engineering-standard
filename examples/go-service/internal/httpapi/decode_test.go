package httpapi

import (
	"encoding/json"
	"testing"
)

// The anti-pattern: the v1 encoding/json API accepts duplicate names and
// keeps the last one, and matches struct fields without regard to case. Go
// 1.27 backs that API with encoding/json/v2 but keeps both behaviours.
func TestEncodingJSONKeepsTheLastDuplicateAndIgnoresCase(t *testing.T) {
	t.Parallel()
	var v struct {
		Name        string `json:"name"`
		BudgetCents int64  `json:"budgetCents"`
	}
	if err := json.Unmarshal([]byte(`{"budgetCents":1,"budgetCents":2,"NAME":"x"}`), &v); err != nil {
		t.Fatal(err)
	}
	if v.BudgetCents != 2 || v.Name != "x" {
		t.Fatalf("got %+v", v)
	}
}

func TestObjectMembers(t *testing.T) {
	t.Parallel()
	for _, tc := range []struct {
		body                string
		members             int
		isObject, duplicate bool
	}{
		{`{}`, 0, true, false},
		{` {"a":1, "b":{"a":2,"a":3}} `, 2, true, false}, // only top-level names are compared
		{`{"a":1,"a":1}`, 0, true, true},
		{`{"a":1,"a":2}`, 0, true, true},
		{`{"a":1,"A":2}`, 2, true, false},
		{`[{"a":1}]`, 0, false, false},
		{`null`, 0, false, false},
		{`"{}"`, 0, false, false},
	} {
		fields, isObject, duplicate := objectMembers([]byte(tc.body))
		if len(fields) != tc.members || isObject != tc.isObject || duplicate != tc.duplicate {
			t.Errorf("%s: got %d members, object %v, duplicate %v", tc.body, len(fields), isObject, duplicate)
		}
	}
}
