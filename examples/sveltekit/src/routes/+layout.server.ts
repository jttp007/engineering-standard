import type { LayoutServerLoad } from "./$types";

// Only what the navigation shows. A layout load is not an access check: it runs in parallel with
// the page's load, and its result is not re-checked on every navigation.
export const load: LayoutServerLoad = ({ locals }) => ({
  user: locals.user === null ? null : { displayName: locals.user.displayName },
});
