import DOMPurify from "dompurify";

// The one place HTML from outside is turned into markup. An allow-list, not a block-list:
// anything not named here is removed, including every event handler and style attribute.
const ALLOWED_TAGS = ["p", "br", "strong", "em", "ul", "ol", "li", "a", "code"];
const ALLOWED_ATTR = ["href"];

export function sanitizeHtml(html: string): string {
  return DOMPurify.sanitize(html, { ALLOWED_TAGS, ALLOWED_ATTR, ALLOWED_URI_REGEXP: /^(?:https?:|mailto:|\/)/i });
}
