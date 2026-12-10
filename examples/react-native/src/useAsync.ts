import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from './api';

export type AsyncState<T> =
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'error'; message: string };

// Loads data and keeps exactly one request in flight: reload() cancels the previous request, and a
// late answer or failure from a cancelled request is ignored. Unmounting the screen cancels it too.
export function useAsync<T>(load: (signal: AbortSignal) => Promise<T>): { state: AsyncState<T>; reload: () => void } {
  const [state, setState] = useState<AsyncState<T>>({ status: 'loading' });
  const controller = useRef<AbortController | null>(null);
  const loadRef = useRef(load);
  loadRef.current = load;

  const reload = useCallback(() => {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setState({ status: 'loading' });
    loadRef.current(current.signal).then(
      (data) => {
        if (controller.current === current) setState({ status: 'success', data });
      },
      (error: unknown) => {
        if (controller.current !== current || current.signal.aborted) return;
        setState({ status: 'error', message: error instanceof ApiError ? error.message : 'Something went wrong.' });
      },
    );
  }, []);

  useEffect(() => {
    reload();
    return () => {
      controller.current?.abort();
      controller.current = null;
    };
  }, [reload]);

  return { state, reload };
}
