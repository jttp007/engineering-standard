// Deep links are untrusted input: any app or web page can open one. Accept only the schemes and
// hosts the app owns, only known routes, and IDs in the expected shape; ignore everything else.
// A link never performs an action by itself (no "confirm payment" or "delete" links): it can only
// open a screen, where the user acts.
//
// The link is matched with one anchored pattern rather than the global URL class, because React
// Native's URL is a partial, regex-based implementation: it accepts any string without throwing
// and returns an empty hostname for custom schemes (tests/deepLinks.test.ts shows both).
export type Route = { name: 'projects' } | { name: 'project'; id: string } | { name: 'new-project' };

// standardapp://projects/... (custom scheme) or https://app.example.com/projects/... (a universal
// link on iOS or a verified App Link on Android). Nothing may sit between the host and the path,
// so user information, ports, and look-alike hosts such as app.example.com.evil.test do not match.
const LINK = /^(?:https:\/\/app\.example\.com|standardapp:\/)\/projects(?:\/([^/?#]+))?\/?(?:[?#][^]*)?$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function parseDeepLink(raw: string): Route | null {
  if (raw.length > 2048) return null;
  const match = LINK.exec(raw);
  if (match === null) return null;
  const segment = match[1];
  if (segment === undefined) return { name: 'projects' };
  if (segment === 'new') return { name: 'new-project' };
  return UUID.test(segment) ? { name: 'project', id: segment.toLowerCase() } : null;
}
