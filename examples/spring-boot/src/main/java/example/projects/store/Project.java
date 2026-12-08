package example.projects.store;

/** The stored record, including fields that stay inside the service. */
public record Project(String id, String tenantId, String createdBy, String name, long budgetCents) {

    /** The public representation: internal fields never leave the service. */
    public record View(String id, String name, long budgetCents) {}

    public View view() {
        return new View(id, name, budgetCents);
    }
}
