"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { setSession, type Paper } from "@/lib/session";

/* ── shared dashboard atoms ─────────────────────────────────────────────── */
const S = {
  page: { padding: "2.5rem 2rem", maxWidth: "860px", margin: "0 auto" } as React.CSSProperties,
  eyebrow: { fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "var(--accent)", marginBottom: "0.375rem" } as React.CSSProperties,
  heading: { fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "clamp(1.5rem,3vw,2rem)", fontWeight: 400, letterSpacing: "-0.025em", color: "var(--text)", margin: "0 0 0.5rem", lineHeight: 1.15 } as React.CSSProperties,
  sub: { fontSize: "0.9375rem", color: "var(--muted)", margin: "0 0 2rem", lineHeight: 1.6 } as React.CSSProperties,
  card: { background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "1.25rem" } as React.CSSProperties,
  label: { fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)", display: "block", marginBottom: "0.375rem" } as React.CSSProperties,
  input: { width: "100%", padding: "0.6rem 0.875rem", fontSize: "0.9375rem", borderRadius: "6px", border: "1px solid var(--border2)", background: "var(--surface)", color: "var(--text)", outline: "none", fontFamily: "inherit" } as React.CSSProperties,
  btnPrimary: { display: "inline-flex", alignItems: "center", justifyContent: "center", gap: "0.4rem", background: "var(--accent)", color: "#fff", fontSize: "0.875rem", fontWeight: 600, padding: "0.6rem 1.5rem", borderRadius: "6px", border: "none", cursor: "pointer", transition: "background 0.15s", whiteSpace: "nowrap" } as React.CSSProperties,
  btnGhost: { display: "inline-flex", alignItems: "center", justifyContent: "center", gap: "0.4rem", background: "transparent", color: "var(--muted)", fontSize: "0.875rem", fontWeight: 500, padding: "0.6rem 1.25rem", borderRadius: "6px", border: "1px solid var(--border2)", cursor: "pointer", transition: "all 0.15s", whiteSpace: "nowrap" } as React.CSSProperties,
  error: { fontSize: "0.875rem", color: "var(--red)", padding: "0.75rem 1rem", background: "rgba(192,57,43,0.07)", border: "1px solid rgba(192,57,43,0.18)", borderRadius: "6px", margin: "0 0 1rem" } as React.CSSProperties,
  stepBanner: { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "1rem", padding: "1rem 1.25rem", background: "var(--accent-dim)", border: "1px solid var(--accent-glow)", borderRadius: "8px", flexWrap: "wrap" as const },
};

function Spinner() {
  return (
    <span style={{ width: "14px", height: "14px", borderRadius: "50%", border: "2px solid rgba(255,255,255,0.4)", borderTopColor: "#fff", animation: "dspin 0.7s linear infinite", display: "inline-block" }} />
  );
}

export default function FinderPage() {
  const router = useRouter();
  const [query, setQuery]       = useState("");
  const [max, setMax]           = useState(10);
  const [papers, setPapers]     = useState<Paper[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [loading, setLoading]   = useState(false);
  const [error, setError]       = useState("");
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  async function search(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true); setError(""); setSelected(new Set());
    try {
      const data = await api.searchPapers(query, max);
      setPapers(data.papers || []);
      setSession({
        topic: query,
        papers: data.papers || [],
        selectedPapers: [],
        gaps: [],
        clusters: [],
        problems: [],
        generatedProblems: [],
        draft: "",
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : "";
      try {
        const payload = JSON.parse(message);
        setError(payload.detail || "Search failed. Please try again.");
      } catch {
        setError(message || "Search failed. Please try again.");
      }
    }
    setLoading(false);
  }

  function toggle(id: string) {
    setSelected(prev => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n; });
  }
  function toggleExpand(id: string) {
    setExpanded(prev => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n; });
  }
  function proceed() {
    const sel = papers.filter(p => selected.has(p.id));
    setSession({
      selectedPapers: sel,
      gaps: [],
      clusters: [],
      problems: [],
      generatedProblems: [],
      draft: "",
    });
    sessionStorage.removeItem("researchai_gap_signature");
    router.push("/dashboard/gaps");
  }

  return (
    <div style={S.page}>
      <style>{`@keyframes dspin { to { transform: rotate(360deg); } }`}</style>

      {/* Header */}
      <div style={{ marginBottom: "2rem" }}>
        <p style={S.eyebrow}>Step 01 of 04</p>
        <h1 style={S.heading}>Paper Finder</h1>
        <p style={S.sub}>Search arXiv for relevant literature. Select papers to carry into gap analysis.</p>
      </div>

      {/* Search form */}
      <form onSubmit={search} style={{ ...S.card, marginBottom: "1.5rem" }}>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
          <div style={{ flex: 1, minWidth: "200px", position: "relative" }}>
            <label htmlFor="finder-query" style={S.label}>Research topic or keywords</label>
            <input
              id="finder-query"
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="e.g. transformer models for medical imaging"
              style={S.input}
              onFocus={e => { e.currentTarget.style.borderColor = "var(--accent)"; e.currentTarget.style.boxShadow = "0 0 0 3px var(--accent-dim)"; }}
              onBlur={e => { e.currentTarget.style.borderColor = "var(--border2)"; e.currentTarget.style.boxShadow = "none"; }}
            />
          </div>
          <div style={{ minWidth: "120px" }}>
            <label htmlFor="finder-max" style={S.label}>Results</label>
            <select
              id="finder-max"
              value={max}
              onChange={e => setMax(Number(e.target.value))}
              style={{ ...S.input }}
            >
              {[5, 10, 20, 30].map(n => <option key={n} value={n}>{n} papers</option>)}
            </select>
          </div>
          <div style={{ display: "flex", alignItems: "flex-end" }}>
            <button type="submit" disabled={loading} style={S.btnPrimary}>
              {loading ? <><Spinner /> Searching…</> : "Search arXiv"}
            </button>
          </div>
        </div>
      </form>

      {error && <p role="alert" style={S.error}>{error}</p>}

      {/* Selection banner */}
      {selected.size > 0 && (
        <div style={{ ...S.stepBanner, marginBottom: "1.5rem" }}>
          <div>
            <p style={{ fontWeight: 600, fontSize: "0.9375rem", color: "var(--text)", margin: 0 }}>
              {selected.size} paper{selected.size !== 1 ? "s" : ""} selected
            </p>
            <p style={{ fontSize: "0.8125rem", color: "var(--muted)", margin: 0 }}>Ready for gap analysis</p>
          </div>
          <button onClick={proceed} style={S.btnPrimary}>
            Identify Gaps →
          </button>
        </div>
      )}

      {/* Results header */}
      {papers.length > 0 && (
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.875rem" }}>
          <p style={{ fontSize: "0.875rem", color: "var(--muted)", margin: 0 }}>
            {papers.length} papers found
          </p>
          <button
            onClick={() => selected.size === papers.length ? setSelected(new Set()) : setSelected(new Set(papers.map(p => p.id)))}
            style={{ ...S.btnGhost, fontSize: "0.8125rem", padding: "0.35rem 0.875rem" }}
          >
            {selected.size === papers.length ? "Deselect all" : "Select all"}
          </button>
        </div>
      )}

      {/* Paper cards */}
      <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
        {papers.map(p => {
          const isSel = selected.has(p.id);
          const isExp = expanded.has(p.id);
          return (
            <div
              key={p.id}
              onClick={() => toggle(p.id)}
              style={{
                ...S.card,
                cursor: "pointer",
                borderColor: isSel ? "var(--accent)" : "var(--border)",
                background: isSel ? "var(--accent-dim)" : "var(--surface)",
                transition: "border-color 0.15s, background 0.15s",
                display: "flex",
                gap: "0.875rem",
              }}
            >
              {/* Checkbox */}
              <div style={{
                width: "18px", height: "18px", borderRadius: "4px", flexShrink: 0, marginTop: "2px",
                border: isSel ? "1.5px solid var(--accent)" : "1.5px solid var(--border2)",
                background: isSel ? "var(--accent)" : "transparent",
                display: "flex", alignItems: "center", justifyContent: "center",
                transition: "all 0.15s",
              }}>
                {isSel && (
                  <svg width="9" height="9" viewBox="0 0 9 9" fill="none">
                    <path d="M1.5 4.5l2 2 4-4" stroke="#fff" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                )}
              </div>

              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: "flex", gap: "0.75rem", justifyContent: "space-between", marginBottom: "0.375rem" }}>
                  <a
                    href={p.url} target="_blank" rel="noreferrer"
                    onClick={e => e.stopPropagation()}
                    style={{ fontSize: "0.9375rem", fontWeight: 600, color: isSel ? "var(--accent)" : "var(--text)", textDecoration: "none", lineHeight: 1.35 }}
                  >
                    {p.title}
                  </a>
                  <span style={{ fontSize: "0.75rem", color: "var(--muted2)", flexShrink: 0, fontWeight: 500 }}>{p.year}</span>
                </div>
                <p style={{ fontSize: "0.8125rem", color: "var(--muted2)", margin: "0 0 0.375rem" }}>
                  {p.authors?.slice(0, 3).join(", ")}{(p.authors?.length ?? 0) > 3 ? ` +${(p.authors?.length ?? 0) - 3} more` : ""}
                </p>
                <p style={{
                  fontSize: "0.8125rem", color: "var(--muted)", lineHeight: 1.6, margin: "0 0 0.5rem",
                  display: isExp ? "block" : "-webkit-box",
                  WebkitLineClamp: isExp ? undefined : 3,
                  WebkitBoxOrient: "vertical" as const,
                  overflow: isExp ? "visible" : "hidden",
                }}>
                  {p.abstract}
                </p>
                <div style={{ display: "flex", gap: "1rem", alignItems: "center" }}>
                  <button
                    onClick={e => { e.stopPropagation(); toggleExpand(p.id); }}
                    style={{ fontSize: "0.75rem", color: "var(--muted2)", background: "none", border: "none", cursor: "pointer", padding: 0 }}
                  >
                    {isExp ? "Show less" : "Read more"}
                  </button>
                  <a
                    href={p.url} target="_blank" rel="noreferrer"
                    onClick={e => e.stopPropagation()}
                    style={{ fontSize: "0.75rem", color: "var(--accent)", textDecoration: "none" }}
                  >
                    View on arXiv ↗
                  </a>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Empty state */}
      {papers.length === 0 && !loading && (
        <div style={{ ...S.card, textAlign: "center", padding: "4rem 2rem", marginTop: "1rem" }}>
          <p style={{ fontSize: "0.9375rem", fontWeight: 600, color: "var(--text)", marginBottom: "0.375rem" }}>Start your literature search</p>
          <p style={{ fontSize: "0.875rem", color: "var(--muted)", margin: 0 }}>
            Try topics like <em style={{ color: "var(--accent)" }}>federated learning privacy</em> or <em style={{ color: "var(--accent)" }}>transformer medical imaging</em>
          </p>
        </div>
      )}
    </div>
  );
}
