// Package projects holds the tenant-scoped project store.
package projects

import (
	"crypto/rand"
	"errors"
	"regexp"
	"sync"
)

// Identity is the authenticated caller.
type Identity struct {
	TenantID string
	UserID   string
}

// Project is the stored record, including fields that stay inside the service.
type Project struct {
	ID          string
	TenantID    string
	CreatedBy   string
	Name        string
	BudgetCents int64
}

// View is the public representation: internal fields never leave the service.
type View struct {
	ID          string `json:"id"`
	Name        string `json:"name"`
	BudgetCents int64  `json:"budgetCents"`
}

// View returns the public fields of p.
func (p Project) View() View {
	return View{ID: p.ID, Name: p.Name, BudgetCents: p.BudgetCents}
}

var (
	// ErrClosed is returned after Close.
	ErrClosed = errors.New("project store is closed")
	// ErrCapacity is returned when the store is full.
	ErrCapacity = errors.New("project store is full")
)

// IDs come from crypto/rand.Text: 26 characters of the RFC 4648 base32 alphabet.
var idPattern = regexp.MustCompile(`^[A-Z2-7]{26}$`)

// ValidID reports whether id has the shape of a project ID.
func ValidID(id string) bool {
	return idPattern.MatchString(id)
}

// Store stands in for a database pool: it is opened once per process, every
// lookup is scoped by tenant, and it must be closed during shutdown.
type Store struct {
	mu       sync.RWMutex
	projects map[string]Project
	capacity int
	closed   bool
}

// NewStore returns an empty store that holds at most capacity projects.
func NewStore(capacity int) *Store {
	return &Store{projects: make(map[string]Project), capacity: capacity}
}

// Create stores a new project owned by the caller's tenant.
func (s *Store) Create(owner Identity, name string, budgetCents int64) (Project, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.closed {
		return Project{}, ErrClosed
	}
	if len(s.projects) >= s.capacity {
		return Project{}, ErrCapacity
	}
	p := Project{
		ID:          rand.Text(),
		TenantID:    owner.TenantID,
		CreatedBy:   owner.UserID,
		Name:        name,
		BudgetCents: budgetCents,
	}
	s.projects[p.ID] = p
	return p, nil
}

// FindForTenant returns the tenant's project. Another tenant's project is
// reported exactly like a missing one.
func (s *Store) FindForTenant(tenantID, id string) (Project, bool, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	if s.closed {
		return Project{}, false, ErrClosed
	}
	p, ok := s.projects[id]
	if !ok || p.TenantID != tenantID {
		return Project{}, false, nil
	}
	return p, true, nil
}

// Close makes every later call fail with ErrClosed.
func (s *Store) Close() {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.closed = true
}

// Closed reports whether Close has been called.
func (s *Store) Closed() bool {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.closed
}
