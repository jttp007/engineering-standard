package example.projects.store;

/** The authenticated caller. */
public record Identity(String tenantId, String userId) {}
