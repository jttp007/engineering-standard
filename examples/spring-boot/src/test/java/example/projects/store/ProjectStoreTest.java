package example.projects.store;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;

class ProjectStoreTest {

    private final Identity alice = new Identity("tenant-a", "alice");

    @Test
    void lookupsAreScopedByTenant() {
        var store = new ProjectStore(10);
        var project = store.create(alice, "Apollo", 100);
        assertThat(project.tenantId()).isEqualTo("tenant-a");
        assertThat(project.createdBy()).isEqualTo("alice");
        assertThat(store.findForTenant("tenant-a", project.id())).contains(project);
        assertThat(store.findForTenant("tenant-b", project.id())).isEmpty();
        assertThat(store.findForTenant("tenant-a", project.id().toUpperCase())).isEmpty();
        assertThat(project.view()).isEqualTo(new Project.View(project.id(), "Apollo", 100));
    }

    @Test
    void capacityAndClose() {
        var store = new ProjectStore(2);
        store.create(alice, "a", 1);
        store.create(alice, "b", 1);
        assertThatThrownBy(() -> store.create(alice, "c", 1)).hasMessage("project store is full");
        assertThat(store.isClosed()).isFalse();
        store.close();
        assertThat(store.isClosed()).isTrue();
        assertThatThrownBy(() -> store.create(alice, "d", 1)).hasMessage("project store is closed");
        assertThatThrownBy(() -> store.findForTenant("tenant-a", "x")).hasMessage("project store is closed");
    }

    @Test
    void concurrentCreatesStayWithinCapacity() throws Exception {
        var store = new ProjectStore(100);
        Set<String> ids = ConcurrentHashMap.newKeySet();
        try (var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 300; i++) {
                pool.submit(() -> {
                    try {
                        ids.add(store.create(alice, "x", 1).id());
                    } catch (IllegalStateException full) {
                        // over capacity
                    }
                });
            }
        }
        assertThat(ids).hasSize(100);
    }
}
