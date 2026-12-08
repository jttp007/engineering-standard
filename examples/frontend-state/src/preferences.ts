// Persisted client state: a versioned key, a schema on read, migration from the old shape, and
// nothing sensitive. Any script on the origin can read this storage.
import { z } from "zod";

export const KEY = "prefs:v2";
const LEGACY_KEY = "prefs";

const preferencesSchema = z.object({ theme: z.enum(["light", "dark", "system"]), density: z.enum(["comfortable", "compact"]) });
export type Preferences = z.infer<typeof preferencesSchema>;
export const DEFAULTS: Preferences = { theme: "system", density: "comfortable" };
const legacySchema = z.object({ darkMode: z.boolean() });

function parse(text: string | null): Preferences | undefined {
  if (text === null) return undefined;
  try {
    const result = preferencesSchema.safeParse(JSON.parse(text));
    return result.success ? result.data : undefined;
  } catch {
    return undefined;
  }
}

export function loadPreferences(storage: Storage): Preferences {
  const current = parse(storage.getItem(KEY));
  if (current !== undefined) return current;
  const legacyText = storage.getItem(LEGACY_KEY);
  if (legacyText !== null) {
    storage.removeItem(LEGACY_KEY);
    try {
      const legacy = legacySchema.safeParse(JSON.parse(legacyText));
      if (legacy.success) {
        const migrated: Preferences = { ...DEFAULTS, theme: legacy.data.darkMode ? "dark" : "light" };
        savePreferences(storage, migrated);
        return migrated;
      }
    } catch {
      // An unreadable old value is dropped.
    }
  }
  if (storage.getItem(KEY) !== null) storage.removeItem(KEY); // an invalid current value is discarded
  return DEFAULTS;
}

export function savePreferences(storage: Storage, preferences: Preferences): void {
  storage.setItem(KEY, JSON.stringify(preferencesSchema.parse(preferences)));
}

// Other tabs see changes through the storage event; this tab's own writes do not fire it.
export function onPreferencesChange(target: Window, listener: (preferences: Preferences) => void): () => void {
  const handler = (event: StorageEvent) => {
    if (event.key !== KEY) return;
    listener(parse(event.newValue) ?? DEFAULTS);
  };
  target.addEventListener("storage", handler);
  return () => target.removeEventListener("storage", handler);
}
