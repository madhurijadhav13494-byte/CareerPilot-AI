"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { ApiError, apiFetch, saveAuthSession, TokenResponse } from "@/lib/api";

function GoogleCallbackHandler() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const code = searchParams.get("code");
    if (!code) {
      setError("Missing Google OAuth authorization code.");
      return;
    }

    apiFetch<TokenResponse>("/api/v1/auth/oauth/google", {
      method: "POST",
      body: JSON.stringify({
        code,
        redirect_uri: `${window.location.origin}/auth/callback/google`,
      }),
    })
      .then((data) => {
        saveAuthSession(data);
        router.replace("/dashboard");
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : "Google sign-in failed.");
      });
  }, [router, searchParams]);

  return (
    <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
      {error ? (
        <>
          <h1 className="text-lg font-semibold text-red-700">Google Sign-In Error</h1>
          <p className="mt-2 text-sm text-slate-600">{error}</p>
          <Link
            href="/login"
            className="mt-4 inline-block rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white"
          >
            Back to Sign In
          </Link>
        </>
      ) : (
        <>
          <h1 className="text-lg font-semibold text-slate-900">Completing Google Sign-In...</h1>
          <p className="mt-2 text-sm text-slate-600">
            Exchanging authorization code and establishing your session.
          </p>
        </>
      )}
    </div>
  );
}

export default function GoogleOAuthCallbackPage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <Suspense fallback={<p className="text-sm text-slate-600">Loading...</p>}>
        <GoogleCallbackHandler />
      </Suspense>
    </main>
  );
}
