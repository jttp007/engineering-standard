/**
 * Merge untrusted JSON into a defaults object without prototype pollution.
 * Keys that could reach Object.prototype are refused, and the result has a null prototype.
 * @param {Record<string, unknown>} defaults
 * @param {Record<string, unknown>} overrides
 * @returns {Record<string, unknown>}
 */
export function safeMerge(defaults, overrides) {
  const out = Object.create(null);
  for (const source of [defaults, overrides]) {
    for (const key of Object.keys(source)) {
      if (key === "__proto__" || key === "constructor" || key === "prototype") continue;
      out[key] = source[key];
    }
  }
  return out;
}

/** The unsafe version, kept to show the failure the test guards against. @param {any} target @param {any} source */
export function unsafeMerge(target, source) {
  for (const key of Object.keys(source)) {
    if (typeof source[key] === "object" && source[key] !== null) {
      target[key] ??= {};
      unsafeMerge(target[key], source[key]);
    } else {
      target[key] = source[key];
    }
  }
  return target;
}
