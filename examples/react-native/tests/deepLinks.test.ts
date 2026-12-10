import { parseDeepLink } from '../src/deepLinks';

const ID = '3f0c1a5e-8f8a-4c1e-9b7d-2a6f4e5d1c00';

describe('parseDeepLink', () => {
  it.each([
    ['standardapp://projects', { name: 'projects' }],
    ['standardapp://projects/', { name: 'projects' }],
    ['https://app.example.com/projects', { name: 'projects' }],
    ['https://app.example.com/projects/new', { name: 'new-project' }],
    [`https://app.example.com/projects/${ID}`, { name: 'project', id: ID }],
    [`standardapp://projects/${ID.toUpperCase()}?utm_source=mail#top`, { name: 'project', id: ID }],
  ])('opens %s', (link, route) => {
    expect(parseDeepLink(link)).toEqual(route);
  });

  it.each([
    'http://app.example.com/projects',
    'https://app.example.com.evil.test/projects',
    'https://evil.test/projects',
    'https://app.example.com@evil.test/projects',
    'https://user@app.example.com/projects',
    'https://app.example.com:8443/projects',
    'https://APP.example.com/projects',
    'otherapp://projects',
    'javascript:alert(1)//projects',
    'standardapp://settings',
    'standardapp://projects/../settings',
    'standardapp://projects/123',
    `standardapp://projects/${ID}/delete`,
    `standardapp://projects/${ID}%2Fdelete`,
    'standardapp://projects/new/extra',
    ' standardapp://projects',
    'not a link',
    `standardapp://projects/${'a'.repeat(2048)}`,
    // Otherwise valid, but longer than any link the app sends.
    `standardapp://projects?ref=${'a'.repeat(2048)}`,
  ])('ignores %s', (link) => {
    expect(parseDeepLink(link)).toBeNull();
  });
});

// Why the parser does not use the global URL class: React Native's URL is a partial implementation.
describe("React Native's URL class", () => {
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const { URL: ReactNativeURL } = require('react-native/Libraries/Blob/URL') as { URL: typeof URL };

  it('accepts a string that is not a URL without throwing', () => {
    expect(() => new ReactNativeURL('not a link')).not.toThrow();
  });

  it('returns an empty hostname for a custom scheme', () => {
    expect(new ReactNativeURL('standardapp://projects/1').hostname).toBe('');
  });
});
