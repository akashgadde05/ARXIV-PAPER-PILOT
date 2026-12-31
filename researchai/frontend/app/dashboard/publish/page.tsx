"use client";
import { useState } from "react";
import { api } from "@/lib/api";

const STYLES = ["APA", "IEEE", "MLA", "BibTeX"] as const;
type CitStyle = typeof STYLES[number];

const CHECKLIST = [
  "Abstract clearly states the problem and contribution",
  "Introduction motivates the research",
  "Related work covers recent papers (last 5 years)",
  "Methodology is reproducible",
  "Experiments include baselines and ablations",
  "Results are statistically significant",
  "Limitations section included",
  "References formatted consistently",
  "Figures and tables have captions",
  "Spell-check and grammar review done",
];

const S = {
  card: { background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "1.5rem" } as React.CSSProperties,
  label: { fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)", display: "block", marginBottom: "0.375rem" } as React.CSSProperties,
  input: { width: "100%", padding: "0.6rem 0.875rem", fontSize: "0.9375rem", borderRadius: "6px", border: "1px solid var(--border2)", background: "var(--surface)", color: "var(--text)", outline: "none", fontFamily: "inherit", marginBottom: "0.75rem" } as React.CSSProperties,
  btnPrimary: { display: "inline-flex", alignItems: "center", justifyContent: "center", background: "var(--accent)", color: "#fff", fontSize: "0.875rem", fontWeight: 600, padding: "0.6rem 1.5rem", borderRadius: "6px", border: "none", cursor: "pointer", width: "100%" } as React.CSSProperties,
};

function focusStyle(e: React.FocusEvent<HTMLInputElement>) {
  e.currentTarget.style.borderColor = "var(--accent)";
  e.currentTarget.style.boxShadow = "0 0 0 3px var(--accent-dim)";
}
function blurStyle(e: React.FocusEvent<HTMLInputElement>) {
  e.currentTarget.style.borderColor = "var(--border2)";
  e.currentTarget.style.boxShadow = "none";
}

export default function PublishPage() {
  const [paper, setPaper]     = useState({ title: "", authors: "", year: "", journal: "", doi: "" });
  const [style, setStyle]     = useState<CitStyle>("APA");
  const [citation, setCitation] = useState("");
  const [loading, setLoading] = useState(false);
  const [copied, setCopied]   = useState(false);
  const [checks, setChecks]   = useState<Record<number, boolean>>({});

  async function generate(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const data = await api.generateCitation(paper, style);
      setCitation(data.citation || "");
      setCopied(false);
    } catch { setCitation("Citation generation failed. Check backend."); }
    setLoading(false);
  }

  function copyCitation() {
    if (!citation) return;
    navigator.clipboard.writeText(citation);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  const progress = Object.values(checks).filter(Boolean).length;

  return (
    <div style={{ padding: "2.5rem 2rem", maxWidth: "960px", margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: "2rem" }}>
        <p style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase" as const, color: "var(--accent)", marginBottom: "0.375rem" }}>Tool</p>
        <h1 style={{ fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "clamp(1.375rem,2.5vw,1.75rem)", fontWeight: 400, letterSpacing: "-0.025em", color: "var(--text)", margin: "0 0 0.375rem" }}>Citations &amp; Publish</h1>
        <p style={{ fontSize: "0.9375rem", color: "var(--muted)", margin: 0 }}>Generate citations and prepare your paper for submission.</p>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1.5rem" }} className="publish-grid">
        {/* Citation generator */}
        <div style={S.card}>
          <p style={{ fontSize: "0.875rem", fontWeight: 700, color: "var(--text)", margin: "0 0 1.25rem" }}>Citation Generator</p>

          {/* Style selector */}
          <div style={{ display: "flex", gap: "0.375rem", marginBottom: "1.25rem" }}>
            {STYLES.map(s => (
              <button
                key={s}
                type="button"
                onClick={() => setStyle(s)}
                style={{
                  flex: 1,
                  padding: "0.4rem 0",
                  fontSize: "0.8125rem",
                  fontWeight: 600,
                  borderRadius: "5px",
                  border: "1px solid",
                  cursor: "pointer",
                  background: style === s ? "var(--accent)" : "transparent",
                  color: style === s ? "#fff" : "var(--muted)",
                  borderColor: style === s ? "var(--accent)" : "var(--border2)",
                  transition: "all 0.15s",
                }}
              >
                {s}
              </button>
            ))}
          </div>

          <form onSubmit={generate}>
            {(["title", "authors", "year", "journal", "doi"] as const).map(field => (
              <div key={field}>
                <label htmlFor={`pub-${field}`} style={S.label}>
                  {field.charAt(0).toUpperCase() + field.slice(1)}
                </label>
                <input
                  id={`pub-${field}`}
                  placeholder={field === "doi" ? "10.xxxx/xxxxx (optional)" : ""}
                  value={paper[field]}
                  onChange={e => setPaper(p => ({ ...p, [field]: e.target.value }))}
                  style={S.input}
                  onFocus={focusStyle}
                  onBlur={blurStyle}
                />
              </div>
            ))}
            <button type="submit" disabled={loading} style={S.btnPrimary}>
              {loading ? "Generating…" : `Generate ${style} Citation`}
            </button>
          </form>

          {citation && (
            <div style={{ marginTop: "1rem", padding: "0.875rem 1rem", background: "var(--surface2)", border: "1px solid var(--border)", borderRadius: "6px" }}>
              <p style={{ fontSize: "0.875rem", color: "var(--text)", lineHeight: 1.65, margin: "0 0 0.625rem", fontFamily: style === "BibTeX" ? "monospace" : "inherit", whiteSpace: style === "BibTeX" ? "pre-wrap" : "normal" }}>
                {citation}
              </p>
              <button
                onClick={copyCitation}
                style={{ fontSize: "0.75rem", color: "var(--accent)", background: "none", border: "none", cursor: "pointer", padding: 0, fontWeight: 600 }}
              >
                {copied ? "Copied!" : "Copy"}
              </button>
            </div>
          )}
        </div>

        {/* Pre-submission checklist */}
        <div style={S.card}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.875rem" }}>
            <p style={{ fontSize: "0.875rem", fontWeight: 700, color: "var(--text)", margin: 0 }}>Pre-Submission Checklist</p>
            <span style={{ fontSize: "0.8125rem", color: "var(--muted)", fontVariantNumeric: "tabular-nums" }}>{progress}/{CHECKLIST.length}</span>
          </div>

          {/* Progress bar */}
          <div style={{ height: "3px", background: "var(--border)", borderRadius: "99px", marginBottom: "1.25rem", overflow: "hidden" }}>
            <div style={{ height: "100%", width: `${(progress / CHECKLIST.length) * 100}%`, background: "var(--accent)", borderRadius: "99px", transition: "width 0.3s" }} />
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {CHECKLIST.map((item, i) => (
              <label key={i} style={{ display: "flex", alignItems: "flex-start", gap: "0.625rem", cursor: "pointer", fontSize: "0.875rem", lineHeight: 1.5 }}>
                <div
                  onClick={() => setChecks(c => ({ ...c, [i]: !c[i] }))}
                  style={{
                    width: "16px", height: "16px", borderRadius: "4px", flexShrink: 0, marginTop: "1px",
                    border: checks[i] ? "1.5px solid var(--accent)" : "1.5px solid var(--border2)",
                    background: checks[i] ? "var(--accent)" : "transparent",
                    display: "flex", alignItems: "center", justifyContent: "center",
                    cursor: "pointer", transition: "all 0.15s",
                  }}
                >
                  {checks[i] && (
                    <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
                      <path d="M1 4l2 2 4-4" stroke="#fff" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                    </svg>
                  )}
                </div>
                <span style={{ color: checks[i] ? "var(--text)" : "var(--muted)" }}>{item}</span>
              </label>
            ))}
          </div>
        </div>
      </div>

      <style>{`
        @media (max-width: 700px) {
          .publish-grid { grid-template-columns: 1fr !important; }
        }
      `}</style>
    </div>
  );
}
