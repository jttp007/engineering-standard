package auth_test

import (
	"strings"
	"testing"

	"example.com/engineering-standard/go-service/internal/auth"
	"example.com/engineering-standard/go-service/internal/projects"
)

func TestHashToken(t *testing.T) {
	// SHA-256 of "abc" (FIPS 180-2 test vector).
	if got := auth.HashToken("abc"); got != "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" {
		t.Fatalf("HashToken = %s", got)
	}
}

func TestAuthenticate(t *testing.T) {
	token := "abcdefghij0123456789._~+/-=="
	alice := projects.Identity{TenantID: "t", UserID: "alice"}
	tokens := auth.Tokens{auth.HashToken(token): alice}
	if got, ok := auth.Authenticate("Bearer "+token, tokens); !ok || got != alice {
		t.Fatalf("valid token: %v %v", got, ok)
	}
	for _, header := range []string{
		"",
		token,
		"Bearer",
		"Bearer ",
		"Bearer  " + token,
		"bearer " + token,
		"Basic " + token,
		"Bearer " + token + " ",
		"Bearer " + token[:19],               // shorter than 20 characters
		"Bearer " + strings.Repeat("a", 513), // longer than 512
		"Bearer abcdefghij0123456789=abc",    // padding only at the end
		"Bearer abcdefghij0123456789\x00",
		"Bearer abcdefghij0123456789-unknown",
	} {
		if got, ok := auth.Authenticate(header, tokens); ok {
			t.Errorf("%q authenticated as %v", header, got)
		}
	}
	// The length bounds hold even for tokens that are in the table.
	for _, stored := range []string{strings.Repeat("a", 19), strings.Repeat("b", 513)} {
		tokens[auth.HashToken(stored)] = alice
		if _, ok := auth.Authenticate("Bearer "+stored, tokens); ok {
			t.Errorf("a %d-character token was accepted", len(stored))
		}
	}
	for _, stored := range []string{strings.Repeat("c", 20), strings.Repeat("d", 512)} {
		tokens[auth.HashToken(stored)] = alice
		if _, ok := auth.Authenticate("Bearer "+stored, tokens); !ok {
			t.Errorf("a %d-character token was refused", len(stored))
		}
	}
}
