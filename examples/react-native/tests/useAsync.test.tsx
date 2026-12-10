import { act, renderHook } from '@testing-library/react-native';
import { ApiError } from '../src/api';
import { useAsync } from '../src/useAsync';
import { deferred } from './fakes';

describe('useAsync', () => {
  it('goes from loading to success', async () => {
    const { result } = await renderHook(() => useAsync(async () => 'data'));
    expect(result.current.state).toEqual({ status: 'success', data: 'data' });
  });

  it('shows the API error message, and a generic one for anything else', async () => {
    const api = await renderHook(() => useAsync(async () => Promise.reject(new ApiError('network', 'Offline.'))));
    expect(api.result.current.state).toEqual({ status: 'error', message: 'Offline.' });
    const other = await renderHook(() => useAsync(async () => Promise.reject(new Error('stack trace detail'))));
    expect(other.result.current.state).toEqual({ status: 'error', message: 'Something went wrong.' });
  });

  it('cancels the earlier request on reload and ignores its late answer and late failure', async () => {
    const calls: { signal: AbortSignal; answer: ReturnType<typeof deferred<string>> }[] = [];
    const load = (signal: AbortSignal) => {
      const answer = deferred<string>();
      calls.push({ signal, answer });
      return answer.promise;
    };
    const { result } = await renderHook(() => useAsync(load));
    const first = calls[0]!;
    await act(async () => result.current.reload());
    const second = calls[1]!;
    expect(first.signal.aborted).toBe(true);
    expect(second.signal.aborted).toBe(false);

    await act(async () => second.answer.resolve('new'));
    await act(async () => first.answer.resolve('old'));
    expect(result.current.state).toEqual({ status: 'success', data: 'new' });

    // A request cancelled while still pending fails late; the newer request's answer stands.
    await act(async () => result.current.reload());
    const third = calls[2]!;
    await act(async () => result.current.reload());
    await act(async () => calls[3]!.answer.resolve('newest'));
    await act(async () => third.answer.reject(new ApiError('network', 'Late failure.')));
    expect(result.current.state).toEqual({ status: 'success', data: 'newest' });
  });

  it('cancels the request when the screen unmounts, without updating state afterwards', async () => {
    let seen: AbortSignal | undefined;
    const answer = deferred<string>();
    const { unmount } = await renderHook(() =>
      useAsync((signal) => {
        seen = signal;
        return answer.promise;
      }),
    );
    await unmount();
    expect(seen?.aborted).toBe(true);
    // A state update after unmount would log through console.error, which fails the test.
    await act(async () => answer.resolve('too late'));
  });
});
