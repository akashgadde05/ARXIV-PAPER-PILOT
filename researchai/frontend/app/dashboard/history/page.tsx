"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

interface HistoryItem {
  id: string; type: string; topic: string;
  created_at: string; summary: string;
}

const TYPE_LABEL: Record<string, string> = {
  search: "Search", gap: "Gap Analysis", problem: "Problem", draft: "Draft", citation: "Citation",
};

export default function HistoryPage() {
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getHistory()
      .then(data => setHistory(data.history || []))
      .catch(() => setHistory([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div style={{ padding: "2.5rem 2rem", maxWidth: "720px", margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: "2rem" }}>
        <p style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase" as const, color: "var(--accent)", marginBottom: "0.375rem" }}>Tool</p>
        <h1 style={{ fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "clamp(1.375rem,2.5vw,1.75rem)", fontWeight: 400, letterSpacing: "-0.025em", color: "var(--text)", margin: "0 0 0.375rem" }}>Session History</h1>
        <p style={{ fontSize: "0.9375rem", color: "var(--muted)", margin: 0 }}>Your past research workflow steps.</p>
      </div>

      {/* Loading skeleton */}
      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {[1, 2, 3].map(i => (
            <div key={i} style={{ height: "72px", background: "var(--surface2)", borderRadius: "8px", border: "1px solid var(--border)", animation: "shimmer 1.5s ease-in-out infinite" }} />
          ))}
        </div>
      )}

      {/* Empty state */}
      {!loading && history.length === 0 && (
        <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "4rem 2rem", textAlign: "center" }}>
          <p style={{ fontWeight: 600, color: "var(--text)", marginBottom: "0.375rem" }}>No history yet</p>
          <p style={{ fontSize: "0.875rem", color: "var(--muted)", margin: 0 }}>Start by searching for papers in the Paper Finder.</p>
        </div>
      )}

      {/* History list */}
      {!loading && history.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {history.map(item => (
            <div
              key={item.id}
              style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "1rem 1.25rem", display: "flex", gap: "1rem", alignItems: "flex-start" }}
            >
              {/* Type badge */}
              <span style={{
                fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase" as const,
                padding: "0.2rem 0.5rem", borderRadius: "4px",
                background: "var(--accent-dim)", color: "var(--accent)", border: "1px solid var(--accent-glow)",
                flexShrink: 0, marginTop: "1px",
              }}>
                {TYPE_LABEL[item.type] ?? item.type}
              </span>

              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: "0.75rem", marginBottom: "0.25rem" }}>
                  <p style={{ fontSize: "0.9375rem", fontWeight: 600, color: "var(--text)", margin: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {item.topic}
                  </p>
                  <p style={{ fontSize: "0.75rem", color: "var(--muted2)", margin: 0, flexShrink: 0 }}>
                    {new Date(item.created_at).toLocaleDateString()}
                  </p>
                </div>
                <p style={{ fontSize: "0.875rem", color: "var(--muted)", margin: 0, lineHeight: 1.5 }}>
                  {item.summary}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}

      <style>{`
        @keyframes shimmer {
          0%, 100% { opacity: 1; }
          50% { opacity: 0.5; }
        }
      `}</style>
    </div>
  );
}
