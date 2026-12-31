"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { getSession, setSession, type Paper } from "@/lib/session";

const S = {
  page: { padding: "2.5rem 2rem", maxWidth: "760px", margin: "0 auto" } as React.CSSProperties,
  eyebrow: { fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "var(--accent)", marginBottom: "0.375rem" } as React.CSSProperties,
  heading: { fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "clamp(1.5rem,3vw,2rem)", fontWeight: 400, letterSpacing: "-0.025em", color: "var(--text)", margin: "0 0 0.5rem", lineHeight: 1.15 } as React.CSSProperties,
  sub: { fontSize: "0.9375rem", color: "var(--muted)", margin: "0 0 2rem", lineHeight: 1.6 } as React.CSSProperties,
  card: { background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "1.25rem" } as React.CSSProperties,
  btnPrimary: { display: "inline-flex", alignItems: "center", justifyContent: "center", gap: "0.4rem", background: "var(--accent)", color: "#fff", fontSize: "0.875rem", fontWeight: 600, padding: "0.6rem 1.5rem", borderRadius: "6px", border: "none", cursor: "pointer", whiteSpace: "nowrap" } as React.CSSProperties,
  btnGhost: { display: "inline-flex", alignItems: "center", justifyContent: "center", background: "transparent", color: "var(--muted)", fontSize: "0.875rem", fontWeight: 500, padding: "0.6rem 1.25rem", borderRadius: "6px", border: "1px solid var(--border2)", cursor: "pointer", whiteSpace: "nowrap" } as React.CSSProperties,
  error: { fontSize: "0.875rem", color: "var(--red)", padding: "0.75rem 1rem", background: "rgba(192,57,43,0.07)", border: "1px solid rgba(192,57,43,0.18)", borderRadius: "6px", margin: "0 0 1rem" } as React.CSSProperties,
  stepBanner: { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "1rem", padding: "1rem 1.25rem", background: "var(--accent-dim)", border: "1px solid var(--accent-glow)", borderRadius: "8px", flexWrap: "wrap" as const },
};

function Spinner() {
  return <span style={{ width: "14px", height: "14px", borderRadius: "50%", border: "2px solid rgba(255,255,255,0.4)", borderTopColor: "#fff", animation: "dspin 0.7s linear infinite", display: "inline-block" }} />;
}

export default function GapsPage() {
  const router = useRouter();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [topic, setTopic]   = useState("");
  const [result, setResult] = useState<{ gaps: string[]; clusters: string[][]; source_status?: string[] } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError]     = useState("");

  useEffect(() => {
    const s = getSession();
    if (s.selectedPapers?.length) setPapers(s.selectedPapers);
    if (s.topic) setTopic(s.topic);

    // Never display gaps cached for a previous paper selection.
    const signature = (s.selectedPapers || [])
      .map(p => `${p.id}:${p.title}:${p.abstract?.slice(0, 80)}`)
      .join("|");
    const storedSignature = typeof window !== "undefined" ? sessionStorage.getItem("researchai_gap_signature") : null;
    if (signature && signature === storedSignature && s.gaps?.length) {
      setResult({ gaps: s.gaps, clusters: s.clusters || [] });
    }
  }, [])

  async function analyze() {
    if (!papers.length) { setError("No papers selected. Go back to Paper Finder and select papers first."); return; }
    setLoading(true); setError("");
    try {
      const ids = papers.map(p => p.id);
      const abstracts = papers.map(p => p.abstract).filter(Boolean);
      setResult(null);
      setSession({ gaps: [], clusters: [], problems: [], generatedProblems: [], draft: "" });
      const data = await api.analyzePapers(ids, topic || "research", abstracts, papers);
      setResult(data);
      setSession({ gaps: data.gaps || [], clusters: data.clusters || [] });
      const signature = papers
        .map(p => `${p.id}:${p.title}:${p.abstract?.slice(0, 80)}`)
        .join("|");
      sessionStorage.setItem("researchai_gap_signature", signature);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown error";
      setError(`Analysis failed: ${message}`);
    }
    setLoading(false);
  }

  return (
    <div style={S.page}>
      <style>{`@keyframes dspin { to { transform: rotate(360deg); } }`}</style>

      {/* Header */}
      <div style={{ marginBottom: "2rem" }}>
        <p style={S.eyebrow}>Step 02 of 04</p>
        <h1 style={S.heading}>Gap Identifier</h1>
        <p style={S.sub}>Analyse the limitations and findings reported by your selected papers to surface evidence-based research gaps.</p>
      </div>

      {/* Selected papers */}
      {papers.length > 0 ? (
        <div style={{ ...S.card, marginBottom: "1.25rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.875rem" }}>
            <p style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--accent)", margin: 0 }}>
              {papers.length} paper{papers.length !== 1 ? "s" : ""} loaded
            </p>
            <button onClick={() => router.push("/dashboard/finder")} style={{ ...S.btnGhost, fontSize: "0.75rem", padding: "0.3rem 0.75rem" }}>
              Change selection
            </button>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {papers.map((p, i) => (
              <div key={p.id} style={{ display: "flex", gap: "0.75rem", alignItems: "baseline", paddingTop: i > 0 ? "0.5rem" : 0, borderTop: i > 0 ? "1px solid var(--border)" : "none" }}>
                <span style={{ fontSize: "0.75rem", fontWeight: 700, color: "var(--muted2)", flexShrink: 0, width: "18px" }}>{i + 1}</span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <p style={{ fontSize: "0.875rem", fontWeight: 500, color: "var(--text)", margin: "0 0 0.125rem", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{p.title}</p>
                  <p style={{ fontSize: "0.75rem", color: "var(--muted2)", margin: 0 }}>{p.authors?.slice(0, 2).join(", ")} · {p.year}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div style={{ ...S.card, textAlign: "center", padding: "3rem 1.5rem", marginBottom: "1.25rem" }}>
          <p style={{ fontWeight: 600, color: "var(--text)", marginBottom: "0.375rem" }}>No papers selected</p>
          <p style={{ fontSize: "0.875rem", color: "var(--muted)", marginBottom: "1.25rem" }}>Go back to Paper Finder and select papers first.</p>
          <button onClick={() => router.push("/dashboard/finder")} style={S.btnPrimary}>← Paper Finder</button>
        </div>
      )}

      {/* Optional topic override */}
      {papers.length > 0 && (
        <div style={{ ...S.card, marginBottom: "1.25rem" }}>
          <label htmlFor="gaps-topic" style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)", display: "block", marginBottom: "0.375rem" }}>
            Research topic <span style={{ fontWeight: 400, color: "var(--muted)" }}>(optional — auto-detected from papers)</span>
          </label>
          <input
            id="gaps-topic"
            value={topic}
            onChange={e => setTopic(e.target.value)}
            placeholder="Leave blank to auto-detect from paper content…"
            style={{ width: "100%", padding: "0.6rem 0.875rem", fontSize: "0.9375rem", borderRadius: "6px", border: "1px solid var(--border2)", background: "var(--surface)", color: "var(--text)", outline: "none", fontFamily: "inherit" }}
            onFocus={e => { e.currentTarget.style.borderColor = "var(--accent)"; e.currentTarget.style.boxShadow = "0 0 0 3px var(--accent-dim)"; }}
            onBlur={e => { e.currentTarget.style.borderColor = "var(--border2)"; e.currentTarget.style.boxShadow = "none"; }}
          />
        </div>
      )}

      {error && <p role="alert" style={S.error}>{error}</p>}

      {papers.length > 0 && !result && (
        <button onClick={analyze} disabled={loading} style={{ ...S.btnPrimary, width: "100%", marginBottom: "1.5rem" }}>
          {loading ? <><Spinner /> Analysing {papers.length} papers…</> : `Analyse ${papers.length} Papers`}
        </button>
      )}

      {/* Results */}
      {result && (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          {/* Gaps */}
          <div style={S.card}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
              <div>
                <p style={{ fontSize: "0.8125rem", fontWeight: 700, color: "var(--accent)", margin: "0 0 0.125rem", textTransform: "uppercase" as const, letterSpacing: "0.06em" }}>Research Gaps</p>
                <p style={{ fontSize: "0.8125rem", color: "var(--muted)", margin: 0 }}>{result.gaps.length} gaps identified across {papers.length} papers</p>
              </div>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              {result.gaps.map((g, i) => (
                <div key={i} style={{ display: "flex", gap: "0.75rem", padding: "0.75rem", background: "var(--surface2)", border: "1px solid var(--border)", borderRadius: "6px" }}>
                  <span style={{ width: "20px", height: "20px", borderRadius: "50%", background: "var(--accent-dim)", border: "1px solid var(--accent-glow)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: "0.625rem", fontWeight: 700, color: "var(--accent)", flexShrink: 0, marginTop: "1px" }}>{i + 1}</span>
                  <p style={{ fontSize: "0.875rem", color: "var(--text)", lineHeight: 1.6, margin: 0 }}>{g}</p>
                </div>
              ))}
            </div>
          </div>

          {result.source_status && result.source_status.length > 0 && (
            <div style={{ ...S.card, fontSize: "0.8125rem", color: "var(--muted)", lineHeight: 1.6 }}>
              <p style={{ fontWeight: 700, color: "var(--text)", margin: "0 0 0.5rem" }}>Source analysis status</p>
              {result.source_status.map((status, i) => (
                <p key={i} style={{ margin: i === 0 ? 0 : "0.25rem 0 0" }}>{status}</p>
              ))}
            </div>
          )}

          {/* Clusters */}
          {result.clusters?.length > 0 && (
            <div style={S.card}>
              <p style={{ fontSize: "0.8125rem", fontWeight: 700, color: "var(--muted)", margin: "0 0 0.875rem", textTransform: "uppercase" as const, letterSpacing: "0.06em" }}>Topic Clusters</p>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: "0.75rem" }}>
                {result.clusters.map((cluster, i) => (
                  <div key={i} style={{ padding: "0.875rem", background: "var(--surface2)", border: "1px solid var(--border)", borderRadius: "6px" }}>
                    <p style={{ fontSize: "0.6875rem", fontWeight: 700, color: "var(--accent)", textTransform: "uppercase" as const, letterSpacing: "0.08em", margin: "0 0 0.5rem" }}>Cluster {i + 1}</p>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "0.3rem" }}>
                      {cluster.map((w, j) => (
                        <span key={j} style={{ fontSize: "0.75rem", padding: "0.15rem 0.5rem", background: "var(--surface)", border: "1px solid var(--border2)", borderRadius: "4px", color: "var(--muted)" }}>{w}</span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div style={S.stepBanner}>
            <div>
              <p style={{ fontWeight: 600, fontSize: "0.9375rem", color: "var(--text)", margin: 0 }}>Gaps identified</p>
              <p style={{ fontSize: "0.8125rem", color: "var(--muted)", margin: 0 }}>Ready to generate problem statements</p>
            </div>
            <button onClick={() => router.push("/dashboard/problems")} style={S.btnPrimary}>Generate Problems →</button>
          </div>

          <button onClick={analyze} disabled={loading} style={{ ...S.btnGhost, width: "100%" }}>
            {loading ? "Re-analysing…" : "Re-analyse"}
          </button>
        </div>
      )}
    </div>
  );
}
