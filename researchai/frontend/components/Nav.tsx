"use client";
import { useState, useEffect } from "react";
import Link from "next/link";

export default function Nav() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Close menu on resize to desktop
  useEffect(() => {
    const onResize = () => { if (window.innerWidth >= 768) setOpen(false); };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  return (
    <header
      role="banner"
      style={{
        position: "fixed",
        top: 0, left: 0, right: 0,
        zIndex: 100,
        height: "3.5rem",
        background: scrolled
          ? "rgba(245,243,239,0.92)"
          : "rgba(245,243,239,0.75)",
        backdropFilter: "blur(14px)",
        WebkitBackdropFilter: "blur(14px)",
        borderBottom: `1px solid ${scrolled ? "var(--border)" : "transparent"}`,
        transition: "background 0.25s, border-color 0.25s",
      }}
    >
      <nav
        aria-label="Main navigation"
        style={{
          maxWidth: "var(--container, 1120px)",
          margin: "0 auto",
          padding: "0 1.5rem",
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "2rem",
        }}
      >
        {/* Wordmark */}
        <Link
          href="/"
          aria-label="ResearchAI home"
          style={{
            display: "flex",
            alignItems: "baseline",
            gap: "0.35rem",
            textDecoration: "none",
            flexShrink: 0,
          }}
        >
          <span
            style={{
              fontFamily: "Georgia, 'Times New Roman', serif",
              fontSize: "1.0625rem",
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
              fontSize: "1.0625rem",
              fontWeight: 400,
              letterSpacing: "-0.02em",
              color: "var(--accent)",
            }}
          >
            AI
          </span>
        </Link>

        {/* Desktop links */}
        <ul
          role="list"
          style={{
            display: "flex",
            alignItems: "center",
            gap: "0.25rem",
            listStyle: "none",
            margin: 0,
            padding: 0,
          }}
          className="nav-desktop-links"
        >
          {[
            { href: "#workflow",   label: "Workflow" },
            { href: "#features",   label: "Features" },
            { href: "#tutor",      label: "AI Tutor" },
          ].map(({ href, label }) => (
            <li key={href}>
              <a
                href={href}
                style={{
                  fontSize: "0.875rem",
                  fontWeight: 500,
                  color: "var(--muted)",
                  textDecoration: "none",
                  padding: "0.35rem 0.75rem",
                  borderRadius: "5px",
                  transition: "color 0.15s, background 0.15s",
                  display: "block",
                }}
                onMouseEnter={e => {
                  (e.currentTarget as HTMLElement).style.color = "var(--text)";
                  (e.currentTarget as HTMLElement).style.background = "var(--accent-dim)";
                }}
                onMouseLeave={e => {
                  (e.currentTarget as HTMLElement).style.color = "var(--muted)";
                  (e.currentTarget as HTMLElement).style.background = "transparent";
                }}
              >
                {label}
              </a>
            </li>
          ))}
        </ul>

        {/* Desktop auth actions */}
        <div
          style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexShrink: 0 }}
          className="nav-desktop-actions"
        >
          <Link
            href="/login"
            style={{
              fontSize: "0.875rem",
              fontWeight: 500,
              color: "var(--muted)",
              textDecoration: "none",
              padding: "0.35rem 0.75rem",
              borderRadius: "5px",
              transition: "color 0.15s",
            }}
            onMouseEnter={e => ((e.currentTarget as HTMLElement).style.color = "var(--text)")}
            onMouseLeave={e => ((e.currentTarget as HTMLElement).style.color = "var(--muted)")}
          >
            Sign in
          </Link>
          <Link href="/login" className="land-cta-primary" style={{ fontSize: "0.8125rem", padding: "0.45rem 1.1rem" }}>
            Start Research
          </Link>
        </div>

        {/* Mobile hamburger */}
        <button
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          aria-controls="mobile-menu"
          onClick={() => setOpen(o => !o)}
          style={{
            display: "none",
            background: "none",
            border: "none",
            cursor: "pointer",
            padding: "0.5rem",
            color: "var(--text)",
          }}
          className="nav-hamburger"
        >
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
            {open ? (
              <>
                <line x1="4" y1="4" x2="16" y2="16" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
                <line x1="16" y1="4" x2="4" y2="16" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              </>
            ) : (
              <>
                <line x1="3" y1="6"  x2="17" y2="6"  stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
                <line x1="3" y1="10" x2="17" y2="10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
                <line x1="3" y1="14" x2="17" y2="14" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              </>
            )}
          </svg>
        </button>
      </nav>

      {/* Mobile dropdown */}
      {open && (
        <div
          id="mobile-menu"
          role="navigation"
          aria-label="Mobile navigation"
          style={{
            position: "absolute",
            top: "3.5rem",
            left: 0,
            right: 0,
            background: "rgba(245,243,239,0.97)",
            backdropFilter: "blur(14px)",
            WebkitBackdropFilter: "blur(14px)",
            borderBottom: "1px solid var(--border)",
            padding: "1rem 1.5rem 1.25rem",
            display: "flex",
            flexDirection: "column",
            gap: "0.25rem",
          }}
        >
          {[
            { href: "#workflow",   label: "Workflow" },
            { href: "#features",   label: "Features" },
            { href: "#tutor",      label: "AI Tutor" },
            { href: "/login",      label: "Sign in" },
          ].map(({ href, label }) => (
            <a
              key={href}
              href={href}
              onClick={() => setOpen(false)}
              style={{
                fontSize: "1rem",
                fontWeight: 500,
                color: "var(--text)",
                textDecoration: "none",
                padding: "0.65rem 0.5rem",
                borderBottom: "1px solid var(--border)",
              }}
            >
              {label}
            </a>
          ))}
          <Link
            href="/login"
            className="land-cta-primary"
            onClick={() => setOpen(false)}
            style={{ marginTop: "0.75rem", textAlign: "center" }}
          >
            Start Research
          </Link>
        </div>
      )}

      <style>{`
        @media (max-width: 767px) {
          .nav-desktop-links  { display: none !important; }
          .nav-desktop-actions { display: none !important; }
          .nav-hamburger      { display: flex !important; }
        }
      `}</style>
    </header>
  );
}
