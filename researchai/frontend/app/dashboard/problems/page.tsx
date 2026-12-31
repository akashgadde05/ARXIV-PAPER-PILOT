"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { getSession, setSession, type Paper, type ProblemStatement } from "@/lib/session";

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

export default function ProblemsPage() {
  const router = useRouter();
  const [topic, setTopic]       = useState("");
  const [gaps, setGaps]         = useState<string[]>([]);
  const [problems, setProblems] = useState<ProblemStatement[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [loading, setLoading]   = useState(false);
  const [error, setError]       = useState("");
  const [copied, setCopied]     = useState<number | null>(null);
  const [papers, setPapers]     = useState<Paper[]>([]);

  useEffect(() => {
    const s = getSession();
    if (s.gaps?.length) setGaps(s.gaps);
    if (s.topic) setTopic(s.topic);
    if (s.selectedPapers?.length) setPapers(s.selectedPapers);
    if (s.generatedProblems?.length) setProblems(s.generatedProblems);
  }, []);

  async function generate() {
    if (!gaps.length) { setError("No gaps found. Complete Gap Identifier first."); return; }
    if (!topic.trim() || topic.trim().toLowerCase() === "research") {
      setError("Select a specific research domain or topic before generating problem statements.");
      return;
    }
    setLoading(true); setError("");
    setSelected(null);
    setCopied(null);
    try {
      const data = await api.generateProblems(gaps, topic, papers);
      setProblems(data.problems);
      setSession({
        generatedProblems: data.problems,
        problems: data.problems.map(formatProblem),
        draft: "",
      });
    } catch (cause) {
      if (cause instanceof Error) {
        try {
          const detail = JSON.parse(cause.message).detail;
          setError(typeof detail === "string" ? detail : cause.message);
        } catch {
          setError(cause.message || "Problem generation failed. Check the backend connection.");
        }
      } else {
        setError("Problem generation failed. Check the backend connection.");
      }
    } finally {
      setLoading(false);
    }
  }

  function formatProblem(problem: ProblemStatement) {
    return `### Problem Statement: ${problem.title}\n\n${problem.paragraph}\n\n**Research Objective:** ${problem.research_objective}`;
  }

  async function copy(problem: ProblemStatement, i: number) {
    try {
      await navigator.clipboard.writeText(formatProblem(problem));
      setCopied(i);
      setTimeout(() => setCopied(null), 2000);
    } catch {
      setError("Could not copy to clipboard. Check your browser clipboard permissions.");
    }
  }

  function proceed() {
    if (selected !== null) setSession({ problems: [formatProblem(problems[selected])] });
    router.push("/dashboard/draft");
  }

  return (
    <div style={S.page}>
      <style>{`@keyframes dspin { to { transform: rotate(360deg); } }`}</style>

      <div style={{ marginBottom: "2rem" }}>
        <p style={S.eyebrow}>Step 03 of 04</p>
        <h1 style={S.heading}>Problem Generator</h1>
        <p style={S.sub}>Transform identified research gaps into structured, publication-ready problem statements.</p>
      </div>

      {/* Gaps summary */}
      {gaps.length > 0 ? (
        <div style={{ ...S.card, marginBottom: "1.25rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
            <p style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--accent)", margin: 0 }}>
              {gaps.length} research gap{gaps.length !== 1 ? "s" : ""} loaded
            </p>
            <button onClick={() => router.push("/dashboard/gaps")} style={{ ...S.btnGhost, fontSize: "0.75rem", padding: "0.3rem 0.75rem" }}>← Back to gaps</button>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.375rem" }}>
            {gaps.map((g, i) => (
              <div key={i} style={{ display: "flex", gap: "0.625rem", fontSize: "0.8125rem", color: "var(--muted)", paddingTop: i > 0 ? "0.375rem" : 0, borderTop: i > 0 ? "1px solid var(--border)" : "none", lineHeight: 1.5 }}>
                <span style={{ color: "var(--accent)", flexShrink: 0, fontWeight: 600 }}>→</span>
                {g}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div style={{ ...S.card, textAlign: "center", padding: "3rem 1.5rem", marginBottom: "1.25rem" }}>
          <p style={{ fontWeight: 600, color: "var(--text)", marginBottom: "0.375rem" }}>No gaps identified yet</p>
          <p style={{ fontSize: "0.875rem", color: "var(--muted)", marginBottom: "1.25rem" }}>Complete the Gap Identifier step first.</p>
          <button onClick={() => router.push("/dashboard/gaps")} style={S.btnPrimary}>← Gap Identifier</button>
        </div>
      )}

      {error && <p role="alert" style={S.error}>{error}</p>}

      {gaps.length > 0 && !problems.length && (
        <button onClick={generate} disabled={loading} style={{ ...S.btnPrimary, width: "100%", marginBottom: "1.5rem" }}>
          {loading ? <><Spinner /> Generating…</> : "Generate Problem Statements"}
        </button>
      )}

      {/* Problem cards */}
      {problems.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.875rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <p style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--text)", margin: 0 }}>{problems.length} problem statements generated</p>
            <button onClick={generate} disabled={loading} style={{ ...S.btnGhost, fontSize: "0.8125rem", padding: "0.35rem 0.875rem" }}>
              {loading ? "Regenerating…" : "Regenerate"}
            </button>
          </div>

          {problems.map((p, i) => {
            const isSel = selected === i;
            return (
              <div
                key={i}
                onClick={() => setSelected(isSel ? null : i)}
                style={{
                  ...S.card,
                  cursor: "pointer",
                  borderColor: isSel ? "var(--accent)" : "var(--border)",
                  background: isSel ? "var(--accent-dim)" : "var(--surface)",
                  transition: "border-color 0.15s, background 0.15s",
                  display: "flex",
                  gap: "1rem",
                }}
              >
                <div style={{
                  width: "28px", height: "28px", borderRadius: "6px", flexShrink: 0,
                  background: isSel ? "var(--accent)" : "var(--surface2)",
                  border: `1px solid ${isSel ? "var(--accent)" : "var(--border2)"}`,
                  display: "flex", alignItems: "center", justifyContent: "center",
                  fontSize: "0.75rem", fontWeight: 700,
                  color: isSel ? "#fff" : "var(--muted)",
                }}>
                  {p.gap_number ?? i + 1}
                </div>
                <div style={{ flex: 1, minWidth: 0, overflowWrap: "anywhere" }}>
                  <h2 style={{ fontSize: "1rem", fontWeight: 650, color: "var(--text)", lineHeight: 1.45, margin: "0 0 0.75rem" }}>
                    Problem Statement: {p.title}
                  </h2>
                  <p style={{ fontSize: "0.9375rem", color: "var(--text)", lineHeight: 1.7, margin: "0 0 1rem", whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{p.paragraph}</p>
                  <p style={{ fontSize: "0.875rem", color: "var(--text)", lineHeight: 1.65, margin: "0 0 0.875rem", overflowWrap: "anywhere" }}>
                    <strong>Research Objective:</strong> {p.research_objective}
                  </p>
                  <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
                    <button
                      onClick={e => { e.stopPropagation(); void copy(p, i); }}
                      style={{ fontSize: "0.75rem", color: "var(--muted2)", background: "none", border: "none", cursor: "pointer", padding: 0 }}
                    >
                      {copied === i ? "Copied" : "Copy"}
                    </button>
                    {isSel && (
                      <span style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase" as const, color: "var(--accent)", background: "var(--accent-dim)", padding: "0.15rem 0.5rem", borderRadius: "4px" }}>
                        Selected
                      </span>
                    )}
                  </div>
                </div>
              </div>
            );
          })}

          <div style={S.stepBanner}>
            <div>
                <p style={{ fontWeight: 600, fontSize: "0.9375rem", color: "var(--text)", margin: 0 }}>
                {selected !== null ? `Problem ${problems[selected].gap_number ?? selected + 1} selected` : "Select a problem statement"}
              </p>
              <p style={{ fontSize: "0.8125rem", color: "var(--muted)", margin: 0 }}>
                {selected !== null ? "Ready to generate your draft" : "Click a card above to select it"}
              </p>
            </div>
            <button onClick={proceed} disabled={selected === null} style={{ ...S.btnPrimary, opacity: selected === null ? 0.4 : 1 }}>
              Generate Draft →
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
