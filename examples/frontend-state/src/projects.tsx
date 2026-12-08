import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useState } from "react";
import type { SearchParams } from "./api.ts";
import { useApi } from "./context.tsx";
import { parseListParams, writeListParams } from "./url-state.ts";

// One key per distinct request: equal params share a cache entry and an in-flight request.
export const projectKeys = {
  all: ["projects"] as const,
  search: (params: SearchParams) => ["projects", "search", params] as const,
};

export function useProjectSearch(params: SearchParams) {
  const api = useApi();
  return useQuery({
    queryKey: projectKeys.search(params),
    // Passing the signal lets TanStack Query abort the request when nothing needs it any more.
    queryFn: ({ signal }) => api.searchProjects(params, signal),
    placeholderData: keepPreviousData,
  });
}

// The URL is the source of truth for the list's filters; Back and Forward restore them.
export function useListParams(): [SearchParams, (next: SearchParams, mode: "replace" | "push") => void] {
  const [params, setParams] = useState(() => parseListParams(window.location.search));
  useEffect(() => {
    const onPop = () => setParams(parseListParams(window.location.search));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const update = (next: SearchParams, mode: "replace" | "push") => {
    writeListParams(next, mode);
    setParams(parseListParams(window.location.search));
  };
  return [params, update];
}

export const SEARCH_DEBOUNCE_MS = 300;

export function ProjectSearch() {
  const [params, setParams] = useListParams();
  const [draft, setDraft] = useState(params.q);
  const inputId = useId();
  const search = useProjectSearch(params);

  // The draft follows the URL when Back or Forward changes it.
  useEffect(() => setDraft(params.q), [params.q]);
  // Typing is debounced; the URL (and so the request) changes only when typing pauses.
  useEffect(() => {
    if (draft.trim() === params.q) return;
    const timer = setTimeout(() => setParams({ ...params, q: draft, page: 1 }, "replace"), SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [draft, params, setParams]);

  return (
    <section aria-labelledby={`${inputId}-heading`}>
      <h2 id={`${inputId}-heading`}>Projects</h2>
      <label htmlFor={inputId}>Search projects</label>
      <input id={inputId} type="search" value={draft} onChange={(event) => setDraft(event.target.value)} />
      {search.status === "pending" ? (
        <p role="status">Loading projects…</p>
      ) : search.status === "error" ? (
        <div role="alert">
          <p>Projects could not be loaded. {search.error.message}</p>
          <button type="button" onClick={() => void search.refetch()}>Try again</button>
        </div>
      ) : search.data.items.length === 0 ? (
        <p>No projects match.</p>
      ) : (
        <>
          <ul aria-label="Results" aria-busy={search.isFetching}>
            {search.data.items.map((project) => (
              <li key={project.id}>{project.name}</li>
            ))}
          </ul>
          <button type="button" disabled={params.page <= 1} onClick={() => setParams({ ...params, page: params.page - 1 }, "push")}>
            Previous page
          </button>
          <button type="button" disabled={params.page * 10 >= search.data.total} onClick={() => setParams({ ...params, page: params.page + 1 }, "push")}>
            Next page
          </button>
        </>
      )}
    </section>
  );
}

// Creating a project invalidates project searches only; other cached data stays.
export function useCreateProject() {
  const api = useApi();
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ name, key }: { name: string; key: string }) => api.createProject(name, key),
    onSuccess: () => client.invalidateQueries({ queryKey: projectKeys.all }),
  });
}
