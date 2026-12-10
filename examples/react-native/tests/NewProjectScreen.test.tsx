import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { AccessibilityInfo } from 'react-native';
import { ApiError } from '../src/api';
import { NewProjectScreen } from '../src/screens/NewProjectScreen';
import { deferred, fakeApi, PROJECT, withApi } from './fakes';

async function fill(name: string, budget: string) {
  await fireEvent.changeText(screen.getByLabelText('Project name'), name);
  await fireEvent.changeText(screen.getByLabelText('Budget in US dollars'), budget);
}

describe('NewProjectScreen', () => {
  let focusEvents: jest.SpyInstance;
  let announcements: jest.SpyInstance;
  beforeEach(() => {
    focusEvents = jest.spyOn(AccessibilityInfo, 'sendAccessibilityEvent').mockImplementation(() => {});
    announcements = jest.spyOn(AccessibilityInfo, 'announceForAccessibility').mockImplementation(() => {});
  });

  it('checks the fields before sending, then moves the screen reader to a summary of the problems', async () => {
    const api = fakeApi();
    await render(<NewProjectScreen onCreated={jest.fn()} />, { wrapper: withApi(api) });
    await fill(' ', '12,50');
    await fireEvent.press(screen.getByRole('button', { name: 'Create project' }));

    const summary = screen.getByRole('alert');
    expect(summary).toHaveTextContent(/There are 2 problems/);
    expect(summary).toHaveTextContent(/Project name: Enter a project name\./);
    expect(summary).toHaveTextContent(/Budget in US dollars: Enter an amount such as 1250 or 1250\.50\./);
    expect(focusEvents).toHaveBeenCalledTimes(1);
    expect(focusEvents.mock.calls[0]?.[1]).toBe('focus');
    // Each field carries its own error, read after its label.
    expect(screen.getByLabelText('Project name').props.accessibilityHint).toBe('Enter a project name.');
    expect(api.createProject).not.toHaveBeenCalled();
    // What the user typed is kept.
    expect(screen.getByLabelText('Budget in US dollars')).toHaveDisplayValue('12,50');
  });

  it('sends the parsed input and hands the created project on', async () => {
    const api = fakeApi();
    const onCreated = jest.fn();
    await render(<NewProjectScreen onCreated={onCreated} />, { wrapper: withApi(api) });
    await fill('  Apollo ', '1250.5');
    await fireEvent.press(screen.getByRole('button', { name: 'Create project' }));
    expect(api.createProject).toHaveBeenCalledWith({ name: 'Apollo', budgetMinor: 125050 }, expect.any(AbortSignal));
    expect(onCreated).toHaveBeenCalledWith(PROJECT);
  });

  it('shows server field errors in the same summary', async () => {
    const createProject = jest.fn(async () => Promise.reject(new ApiError('http', 'The server answered 422.', 422, { name: 'A project with this name exists.' })));
    await render(<NewProjectScreen onCreated={jest.fn()} />, { wrapper: withApi(fakeApi({ createProject })) });
    await fill('Apollo', '10');
    await fireEvent.press(screen.getByRole('button', { name: 'Create project' }));
    const summary = await screen.findByRole('alert');
    expect(summary).toHaveTextContent(/There is a problem/);
    expect(summary).toHaveTextContent(/Project name: A project with this name exists\./);
    expect(focusEvents).toHaveBeenCalledTimes(1);
  });

  it('announces other failures and clears old field errors', async () => {
    const createProject = jest.fn(async () => Promise.reject(new ApiError('timeout', 'The server took too long to answer.')));
    await render(<NewProjectScreen onCreated={jest.fn()} />, { wrapper: withApi(fakeApi({ createProject })) });
    await fill('', '10');
    await fireEvent.press(screen.getByRole('button', { name: 'Create project' }));
    expect(screen.getByRole('alert')).toHaveTextContent(/Enter a project name/);

    await fill('Apollo', '10');
    await fireEvent.press(screen.getByRole('button', { name: 'Create project' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('The server took too long to answer.');
    expect(announcements).toHaveBeenCalledWith('The server took too long to answer.');
    expect(screen.getByLabelText('Project name').props.accessibilityHint).toBeUndefined();
  });

  it('disables the button and ignores a second press while the request is in flight', async () => {
    const answer = deferred<typeof PROJECT>();
    const createProject = jest.fn(() => answer.promise);
    const onCreated = jest.fn();
    await render(<NewProjectScreen onCreated={onCreated} />, { wrapper: withApi(fakeApi({ createProject })) });
    await fill('Apollo', '10');
    const button = screen.getByRole('button', { name: 'Create project' });
    // Two activations in the same frame (here through the accessibility click path), before React
    // re-renders the disabled button: only the ref guard stops the second.
    const click = { nativeEvent: {}, target: 1, currentTarget: 1, stopPropagation() {} };
    await act(async () => {
      button.props.onClick(click);
      button.props.onClick(click);
    });
    expect(createProject).toHaveBeenCalledTimes(1);
    await fireEvent.press(button);
    expect(createProject).toHaveBeenCalledTimes(1);
    const busy = screen.getByRole('button', { name: 'Creating…' });
    expect(busy).toBeDisabled();
    expect(busy).toBeBusy();

    await act(async () => answer.resolve(PROJECT));
    expect(await screen.findByRole('button', { name: 'Create project' })).toBeEnabled();
    expect(onCreated).toHaveBeenCalledTimes(1);
  });

  it('cancels the request when the screen is left and does not report the result', async () => {
    let signal: AbortSignal | undefined;
    const answer = deferred<typeof PROJECT>();
    const createProject = jest.fn((_input: unknown, s?: AbortSignal) => {
      signal = s;
      return answer.promise;
    });
    const onCreated = jest.fn();
    const { unmount } = await render(<NewProjectScreen onCreated={onCreated} />, { wrapper: withApi(fakeApi({ createProject })) });
    await fill('Apollo', '10');
    await fireEvent.press(screen.getByRole('button', { name: 'Create project' }));
    await unmount();
    expect(signal?.aborted).toBe(true);
    await act(async () => answer.resolve(PROJECT));
    expect(onCreated).not.toHaveBeenCalled();
  });
});
