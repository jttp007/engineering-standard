package example.projects.store;

import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

/**
 * Stands in for a database pool: one per application, every lookup scoped by
 * tenant, and closed by Spring after the web server has drained, because it
 * is {@link AutoCloseable}.
 */
@Component
public class ProjectStore implements AutoCloseable {

    private static final Pattern ID = Pattern.compile("[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}");

    private final Map<String, Project> projects = new ConcurrentHashMap<>();
    private final AtomicBoolean closed = new AtomicBoolean();
    private final int capacity;

    public ProjectStore() {
        this(10_000);
    }

    ProjectStore(int capacity) {
        this.capacity = capacity;
    }

    public synchronized Project create(Identity owner, String name, long budgetCents) {
        assertOpen();
        if (projects.size() >= capacity) {
            throw new IllegalStateException("project store is full");
        }
        var project = new Project(UUID.randomUUID().toString(), owner.tenantId(), owner.userId(), name, budgetCents);
        projects.put(project.id(), project);
        return project;
    }

    /** Another tenant's project, a missing one, and a malformed ID all come back empty. */
    public Optional<Project> findForTenant(String tenantId, String id) {
        assertOpen();
        if (!ID.matcher(id).matches()) {
            return Optional.empty();
        }
        return Optional.ofNullable(projects.get(id)).filter(p -> p.tenantId().equals(tenantId));
    }

    public boolean isClosed() {
        return closed.get();
    }

    @Override
    public void close() {
        closed.set(true);
    }

    private void assertOpen() {
        if (closed.get()) {
            throw new IllegalStateException("project store is closed");
        }
    }
}
