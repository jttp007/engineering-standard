package example.projects.web;

import example.projects.rates.RatesClient;
import example.projects.store.Identity;
import example.projects.store.Project;
import example.projects.store.ProjectStore;
import jakarta.validation.Valid;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/projects")
class ProjectsController {

    static final List<String> CURRENCIES = List.of("EUR", "GBP", "JPY");

    record Budget(String currency, long amountMinor) {}

    /** A 404 that looks the same for every reason. */
    static final class NotFoundException extends RuntimeException {
        NotFoundException() {
            super(null, null, false, false);
        }
    }

    /** A query that breaks the schema; carries field errors, never values. */
    static final class InvalidQueryException extends RuntimeException {
        final List<Problems.FieldError> errors;

        InvalidQueryException(List<Problems.FieldError> errors) {
            super(null, null, false, false);
            this.errors = errors;
        }
    }

    private final ProjectStore store;
    private final RatesClient rates;

    ProjectsController(ProjectStore store, RatesClient rates) {
        this.store = store;
        this.rates = rates;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Project.View> create(@AuthenticationPrincipal Identity identity,
            @Valid @RequestBody CreateProjectRequest body) {
        Project project = store.create(identity, body.name(), body.budgetCents());
        return ResponseEntity.created(URI.create("/projects/" + project.id())).body(project.view());
    }

    @GetMapping("/{id}")
    Project.View get(@AuthenticationPrincipal Identity identity, @PathVariable String id) {
        return store.findForTenant(identity.tenantId(), id).map(Project::view).orElseThrow(NotFoundException::new);
    }

    @GetMapping("/{id}/budget")
    Budget budget(@AuthenticationPrincipal Identity identity, @PathVariable String id,
            @RequestParam MultiValueMap<String, String> query) {
        String currency = currency(query);
        Project project = store.findForTenant(identity.tenantId(), id).orElseThrow(NotFoundException::new);
        double rate = rates.rate(currency);
        return new Budget(currency, Math.round(project.budgetCents() * rate));
    }

    /** Exactly one currency parameter from the allowed list, and nothing else. */
    static String currency(MultiValueMap<String, String> query) {
        var errors = new ArrayList<Problems.FieldError>();
        List<String> values = query.getOrDefault("currency", List.of());
        if (values.size() != 1) {
            errors.add(new Problems.FieldError(Problems.pointer("currency"), "must be given once"));
        } else if (!CURRENCIES.contains(values.getFirst())) {
            errors.add(new Problems.FieldError(Problems.pointer("currency"), "must be one of " + String.join(", ", CURRENCIES)));
        }
        for (String key : new TreeSet<>(query.keySet())) {
            if (!key.equals("currency")) {
                errors.add(new Problems.FieldError(Problems.pointer(key), "is not allowed"));
            }
        }
        if (!errors.isEmpty()) {
            throw new InvalidQueryException(errors);
        }
        return values.getFirst();
    }
}
