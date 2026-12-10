module.exports = {
  preset: '@react-native/jest-preset',
  testMatch: ['<rootDir>/tests/**/*.test.ts?(x)'],
  // Fail on any console.error, such as an act() warning or a state update after unmount.
  setupFilesAfterEnv: ['<rootDir>/tests/setup.ts'],
};
