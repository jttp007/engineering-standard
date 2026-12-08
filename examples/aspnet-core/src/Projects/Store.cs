using System.Text.RegularExpressions;

namespace Projects;

/// <summary>Who is calling: every lookup is scoped by tenant.</summary>
public sealed record Identity(string TenantId, string UserId);

public sealed record Project(string Id, string TenantId, string CreatedBy, string Name, long BudgetCents)
{
    /// <summary>Only these fields leave the service.</summary>
    public object View() => new { id = Id, name = Name, budgetCents = BudgetCents };
}

public sealed class StoreClosedException() : InvalidOperationException("the store is closed");

public sealed class StoreFullException() : InvalidOperationException("the store is full");

/// <summary>
/// Stands in for a database: tenant-scoped, capacity-limited, and disposed
/// by the host after the server has drained.
/// </summary>
public sealed partial class ProjectStore(int capacity = 10_000) : IDisposable
{
    private readonly Lock gate = new();
    private readonly Dictionary<string, Project> projects = [];
    private bool closed;

    [GeneratedRegex("^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")]
    private static partial Regex IdPattern();

    public static bool IsValidId(string id) => IdPattern().IsMatch(id);

    public bool IsClosed
    {
        get { lock (gate) { return closed; } }
    }

    public Project Create(Identity identity, string name, long budgetCents)
    {
        lock (gate)
        {
            if (closed) throw new StoreClosedException();
            if (projects.Count >= capacity) throw new StoreFullException();
            var project = new Project(Guid.CreateVersion7().ToString("D"), identity.TenantId, identity.UserId, name, budgetCents);
            projects.Add(project.Id, project);
            return project;
        }
    }

    /// <summary>Another tenant's project and a missing one look the same.</summary>
    public Project? Find(string tenantId, string id)
    {
        if (!IsValidId(id)) return null;
        lock (gate)
        {
            if (closed) throw new StoreClosedException();
            return projects.TryGetValue(id, out var project) && project.TenantId == tenantId ? project : null;
        }
    }

    public void Dispose()
    {
        lock (gate) { closed = true; }
    }
}
