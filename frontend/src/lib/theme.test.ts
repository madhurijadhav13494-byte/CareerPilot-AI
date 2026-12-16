import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";
import { persistTheme, resolveInitialTheme, THEME_STORAGE_KEY } from "./theme.ts";

function createStorageMock(): Storage {
  const store = new Map<string, string>();
  return {
    get length() {
      return store.size;
    },
    clear() {
      store.clear();
    },
    getItem(key: string) {
      return store.has(key) ? store.get(key)! : null;
    },
    key(index: number) {
      return Array.from(store.keys())[index] ?? null;
    },
    removeItem(key: string) {
      store.delete(key);
    },
    setItem(key: string, value: string) {
      store.set(key, String(value));
    },
  };
}

describe("theme helpers", () => {
  const originalWindow = globalThis.window;

  beforeEach(() => {
    const storage = createStorageMock();
    Object.defineProperty(globalThis, "window", {
      value: {
        localStorage: storage,
        matchMedia: () => ({ matches: false }),
      },
      configurable: true,
    });
  });

  afterEach(() => {
    Object.defineProperty(globalThis, "window", {
      value: originalWindow,
      configurable: true,
    });
  });

  it("defaults to light when no preference is stored and system prefers light", () => {
    assert.equal(resolveInitialTheme(), "light");
  });

  it("uses system dark preference when no value is stored", () => {
    Object.defineProperty(globalThis, "window", {
      value: {
        localStorage: createStorageMock(),
        matchMedia: (query: string) => ({ matches: query.includes("dark") }),
      },
      configurable: true,
    });
    assert.equal(resolveInitialTheme(), "dark");
  });

  it("persists and restores explicit theme preference over system preference", () => {
    Object.defineProperty(globalThis, "window", {
      value: {
        localStorage: createStorageMock(),
        matchMedia: () => ({ matches: true }),
      },
      configurable: true,
    });
    persistTheme("light");
    assert.equal(globalThis.window.localStorage.getItem(THEME_STORAGE_KEY), "light");
    assert.equal(resolveInitialTheme(), "light");
  });
});
