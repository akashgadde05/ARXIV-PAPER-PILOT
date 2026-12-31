import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

/*
  Inter is kept as the body stack — it's used throughout the dashboard.
  The landing page layers the display (serif) font via CSS var(--font-display)
  rather than a Next.js font import, so no new network request is needed
  (Georgia/Times are system fonts on every OS).
*/
const inter = Inter({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
  display: "swap",
  variable: "--inter",
});

export const metadata: Metadata = {
  title: "ResearchAI — AI-Powered Academic Research Companion",
  description:
    "ResearchAI helps students and researchers discover relevant papers, identify research gaps, formulate research problems, and generate structured IEEE paper drafts through one guided workflow.",
  keywords: [
    "academic research",
    "research assistant",
    "paper search",
    "gap analysis",
    "IEEE paper generator",
    "arXiv search",
    "literature review",
    "research problem statement",
    "AI writing assistant",
  ],
  openGraph: {
    title: "ResearchAI — AI-Powered Academic Research Companion",
    description:
      "From research idea to paper draft. Discover papers, identify gaps, formulate problems, and generate structured IEEE drafts.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      {/*
        No data-theme here — the root is neutral.
        Landing page and login set data-theme="light" on their own wrapper.
        Dashboard pages inherit the dark :root tokens (no data-theme needed).
      */}
      <body className={inter.className}>{children}</body>
    </html>
  );
}
