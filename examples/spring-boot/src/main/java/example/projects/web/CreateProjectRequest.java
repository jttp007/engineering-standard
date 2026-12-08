package example.projects.web;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

/**
 * The request body. Only these two properties are accepted: Jackson is set to
 * fail on unknown properties, so a client cannot set the tenant or the owner.
 * Boxed types make a missing value or {@code null} a validation error.
 */
public record CreateProjectRequest(
        @NotNull @Size(min = 1, max = 100) String name,
        @NotNull @Min(0) @Max(1_000_000_000) Long budgetCents) {

    public CreateProjectRequest {
        name = name == null ? null : name.strip();
    }
}
