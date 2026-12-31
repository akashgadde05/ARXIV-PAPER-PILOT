"use client";
import { useState, useRef, useEffect } from "react";
import { api } from "@/lib/api";
import { getSession } from "@/lib/session";

interface Message { role: "user" | "assistant"; content: string; }

const S = {
  btnPrimary: { display: "inline-flex", alignItems: "center", justifyContent: "center", background: "var(--accent)", color: "#fff", fontSize: "0.875rem", fontWeight: 600, padding: "0.6rem 1.25rem", borderRadius: "6px", border: "none", cursor: "pointer" } as React.CSSProperties,
};

export default function TutorPage() {
  const [messages, setMessages] = useState<Message[]>([
    { role: "assistant", content: "Hi — I'm your AI research tutor. Ask me anything about research methodology, paper writing, citation style, gap analysis, or your specific topic." },
  ]);
  const [input, setInput]   = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!input.trim() || loading) return;
    const userMsg: Message = { role: "user", content: input };
    const history = [...messages, userMsg];
    setMessages(history);
    setInput("");
    setLoading(true);
    try {
      const session = getSession();
      let draft: unknown = session.draft;
      if (typeof draft === "string" && draft) {
        try { draft = JSON.parse(draft); } catch { /* keep the stored draft string */ }
      }
      const data = await api.chat(input, messages, {
        topic: session.topic,
        selectedPapers: session.selectedPapers,
        gaps: session.gaps,
        generatedProblems: session.generatedProblems,
        problems: session.problems,
        draft,
      });
      setMessages([...history, { role: "assistant", content: data.response }]);
    } catch {
      setMessages([...history, { role: "assistant", content: "Sorry, I couldn't connect to the backend." }]);
    }
    setLoading(false);
  }

  return (
    <div style={{ padding: "2.5rem 2rem", maxWidth: "720px", margin: "0 auto", display: "flex", flexDirection: "column", height: "calc(100vh - 0px)" }}>
      {/* Header */}
      <div style={{ marginBottom: "1.5rem", flexShrink: 0 }}>
        <p style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase" as const, color: "var(--accent)", marginBottom: "0.25rem" }}>Tool</p>
        <h1 style={{ fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "clamp(1.375rem,2.5vw,1.75rem)", fontWeight: 400, letterSpacing: "-0.025em", color: "var(--text)", margin: "0 0 0.25rem" }}>AI Tutor</h1>
        <p style={{ fontSize: "0.875rem", color: "var(--muted)", margin: 0 }}>Research guidance, methodology, and academic writing assistance.</p>
      </div>

      {/* Message list */}
      <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column", gap: "0.875rem", paddingBottom: "0.5rem", minHeight: 0 }}>
        {messages.map((m, i) => (
          <div key={i} style={{ display: "flex", justifyContent: m.role === "user" ? "flex-end" : "flex-start" }}>
            <div style={{
              maxWidth: "75%",
              padding: "0.75rem 1rem",
              borderRadius: m.role === "user" ? "12px 12px 3px 12px" : "12px 12px 12px 3px",
              background: m.role === "user" ? "var(--accent)" : "var(--surface)",
              color: m.role === "user" ? "#fff" : "var(--text)",
              border: m.role === "assistant" ? "1px solid var(--border)" : "none",
              fontSize: "0.9375rem",
              lineHeight: 1.65,
            }}>
              {m.content}
            </div>
          </div>
        ))}
        {loading && (
          <div style={{ display: "flex", justifyContent: "flex-start" }}>
            <div style={{ padding: "0.75rem 1rem", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "12px 12px 12px 3px", display: "flex", gap: "4px", alignItems: "center" }}>
              {[0, 1, 2].map(i => (
                <span key={i} style={{ width: "6px", height: "6px", borderRadius: "50%", background: "var(--muted2)", animation: `dotpulse 1.2s ease-in-out ${i * 0.2}s infinite` }} />
              ))}
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <form
        onSubmit={send}
        style={{ display: "flex", gap: "0.625rem", paddingTop: "1rem", borderTop: "1px solid var(--border)", flexShrink: 0 }}
      >
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder="Ask your research question…"
          style={{ flex: 1, padding: "0.65rem 0.875rem", fontSize: "0.9375rem", borderRadius: "6px", border: "1px solid var(--border2)", background: "var(--surface)", color: "var(--text)", outline: "none", fontFamily: "inherit" }}
          onFocus={e => { e.currentTarget.style.borderColor = "var(--accent)"; e.currentTarget.style.boxShadow = "0 0 0 3px var(--accent-dim)"; }}
          onBlur={e => { e.currentTarget.style.borderColor = "var(--border2)"; e.currentTarget.style.boxShadow = "none"; }}
          aria-label="Message to AI tutor"
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()} style={{ ...S.btnPrimary, opacity: !input.trim() ? 0.4 : 1 }}>
          Send
        </button>
      </form>

      <style>{`
        @keyframes dotpulse {
          0%, 80%, 100% { opacity: 0.3; transform: scale(0.8); }
          40% { opacity: 1; transform: scale(1); }
        }
      `}</style>
    </div>
  );
}
