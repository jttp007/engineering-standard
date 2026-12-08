import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { Task } from "./api.ts";
import { useApi } from "./context.tsx";

export const taskKeys = { all: ["tasks"] as const };

export function useTasks() {
  const api = useApi();
  return useQuery({ queryKey: taskKeys.all, queryFn: ({ signal }) => api.listTasks(signal) });
}

// Marking a task done is low risk and likely to succeed, so it is applied at once. On failure the
// previous list comes back and the user is told; either way the list is refetched to remove drift.
export function useSetTaskDone(onFailure: (task: Task) => void) {
  const api = useApi();
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ task, done }: { task: Task; done: boolean }) => api.setTaskDone(task.id, done),
    onMutate: async ({ task, done }) => {
      await client.cancelQueries({ queryKey: taskKeys.all }); // an older read must not overwrite the change
      const previous = client.getQueryData<Task[]>(taskKeys.all);
      client.setQueryData<Task[]>(taskKeys.all, (tasks) => tasks?.map((t) => (t.id === task.id ? { ...t, done } : t)));
      return { previous };
    },
    onError: (_error, { task }, context) => {
      client.setQueryData(taskKeys.all, context?.previous);
      onFailure(task);
    },
    onSuccess: (saved) => {
      client.setQueryData<Task[]>(taskKeys.all, (tasks) => tasks?.map((t) => (t.id === saved.id ? saved : t)));
    },
    onSettled: () => client.invalidateQueries({ queryKey: taskKeys.all }),
  });
}

export function TaskList() {
  const tasks = useTasks();
  const [message, setMessage] = useState("");
  const setDone = useSetTaskDone((task) => setMessage(`“${task.title}” could not be updated. It is back as it was.`));
  if (tasks.status === "pending") return <p role="status">Loading tasks…</p>;
  if (tasks.status === "error") return <p role="alert">Tasks could not be loaded.</p>;
  return (
    <section aria-label="Tasks">
      <p role="status">{message}</p>
      <ul>
        {tasks.data.map((task) => (
          <li key={task.id}>
            <label>
              <input
                type="checkbox"
                checked={task.done}
                onChange={(event) => {
                  setMessage("");
                  setDone.mutate({ task, done: event.target.checked });
                }}
              />
              {task.title}
            </label>
          </li>
        ))}
      </ul>
    </section>
  );
}
