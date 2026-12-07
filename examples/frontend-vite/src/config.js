// Public configuration only. Anything read through import.meta.env.VITE_* is
// copied into the bundle as a string and is visible to every visitor.
export const config = {
  apiBase: import.meta.env.VITE_API_BASE ?? "/api",
  // Not prefixed, so Vite does not expose it. This evaluates to undefined.
  leaked: import.meta.env.SECRET_TOKEN,
};
