"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";
import { getSession, clearSession } from "@/lib/session";
import type { User } from "@supabase/supabase-js";

const PIPELINE = [
  { href: "/dashboard/finder",   label: "Paper Finder",      step: 1 },
  { href: "/dashboard/gaps",     label: "Gap Identifier",    step: 2 },
  { href: "/dashboard/problems", label: "Problem Generator", step: 3 },
  { href: "/dashboard/draft",    label: "Draft Generator",   step: 4 },
];

const TOOLS = [
  { href: "/dashboard/tutor",   label: "AI Tutor" },
  { href: "/dashboard/publish", label: "Citations" },
  { href: "/dashboard/history", label: "History" },
];

export default function Sidebar({ user }: { user: User }) {
  const pathname = usePathname();
  const router   = useRouter();
  const [progress, setProgress] = useState({
    papers: false, gaps: false, problems: false, draft: false,
  });
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const s = getSession();
    setProgress({
      papers:   (s.selectedPapers?.length ?? 0) > 0,
      gaps:     (s.gaps?.length ?? 0) > 0,
      problems: (s.problems?.length ?? 0) > 0,
      draft:    !!s.draft,
    });
  }, [pathname]);

  async function signOut() {
    clearSession();
    await supabase.auth.signOut();
    router.push("/login");
  }

  function newSession() {
    clearSession();
    router.push("/dashboard/finder");
  }

  const stepDone = [false, progress.papers, progress.gaps, progress.problems, progress.draft];
  const stepsComplete = [progress.papers, progress.gaps, progress.problems, progress.draft].filter(Boolean).length;

  const NavContent = () => (
    <>
      {/* ── Wordmark ─────────────────────────────────────────────── */}
      <div style={{
        padding: "1.25rem 1.25rem 1rem",
        borderBottom: "1px solid var(--border)",
      }}>
        <Link
          href="/"
          style={{ textDecoration: "none", display: "flex", alignItems: "baseline", gap: "0.25rem", marginBottom: "1.25rem" }}
          aria-label="ResearchAI home"
        >
          <span style={{ fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "1rem", fontWeight: 700, letterSpacing: "-0.02em", color: "var(--text)" }}>
            Research
          </span>
          <span style={{ fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "1rem", fontWeight: 400, letterSpacing: "-0.02em", color: "var(--accent)" }}>
            AI
          </span>
        </Link>

        {/* Pipeline progress bar */}
        <div style={{ marginBottom: "0.375rem" }}>
          <div style={{ display: "flex", gap: "3px", marginBottom: "0.375rem" }}>
            {[1, 2, 3, 4].map(i => (
              <div
                key={i}
                style={{
                  flex: 1,
                  height: "2px",
                  borderRadius: "99px",
                  background: stepDone[i] ? "var(--accent)" : "var(--border2)",
                  transition: "background 0.3s",
                }}
              />
            ))}
          </div>
          <p style={{ fontSize: "0.6875rem", color: "var(--muted2)", margin: 0, fontWeight: 500 }}>
            {stepsComplete}/4 steps complete
          </p>
        </div>
      </div>

      {/* ── Navigation ───────────────────────────────────────────── */}
      <nav
        aria-label="Research pipeline navigation"
        style={{ flex: 1, padding: "1rem 0.75rem", overflowY: "auto", display: "flex", flexDirection: "column", gap: "0" }}
      >
        <p style={{ fontSize: "0.625rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "var(--muted2)", padding: "0 0.5rem", margin: "0 0 0.375rem" }}>
          Pipeline
        </p>
        {PIPELINE.map(({ href, label, step }) => {
          const active = pathname === href;
          const done   = stepDone[step];
          return (
            <Link
              key={href}
              href={href}
              onClick={() => setMobileOpen(false)}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "0.625rem",
                padding: "0.5rem 0.625rem",
                borderRadius: "6px",
                marginBottom: "1px",
                textDecoration: "none",
                background: active ? "var(--accent-dim)" : "transparent",
                borderLeft: `2px solid ${active ? "var(--accent)" : "transparent"}`,
                transition: "background 0.15s",
              }}
            >
              <span style={{
                fontSize: "0.625rem",
                fontWeight: 700,
                letterSpacing: "0.06em",
                color: active ? "var(--accent)" : "var(--muted2)",
                fontVariantNumeric: "tabular-nums",
                width: "16px",
                flexShrink: 0,
              }}>
                {String(step).padStart(2, "0")}
              </span>
              <span style={{
                fontSize: "0.875rem",
                fontWeight: active ? 600 : 400,
                color: active ? "var(--accent)" : done ? "var(--text)" : "var(--muted)",
                flex: 1,
              }}>
                {label}
              </span>
              {done && !active && (
                <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden>
                  <path d="M2.5 6l2.5 2.5 4.5-5" stroke="var(--accent)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
              )}
              {active && (
                <div style={{ width: "5px", height: "5px", borderRadius: "50%", background: "var(--accent)", flexShrink: 0 }} />
              )}
            </Link>
          );
        })}

        <div style={{ height: "1px", background: "var(--border)", margin: "0.75rem 0.5rem" }} />

        <p style={{ fontSize: "0.625rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "var(--muted2)", padding: "0 0.5rem", margin: "0 0 0.375rem" }}>
          Tools
        </p>
        {TOOLS.map(({ href, label }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              onClick={() => setMobileOpen(false)}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "0.625rem",
                padding: "0.5rem 0.625rem",
                paddingLeft: "1.875rem",
                borderRadius: "6px",
                marginBottom: "1px",
                textDecoration: "none",
                background: active ? "var(--accent-dim)" : "transparent",
                transition: "background 0.15s",
              }}
            >
              <span style={{
                fontSize: "0.875rem",
                fontWeight: active ? 600 : 400,
                color: active ? "var(--accent)" : "var(--muted)",
              }}>
                {label}
              </span>
            </Link>
          );
        })}
      </nav>

      {/* ── User footer ──────────────────────────────────────────── */}
      <div style={{
        padding: "0.875rem 1rem",
        borderTop: "1px solid var(--border)",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.625rem", marginBottom: "0.75rem" }}>
          <div style={{
            width: "30px", height: "30px", borderRadius: "50%",
            background: "var(--accent)", color: "#fff",
            display: "flex", alignItems: "center", justifyContent: "center",
            fontSize: "0.75rem", fontWeight: 700, flexShrink: 0,
          }}>
            {(user.email?.[0] ?? "U").toUpperCase()}
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <p style={{ fontSize: "0.75rem", fontWeight: 500, color: "var(--text)", margin: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {user.email}
            </p>
          </div>
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <button
            onClick={newSession}
            style={{
              flex: 1, fontSize: "0.75rem", fontWeight: 500, padding: "0.4rem 0",
              background: "var(--accent-dim)", color: "var(--accent)",
              border: "1px solid var(--accent-glow)", borderRadius: "5px",
              cursor: "pointer", transition: "background 0.15s",
            }}
          >
            New
          </button>
          <button
            onClick={signOut}
            style={{
              flex: 1, fontSize: "0.75rem", fontWeight: 500, padding: "0.4rem 0",
              background: "transparent", color: "var(--muted)",
              border: "1px solid var(--border2)", borderRadius: "5px",
              cursor: "pointer", transition: "all 0.15s",
            }}
          >
            Sign out
          </button>
        </div>
      </div>
    </>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        style={{
          width: "220px",
          flexShrink: 0,
          display: "flex",
          flexDirection: "column",
          background: "var(--surface)",
          borderRight: "1px solid var(--border)",
          height: "100vh",
          position: "sticky",
          top: 0,
        }}
        className="sidebar-desktop"
      >
        <NavContent />
      </aside>

      {/* Mobile top bar */}
      <div
        style={{
          display: "none",
          position: "fixed",
          top: 0, left: 0, right: 0,
          height: "3.25rem",
          background: "var(--surface)",
          borderBottom: "1px solid var(--border)",
          zIndex: 90,
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0 1rem",
        }}
        className="sidebar-mobile-bar"
      >
        <Link href="/" style={{ textDecoration: "none", display: "flex", alignItems: "baseline", gap: "0.2rem" }}>
          <span style={{ fontFamily: "Georgia, serif", fontSize: "0.9375rem", fontWeight: 700, color: "var(--text)" }}>Research</span>
          <span style={{ fontFamily: "Georgia, serif", fontSize: "0.9375rem", fontWeight: 400, color: "var(--accent)" }}>AI</span>
        </Link>
        <button
          aria-label={mobileOpen ? "Close menu" : "Open menu"}
          aria-expanded={mobileOpen}
          onClick={() => setMobileOpen(o => !o)}
          style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text)", padding: "0.375rem" }}
        >
          <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden>
            {mobileOpen ? (
              <>
                <line x1="3" y1="3" x2="15" y2="15" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
                <line x1="15" y1="3" x2="3" y2="15" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              </>
            ) : (
              <>
                <line x1="2" y1="5"  x2="16" y2="5"  stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
                <line x1="2" y1="9"  x2="16" y2="9"  stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
                <line x1="2" y1="13" x2="16" y2="13" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              </>
            )}
          </svg>
        </button>
      </div>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div
          style={{
            position: "fixed",
            top: "3.25rem", left: 0, right: 0, bottom: 0,
            zIndex: 89,
            display: "flex",
            flexDirection: "column",
            background: "var(--surface)",
            borderTop: "1px solid var(--border)",
            overflowY: "auto",
          }}
          className="sidebar-mobile-drawer"
        >
          <NavContent />
        </div>
      )}

      <style>{`
        @media (max-width: 767px) {
          .sidebar-desktop    { display: none !important; }
          .sidebar-mobile-bar { display: flex !important; }
        }
      `}</style>
    </>
  );
}
