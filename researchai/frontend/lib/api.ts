import type { Paper, ProblemStatement } from "@/lib/session";

const base = "/api/proxy";

export async function apiFetch(path: string, options?: RequestInit) {
  const res = await fetch(`${base}/${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export const api = {
  searchPapers: (query: string, max?: number) =>
    apiFetch(`papers/search?query=${encodeURIComponent(query)}&max=${max ?? 10}`),

  analyzePapers: (paperIds: string[], topic: string, abstracts?: string[], papers?: object[]) => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 60_000);
    return apiFetch("gaps/analyze", {
      method: "POST",
      signal: controller.signal,
      body: JSON.stringify({ paper_ids: paperIds, topic, abstracts, papers }),
    }).finally(() => window.clearTimeout(timeout));
  },

  generateProblems: (gaps: string[], topic: string, papers?: object[]) =>
    apiFetch("problems/generate", {
      method: "POST",
      body: JSON.stringify({ gaps, topic, papers }),
    }) as Promise<{ problems: ProblemStatement[] }>,

  chat: (
    message: string,
    history: { role: string; content: string }[],
    context?: object,
  ) =>
    apiFetch("tutor/chat", {
      method: "POST",
      body: JSON.stringify({ message, history, context }),
    }),

  generateDraft: (problemStatement: string, papers: Paper[], author?: string) =>
    apiFetch("draft/generate", {
      method: "POST",
      body: JSON.stringify({ problem_statement: problemStatement, papers, author }),
    }),

  downloadPdf: async (problemStatement: string, papers: Paper[], author?: string) => {
    const res = await fetch("/api/proxy/draft/pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ problem_statement: problemStatement, papers, author }),
    });
    if (!res.ok) throw new Error("PDF generation failed");
    const contentType = res.headers.get("content-type") || "";
    const blob = await res.blob();
    const ext = contentType.includes("pdf") ? "pdf" : "tex";
    return { blob, ext };
  },

  downloadTex: async (problemStatement: string, papers: Paper[], author?: string) => {
    const res = await fetch("/api/proxy/draft/tex", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ problem_statement: problemStatement, papers, author }),
    });
    const blob = await res.blob();
    return blob;
  },

  generateCitation: (paper: Record<string, string>, style: string) =>
    apiFetch("publish/cite", {
      method: "POST",
      body: JSON.stringify({ paper, style }),
    }),

  getHistory: () => apiFetch("history"),
};
