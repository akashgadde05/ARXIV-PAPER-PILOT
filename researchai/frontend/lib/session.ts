// Lightweight cross-page session store using localStorage
export interface Paper {
  id: string;
  title: string;
  authors: string[];
  abstract: string;
  year: string;
  url: string;
  pdf_url?: string;
  source?: string;
}

export interface ProblemStatement {
  gap_number?: number;
  title: string;
  paragraph: string;
  research_objective: string;
}

export interface SessionData {
  topic: string;
  papers: Paper[];
  selectedPapers: Paper[];
  gaps: string[];
  clusters: string[][];
  problems: string[];
  generatedProblems: ProblemStatement[];
  draft: string;
  originalityNotes: Record<string, string>;
}

const KEY = "researchai_session";

export function getSession(): SessionData {
  if (typeof window === "undefined") return empty();
  try {
    return JSON.parse(localStorage.getItem(KEY) || "{}") as SessionData || empty();
  } catch { return empty(); }
}

export function setSession(data: Partial<SessionData>) {
  if (typeof window === "undefined") return;
  const current = getSession();
  localStorage.setItem(KEY, JSON.stringify({ ...current, ...data }));
}

export function clearSession() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(KEY);
}

function empty(): SessionData {
  return {
    topic: "",
    papers: [],
    selectedPapers: [],
    gaps: [],
    clusters: [],
    problems: [],
    generatedProblems: [],
    draft: "",
    originalityNotes: {},
  };
}
