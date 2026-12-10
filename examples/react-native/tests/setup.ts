// Any console.error (an act() warning, a state update after unmount, a failed prop type) fails the test.
const original = console.error;
beforeEach(() => {
  jest.spyOn(console, 'error').mockImplementation((...args: unknown[]) => {
    original(...args);
    throw new Error(`console.error was called: ${String(args[0])}`);
  });
});
afterEach(() => {
  // React Native's Jest setup already mocks modules such as AccessibilityInfo with jest.fn, and
  // restoring a spy on a mock keeps its calls, so clear them too.
  jest.clearAllMocks();
  jest.restoreAllMocks();
});
