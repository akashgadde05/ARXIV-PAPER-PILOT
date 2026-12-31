"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { getSession, setSession } from "@/lib/session";
import type { Paper } from "@/lib/session";

const S = {
  page: { padding: "2.5rem 2rem", maxWidth: "960px", margin: "0 auto" } as React.CSSProperties,
  eyebrow: { fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "var(--accent)", marginBottom: "0.375rem" } as React.CSSProperties,
  heading: { fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "clamp(1.5rem,3vw,2rem)", fontWeight: 400, letterSpacing: "-0.025em", color: "var(--text)", margin: "0 0 0.5rem", lineHeight: 1.15 } as React.CSSProperties,
  sub: { fontSize: "0.9375rem", color: "var(--muted)", margin: "0 0 2rem", lineHeight: 1.6 } as React.CSSProperties,
  card: { background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "1.25rem" } as React.CSSProperties,
  btnPrimary: { display: "inline-flex", alignItems: "center", justifyContent: "center", gap: "0.4rem", background: "var(--accent)", color: "#fff", fontSize: "0.875rem", fontWeight: 600, padding: "0.6rem 1.5rem", borderRadius: "6px", border: "none", cursor: "pointer", whiteSpace: "nowrap" } as React.CSSProperties,
  btnGhost: { display: "inline-flex", alignItems: "center", justifyContent: "center", background: "transparent", color: "var(--muted)", fontSize: "0.875rem", fontWeight: 500, padding: "0.6rem 1.25rem", borderRadius: "6px", border: "1px solid var(--border2)", cursor: "pointer", whiteSpace: "nowrap" } as React.CSSProperties,
  error: { fontSize: "0.875rem", color: "var(--red)", padding: "0.75rem 1rem", background: "rgba(192,57,43,0.07)", border: "1px solid rgba(192,57,43,0.18)", borderRadius: "6px", margin: "0 0 1rem" } as React.CSSProperties,
  label: { fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)", display: "block", marginBottom: "0.375rem" } as React.CSSProperties,
  input: { width: "100%", padding: "0.6rem 0.875rem", fontSize: "0.9375rem", borderRadius: "6px", border: "1px solid var(--border2)", background: "var(--surface)", color: "var(--text)", outline: "none", fontFamily: "inherit" } as React.CSSProperties,
};

interface DraftResult {
  latex: string; title: string; author: string;
  sections: Record<string, string>; ai_powered: boolean;
  generation_mode?: "ai" | "partial" | "template";
  originality_review?: {
    disclaimer: string;
    source_summary: {
      total: number;
      abstracts_available: number;
      complete_metadata: number;
    };
    sources: Array<{
      id: string;
      title: string;
      year: string | null;
      url: string | null;
      has_abstract: boolean;
      shared_terms: string[];
      comparison_prompt: string;
    }>;
    review_checks: Array<{
      id: string;
      label: string;
      prompt: string;
    }>;
  };
}

function noteKey(kind: "source" | "check", id: string) {
  return `${kind}:${encodeURIComponent(id)}`;
}

function Spinner({ light }: { light?: boolean }) {
  return <span style={{ width: "14px", height: "14px", borderRadius: "50%", border: `2px solid ${light ? "rgba(255,255,255,0.4)" : "var(--border2)"}`, borderTopColor: light ? "#fff" : "var(--accent)", animation: "dspin 0.7s linear infinite", display: "inline-block" }} />;
}

export default function DraftPage() {
  const router = useRouter();
  const [problem, setProblem]       = useState("");
  const [author, setAuthor]         = useState("");
  const [selectedPapers, setSelectedPapers] = useState<Paper[]>([]);
  const [result, setResult]         = useState<DraftResult | null>(null);
  const [loading, setLoading]       = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [texLoading, setTexLoading] = useState(false);
  const [error, setError]           = useState("");
  const [originalityNotes, setOriginalityNotes] = useState<Record<string, string>>({});
  const [tab, setTab]               = useState<"input" | "preview" | "originality" | "latex">("input");

  useEffect(() => {
    const s = getSession();
    if (s.problems?.[0]) setProblem(s.problems[0]);
    if (s.selectedPapers?.length) setSelectedPapers(s.selectedPapers);
    setOriginalityNotes(s.originalityNotes || {});
    if (s.draft) {
      try { setResult(JSON.parse(s.draft)); setTab("preview"); } catch { /* old format */ }
    }
  }, []);

  async function generate() {
    if (!problem.trim()) { setError("Problem statement is required."); return; }
    setLoading(true); setError("");
    try {
      const data = await api.generateDraft(problem, selectedPapers, author || undefined);
      setResult(data);
      setSession({ draft: JSON.stringify(data) });
      setTab("preview");
    } catch { setError("Draft generation failed. Check backend connection."); }
    setLoading(false);
  }

  async function downloadPdf() {
    if (!problem.trim()) return;
    setPdfLoading(true);
    try {
      const { blob, ext } = await api.downloadPdf(problem, selectedPapers, author || undefined);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = `research_paper.${ext}`; a.click();
      URL.revokeObjectURL(url);
      if (ext === "tex") setError("PDF compiler unavailable — downloaded .tex instead. Open with Overleaf.");
    } catch { setError("Download failed."); }
    setPdfLoading(false);
  }

  async function downloadTex() {
    if (!problem.trim()) return;
    setTexLoading(true);
    try {
      const blob = await api.downloadTex(problem, selectedPapers, author || undefined);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = "research_paper.tex"; a.click();
      URL.revokeObjectURL(url);
    } catch { setError("Download failed."); }
    setTexLoading(false);
  }

  function saveOriginalityNote(key: string, value: string) {
    const updated = { ...originalityNotes, [key]: value };
    setOriginalityNotes(updated);
    setSession({ originalityNotes: updated });
  }

  const TABS = [
    { id: "input",   label: "Research Blueprint" },
    { id: "preview", label: "Paper Preview" },
    { id: "originality", label: "Originality Stress Test" },
    { id: "latex",   label: "LaTeX Source" },
  ] as const;

  return (
    <div style={S.page}>
      <style>{`@keyframes dspin { to { transform: rotate(360deg); } }`}</style>

      {/* Header */}
      <div style={{ marginBottom: "1.75rem" }}>
        <p style={S.eyebrow}>Step 04 of 04</p>
        <h1 style={S.heading}>Research Writing Studio</h1>
        <p style={{ ...S.sub, marginBottom: 0, marginTop: "0.5rem" }}>Build a defensible proposal, pressure-test its originality against your sources, and keep your research decisions attached to the draft.</p>
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.5rem" }}>
          <span style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase" as const, padding: "0.2rem 0.6rem", borderRadius: "4px", background: "var(--accent-dim)", color: "var(--accent)", border: "1px solid var(--accent-glow)" }}>IEEE Format</span>
          {result?.generation_mode === "ai" && <span style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase" as const, padding: "0.2rem 0.6rem", borderRadius: "4px", background: "rgba(92,79,168,0.08)", color: "var(--purple)", border: "1px solid rgba(92,79,168,0.2)" }}>Groq LLM</span>}
          {result?.generation_mode === "partial" && <span style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase" as const, padding: "0.2rem 0.6rem", borderRadius: "4px", background: "rgba(251,146,60,0.08)", color: "#c2410c", border: "1px solid rgba(251,146,60,0.25)" }}>Partial AI · scaffold sections</span>}
          {result?.generation_mode === "template" && <span style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase" as const, padding: "0.2rem 0.6rem", borderRadius: "4px", background: "var(--surface2)", color: "var(--muted)", border: "1px solid var(--border2)" }}>Proposal scaffolding</span>}
          {result?.ai_powered && !result.generation_mode && <span style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase" as const, padding: "0.2rem 0.6rem", borderRadius: "4px", background: "rgba(92,79,168,0.08)", color: "var(--purple)", border: "1px solid rgba(92,79,168,0.2)" }}>Groq LLM</span>}
          {result && <span style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase" as const, padding: "0.2rem 0.6rem", borderRadius: "4px", background: "var(--surface2)", color: "var(--muted)", border: "1px solid var(--border2)" }}>Draft ready</span>}
        </div>
      </div>

      {/* Tab bar */}
      <div style={{ display: "flex", gap: "2px", marginBottom: "1.5rem", borderBottom: "1px solid var(--border)" }}>
        {TABS.map(t => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            style={{
              padding: "0.6rem 1.25rem",
              fontSize: "0.875rem",
              fontWeight: tab === t.id ? 600 : 400,
              color: tab === t.id ? "var(--accent)" : "var(--muted)",
              background: "none",
              border: "none",
              borderBottom: `2px solid ${tab === t.id ? "var(--accent)" : "transparent"}`,
              cursor: "pointer",
              marginBottom: "-1px",
              transition: "color 0.15s",
            }}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* ── INPUT TAB ── */}
      {tab === "input" && (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div style={S.card}>
            <label htmlFor="draft-problem" style={S.label}>
              Problem Statement
              {!problem && (
                <button onClick={() => router.push("/dashboard/problems")} style={{ marginLeft: "0.75rem", fontSize: "0.75rem", fontWeight: 400, color: "var(--muted)", background: "none", border: "none", cursor: "pointer", padding: 0 }}>
                  Generate one first ↗
                </button>
              )}
            </label>
            <textarea
              id="draft-problem"
              value={problem}
              onChange={e => setProblem(e.target.value)}
              rows={5}
              placeholder="Your research problem statement (auto-loaded from Step 3)…"
              style={{ ...S.input, resize: "vertical" }}
              onFocus={e => { e.currentTarget.style.borderColor = "var(--accent)"; e.currentTarget.style.boxShadow = "0 0 0 3px var(--accent-dim)"; }}
              onBlur={e => { e.currentTarget.style.borderColor = "var(--border2)"; e.currentTarget.style.boxShadow = "none"; }}
            />
          </div>

          <div style={S.card}>
            <label htmlFor="draft-author" style={S.label}>Author Name <span style={{ fontWeight: 400, color: "var(--muted)" }}>(optional)</span></label>
            <input
              id="draft-author"
              value={author}
              onChange={e => setAuthor(e.target.value)}
              placeholder="e.g. Jane Smith, University of XYZ"
              style={S.input}
              onFocus={e => { e.currentTarget.style.borderColor = "var(--accent)"; e.currentTarget.style.boxShadow = "0 0 0 3px var(--accent-dim)"; }}
              onBlur={e => { e.currentTarget.style.borderColor = "var(--border2)"; e.currentTarget.style.boxShadow = "none"; }}
            />
          </div>

          {selectedPapers.length > 0 && (
            <div style={S.card}>
              <p style={{ ...S.label, marginBottom: "0.75rem" }}>References <span style={{ fontWeight: 400, color: "var(--muted)" }}>({selectedPapers.length} from Paper Finder)</span></p>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.375rem" }}>
                {selectedPapers.map((paper, i) => (
                  <div key={i} style={{ display: "flex", gap: "0.625rem", fontSize: "0.8125rem", color: "var(--muted)", borderTop: i > 0 ? "1px solid var(--border)" : "none", paddingTop: i > 0 ? "0.375rem" : 0 }}>
                    <span style={{ color: "var(--accent)", flexShrink: 0, fontWeight: 600 }}>[{i + 1}]</span>
                    {paper.title}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div style={{ padding: "0.875rem 1rem", background: "rgba(92,79,168,0.06)", border: "1px solid rgba(92,79,168,0.18)", borderRadius: "6px", fontSize: "0.8125rem", color: "var(--purple)", lineHeight: 1.6 }}>
            Set <code style={{ fontFamily: "monospace", background: "var(--surface2)", padding: "0.1em 0.35em", borderRadius: "3px" }}>GROQ_API_KEY</code> in the backend <code style={{ fontFamily: "monospace", background: "var(--surface2)", padding: "0.1em 0.35em", borderRadius: "3px" }}>.env</code> to enable AI-assisted drafting. If generation is unavailable, the app uses clearly marked proposal scaffolding. It never treats generated text as experimental findings.
          </div>

          {error && <p role="alert" style={S.error}>{error}</p>}

          <button onClick={generate} disabled={loading || !problem.trim()} style={{ ...S.btnPrimary, width: "100%", opacity: !problem.trim() ? 0.4 : 1 }}>
            {loading ? <><Spinner light /> Generating proposal draft…</> : "Generate Research Proposal Draft"}
          </button>
        </div>
      )}

      {/* ── PREVIEW TAB ── */}
      {tab === "preview" && (
        result ? (
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1.5rem", flexWrap: "wrap", gap: "0.75rem" }}>
              <div>
                <p style={{ fontWeight: 600, color: "var(--accent)", margin: "0 0 0.25rem", fontSize: "0.9375rem" }}>Research Proposal Draft Ready</p>
                <p style={{ fontSize: "0.8125rem", color: "var(--muted)", margin: 0 }}>{Object.keys(result.sections).length} sections · IEEEtran · Double-column</p>
              </div>
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <button onClick={downloadTex} disabled={texLoading} style={S.btnGhost}>{texLoading ? "…" : "Download .tex"}</button>
                <button onClick={downloadPdf} disabled={pdfLoading} style={S.btnPrimary}>{pdfLoading ? <><Spinner light /> Compiling…</> : "Download PDF"}</button>
              </div>
            </div>

            {error && <p style={{ ...S.error, background: "rgba(251,146,60,0.08)", borderColor: "rgba(251,146,60,0.25)", color: "#c2410c" }}>{error}</p>}

            <p role="note" style={{ ...S.error, color: "var(--muted)", background: "var(--surface2)", borderColor: "var(--border2)" }}>
              Proposal draft only: the Evaluation Plan describes work to perform; no empirical findings are generated. Verify claims and complete source citations before submission.
            </p>

            {/* Paper preview */}
            <div style={{ border: "1px solid var(--border)", borderRadius: "8px", overflow: "hidden", background: "#fff" }}>
              {/* Paper header */}
              <div style={{ padding: "2rem 2.5rem 1.25rem", textAlign: "center", borderBottom: "2px solid #0d6e5c" }}>
                <p style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "#999", marginBottom: "0.75rem" }}>
                  IEEE-Style Research Proposal · ResearchAI Draft
                </p>
                <h2 style={{ fontFamily: "Georgia, serif", fontSize: "1.25rem", fontWeight: 700, color: "#0d6e5c", margin: "0 0 0.625rem", lineHeight: 1.3 }}>
                  {result.title}
                </h2>
                <p style={{ fontSize: "0.875rem", color: "#555", margin: 0 }}>
                  {result.author || author || "ResearchAI"} · ResearchAI Research Companion
                </p>
              </div>

              {/* Two-column body */}
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1.5rem", padding: "1.5rem 2rem", fontSize: "0.8125rem", lineHeight: 1.65, color: "#333", fontFamily: "Georgia, serif" }} className="paper-preview-grid">
                <div>
                  {(["Abstract", "Introduction", "Literature Review", "Methodology"] as const).map((sec, i) =>
                    result.sections[sec] ? (
                      <div key={sec} style={{ marginBottom: "1.25rem" }}>
                        <p style={{ fontWeight: 700, fontSize: "0.8125rem", borderBottom: "1px solid #0d6e5c", paddingBottom: "0.25rem", marginBottom: "0.5rem", color: "#0d6e5c" }}>
                          {i === 0 ? sec : `${["I", "II", "III"][i - 1]}. ${sec}`}
                        </p>
                        <p style={{ margin: 0, fontStyle: sec === "Abstract" ? "italic" : "normal", color: "#444" }}>
                          {result.sections[sec]}
                        </p>
                      </div>
                    ) : null
                  )}
                </div>
                <div>
                  {(["Evaluation Plan", "Conclusion", "Future Work"] as const).map((sec, i) =>
                    result.sections[sec] ? (
                      <div key={sec} style={{ marginBottom: "1.25rem" }}>
                        <p style={{ fontWeight: 700, fontSize: "0.8125rem", borderBottom: "1px solid #0d6e5c", paddingBottom: "0.25rem", marginBottom: "0.5rem", color: "#0d6e5c" }}>
                          {`${["IV", "V", "VI"][i]}. ${sec}`}
                        </p>
                        <p style={{ margin: 0, color: "#444" }}>{result.sections[sec]}</p>
                      </div>
                    ) : null
                  )}
                  <div>
                    <p style={{ fontWeight: 700, fontSize: "0.8125rem", borderBottom: "1px solid #0d6e5c", paddingBottom: "0.25rem", marginBottom: "0.5rem", color: "#0d6e5c" }}>Source Titles — Verify Before Submission</p>
                    {(selectedPapers.length > 0 ? selectedPapers.map(paper => paper.title) : ["No references provided."]).slice(0, 8).map((title, i) => (
                      <p key={i} style={{ fontSize: "0.75rem", color: "#666", margin: "0 0 0.25rem" }}>[{i + 1}] {title}</p>
                    ))}
                  </div>
                </div>
              </div>

              <div style={{ padding: "0.75rem 2rem", borderTop: "1px solid #eee", textAlign: "center", fontSize: "0.75rem", color: "#aaa" }}>
                Generated by ResearchAI · Proposal draft, not a report of completed research
              </div>
            </div>

            <div style={{ marginTop: "1rem", display: "flex", justifyContent: "flex-end" }}>
              <button onClick={() => router.push("/dashboard/publish")} style={S.btnPrimary}>Generate Citations →</button>
            </div>
          </div>
        ) : (
          <div style={{ ...S.card, textAlign: "center", padding: "4rem 2rem" }}>
            <p style={{ fontWeight: 600, color: "var(--text)", marginBottom: "0.375rem" }}>No paper generated yet</p>
            <button onClick={() => setTab("input")} style={{ ...S.btnPrimary, marginTop: "0.75rem" }}>Go to Input →</button>
          </div>
        )
      )}

      {/* ── ORIGINALITY STRESS TEST ── */}
      {tab === "originality" && (
        result?.originality_review ? (
          <div>
            <div style={{ ...S.card, padding: "1.25rem 1.5rem", marginBottom: "1rem", borderColor: "var(--accent-glow)", background: "linear-gradient(120deg, var(--surface), var(--accent-dim))" }}>
              <p style={{ ...S.eyebrow, marginBottom: "0.5rem" }}>Researcher-led originality review</p>
              <p style={{ margin: 0, color: "var(--text)", fontSize: "0.9375rem", lineHeight: 1.7 }}>{result.originality_review.disclaimer}</p>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.35fr) minmax(250px, 0.65fr)", gap: "1rem", alignItems: "start" }} className="draft-review-grid">
              <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                <section style={S.card} aria-labelledby="review-gates-heading">
                  <p id="review-gates-heading" style={{ ...S.label, fontSize: "0.9375rem", marginBottom: "0.25rem" }}>Four gates before you call it a contribution</p>
                  <p style={{ margin: "0 0 0.75rem", color: "var(--muted)", fontSize: "0.75rem", lineHeight: 1.5 }}>Capture your reasoning as you review. Notes are saved in this browser and are not treated as verified evidence.</p>
                  {result.originality_review.review_checks.map((check, index) => {
                    const key = noteKey("check", check.id);
                    return (
                      <div key={check.id} style={{ padding: "0.875rem 0", borderTop: index > 0 ? "1px solid var(--border)" : "none" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", gap: "0.75rem", alignItems: "baseline", marginBottom: "0.25rem" }}>
                          <p style={{ margin: 0, color: "var(--text)", fontSize: "0.875rem", fontWeight: 600 }}>{String(index + 1).padStart(2, "0")} · {check.label}</p>
                          <span style={{ flexShrink: 0, color: originalityNotes[key]?.trim() ? "var(--accent)" : "var(--muted2)", fontSize: "0.6875rem", fontWeight: 700 }}>
                            {originalityNotes[key]?.trim() ? "NOTE CAPTURED" : "OPEN"}
                          </span>
                        </div>
                        <p style={{ margin: "0 0 0.5rem", color: "var(--muted)", fontSize: "0.8125rem", lineHeight: 1.5 }}>{check.prompt}</p>
                        <textarea
                          aria-label={`Researcher notes: ${check.label}`}
                          value={originalityNotes[key] || ""}
                          onChange={event => saveOriginalityNote(key, event.target.value)}
                          rows={2}
                          placeholder="Record your answer and the evidence you still need…"
                          style={{ ...S.input, resize: "vertical", fontSize: "0.8125rem" }}
                        />
                      </div>
                    );
                  })}
                </section>

                <section style={S.card} aria-labelledby="source-comparison-heading">
                  <p id="source-comparison-heading" style={{ ...S.label, fontSize: "0.9375rem", marginBottom: "0.25rem" }}>Closest-work comparison</p>
                  <p style={{ margin: "0 0 0.5rem", color: "var(--muted)", fontSize: "0.75rem", lineHeight: 1.5 }}>Exact shared terms are surfaced to help you prioritize reading—not to infer similarity or novelty.</p>
                  {result.originality_review.sources.length ? result.originality_review.sources.map((source, index) => {
                    const key = noteKey("source", source.id);
                    return (
                      <div key={`${source.id}-${index}`} style={{ padding: "0.875rem 0", borderTop: index > 0 ? "1px solid var(--border)" : "none" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", gap: "0.75rem", alignItems: "flex-start" }}>
                          <p style={{ margin: "0 0 0.25rem", color: "var(--text)", fontSize: "0.8125rem", fontWeight: 600, lineHeight: 1.5 }}>{source.title}{source.year ? ` · ${source.year}` : ""}</p>
                          {source.url && <a href={source.url} target="_blank" rel="noreferrer" style={{ color: "var(--accent)", fontSize: "0.75rem", flexShrink: 0 }}>Open source ↗</a>}
                        </div>
                        <p style={{ margin: "0.25rem 0", color: "var(--muted)", fontSize: "0.75rem", lineHeight: 1.5 }}>{source.comparison_prompt}</p>
                        <p style={{ margin: "0.5rem 0", color: "var(--muted)", fontSize: "0.75rem" }}>
                          {source.has_abstract ? "Abstract supplied" : "No abstract supplied"}
                          {source.shared_terms.length > 0 ? ` · Shared terms: ${source.shared_terms.join(", ")}` : " · No exact shared terms found in the supplied text"}
                        </p>
                        <textarea
                          aria-label={`Your comparison with ${source.title}`}
                          value={originalityNotes[key] || ""}
                          onChange={event => saveOriginalityNote(key, event.target.value)}
                          rows={2}
                          placeholder="How is your proposed work materially different?"
                          style={{ ...S.input, resize: "vertical", fontSize: "0.8125rem" }}
                        />
                      </div>
                    );
                  }) : (
                    <p style={{ margin: "0.75rem 0 0", color: "var(--muted)", fontSize: "0.8125rem", lineHeight: 1.6 }}>
                      No papers are attached to this draft. Add relevant work from Paper Finder, then compare your proposal with the closest sources.
                    </p>
                  )}
                </section>
              </div>

              <aside style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                <section style={S.card} aria-labelledby="evidence-inventory-heading">
                  <p id="evidence-inventory-heading" style={{ ...S.label, marginBottom: "0.75rem" }}>Evidence inventory</p>
                  {[
                    ["Selected sources", result.originality_review.source_summary.total],
                    ["Sources with abstracts", result.originality_review.source_summary.abstracts_available],
                    ["Complete author/year/ID", result.originality_review.source_summary.complete_metadata],
                  ].map(([label, value]) => (
                    <div key={String(label)} style={{ display: "flex", justifyContent: "space-between", gap: "0.75rem", padding: "0.625rem 0", borderTop: "1px solid var(--border)", fontSize: "0.8125rem" }}>
                      <span style={{ color: "var(--muted)" }}>{label}</span>
                      <strong style={{ color: "var(--text)", fontVariantNumeric: "tabular-nums" }}>{value}</strong>
                    </div>
                  ))}
                  <p style={{ margin: "0.75rem 0 0", color: "var(--muted)", fontSize: "0.75rem", lineHeight: 1.6 }}>Counts describe the material supplied to this draft; they do not measure literature quality or coverage.</p>
                </section>
                <section style={S.card}>
                  <p style={{ ...S.label, marginBottom: "0.5rem" }}>What makes this different</p>
                  <p style={{ margin: 0, color: "var(--muted)", fontSize: "0.8125rem", lineHeight: 1.65 }}>Instead of inventing a novelty score, this workspace links your originality argument to specific prior work, keeps your comparison notes beside the draft, and asks how the proposed contribution could be disproved.</p>
                </section>
              </aside>
            </div>
          </div>
        ) : (
          <div style={{ ...S.card, textAlign: "center", padding: "4rem 2rem" }}>
            <p style={{ fontWeight: 600, color: "var(--text)", marginBottom: "0.375rem" }}>Generate a draft to start the originality review</p>
            <p style={{ color: "var(--muted)", fontSize: "0.8125rem" }}>Older saved drafts need to be regenerated to create the evidence inventory.</p>
            <button onClick={() => setTab("input")} style={{ ...S.btnPrimary, marginTop: "0.75rem" }}>Open Research Blueprint →</button>
          </div>
        )
      )}

      {/* ── LATEX TAB ── */}
      {tab === "latex" && (
        result?.latex ? (
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.75rem" }}>
              <div>
                <p style={{ fontWeight: 600, color: "var(--accent)", margin: "0 0 0.125rem", fontSize: "0.9375rem" }}>LaTeX Source</p>
                <p style={{ fontSize: "0.8125rem", color: "var(--muted)", margin: 0 }}>IEEEtran · Ready for Overleaf or pdflatex</p>
              </div>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button onClick={() => navigator.clipboard.writeText(result.latex)} style={{ ...S.btnGhost, fontSize: "0.8125rem" }}>Copy</button>
                <button onClick={downloadTex} disabled={texLoading} style={{ ...S.btnGhost, fontSize: "0.8125rem" }}>{texLoading ? "…" : "Download .tex"}</button>
                <button onClick={downloadPdf} disabled={pdfLoading} style={{ ...S.btnPrimary, fontSize: "0.8125rem" }}>{pdfLoading ? "Compiling…" : "Download PDF"}</button>
              </div>
            </div>

            <div style={{ padding: "0.75rem 1rem", background: "var(--accent-dim)", border: "1px solid var(--accent-glow)", borderRadius: "6px", fontSize: "0.8125rem", color: "var(--accent)", marginBottom: "1rem", lineHeight: 1.6 }}>
              Download the .tex file and upload to <a href="https://overleaf.com" target="_blank" rel="noreferrer" style={{ color: "var(--accent)", fontWeight: 600 }}>overleaf.com</a> for instant online compilation.
            </div>

            <div style={{ ...S.card, padding: "1.25rem" }}>
              <pre style={{ fontSize: "0.8125rem", lineHeight: 1.6, overflow: "auto", maxHeight: "560px", margin: 0, color: "var(--text)", fontFamily: "monospace", whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
                {result.latex}
              </pre>
            </div>
          </div>
        ) : (
          <div style={{ ...S.card, textAlign: "center", padding: "4rem 2rem" }}>
            <p style={{ fontWeight: 600, color: "var(--text)", marginBottom: "0.375rem" }}>Generate a paper first</p>
            <button onClick={() => setTab("input")} style={{ ...S.btnPrimary, marginTop: "0.75rem" }}>Go to Input →</button>
          </div>
        )
      )}

      <style>{`
        @media (max-width: 700px) {
          .paper-preview-grid { grid-template-columns: 1fr !important; }
          .draft-review-grid { grid-template-columns: 1fr !important; }
        }
      `}</style>
    </div>
  );
}
