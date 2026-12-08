package projects_test

import (
	"errors"
	"sync"
	"testing"

	"example.com/engineering-standard/go-service/internal/projects"
)

var (
	alice = projects.Identity{TenantID: "tenant-a", UserID: "alice"}
	bo    = projects.Identity{TenantID: "tenant-b", UserID: "bo"}
)

func TestLookupsAreScopedByTenant(t *testing.T) {
	s := projects.NewStore(10)
	p, err := s.Create(alice, "Apollo", 100)
	if err != nil {
		t.Fatal(err)
	}
	if !projects.ValidID(p.ID) || p.TenantID != "tenant-a" || p.CreatedBy != "alice" {
		t.Fatalf("project = %+v", p)
	}
	if got, ok, err := s.FindForTenant("tenant-a", p.ID); err != nil || !ok || got != p {
		t.Fatalf("own tenant: %+v %v %v", got, ok, err)
	}
	if got, ok, err := s.FindForTenant("tenant-b", p.ID); err != nil || ok || got != (projects.Project{}) {
		t.Fatalf("other tenant: %+v %v %v", got, ok, err)
	}
	if v := p.View(); v != (projects.View{ID: p.ID, Name: "Apollo", BudgetCents: 100}) {
		t.Fatalf("view = %+v", v)
	}
}

func TestCapacityAndClose(t *testing.T) {
	s := projects.NewStore(2)
	for range 2 {
		if _, err := s.Create(alice, "x", 1); err != nil {
			t.Fatal(err)
		}
	}
	if _, err := s.Create(bo, "x", 1); !errors.Is(err, projects.ErrCapacity) {
		t.Fatalf("third create: %v", err)
	}
	if s.Closed() {
		t.Fatal("closed before Close")
	}
	s.Close()
	if _, err := s.Create(alice, "x", 1); !errors.Is(err, projects.ErrClosed) || !s.Closed() {
		t.Fatalf("create after close: %v", err)
	}
	if _, _, err := s.FindForTenant("tenant-a", "x"); !errors.Is(err, projects.ErrClosed) {
		t.Fatalf("find after close: %v", err)
	}
}

// Run with -race: concurrent writers and readers share one map.
func TestConcurrentUse(t *testing.T) {
	s := projects.NewStore(1000)
	var wg sync.WaitGroup
	ids := make(chan string, 200)
	for range 200 {
		wg.Go(func() {
			p, err := s.Create(alice, "x", 1)
			if err != nil {
				t.Error(err)
				return
			}
			ids <- p.ID
			if _, ok, _ := s.FindForTenant("tenant-a", p.ID); !ok {
				t.Error("own project not found")
			}
		})
	}
	wg.Wait()
	close(ids)
	seen := map[string]bool{}
	for id := range ids {
		if seen[id] {
			t.Fatalf("duplicate ID %s", id)
		}
		seen[id] = true
	}
}

func TestValidID(t *testing.T) {
	for id, want := range map[string]bool{
		"ABCDEFGHIJKLMNOPQRSTUVWXYZ":  true,
		"234567ABCDEFGHIJKLMNOPQRST":  true,
		"ABCDEFGHIJKLMNOPQRSTUVWXY":   false,
		"ABCDEFGHIJKLMNOPQRSTUVWXYZA": false,
		"abcdefghijklmnopqrstuvwxyz":  false,
		"ABCDEFGHIJKLMNOPQRSTUVWXY1":  false,
		"../../etc/passwdAAAAAAAAAA":  false,
	} {
		if got := projects.ValidID(id); got != want {
			t.Errorf("ValidID(%q) = %v", id, got)
		}
	}
}
