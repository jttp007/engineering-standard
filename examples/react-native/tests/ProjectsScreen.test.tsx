import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { StyleSheet } from 'react-native';
import { ApiError } from '../src/api';
import { ProjectsScreen } from '../src/screens/ProjectsScreen';
import { MIN_TOUCH_TARGET } from '../src/styles';
import { deferred, fakeApi, PROJECT, withApi } from './fakes';

const noop = () => {};

describe('ProjectsScreen', () => {
  it('shows a labelled loading indicator, then the projects with their budgets', async () => {
    const answer = deferred<(typeof PROJECT)[]>();
    const api = fakeApi({ listProjects: jest.fn(() => answer.promise) });
    await render(<ProjectsScreen onNewProject={noop} onOpenProject={noop} />, { wrapper: withApi(api) });
    expect(screen.getByLabelText('Loading projects')).toBeOnTheScreen();
    expect(screen.getByRole('header', { name: 'Projects' })).toBeOnTheScreen();

    await act(async () => answer.resolve([PROJECT]));
    expect(await screen.findByRole('link', { name: 'Apollo, budget $1250.50' })).toBeOnTheScreen();
    expect(screen.queryByLabelText('Loading projects')).not.toBeOnTheScreen();
  });

  it('shows the error as an alert with a retry that loads again', async () => {
    const listProjects = jest
      .fn()
      .mockRejectedValueOnce(new ApiError('network', 'We could not reach the server.'))
      .mockResolvedValueOnce([PROJECT]);
    await render(<ProjectsScreen onNewProject={noop} onOpenProject={noop} />, { wrapper: withApi(fakeApi({ listProjects })) });
    expect(await screen.findByRole('alert')).toHaveTextContent('We could not reach the server.');

    await fireEvent.press(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByRole('link', { name: /Apollo/ })).toBeOnTheScreen();
    expect(listProjects).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole('alert')).not.toBeOnTheScreen();
  });

  it('says so when there are no projects', async () => {
    await render(<ProjectsScreen onNewProject={noop} onOpenProject={noop} />, { wrapper: withApi(fakeApi({ listProjects: jest.fn(async () => []) })) });
    expect(await screen.findByText('No projects yet.')).toBeOnTheScreen();
  });

  it('opens a project and the new-project form through real buttons and links', async () => {
    const onNewProject = jest.fn();
    const onOpenProject = jest.fn();
    await render(<ProjectsScreen onNewProject={onNewProject} onOpenProject={onOpenProject} />, { wrapper: withApi(fakeApi()) });
    await fireEvent.press(await screen.findByRole('link', { name: /Apollo/ }));
    expect(onOpenProject).toHaveBeenCalledWith(PROJECT.id);
    await fireEvent.press(screen.getByRole('button', { name: 'New project' }));
    expect(onNewProject).toHaveBeenCalledTimes(1);
  });

  it('gives every button a touch target of at least 44 by 44 points', async () => {
    await render(<ProjectsScreen onNewProject={noop} onOpenProject={noop} />, { wrapper: withApi(fakeApi()) });
    await screen.findByRole('link', { name: /Apollo/ });
    for (const button of screen.getAllByRole('button')) {
      const style = StyleSheet.flatten(button.props.style);
      expect(style.minHeight).toBeGreaterThanOrEqual(MIN_TOUCH_TARGET);
      expect(style.minWidth).toBeGreaterThanOrEqual(MIN_TOUCH_TARGET);
    }
  });

  it('cancels the request in flight when the screen is left', async () => {
    let signal: AbortSignal | undefined;
    const api = fakeApi({
      listProjects: jest.fn((s?: AbortSignal) => {
        signal = s;
        return new Promise<never>(() => {});
      }),
    });
    const { unmount } = await render(<ProjectsScreen onNewProject={noop} onOpenProject={noop} />, { wrapper: withApi(api) });
    await unmount();
    expect(signal?.aborted).toBe(true);
  });
});
