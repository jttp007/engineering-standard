import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

// Rules a reviewer would otherwise have to remember, checked over every source file.
function sources(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? sources(join(dir, entry.name)) : [join(dir, entry.name)],
  );
}

const files = sources(join(__dirname, '..', 'src')).map((path) => ({ path, text: readFileSync(path, 'utf8') }));

describe('source rules', () => {
  it('finds the source files', () => {
    expect(files.length).toBeGreaterThan(5);
  });

  it.each([
    ['AsyncStorage (unencrypted; tokens go to Keychain or Keystore)', /@react-native-async-storage|AsyncStorage\./],
    ['a cleartext http:// URL', /http:\/\//],
    ['console logging, which ends up in device logs', /console\.(log|info|debug)\(/],
    ['a TouchableOpacity or Touchable* instead of Pressable', /Touchable[A-Z]\w*/],
  ])('no file uses %s', (_rule, pattern) => {
    expect(files.filter(({ text }) => pattern.test(text)).map(({ path }) => path)).toEqual([]);
  });
});
