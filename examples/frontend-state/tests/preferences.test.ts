import { beforeEach, describe, expect, it } from "vitest";
import { DEFAULTS, KEY, loadPreferences, onPreferencesChange, savePreferences } from "../src/preferences.ts";

beforeEach(() => localStorage.clear());

describe("persisted preferences", () => {
  it("returns defaults when nothing is stored", () => {
    expect(loadPreferences(localStorage)).toEqual(DEFAULTS);
  });

  it("saves under a versioned key and reads it back", () => {
    savePreferences(localStorage, { theme: "dark", density: "compact" });
    expect(Object.keys(localStorage)).toEqual([KEY]);
    expect(loadPreferences(localStorage)).toEqual({ theme: "dark", density: "compact" });
  });

  it("migrates the old unversioned shape once and removes it", () => {
    localStorage.setItem("prefs", JSON.stringify({ darkMode: true }));
    expect(loadPreferences(localStorage)).toEqual({ theme: "dark", density: "comfortable" });
    expect(localStorage.getItem("prefs")).toBeNull();
    expect(JSON.parse(localStorage.getItem(KEY)!)).toEqual({ theme: "dark", density: "comfortable" });
  });

  it("discards values that are not valid JSON or do not match the schema", () => {
    for (const value of ["{", '{"theme":"neon","density":"compact"}', '"dark"', '{"theme":"dark"}']) {
      localStorage.setItem(KEY, value);
      expect(loadPreferences(localStorage)).toEqual(DEFAULTS);
      expect(localStorage.getItem(KEY)).toBeNull();
    }
    localStorage.setItem("prefs", "not json");
    expect(loadPreferences(localStorage)).toEqual(DEFAULTS);
    expect(localStorage.getItem("prefs")).toBeNull();
  });

  it("refuses to save a value outside the schema", () => {
    expect(() => savePreferences(localStorage, { theme: "dark", density: "compact", token: "secret" } as never)).not.toThrow();
    expect(localStorage.getItem(KEY)).not.toContain("secret");
    expect(() => savePreferences(localStorage, { theme: "neon", density: "compact" } as never)).toThrow();
  });

  it("hears changes made in other tabs through the storage event, and ignores other keys", () => {
    const seen: unknown[] = [];
    const stop = onPreferencesChange(window, (preferences) => seen.push(preferences));
    window.dispatchEvent(new StorageEvent("storage", { key: "other", newValue: "x" }));
    window.dispatchEvent(new StorageEvent("storage", { key: KEY, newValue: JSON.stringify({ theme: "light", density: "compact" }) }));
    window.dispatchEvent(new StorageEvent("storage", { key: KEY, newValue: "garbage" }));
    window.dispatchEvent(new StorageEvent("storage", { key: KEY, newValue: null }));
    stop();
    window.dispatchEvent(new StorageEvent("storage", { key: KEY, newValue: JSON.stringify({ theme: "dark", density: "compact" }) }));
    expect(seen).toEqual([{ theme: "light", density: "compact" }, DEFAULTS, DEFAULTS]);
  });
});
