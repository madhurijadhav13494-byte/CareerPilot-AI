import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";
import {
  ApiError,
  apiFetch,
  clearAuthSession,
  getAccessToken,
  getRefreshToken,
  getStoredUser,
  saveAuthSession,
  type TokenResponse,
} from "./api.ts";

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

const sampleSession: TokenResponse = {
  access_token: "access-123",
  refresh_token: "refresh-456",
  token_type: "bearer",
  expires_in: 3600,
  user: {
    id: "user-1",
    email: "candidate@example.com",
    full_name: "Test Candidate",
    role: "candidate",
    account_status: "active",
    is_email_verified: true,
    created_at: "2026-01-01T00:00:00Z",
  },
};

describe("api auth session helpers", () => {
  const originalWindow = globalThis.window;
  const originalLocalStorage = globalThis.localStorage;

  beforeEach(() => {
    const storage = createStorageMock();
    Object.defineProperty(globalThis, "window", {
      value: globalThis,
      configurable: true,
    });
    Object.defineProperty(globalThis, "localStorage", {
      value: storage,
      configurable: true,
    });
  });

  afterEach(() => {
    if (originalWindow === undefined) {
      delete (globalThis as { window?: unknown }).window;
    } else {
      Object.defineProperty(globalThis, "window", {
        value: originalWindow,
        configurable: true,
      });
    }
    if (originalLocalStorage === undefined) {
      delete (globalThis as { localStorage?: unknown }).localStorage;
    } else {
      Object.defineProperty(globalThis, "localStorage", {
        value: originalLocalStorage,
        configurable: true,
      });
    }
  });

  it("saves, reads, and clears auth session in localStorage", () => {
    assert.equal(getAccessToken(), null);
    assert.equal(getRefreshToken(), null);
    assert.equal(getStoredUser(), null);

    saveAuthSession(sampleSession);
    assert.equal(getAccessToken(), "access-123");
    assert.equal(getRefreshToken(), "refresh-456");
    assert.deepEqual(getStoredUser(), sampleSession.user);

    clearAuthSession();
    assert.equal(getAccessToken(), null);
    assert.equal(getRefreshToken(), null);
    assert.equal(getStoredUser(), null);
  });

  it("returns null when stored user JSON is malformed", () => {
    globalThis.localStorage.setItem("cp_user", "{not-json");
    assert.equal(getStoredUser(), null);
  });
});

describe("apiFetch", () => {
  const originalFetch = globalThis.fetch;
  const originalWindow = globalThis.window;
  const originalLocalStorage = globalThis.localStorage;

  beforeEach(() => {
    const storage = createStorageMock();
    Object.defineProperty(globalThis, "window", {
      value: globalThis,
      configurable: true,
    });
    Object.defineProperty(globalThis, "localStorage", {
      value: storage,
      configurable: true,
    });
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    if (originalWindow === undefined) {
      delete (globalThis as { window?: unknown }).window;
    } else {
      Object.defineProperty(globalThis, "window", {
        value: originalWindow,
        configurable: true,
      });
    }
    if (originalLocalStorage === undefined) {
      delete (globalThis as { localStorage?: unknown }).localStorage;
    } else {
      Object.defineProperty(globalThis, "localStorage", {
        value: originalLocalStorage,
        configurable: true,
      });
    }
  });

  it("attaches bearer token and JSON content-type and parses response", async () => {
    saveAuthSession(sampleSession);
    let capturedHeaders: Headers | undefined;

    globalThis.fetch = (async (_input: RequestInfo | URL, init?: RequestInit) => {
      capturedHeaders = new Headers(init?.headers);
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const result = await apiFetch<{ ok: boolean }>("/api/v1/profile/me", {
      method: "PUT",
      body: JSON.stringify({ full_name: "Updated" }),
    });

    assert.deepEqual(result, { ok: true });
    assert.equal(capturedHeaders?.get("Authorization"), "Bearer access-123");
    assert.equal(capturedHeaders?.get("Content-Type"), "application/json");
  });

  it("throws ApiError with detail string on failed response", async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ detail: "Invalid credentials" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    await assert.rejects(
      () => apiFetch("/api/v1/auth/login"),
      (err: unknown) =>
        err instanceof ApiError &&
        err.status === 401 &&
        err.message === "Invalid credentials"
    );
  });

  it("proactively refreshes an expired JWT access token before calling /api/v1/auth/me", async () => {
    const expiredPayload = Buffer.from(
      JSON.stringify({ exp: Math.floor(Date.now() / 1000) - 60 })
    ).toString("base64url");
    const expiredJwt = `header.${expiredPayload}.sig`;

    const freshPayload = Buffer.from(
      JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 900 })
    ).toString("base64url");
    const freshJwt = `header.${freshPayload}.sig`;

    saveAuthSession({
      ...sampleSession,
      access_token: expiredJwt,
      refresh_token: "refresh-old",
    });

    const calls: Array<{ url: string; auth: string | null }> = [];
    globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const headers = new Headers(init?.headers);
      calls.push({ url, auth: headers.get("Authorization") });

      if (url === "/api/v1/auth/refresh") {
        return new Response(
          JSON.stringify({
            ...sampleSession,
            access_token: freshJwt,
            refresh_token: "refresh-new",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      return new Response(JSON.stringify(sampleSession.user), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const me = await apiFetch<typeof sampleSession.user>("/api/v1/auth/me");
    assert.equal(me.email, sampleSession.user.email);
    assert.deepEqual(calls, [
      { url: "/api/v1/auth/refresh", auth: null },
      { url: "/api/v1/auth/me", auth: `Bearer ${freshJwt}` },
    ]);
    assert.equal(getAccessToken(), freshJwt);
    assert.equal(getRefreshToken(), "refresh-new");
  });

  it("deduplicates concurrent refresh calls and retries 401 responses once", async () => {
    saveAuthSession({
      ...sampleSession,
      access_token: "stale-opaque-token",
      refresh_token: "refresh-1",
    });

    let refreshCount = 0;
    globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const auth = new Headers(init?.headers).get("Authorization");

      if (url === "/api/v1/auth/refresh") {
        refreshCount += 1;
        return new Response(
          JSON.stringify({
            ...sampleSession,
            access_token: "fresh-token-2",
            refresh_token: "refresh-2",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      if (auth === "Bearer stale-opaque-token") {
        return new Response(JSON.stringify({ detail: "Token has expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }

      return new Response(JSON.stringify({ path: url }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const [me, profile] = await Promise.all([
      apiFetch<{ path: string }>("/api/v1/auth/me"),
      apiFetch<{ path: string }>("/api/v1/profile"),
    ]);

    assert.equal(refreshCount, 1);
    assert.equal(me.path, "/api/v1/auth/me");
    assert.equal(profile.path, "/api/v1/profile");
    assert.equal(getAccessToken(), "fresh-token-2");
    assert.equal(getRefreshToken(), "refresh-2");
  });

  it("clears auth session and throws ApiError when refresh fails", async () => {
    saveAuthSession({
      ...sampleSession,
      access_token: "stale-opaque-token",
      refresh_token: "refresh-expired",
    });

    globalThis.fetch = (async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/v1/auth/refresh") {
        return new Response(JSON.stringify({ detail: "Session has expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ detail: "Token has expired" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    await assert.rejects(
      () => apiFetch("/api/v1/auth/me"),
      (err: unknown) => err instanceof ApiError && err.status === 401
    );

    assert.equal(getAccessToken(), null);
    assert.equal(getRefreshToken(), null);
    assert.equal(getStoredUser(), null);
  });
});
