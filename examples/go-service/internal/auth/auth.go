// Package auth checks bearer tokens against stored SHA-256 digests.
package auth

import (
	"crypto/sha256"
	"encoding/hex"
	"regexp"

	"example.com/engineering-standard/go-service/internal/projects"
)

// Tokens maps the hex SHA-256 digest of each API token to its identity. The
// service never stores raw tokens, and a lookup by digest does not compare
// secret bytes.
type Tokens map[string]projects.Identity

// HashToken returns the hex SHA-256 digest of token.
func HashToken(token string) string {
	sum := sha256.Sum256([]byte(token))
	return hex.EncodeToString(sum[:])
}

// RFC 6750 token68 syntax, with a length bound so a huge header is not hashed.
var bearer = regexp.MustCompile(`^Bearer ([A-Za-z0-9._~+/-]{20,512}=*)$`)

// Authenticate returns the identity for an Authorization header value.
func Authenticate(header string, tokens Tokens) (projects.Identity, bool) {
	match := bearer.FindStringSubmatch(header)
	if match == nil {
		return projects.Identity{}, false
	}
	identity, ok := tokens[HashToken(match[1])]
	return identity, ok
}
