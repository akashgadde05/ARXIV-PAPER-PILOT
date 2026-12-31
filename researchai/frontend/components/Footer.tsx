import Link from "next/link";

export default function Footer() {
  const year = new Date().getFullYear();

  return (
    <footer
      role="contentinfo"
      style={{
        borderTop: "1px solid var(--border)",
        background: "var(--surface2)",
        padding: "3rem 1.5rem 2.5rem",
      }}
    >
      <div
        style={{
          maxWidth: "var(--container, 1120px)",
          margin: "0 auto",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
          gap: "2.5rem",
          marginBottom: "2.5rem",
        }}
      >
        {/* Brand */}
        <div>
          <div
            style={{
              fontFamily: "Georgia, 'Times New Roman', serif",
              fontSize: "1.0625rem",
              fontWeight: 700,
              letterSpacing: "-0.02em",
              color: "var(--text)",
              marginBottom: "0.5rem",
            }}
          >
            Research<span style={{ color: "var(--accent)", fontWeight: 400 }}>AI</span>
          </div>
          <p style={{ fontSize: "0.8125rem", color: "var(--muted)", lineHeight: 1.6, maxWidth: "220px" }}>
            AI-powered academic research companion for students and researchers.
          </p>
        </div>

        {/* Workflow */}
        <div>
          <p style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "var(--muted2)", marginBottom: "0.875rem" }}>
            Workflow
          </p>
          <ul role="list" style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {[
              { href: "/dashboard/finder",   label: "Paper Finder" },
              { href: "/dashboard/gaps",     label: "Gap Identifier" },
              { href: "/dashboard/problems", label: "Problem Generator" },
              { href: "/dashboard/draft",    label: "Draft Generator" },
            ].map(({ href, label }) => (
              <li key={href}>
                <Link href={href} style={{ fontSize: "0.875rem", color: "var(--muted)", textDecoration: "none" }}
                  onMouseEnter={e => ((e.currentTarget as HTMLElement).style.color = "var(--text)")}
                  onMouseLeave={e => ((e.currentTarget as HTMLElement).style.color = "var(--muted)")}
                >
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Tools */}
        <div>
          <p style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "var(--muted2)", marginBottom: "0.875rem" }}>
            Tools
          </p>
          <ul role="list" style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {[
              { href: "/dashboard/tutor",    label: "AI Tutor" },
              { href: "/dashboard/publish",  label: "Citation Manager" },
              { href: "/dashboard/history",  label: "Session History" },
            ].map(({ href, label }) => (
              <li key={href}>
                <Link href={href} style={{ fontSize: "0.875rem", color: "var(--muted)", textDecoration: "none" }}
                  onMouseEnter={e => ((e.currentTarget as HTMLElement).style.color = "var(--text)")}
                  onMouseLeave={e => ((e.currentTarget as HTMLElement).style.color = "var(--muted)")}
                >
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Legal */}
        <div>
          <p style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "var(--muted2)", marginBottom: "0.875rem" }}>
            Legal
          </p>
          <ul role="list" style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {[
              { href: "/terms",   label: "Terms of Service" },
              { href: "/privacy", label: "Privacy Policy" },
            ].map(({ href, label }) => (
              <li key={href}>
                <Link href={href} style={{ fontSize: "0.875rem", color: "var(--muted)", textDecoration: "none" }}
                  onMouseEnter={e => ((e.currentTarget as HTMLElement).style.color = "var(--text)")}
                  onMouseLeave={e => ((e.currentTarget as HTMLElement).style.color = "var(--muted)")}
                >
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Bottom bar */}
      <div
        style={{
          maxWidth: "var(--container, 1120px)",
          margin: "0 auto",
          paddingTop: "1.5rem",
          borderTop: "1px solid var(--border)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "0.75rem",
        }}
      >
        <p style={{ fontSize: "0.8125rem", color: "var(--muted2)", margin: 0 }}>
          © {year} ResearchAI. All rights reserved.
        </p>
        <p style={{ fontSize: "0.8125rem", color: "var(--muted2)", margin: 0 }}>
          Powered by{" "}
          <a href="https://arxiv.org" target="_blank" rel="noreferrer"
            style={{ color: "var(--muted)", textDecoration: "none" }}>arXiv</a>
          {" "}and{" "}
          <a href="https://groq.com" target="_blank" rel="noreferrer"
            style={{ color: "var(--muted)", textDecoration: "none" }}>Groq</a>
        </p>
      </div>
    </footer>
  );
}
