"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import Nav from "@/components/Nav";
import Footer from "@/components/Footer";

/* ─── shared style helpers ─────────────────────────────────────────────────── */
const C = "var(--container, 1120px)";

function Section({
  id,
  children,
  style,
}: {
  id?: string;
  children: React.ReactNode;
  style?: React.CSSProperties;
}) {
  return (
    <section
      id={id}
      style={{
        padding: "6rem 1.5rem",
        maxWidth: C,
        margin: "0 auto",
        ...style,
      }}
    >
      {children}
    </section>
  );
}

function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <p
      style={{
        fontSize: "0.6875rem",
        fontWeight: 700,
        letterSpacing: "0.12em",
        textTransform: "uppercase",
        color: "var(--accent)",
        marginBottom: "1rem",
      }}
    >
      {children}
    </p>
  );
}

function DisplayHeading({
  children,
  style,
}: {
  children: React.ReactNode;
  style?: React.CSSProperties;
}) {
  return (
    <h2
      style={{
        fontFamily: "Georgia, 'Times New Roman', serif",
        fontSize: "clamp(2rem, 4vw, 3rem)",
        fontWeight: 400,
        letterSpacing: "-0.03em",
        lineHeight: 1.12,
        color: "var(--text)",
        margin: 0,
        ...style,
      }}
    >
      {children}
    </h2>
  );
}

function Body({
  children,
  style,
}: {
  children: React.ReactNode;
  style?: React.CSSProperties;
}) {
  return (
    <p
      style={{
        fontSize: "1.0625rem",
        lineHeight: 1.7,
        color: "var(--muted)",
        maxWidth: "540px",
        margin: "1.25rem 0 0",
        ...style,
      }}
    >
      {children}
    </p>
  );
}

function HRule() {
  return (
    <div
      aria-hidden
      style={{ width: "100%", height: "1px", background: "var(--border)" }}
    />
  );
}

/* ─── demo paper cards ───────────────────────────────────────────────────────*/
const DEMO_PAPERS = [
  {
    id: "2312.01234",
    title: "FedPriv: Differential Privacy in Heterogeneous Federated Learning",
    authors: ["Chen, L.", "Park, J.", "Gupta, R."],
    year: "2024",
    selected: true,
  },
  {
    id: "2310.05678",
    title: "Non-IID Data Challenges in Cross-Device Federated Optimization",
    authors: ["Williams, A.", "Torres, M."],
    year: "2023",
    selected: true,
  },
  {
    id: "2309.09012",
    title: "Privacy-Utility Tradeoffs in Distributed Machine Learning",
    authors: ["Kim, S.", "Ahmed, F.", "Liu, W."],
    year: "2023",
    selected: false,
  },
  {
    id: "2311.03456",
    title: "Advances in Communication-Efficient Federated Learning",
    authors: ["Müller, H.", "Zhao, Q."],
    year: "2024",
    selected: false,
  },
];

const DEMO_GAPS = [
  "Limited exploration of differential privacy mechanisms under non-IID client distributions",
  "No unified benchmark for privacy-utility tradeoffs across heterogeneous device types",
  "Inconsistent evaluation methodology for federated models in healthcare settings",
  "Scalability of existing DP-SGD approaches remains untested beyond 1,000 clients",
];

const DEMO_PROBLEM = `Existing federated learning frameworks fail to simultaneously guarantee differential privacy and handle non-IID data distributions across heterogeneous client devices. Current approaches either sacrifice privacy guarantees to achieve acceptable accuracy under statistical heterogeneity, or apply uniform noise calibration that does not account for divergent local data distributions. This work proposes a principled framework that adaptively calibrates differential privacy budgets to client-specific data characteristics, enabling robust, privacy-preserving federated learning at scale in healthcare and financial domains where data sensitivity and statistical diversity are both high.`;

const DEMO_SECTIONS = [
  { label: "Abstract",          chars: 1632 },
  { label: "Introduction",      chars: 1796 },
  { label: "Literature Review", chars: 2344 },
  { label: "Methodology",       chars: 2525 },
  { label: "Evaluation Plan",   chars: 1736 },
  { label: "Conclusion",        chars: 1570 },
  { label: "Future Work",       chars: 1050 },
];

/* ─── workflow step type ─────────────────────────────────────────────────────*/
type Step = {
  number: string;
  label: string;
  href: string;
  headline: string;
  body: string;
};

const STEPS: Step[] = [
  {
    number: "01",
    label: "Paper Finder",
    href: "/dashboard/finder",
    headline: "Search arXiv for relevant literature.",
    body: "Enter a research topic or keyword to query arXiv's open-access database in real time. Select the papers that match your research direction — they carry forward automatically into the next step.",
  },
  {
    number: "02",
    label: "Gap Identifier",
    href: "/dashboard/gaps",
    headline: "Surface what the literature hasn't answered.",
    body: "ResearchAI analyses your selected abstracts using TF-IDF scoring and topic clustering to extract key themes and identify understudied areas. The result is a set of specific, grounded research gaps — not generic suggestions.",
  },
  {
    number: "03",
    label: "Problem Generator",
    href: "/dashboard/problems",
    headline: "Turn gaps into focused research problems.",
    body: "The identified gaps become structured, publication-ready research problem statements. Each problem names the specific gap, explains why existing work is insufficient, and describes what kind of solution is needed.",
  },
  {
    number: "04",
    label: "Draft Generator",
    href: "/dashboard/draft",
    headline: "Generate a structured IEEE paper draft.",
    body: "Turn your research problem into a seven-section proposal draft with an Evaluation Plan—not fabricated Results—then pressure-test your originality against the selected sources.",
  },
];

/* ═══════════════════════════════════════════════════════════════════════════ */
export default function LandingPage() {
  /* Apply light theme */
  useEffect(() => {
    document.body.setAttribute("data-theme", "light");
    document.documentElement.style.background = "#f5f3ef";
    return () => {
      document.body.removeAttribute("data-theme");
      document.documentElement.style.background = "";
    };
  }, []);

  /* Active workflow step for the interactive demo */
  const [activeStep, setActiveStep] = useState(0);

  /* Animate section chars progress bar */
  const [genProgress, setGenProgress] = useState(0);
  const genRef = useRef<number | null>(null);
  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting && genProgress === 0) {
          let step = 0;
          genRef.current = window.setInterval(() => {
            step++;
            setGenProgress(step);
            if (step >= DEMO_SECTIONS.length && genRef.current) {
              clearInterval(genRef.current);
            }
          }, 180);
        }
      },
      { threshold: 0.3 }
    );
    const el = document.getElementById("draft-section");
    if (el) observer.observe(el);
    return () => {
      observer.disconnect();
      if (genRef.current) clearInterval(genRef.current);
    };
  }, [genProgress]);

  return (
    <div data-theme="light" style={{ background: "var(--bg)", minHeight: "100vh" }}>
      <Nav />

      {/* ── HERO ────────────────────────────────────────────────────────────── */}
      <div
        style={{
          paddingTop: "3.5rem" /* nav height offset */,
          background: "var(--bg)",
        }}
      >
        <div
          style={{
            maxWidth: C,
            margin: "0 auto",
            padding: "7rem 1.5rem 5rem",
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: "5rem",
            alignItems: "center",
          }}
          className="hero-grid"
        >
          {/* Left: copy */}
          <div>
            <p
              style={{
                fontSize: "0.75rem",
                fontWeight: 700,
                letterSpacing: "0.12em",
                textTransform: "uppercase",
                color: "var(--accent)",
                marginBottom: "1.5rem",
              }}
            >
              AI-Powered Research Companion
            </p>
            <h1
              style={{
                fontFamily: "Georgia, 'Times New Roman', serif",
                fontSize: "clamp(2.5rem, 5vw, 3.75rem)",
                fontWeight: 400,
                letterSpacing: "-0.04em",
                lineHeight: 1.06,
                color: "var(--text)",
                margin: "0 0 1.75rem",
              }}
            >
              From research idea
              <br />
              to paper draft.
            </h1>
            <p
              style={{
                fontSize: "1.125rem",
                lineHeight: 1.65,
                color: "var(--muted)",
                maxWidth: "460px",
                margin: "0 0 2.5rem",
              }}
            >
              ResearchAI guides you from discovering relevant papers through
              gap analysis, problem formulation, and all the way to a structured
              IEEE paper draft — in one continuous workflow.
            </p>
            <div style={{ display: "flex", gap: "0.875rem", flexWrap: "wrap" }}>
              <Link href="/login" className="land-cta-primary">
                Start Research
              </Link>
              <a href="#workflow" className="land-cta-secondary">
                Explore the workflow
              </a>
            </div>
          </div>

          {/* Right: mini workflow diagram */}
          <div
            aria-label="Workflow preview showing 4 steps: Paper Finder, Gap Identifier, Problem Generator, Draft Generator"
            style={{
              display: "flex",
              flexDirection: "column",
              gap: 0,
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: "12px",
              overflow: "hidden",
            }}
          >
            {STEPS.map((step, i) => (
              <div key={step.number}>
                <button
                  onClick={() => setActiveStep(i)}
                  aria-pressed={activeStep === i}
                  style={{
                    width: "100%",
                    textAlign: "left",
                    padding: "1.125rem 1.5rem",
                    background:
                      activeStep === i ? "var(--accent-dim)" : "transparent",
                    border: "none",
                    borderLeft: `3px solid ${activeStep === i ? "var(--accent)" : "transparent"}`,
                    cursor: "pointer",
                    transition: "background 0.15s, border-color 0.15s",
                    display: "flex",
                    alignItems: "baseline",
                    gap: "1rem",
                  }}
                >
                  <span
                    style={{
                      fontSize: "0.6875rem",
                      fontWeight: 700,
                      letterSpacing: "0.08em",
                      color:
                        activeStep === i ? "var(--accent)" : "var(--muted2)",
                      fontVariantNumeric: "tabular-nums",
                      flexShrink: 0,
                    }}
                  >
                    {step.number}
                  </span>
                  <span
                    style={{
                      fontSize: "0.9375rem",
                      fontWeight: activeStep === i ? 600 : 400,
                      color:
                        activeStep === i ? "var(--text)" : "var(--muted)",
                    }}
                  >
                    {step.label}
                  </span>
                </button>
                {i < STEPS.length - 1 && (
                  <div
                    aria-hidden
                    style={{ height: "1px", background: "var(--border)", marginLeft: "1.5rem" }}
                  />
                )}
              </div>
            ))}
            {/* Step detail */}
            <div
              style={{
                padding: "1.5rem",
                background: "var(--surface2)",
                borderTop: "1px solid var(--border)",
              }}
            >
              <p
                style={{
                  fontSize: "0.9375rem",
                  fontWeight: 600,
                  color: "var(--text)",
                  marginBottom: "0.5rem",
                  lineHeight: 1.4,
                }}
              >
                {STEPS[activeStep].headline}
              </p>
              <p
                style={{
                  fontSize: "0.8125rem",
                  lineHeight: 1.65,
                  color: "var(--muted)",
                }}
              >
                {STEPS[activeStep].body}
              </p>
              <Link
                href={STEPS[activeStep].href}
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "0.35rem",
                  fontSize: "0.8125rem",
                  fontWeight: 600,
                  color: "var(--accent)",
                  textDecoration: "none",
                  marginTop: "0.875rem",
                }}
              >
                Open {STEPS[activeStep].label}
                <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden>
                  <path d="M2.5 6h7M6.5 3l3 3-3 3" stroke="currentColor" strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
              </Link>
            </div>
          </div>
        </div>
      </div>

      <HRule />

      {/* ── WORKFLOW SECTION ─────────────────────────────────────────────────── */}
      <Section id="workflow">
        <div style={{ maxWidth: "640px", marginBottom: "4rem" }}>
          <Eyebrow>The Research Pipeline</Eyebrow>
          <DisplayHeading>One workflow. Every step connected.</DisplayHeading>
          <Body>
            Most research tools handle one part of the process. ResearchAI
            connects paper discovery, gap analysis, problem formulation, and
            draft generation into a single continuous workflow — where the
            output of each step becomes the input of the next.
          </Body>
        </div>

        {/* Vertical step list */}
        <ol
          role="list"
          style={{ listStyle: "none", margin: 0, padding: 0 }}
        >
          {STEPS.map((step, i) => (
            <li
              key={step.number}
              style={{
                display: "grid",
                gridTemplateColumns: "3rem 1fr",
                gap: "0 2rem",
                paddingBottom: i < STEPS.length - 1 ? "3rem" : 0,
                position: "relative",
              }}
            >
              {/* Connector line */}
              {i < STEPS.length - 1 && (
                <div
                  aria-hidden
                  style={{
                    position: "absolute",
                    left: "1.4375rem",
                    top: "3rem",
                    width: "1px",
                    bottom: "0.5rem",
                    background: "var(--border)",
                  }}
                />
              )}
              {/* Step number circle */}
              <div
                aria-hidden
                style={{
                  width: "2.875rem",
                  height: "2.875rem",
                  borderRadius: "50%",
                  border: "1px solid var(--border2)",
                  background: "var(--surface)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  flexShrink: 0,
                  zIndex: 1,
                }}
              >
                <span
                  style={{
                    fontSize: "0.6875rem",
                    fontWeight: 700,
                    letterSpacing: "0.06em",
                    color: "var(--accent)",
                  }}
                >
                  {step.number}
                </span>
              </div>
              {/* Content */}
              <div style={{ paddingTop: "0.5rem" }}>
                <p
                  style={{
                    fontSize: "0.6875rem",
                    fontWeight: 700,
                    letterSpacing: "0.1em",
                    textTransform: "uppercase",
                    color: "var(--accent)",
                    marginBottom: "0.375rem",
                  }}
                >
                  {step.label}
                </p>
                <h3
                  style={{
                    fontFamily: "Georgia, 'Times New Roman', serif",
                    fontSize: "clamp(1.25rem, 2.5vw, 1.625rem)",
                    fontWeight: 400,
                    letterSpacing: "-0.02em",
                    color: "var(--text)",
                    margin: "0 0 0.75rem",
                    lineHeight: 1.25,
                  }}
                >
                  {step.headline}
                </h3>
                <p
                  style={{
                    fontSize: "0.9375rem",
                    lineHeight: 1.65,
                    color: "var(--muted)",
                    maxWidth: "560px",
                    margin: 0,
                  }}
                >
                  {step.body}
                </p>
              </div>
            </li>
          ))}
        </ol>
      </Section>

      <HRule />

      {/* ── PAPER FINDER ─────────────────────────────────────────────────────── */}
      <Section id="features">
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: "5rem",
            alignItems: "start",
          }}
          className="feature-grid"
        >
          {/* Copy */}
          <div>
            <Eyebrow>Step 01 — Paper Finder</Eyebrow>
            <DisplayHeading>Real-time literature discovery from arXiv.</DisplayHeading>
            <Body>
              Search across arXiv's open-access database using research
              keywords or topic phrases. Results include titles, authors,
              publication years, and abstracts. Select the papers that match
              your direction and carry them forward.
            </Body>
            <ul
              role="list"
              style={{
                listStyle: "none",
                margin: "1.75rem 0 0",
                padding: 0,
                display: "flex",
                flexDirection: "column",
                gap: "0.625rem",
              }}
            >
              {[
                "Queries the arXiv Atom API directly",
                "Returns up to 30 papers per search",
                "Full abstract, authors, and publication year",
                "Direct links to arXiv paper pages",
                "Selected papers flow into gap analysis automatically",
              ].map((item) => (
                <li
                  key={item}
                  style={{
                    display: "flex",
                    alignItems: "baseline",
                    gap: "0.625rem",
                    fontSize: "0.9375rem",
                    color: "var(--muted)",
                  }}
                >
                  <span
                    aria-hidden
                    style={{
                      width: "4px",
                      height: "4px",
                      borderRadius: "50%",
                      background: "var(--accent)",
                      flexShrink: 0,
                      position: "relative",
                      top: "-2px",
                    }}
                  />
                  {item}
                </li>
              ))}
            </ul>
          </div>

          {/* Demo: paper list */}
          <div
            aria-label="Demo: paper search results — labeled as demo content"
            style={{
              border: "1px solid var(--border)",
              borderRadius: "10px",
              overflow: "hidden",
              background: "var(--surface)",
            }}
          >
            {/* Search bar */}
            <div
              style={{
                padding: "1rem 1.25rem",
                borderBottom: "1px solid var(--border)",
                background: "var(--surface2)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "0.625rem",
                  background: "var(--surface)",
                  border: "1px solid var(--border2)",
                  borderRadius: "6px",
                  padding: "0.5rem 0.875rem",
                }}
              >
                <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden>
                  <circle cx="6" cy="6" r="4.5" stroke="var(--muted2)" strokeWidth="1.25"/>
                  <path d="M9.5 9.5L12 12" stroke="var(--muted2)" strokeWidth="1.25" strokeLinecap="round"/>
                </svg>
                <span style={{ fontSize: "0.8125rem", color: "var(--muted2)" }}>
                  federated learning differential privacy
                </span>
              </div>
            </div>

            {/* Paper results */}
            <div>
              {DEMO_PAPERS.map((paper, i) => (
                <div
                  key={paper.id}
                  style={{
                    padding: "0.875rem 1.25rem",
                    borderBottom:
                      i < DEMO_PAPERS.length - 1
                        ? "1px solid var(--border)"
                        : "none",
                    background: paper.selected
                      ? "rgba(13,110,92,0.05)"
                      : "transparent",
                    display: "flex",
                    gap: "0.75rem",
                    alignItems: "flex-start",
                  }}
                >
                  {/* Checkbox */}
                  <div
                    aria-hidden
                    style={{
                      width: "16px",
                      height: "16px",
                      borderRadius: "3px",
                      border: paper.selected
                        ? "1.5px solid var(--accent)"
                        : "1.5px solid var(--border2)",
                      background: paper.selected
                        ? "var(--accent)"
                        : "transparent",
                      flexShrink: 0,
                      marginTop: "2px",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                    }}
                  >
                    {paper.selected && (
                      <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
                        <path d="M1.5 4l2 2 3-3" stroke="#fff" strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round"/>
                      </svg>
                    )}
                  </div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <p
                      style={{
                        fontSize: "0.8125rem",
                        fontWeight: 600,
                        color: paper.selected ? "var(--accent)" : "var(--text)",
                        lineHeight: 1.35,
                        margin: "0 0 0.25rem",
                      }}
                    >
                      {paper.title}
                    </p>
                    <p
                      style={{
                        fontSize: "0.75rem",
                        color: "var(--muted2)",
                        margin: 0,
                      }}
                    >
                      {paper.authors.slice(0, 2).join(", ")} · {paper.year}
                    </p>
                  </div>
                </div>
              ))}
            </div>

            {/* Demo label */}
            <div
              style={{
                padding: "0.625rem 1.25rem",
                background: "var(--surface2)",
                borderTop: "1px solid var(--border)",
              }}
            >
              <p
                style={{
                  fontSize: "0.6875rem",
                  color: "var(--muted2)",
                  margin: 0,
                  letterSpacing: "0.06em",
                  textTransform: "uppercase",
                  fontWeight: 600,
                }}
              >
                Demo — simulated arXiv results
              </p>
            </div>
          </div>
        </div>
      </Section>

      <HRule />

      {/* ── GAP IDENTIFIER ───────────────────────────────────────────────────── */}
      <Section>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: "5rem",
            alignItems: "start",
            direction: "rtl",
          }}
          className="feature-grid"
        >
          {/* Demo: gap analysis output (rendered LTR inside) */}
          <div
            aria-label="Demo: gap analysis output — labeled as demo content"
            style={{
              direction: "ltr",
              border: "1px solid var(--border)",
              borderRadius: "10px",
              overflow: "hidden",
              background: "var(--surface)",
            }}
          >
            {/* Header */}
            <div
              style={{
                padding: "1rem 1.25rem",
                borderBottom: "1px solid var(--border)",
                background: "var(--surface2)",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)" }}>
                Gap Analysis
              </span>
              <span
                style={{
                  fontSize: "0.6875rem",
                  padding: "0.2rem 0.6rem",
                  borderRadius: "99px",
                  background: "rgba(13,110,92,0.1)",
                  color: "var(--accent)",
                  fontWeight: 700,
                  letterSpacing: "0.06em",
                  textTransform: "uppercase",
                }}
              >
                4 gaps found
              </span>
            </div>

            {/* Gap items */}
            <div style={{ padding: "0.875rem 1.25rem", display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              {DEMO_GAPS.map((gap, i) => (
                <div
                  key={i}
                  style={{
                    display: "flex",
                    gap: "0.75rem",
                    padding: "0.75rem",
                    background: "var(--surface2)",
                    borderRadius: "6px",
                    border: "1px solid var(--border)",
                  }}
                >
                  <span
                    aria-hidden
                    style={{
                      width: "20px",
                      height: "20px",
                      borderRadius: "50%",
                      background: "rgba(13,110,92,0.1)",
                      border: "1px solid rgba(13,110,92,0.25)",
                      flexShrink: 0,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontSize: "0.625rem",
                      fontWeight: 700,
                      color: "var(--accent)",
                    }}
                  >
                    {i + 1}
                  </span>
                  <p style={{ fontSize: "0.8125rem", color: "var(--muted)", margin: 0, lineHeight: 1.55 }}>
                    {gap}
                  </p>
                </div>
              ))}
            </div>

            {/* Topic clusters */}
            <div
              style={{
                padding: "0.875rem 1.25rem",
                borderTop: "1px solid var(--border)",
                background: "var(--surface2)",
              }}
            >
              <p style={{ fontSize: "0.6875rem", fontWeight: 700, letterSpacing: "0.08em", textTransform: "uppercase", color: "var(--muted2)", margin: "0 0 0.625rem" }}>
                Topic Clusters
              </p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "0.375rem" }}>
                {["privacy", "federated", "non-iid", "differential", "distributed", "heterogeneous", "clients", "noise"].map((w) => (
                  <span
                    key={w}
                    style={{
                      fontSize: "0.75rem",
                      padding: "0.2rem 0.5rem",
                      background: "var(--surface)",
                      border: "1px solid var(--border2)",
                      borderRadius: "4px",
                      color: "var(--muted)",
                    }}
                  >
                    {w}
                  </span>
                ))}
              </div>
            </div>

            {/* Demo label */}
            <div
              style={{
                padding: "0.5rem 1.25rem",
                borderTop: "1px solid var(--border)",
              }}
            >
              <p style={{ fontSize: "0.6875rem", color: "var(--muted2)", margin: 0, letterSpacing: "0.06em", textTransform: "uppercase", fontWeight: 600 }}>
                Demo — simulated analysis output
              </p>
            </div>
          </div>

          {/* Copy */}
          <div style={{ direction: "ltr" }}>
            <Eyebrow>Step 02 — Gap Identifier</Eyebrow>
            <DisplayHeading>What the literature hasn't answered yet.</DisplayHeading>
            <Body>
              ResearchAI analyses your selected paper abstracts to surface
              understudied areas using TF-IDF scoring across the full corpus.
              Topic clustering groups related themes so you can see where the
              field is concentrated — and where it isn't.
            </Body>
            <Body style={{ marginTop: "1rem" }}>
              The gaps are grounded in what the papers actually discuss — not
              generic suggestions. Each identified gap is a specific, arguable
              research opportunity.
            </Body>
          </div>
        </div>
      </Section>

      <HRule />

      {/* ── PROBLEM GENERATOR ────────────────────────────────────────────────── */}
      <Section>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: "5rem",
            alignItems: "start",
          }}
          className="feature-grid"
        >
          {/* Copy */}
          <div>
            <Eyebrow>Step 03 — Problem Generator</Eyebrow>
            <DisplayHeading>From gap to research problem.</DisplayHeading>
            <Body>
              Each identified gap becomes the basis for a structured,
              publication-ready research problem statement. The generator
              produces multiple candidates — each naming the specific gap,
              explaining why existing approaches fall short, and describing
              the research challenge to be solved.
            </Body>
            <Body style={{ marginTop: "1rem" }}>
              Select the statement that best frames your work and carry it
              directly into the Draft Generator.
            </Body>
          </div>

          {/* Demo: problem statement */}
          <div
            aria-label="Demo: generated research problem statement — labeled as demo content"
            style={{
              border: "1px solid var(--border)",
              borderRadius: "10px",
              overflow: "hidden",
              background: "var(--surface)",
            }}
          >
            <div
              style={{
                padding: "1rem 1.25rem",
                background: "var(--surface2)",
                borderBottom: "1px solid var(--border)",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)" }}>
                Generated Problem Statement
              </span>
              <span
                style={{
                  fontSize: "0.6875rem",
                  padding: "0.2rem 0.6rem",
                  borderRadius: "99px",
                  background: "rgba(13,110,92,0.1)",
                  color: "var(--accent)",
                  fontWeight: 700,
                  letterSpacing: "0.06em",
                  textTransform: "uppercase",
                }}
              >
                Selected
              </span>
            </div>

            <div style={{ padding: "1.25rem" }}>
              <p
                style={{
                  fontSize: "0.875rem",
                  lineHeight: 1.7,
                  color: "var(--text)",
                  margin: 0,
                  borderLeft: "3px solid var(--accent)",
                  paddingLeft: "1rem",
                }}
              >
                {DEMO_PROBLEM}
              </p>
            </div>

            <div
              style={{
                padding: "0.875rem 1.25rem",
                borderTop: "1px solid var(--border)",
                background: "var(--surface2)",
                display: "flex",
                gap: "0.625rem",
                alignItems: "center",
              }}
            >
              <span
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "0.25rem",
                  fontSize: "0.75rem",
                  padding: "0.3rem 0.75rem",
                  background: "var(--accent)",
                  color: "#fff",
                  borderRadius: "5px",
                  fontWeight: 600,
                  cursor: "default",
                }}
              >
                Generate Draft →
              </span>
              <span
                style={{
                  fontSize: "0.75rem",
                  padding: "0.3rem 0.75rem",
                  border: "1px solid var(--border2)",
                  borderRadius: "5px",
                  color: "var(--muted)",
                  cursor: "default",
                }}
              >
                Regenerate
              </span>
              <span style={{ marginLeft: "auto", fontSize: "0.6875rem", color: "var(--muted2)", letterSpacing: "0.06em", textTransform: "uppercase", fontWeight: 600 }}>
                Demo
              </span>
            </div>
          </div>
        </div>
      </Section>

      <HRule />

      {/* ── DRAFT GENERATOR ──────────────────────────────────────────────────── */}
      <Section id="draft-section">
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: "5rem",
            alignItems: "start",
            direction: "rtl",
          }}
          className="feature-grid"
        >
          {/* Demo: section generation progress */}
          <div
            aria-label="Demo: paper section generation — labeled as demo content"
            style={{
              direction: "ltr",
              border: "1px solid var(--border)",
              borderRadius: "10px",
              overflow: "hidden",
              background: "var(--surface)",
            }}
          >
            {/* Header */}
            <div
              style={{
                padding: "1rem 1.25rem",
                background: "var(--surface2)",
                borderBottom: "1px solid var(--border)",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)" }}>
                IEEE Paper Draft
              </span>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <span
                  style={{
                    fontSize: "0.6875rem",
                    padding: "0.2rem 0.6rem",
                    borderRadius: "4px",
                    background: "rgba(13,110,92,0.1)",
                    color: "var(--accent)",
                    fontWeight: 700,
                    letterSpacing: "0.04em",
                    textTransform: "uppercase",
                  }}
                >
                  IEEEtran
                </span>
                <span
                  style={{
                    fontSize: "0.6875rem",
                    padding: "0.2rem 0.6rem",
                    borderRadius: "4px",
                    background: "rgba(92,79,168,0.1)",
                    color: "var(--purple)",
                    fontWeight: 700,
                    letterSpacing: "0.04em",
                    textTransform: "uppercase",
                  }}
                >
                  Groq LLM
                </span>
              </div>
            </div>

            {/* Sections with progress bars */}
            <div style={{ padding: "1rem 1.25rem", display: "flex", flexDirection: "column", gap: "0.625rem" }}>
              {DEMO_SECTIONS.map((sec, i) => {
                const visible = i < genProgress;
                const maxChars = Math.max(...DEMO_SECTIONS.map(s => s.chars));
                const pct = (sec.chars / maxChars) * 100;
                return (
                  <div key={sec.label}>
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.3rem" }}>
                      <span
                        style={{
                          fontSize: "0.8125rem",
                          fontWeight: visible ? 500 : 400,
                          color: visible ? "var(--text)" : "var(--muted2)",
                          transition: "color 0.3s",
                        }}
                      >
                        {sec.label}
                      </span>
                      <span
                        style={{
                          fontSize: "0.75rem",
                          color: visible ? "var(--accent)" : "var(--muted2)",
                          fontVariantNumeric: "tabular-nums",
                          transition: "color 0.3s",
                        }}
                      >
                        {visible ? `${sec.chars} chars` : "—"}
                      </span>
                    </div>
                    <div
                      style={{
                        height: "3px",
                        background: "var(--border)",
                        borderRadius: "99px",
                        overflow: "hidden",
                      }}
                    >
                      <div
                        style={{
                          height: "100%",
                          width: visible ? `${pct}%` : "0%",
                          background: "var(--accent)",
                          borderRadius: "99px",
                          transition: "width 0.5s ease",
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Export row */}
            <div
              style={{
                padding: "0.875rem 1.25rem",
                borderTop: "1px solid var(--border)",
                background: "var(--surface2)",
                display: "flex",
                gap: "0.5rem",
                alignItems: "center",
                flexWrap: "wrap",
              }}
            >
              <span
                style={{
                  fontSize: "0.75rem",
                  padding: "0.3rem 0.75rem",
                  background: "var(--accent)",
                  color: "#fff",
                  borderRadius: "5px",
                  fontWeight: 600,
                  cursor: "default",
                }}
              >
                Download PDF
              </span>
              <span
                style={{
                  fontSize: "0.75rem",
                  padding: "0.3rem 0.75rem",
                  border: "1px solid var(--border2)",
                  borderRadius: "5px",
                  color: "var(--muted)",
                  cursor: "default",
                }}
              >
                .tex Source
              </span>
              <span style={{ marginLeft: "auto", fontSize: "0.6875rem", color: "var(--muted2)", letterSpacing: "0.06em", textTransform: "uppercase", fontWeight: 600 }}>
                Demo
              </span>
            </div>
          </div>

          {/* Copy */}
          <div style={{ direction: "ltr" }}>
            <Eyebrow>Step 04 — Draft Generator</Eyebrow>
            <DisplayHeading>A defensible proposal draft, with an originality stress test.</DisplayHeading>
            <Body>
              The research problem becomes a seven-section IEEE-style proposal:
              Abstract, Introduction, Literature Review, Methodology, Evaluation
              Plan, Conclusion, and Future Work. The draft does not invent
              experimental results or claim to certify novelty.
            </Body>
            <Body style={{ marginTop: "1rem" }}>
              The output is valid IEEEtran LaTeX — export the{" "}
              <code
                style={{
                  fontFamily: "var(--font-mono, monospace)",
                  fontSize: "0.875em",
                  background: "var(--surface2)",
                  border: "1px solid var(--border)",
                  padding: "0.1em 0.4em",
                  borderRadius: "3px",
                }}
              >
                .tex
              </code>{" "}
              source directly, or compile to PDF where supported.
            </Body>
            <ul
              role="list"
              style={{
                listStyle: "none",
                margin: "1.75rem 0 0",
                padding: 0,
                display: "flex",
                flexDirection: "column",
                gap: "0.5rem",
              }}
            >
              {[
                "Seven proposal sections, including an Evaluation Plan",
                "Source-by-source originality comparison prompts",
                "Researcher notes saved alongside the draft",
                "No fabricated novelty scores or experimental results",
                "IEEE conference LaTeX structure (IEEEtran)",
                "Export as .tex or compile to PDF",
                "Fallback template if LLM is unavailable",
              ].map((item) => (
                <li
                  key={item}
                  style={{
                    display: "flex",
                    alignItems: "baseline",
                    gap: "0.625rem",
                    fontSize: "0.9375rem",
                    color: "var(--muted)",
                  }}
                >
                  <span
                    aria-hidden
                    style={{
                      width: "4px",
                      height: "4px",
                      borderRadius: "50%",
                      background: "var(--accent)",
                      flexShrink: 0,
                      position: "relative",
                      top: "-2px",
                    }}
                  />
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </Section>

      <HRule />

      {/* ── SUPPORTING TOOLS ─────────────────────────────────────────────────── */}
      <Section id="tutor">
        <div style={{ maxWidth: "640px", marginBottom: "4rem" }}>
          <Eyebrow>Supporting Tools</Eyebrow>
          <DisplayHeading>Every other thing a researcher needs.</DisplayHeading>
          <Body>
            The four-step pipeline is the core, but ResearchAI includes three
            additional tools that support the broader research process.
          </Body>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(3, 1fr)",
            gap: "1.5px",
            background: "var(--border)",
            border: "1px solid var(--border)",
            borderRadius: "10px",
            overflow: "hidden",
          }}
          className="tools-grid"
        >
          {[
            {
              label: "AI Tutor",
              href: "/dashboard/tutor",
              headline: "Research guidance on demand.",
              body: "Ask questions about research methodology, academic writing, citation style, gap analysis, or anything else about your topic. The tutor maintains conversation history across turns.",
              detail: "7 keyword-matched fallback responses · conversational history",
            },
            {
              label: "Citation Manager",
              href: "/dashboard/publish",
              headline: "Four citation formats. One tool.",
              body: "Generate correctly formatted citations for any paper in APA, IEEE, MLA, or BibTeX. A 10-item pre-submission checklist helps prepare the paper before submitting.",
              detail: "APA · IEEE · MLA · BibTeX",
            },
            {
              label: "Session History",
              href: "/dashboard/history",
              headline: "Pick up exactly where you left off.",
              body: "The full pipeline state — topic, selected papers, identified gaps, problem statements, and draft — is preserved in your session. Return anytime without restarting.",
              detail: "Persists across page navigations",
            },
          ].map((tool) => (
            <div
              key={tool.label}
              style={{
                background: "var(--surface)",
                padding: "2rem",
              }}
            >
              <p
                style={{
                  fontSize: "0.6875rem",
                  fontWeight: 700,
                  letterSpacing: "0.1em",
                  textTransform: "uppercase",
                  color: "var(--accent)",
                  marginBottom: "0.75rem",
                }}
              >
                {tool.label}
              </p>
              <h3
                style={{
                  fontFamily: "Georgia, 'Times New Roman', serif",
                  fontSize: "1.25rem",
                  fontWeight: 400,
                  letterSpacing: "-0.02em",
                  color: "var(--text)",
                  margin: "0 0 0.75rem",
                  lineHeight: 1.25,
                }}
              >
                {tool.headline}
              </h3>
              <p
                style={{
                  fontSize: "0.875rem",
                  lineHeight: 1.65,
                  color: "var(--muted)",
                  margin: "0 0 1.25rem",
                }}
              >
                {tool.body}
              </p>
              <p
                style={{
                  fontSize: "0.75rem",
                  color: "var(--muted2)",
                  margin: "0 0 1.25rem",
                  fontFamily: "var(--font-mono, monospace)",
                }}
              >
                {tool.detail}
              </p>
              <Link
                href={tool.href}
                style={{
                  fontSize: "0.8125rem",
                  fontWeight: 600,
                  color: "var(--accent)",
                  textDecoration: "none",
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "0.25rem",
                }}
              >
                Open
                <svg width="11" height="11" viewBox="0 0 12 12" fill="none" aria-hidden>
                  <path d="M2.5 6h7M6.5 3l3 3-3 3" stroke="currentColor" strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
              </Link>
            </div>
          ))}
        </div>
      </Section>

      <HRule />

      {/* ── CTA BAND ──────────────────────────────────────────────────────────── */}
      <section
        style={{
          padding: "7rem 1.5rem",
          background: "var(--surface2)",
          borderTop: "1px solid var(--border)",
          borderBottom: "1px solid var(--border)",
          textAlign: "center",
        }}
      >
        <div style={{ maxWidth: "600px", margin: "0 auto" }}>
          <p
            style={{
              fontSize: "0.75rem",
              fontWeight: 700,
              letterSpacing: "0.12em",
              textTransform: "uppercase",
              color: "var(--accent)",
              marginBottom: "1.25rem",
            }}
          >
            Start your research
          </p>
          <h2
            style={{
              fontFamily: "Georgia, 'Times New Roman', serif",
              fontSize: "clamp(2rem, 4.5vw, 3rem)",
              fontWeight: 400,
              letterSpacing: "-0.035em",
              lineHeight: 1.1,
              color: "var(--text)",
              margin: "0 0 1.5rem",
            }}
          >
            One topic.
            <br />
            One complete research workflow.
          </h2>
          <p
            style={{
              fontSize: "1.0625rem",
              lineHeight: 1.65,
              color: "var(--muted)",
              margin: "0 0 2.5rem",
            }}
          >
            Discover papers, identify gaps, formulate a research problem, and
            generate a structured IEEE draft — all in one session.
          </p>
          <div
            style={{
              display: "flex",
              gap: "0.875rem",
              justifyContent: "center",
              flexWrap: "wrap",
            }}
          >
            <Link href="/login" className="land-cta-primary">
              Start Research
            </Link>
            <Link href="/login" className="land-cta-secondary">
              Sign in
            </Link>
          </div>
        </div>
      </section>

      <Footer />

      {/* Responsive overrides */}
      <style>{`
        .hero-grid {
          grid-template-columns: 1fr 1fr;
        }
        .feature-grid {
          grid-template-columns: 1fr 1fr;
        }
        .tools-grid {
          grid-template-columns: repeat(3, 1fr);
        }
        @media (max-width: 900px) {
          .hero-grid,
          .feature-grid {
            grid-template-columns: 1fr !important;
            direction: ltr !important;
          }
          .feature-grid > * {
            direction: ltr !important;
          }
          .tools-grid {
            grid-template-columns: 1fr !important;
          }
        }
        @media (max-width: 600px) {
          .hero-grid {
            padding: 4rem 0 !important;
          }
        }
      `}</style>
    </div>
  );
}
