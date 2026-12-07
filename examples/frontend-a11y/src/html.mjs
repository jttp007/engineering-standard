// Output encoding for HTML text and attribute contexts. Frameworks do this by default;
// this module exists for the framework-free server and to test the rule itself.
const MAP = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => MAP[ch]);
}
