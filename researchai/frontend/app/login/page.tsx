"use client";
import { useState, useEffect } from "react";
import { supabase } from "@/lib/supabase";
import { useRouter } from "next/navigation";
import Link from "next/link";
import type { User } from "@supabase/supabase-js";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail]       = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode]         = useState<"login" | "signup">("login");
  const [loading, setLoading]   = useState(false);
  const [checking, setChecking] = useState(true);
  const [existingUser, setExistingUser] = useState<User | null>(null);
  const [error, setError]     = useState("");
  const [message, setMessage] = useState("");

  /* Apply light theme */
  useEffect(() => {
    document.body.setAttribute("data-theme", "light");
    document.documentElement.style.background = "#f5f3ef";
    return () => {
      document.body.removeAttribute("data-theme");
      document.documentElement.style.background = "";
    };
  }, []);

  /* Check existing session */
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const oauthError = params.get("error");
    if (oauthError) {
      setError(decodeURIComponent(oauthError.replace(/\+/g, " ")));
      window.history.replaceState(null, "", window.location.pathname);
    }
    supabase.auth.getUser().then(({ data }: { data: { user: User | null } }) => {
      setExistingUser(data.user);
      setChecking(false);
    });
  }, []);

  async function handleEmailAuth(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    if (mode === "login") {
      const { error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) setError(error.message);
      else router.push("/dashboard/finder");
    } else {
      const { error } = await supabase.auth.signUp({ email, password });
      if (error) setError(error.message);
      else setMessage("Check your email to confirm your account.");
    }
    setLoading(false);
  }

  async function handleOAuth(provider: "google" | "github") {
    await supabase.auth.signInWithOAuth({
      provider,
      options: {
        redirectTo: `${window.location.origin}/auth/callback`,
        queryParams:
          provider === "google"
            ? { prompt: "select_account" }   // Google: always show account picker
            : { login: "" },                  // GitHub: force re-authentication screen
      },
    });
  }

  async function signOutAndSwitch() {
    await supabase.auth.signOut();
    setExistingUser(null);
  }

  /* ── Loading state ─────────────────────────────────────────────────────── */
  if (checking) {
    return (
      <div
        data-theme="light"
        style={{
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: "var(--bg)",
        }}
      >
        <div
          style={{
            width: "24px",
            height: "24px",
            borderRadius: "50%",
            border: "2px solid var(--border2)",
            borderTopColor: "var(--accent)",
            animation: "spin 0.7s linear infinite",
          }}
          aria-label="Loading"
          role="status"
        />
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    );
  }

  /* ── Page shell ─────────────────────────────────────────────────────────── */
  return (
    <div
      data-theme="light"
      style={{
        minHeight: "100vh",
        background: "var(--bg)",
        display: "flex",
        flexDirection: "column",
      }}
    >
      {/* Minimal header */}
      <header
        style={{
          height: "3.5rem",
          borderBottom: "1px solid var(--border)",
          display: "flex",
          alignItems: "center",
          padding: "0 1.5rem",
        }}
      >
        <Link
          href="/"
          aria-label="ResearchAI home"
          style={{ textDecoration: "none", display: "flex", alignItems: "baseline", gap: "0.3rem" }}
        >
          <span
            style={{
              fontFamily: "Georgia, 'Times New Roman', serif",
              fontSize: "1rem",
              fontWeight: 700,
              letterSpacing: "-0.02em",
              color: "var(--text)",
            }}
          >
            Research
          </span>
          <span
            style={{
              fontFamily: "Georgia, 'Times New Roman', serif",
              fontSize: "1rem",
              fontWeight: 400,
              letterSpacing: "-0.02em",
              color: "var(--accent)",
            }}
          >
            AI
          </span>
        </Link>
      </header>

      {/* Centered card */}
      <main
        style={{
          flex: 1,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "3rem 1.5rem",
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: "400px",
          }}
        >
          {/* Card */}
          <div
            style={{
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: "12px",
              padding: "2.25rem 2rem",
            }}
          >
            {/* Title */}
            <h1
              style={{
                fontFamily: "Georgia, 'Times New Roman', serif",
                fontSize: "1.5rem",
                fontWeight: 400,
                letterSpacing: "-0.025em",
                color: "var(--text)",
                margin: "0 0 0.375rem",
                lineHeight: 1.2,
              }}
            >
              {existingUser
                ? "Welcome back"
                : mode === "login"
                ? "Sign in"
                : "Create account"}
            </h1>
            <p style={{ fontSize: "0.875rem", color: "var(--muted)", margin: "0 0 1.75rem" }}>
              {existingUser
                ? `Signed in as ${existingUser.email}`
                : mode === "login"
                ? "Sign in to continue your research."
                : "Create a free account to start researching."}
            </p>

            {/* ── Already signed in ─────────────────────────────────────────── */}
            {existingUser ? (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                <div
                  style={{
                    padding: "0.875rem 1rem",
                    background: "var(--accent-dim)",
                    border: "1px solid var(--accent-glow)",
                    borderRadius: "8px",
                    fontSize: "0.875rem",
                    color: "var(--accent)",
                    fontWeight: 500,
                  }}
                >
                  {existingUser.email}
                </div>
                <button
                  onClick={() => router.push("/dashboard/finder")}
                  className="land-cta-primary"
                  style={{ width: "100%", justifyContent: "center" }}
                >
                  Continue to Dashboard
                </button>
                <button
                  onClick={signOutAndSwitch}
                  className="land-cta-secondary"
                  style={{ width: "100%", justifyContent: "center", fontSize: "0.875rem" }}
                >
                  Switch account
                </button>
              </div>
            ) : (
              <>
                {/* ── OAuth ─────────────────────────────────────────────────── */}
                <div style={{ display: "flex", flexDirection: "column", gap: "0.625rem", marginBottom: "1.5rem" }}>
                  <button
                    onClick={() => handleOAuth("google")}
                    className="land-cta-secondary"
                    style={{ width: "100%", justifyContent: "center", gap: "0.625rem" }}
                    type="button"
                  >
                    <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden>
                      <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                      <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                      <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z"/>
                      <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
                    </svg>
                    Continue with Google
                  </button>
                  <button
                    onClick={() => handleOAuth("github")}
                    className="land-cta-secondary"
                    style={{ width: "100%", justifyContent: "center", gap: "0.625rem" }}
                    type="button"
                  >
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
                      <path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"/>
                    </svg>
                    Continue with GitHub
                  </button>
                </div>

                {/* Divider */}
                <div style={{ display: "flex", alignItems: "center", gap: "0.875rem", marginBottom: "1.5rem" }}>
                  <div style={{ flex: 1, height: "1px", background: "var(--border)" }} />
                  <span style={{ fontSize: "0.75rem", color: "var(--muted2)", fontWeight: 500 }}>or</span>
                  <div style={{ flex: 1, height: "1px", background: "var(--border)" }} />
                </div>

                {/* ── Email form ────────────────────────────────────────────── */}
                <form onSubmit={handleEmailAuth} style={{ display: "flex", flexDirection: "column", gap: "0.875rem" }}>
                  <div>
                    <label
                      htmlFor="login-email"
                      style={{ display: "block", fontSize: "0.8125rem", fontWeight: 500, color: "var(--text)", marginBottom: "0.375rem" }}
                    >
                      Email
                    </label>
                    <input
                      id="login-email"
                      type="email"
                      autoComplete="email"
                      placeholder="you@university.edu"
                      value={email}
                      onChange={e => setEmail(e.target.value)}
                      required
                      style={{
                        width: "100%",
                        padding: "0.6rem 0.875rem",
                        fontSize: "0.9375rem",
                        borderRadius: "7px",
                        border: "1px solid var(--border2)",
                        background: "var(--surface)",
                        color: "var(--text)",
                        outline: "none",
                        transition: "border-color 0.15s, box-shadow 0.15s",
                        fontFamily: "inherit",
                      }}
                      onFocus={e => {
                        e.currentTarget.style.borderColor = "var(--accent)";
                        e.currentTarget.style.boxShadow = "0 0 0 3px var(--accent-dim)";
                      }}
                      onBlur={e => {
                        e.currentTarget.style.borderColor = "var(--border2)";
                        e.currentTarget.style.boxShadow = "none";
                      }}
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="login-password"
                      style={{ display: "block", fontSize: "0.8125rem", fontWeight: 500, color: "var(--text)", marginBottom: "0.375rem" }}
                    >
                      Password
                    </label>
                    <input
                      id="login-password"
                      type="password"
                      autoComplete={mode === "login" ? "current-password" : "new-password"}
                      placeholder={mode === "signup" ? "Minimum 6 characters" : ""}
                      value={password}
                      onChange={e => setPassword(e.target.value)}
                      required
                      style={{
                        width: "100%",
                        padding: "0.6rem 0.875rem",
                        fontSize: "0.9375rem",
                        borderRadius: "7px",
                        border: "1px solid var(--border2)",
                        background: "var(--surface)",
                        color: "var(--text)",
                        outline: "none",
                        transition: "border-color 0.15s, box-shadow 0.15s",
                        fontFamily: "inherit",
                      }}
                      onFocus={e => {
                        e.currentTarget.style.borderColor = "var(--accent)";
                        e.currentTarget.style.boxShadow = "0 0 0 3px var(--accent-dim)";
                      }}
                      onBlur={e => {
                        e.currentTarget.style.borderColor = "var(--border2)";
                        e.currentTarget.style.boxShadow = "none";
                      }}
                    />
                  </div>

                  {/* Error / success messages */}
                  {error && (
                    <p
                      role="alert"
                      style={{
                        fontSize: "0.8125rem",
                        color: "var(--red)",
                        margin: 0,
                        padding: "0.625rem 0.875rem",
                        background: "rgba(192,57,43,0.07)",
                        border: "1px solid rgba(192,57,43,0.18)",
                        borderRadius: "6px",
                      }}
                    >
                      {error}
                    </p>
                  )}
                  {message && (
                    <p
                      role="status"
                      style={{
                        fontSize: "0.8125rem",
                        color: "var(--accent)",
                        margin: 0,
                        padding: "0.625rem 0.875rem",
                        background: "var(--accent-dim)",
                        border: "1px solid var(--accent-glow)",
                        borderRadius: "6px",
                      }}
                    >
                      {message}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={loading}
                    className="land-cta-primary"
                    style={{ width: "100%", justifyContent: "center", marginTop: "0.125rem" }}
                  >
                    {loading
                      ? "Please wait…"
                      : mode === "login"
                      ? "Sign In"
                      : "Create Account"}
                  </button>
                </form>

                {/* Toggle mode */}
                <p style={{ textAlign: "center", fontSize: "0.875rem", color: "var(--muted)", margin: "1.25rem 0 0" }}>
                  {mode === "login" ? "No account? " : "Have an account? "}
                  <button
                    type="button"
                    onClick={() => { setMode(mode === "login" ? "signup" : "login"); setError(""); setMessage(""); }}
                    style={{
                      background: "none",
                      border: "none",
                      cursor: "pointer",
                      color: "var(--accent)",
                      fontWeight: 600,
                      fontSize: "0.875rem",
                      padding: 0,
                      textDecoration: "underline",
                      textUnderlineOffset: "2px",
                    }}
                  >
                    {mode === "login" ? "Sign up free" : "Sign in"}
                  </button>
                </p>
              </>
            )}
          </div>

          {/* Legal links */}
          <p style={{ textAlign: "center", fontSize: "0.75rem", color: "var(--muted2)", marginTop: "1.25rem" }}>
            By continuing you agree to our{" "}
            <Link href="/terms" style={{ color: "var(--muted)", textDecoration: "underline", textUnderlineOffset: "2px" }}>
              Terms of Service
            </Link>{" "}
            and{" "}
            <Link href="/privacy" style={{ color: "var(--muted)", textDecoration: "underline", textUnderlineOffset: "2px" }}>
              Privacy Policy
            </Link>
            .
          </p>
        </div>
      </main>

      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  );
}
