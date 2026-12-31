"use client";
import { useEffect } from "react";
import Link from "next/link";
import Footer from "@/components/Footer";

/* ── shared prose helpers ─────────────────────────────────────────────────── */
function H2({ children }: { children: React.ReactNode }) {
  return (
    <h2
      style={{
        fontFamily: "Georgia, 'Times New Roman', serif",
        fontSize: "1.375rem",
        fontWeight: 400,
        letterSpacing: "-0.02em",
        color: "var(--text)",
        margin: "3rem 0 0.875rem",
        lineHeight: 1.25,
      }}
    >
      {children}
    </h2>
  );
}

function P({ children }: { children: React.ReactNode }) {
  return (
    <p
      style={{
        fontSize: "0.9375rem",
        lineHeight: 1.75,
        color: "var(--muted)",
        margin: "0 0 1rem",
      }}
    >
      {children}
    </p>
  );
}

function Li({ children }: { children: React.ReactNode }) {
  return (
    <li
      style={{
        fontSize: "0.9375rem",
        lineHeight: 1.75,
        color: "var(--muted)",
        paddingLeft: "0.25rem",
      }}
    >
      {children}
    </li>
  );
}

function DraftBadge() {
  return (
    <span
      style={{
        display: "inline-block",
        fontSize: "0.625rem",
        fontWeight: 700,
        letterSpacing: "0.1em",
        textTransform: "uppercase",
        background: "rgba(192,57,43,0.08)",
        color: "var(--red)",
        border: "1px solid rgba(192,57,43,0.2)",
        borderRadius: "4px",
        padding: "0.15rem 0.5rem",
        marginLeft: "0.5rem",
        verticalAlign: "middle",
      }}
    >
      Draft for review
    </span>
  );
}

export default function TermsPage() {
  useEffect(() => {
    document.body.setAttribute("data-theme", "light");
    document.documentElement.style.background = "#f5f3ef";
    return () => {
      document.body.removeAttribute("data-theme");
      document.documentElement.style.background = "";
    };
  }, []);

  return (
    <div data-theme="light" style={{ background: "var(--bg)", minHeight: "100vh" }}>
      {/* Minimal header */}
      <header
        style={{
          height: "3.5rem",
          borderBottom: "1px solid var(--border)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0 1.5rem",
          background: "var(--bg)",
          position: "sticky",
          top: 0,
          zIndex: 50,
        }}
      >
        <Link
          href="/"
          style={{ textDecoration: "none", display: "flex", alignItems: "baseline", gap: "0.3rem" }}
          aria-label="ResearchAI home"
        >
          <span style={{ fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "1rem", fontWeight: 700, letterSpacing: "-0.02em", color: "var(--text)" }}>
            Research
          </span>
          <span style={{ fontFamily: "Georgia, 'Times New Roman', serif", fontSize: "1rem", fontWeight: 400, letterSpacing: "-0.02em", color: "var(--accent)" }}>
            AI
          </span>
        </Link>
        <Link href="/privacy" style={{ fontSize: "0.875rem", color: "var(--muted)", textDecoration: "none" }}>
          Privacy Policy →
        </Link>
      </header>

      <main>
        <article
          style={{
            maxWidth: "740px",
            margin: "0 auto",
            padding: "4rem 1.5rem 6rem",
          }}
        >
          {/* Page heading */}
          <div style={{ borderBottom: "1px solid var(--border)", paddingBottom: "2rem", marginBottom: "0.5rem" }}>
            <p
              style={{
                fontSize: "0.6875rem",
                fontWeight: 700,
                letterSpacing: "0.12em",
                textTransform: "uppercase",
                color: "var(--accent)",
                marginBottom: "0.875rem",
              }}
            >
              Legal
            </p>
            <h1
              style={{
                fontFamily: "Georgia, 'Times New Roman', serif",
                fontSize: "clamp(2rem, 4vw, 2.75rem)",
                fontWeight: 400,
                letterSpacing: "-0.035em",
                lineHeight: 1.1,
                color: "var(--text)",
                margin: "0 0 1rem",
              }}
            >
              Terms of Service
            </h1>
            <p style={{ fontSize: "0.875rem", color: "var(--muted2)", margin: 0 }}>
              Last updated: September 2026
            </p>
          </div>

          {/* Draft notice */}
          <div
            role="note"
            style={{
              margin: "2rem 0",
              padding: "1rem 1.25rem",
              background: "rgba(192,57,43,0.06)",
              border: "1px solid rgba(192,57,43,0.2)",
              borderRadius: "8px",
            }}
          >
            <p style={{ fontSize: "0.875rem", color: "var(--red)", margin: 0, lineHeight: 1.65 }}>
              <strong>Draft for review.</strong> These terms have not been reviewed by legal counsel.
              Sections marked <DraftBadge /> contain placeholder language pending finalisation.
              Do not treat this document as a binding legal agreement until it has been reviewed
              and approved.
            </p>
          </div>

          {/* 1 */}
          <H2>1. About ResearchAI</H2>
          <P>
            ResearchAI is an AI-powered academic research companion that helps students and
            researchers discover relevant literature, identify research gaps, formulate research
            problem statements, and generate structured IEEE-format paper drafts. The service
            is provided as a software tool to support the research process and does not
            constitute professional academic, legal, or publishing advice.
          </P>

          {/* 2 */}
          <H2>2. Acceptance of Terms</H2>
          <P>
            By accessing or using ResearchAI, you agree to be bound by these Terms of Service.
            If you do not agree, do not use the service. These terms apply to all users,
            including visitors to the landing page, registered account holders, and anyone
            accessing the research workflow.
          </P>

          {/* 3 */}
          <H2>3. Eligibility</H2>
          <P>
            ResearchAI is intended for use by students, researchers, and educators. You must
            be at least 13 years of age to create an account. If you are under 18, you confirm
            that you have the consent of a parent or legal guardian to use this service.
          </P>

          {/* 4 */}
          <H2>4. Your Account</H2>
          <P>
            Authentication is handled through Supabase using your email address or a supported
            OAuth provider (Google or GitHub). You are responsible for maintaining the
            confidentiality of your credentials and for all activity that occurs under your
            account. Notify us immediately if you believe your account has been compromised.
          </P>

          {/* 5 */}
          <H2>5. Permitted Use</H2>
          <P>You may use ResearchAI to:</P>
          <ul style={{ margin: "0 0 1rem", paddingLeft: "1.5rem", display: "flex", flexDirection: "column", gap: "0.375rem" }}>
            <Li>Search arXiv for published academic papers.</Li>
            <Li>Analyse selected papers to identify potential research gaps.</Li>
            <Li>Generate research problem statements based on identified gaps.</Li>
            <Li>Generate structured paper draft content for use in your own academic work.</Li>
            <Li>Format citations in APA, IEEE, MLA, and BibTeX styles.</Li>
            <Li>Use the AI Tutor for research guidance and methodology questions.</Li>
          </ul>
          <P>
            You may not use ResearchAI to submit AI-generated content as your own original work
            in violation of your institution&apos;s academic integrity policies. You are solely
            responsible for reviewing, editing, and verifying any content generated by
            ResearchAI before using it in any academic submission.
          </P>

          {/* 6 */}
          <H2>6. Content and Intellectual Property</H2>
          <P>
            Paper metadata and abstracts displayed in ResearchAI are retrieved from the arXiv
            API under arXiv&apos;s terms of use. ResearchAI does not host or reproduce full
            paper text. All rights to original research papers remain with their respective
            authors and publishers.
          </P>
          <P>
            Content generated by ResearchAI (including problem statements, paper sections, and
            citations) is produced using AI models operated via the Groq API. You retain
            ownership of any original input you provide. Generated output is provided for
            reference and should be treated as a draft starting point, not a finished work.
          </P>

          {/* 7 */}
          <H2>7. Limitations of the Service</H2>
          <P>
            ResearchAI is a research support tool. It does not guarantee the accuracy,
            completeness, or originality of any generated content. AI-generated text may
            contain errors, unsupported claims, or hallucinated references. You are responsible
            for verifying all content before use.
          </P>
          <P>
            arXiv search results depend on the availability and accuracy of the arXiv API.
            ResearchAI has no control over arXiv&apos;s content or availability. LLM-powered
            features depend on the Groq API; if the API is unavailable, the service falls back
            to template-based generation, which will be clearly indicated.
          </P>

          {/* 8 */}
          <H2>8. Academic Integrity <DraftBadge /></H2>
          <P>
            ResearchAI is designed to assist your research process, not to replace it.
            Using AI-generated content without disclosure may violate your institution&apos;s
            academic integrity policies. It is your responsibility to understand and comply
            with your institution&apos;s rules regarding AI-assisted work.
          </P>

          {/* 9 */}
          <H2>9. Disclaimer of Warranties <DraftBadge /></H2>
          <P>
            ResearchAI is provided &quot;as is&quot; and &quot;as available&quot; without warranties of any kind,
            express or implied. We do not warrant that the service will be uninterrupted,
            error-free, or that generated content will be accurate or fit for any particular
            academic purpose.
          </P>

          {/* 10 */}
          <H2>10. Limitation of Liability <DraftBadge /></H2>
          <P>
            To the fullest extent permitted by applicable law, ResearchAI and its operators
            shall not be liable for any indirect, incidental, special, or consequential
            damages arising from your use of, or inability to use, the service — including
            any consequences arising from the use of AI-generated content in academic work.
          </P>

          {/* 11 */}
          <H2>11. Changes to These Terms</H2>
          <P>
            We may update these Terms of Service as the product evolves. We will indicate the
            date of the most recent update at the top of this page. Continued use of
            ResearchAI after changes are posted constitutes acceptance of the revised terms.
          </P>

          {/* 12 */}
          <H2>12. Contact</H2>
          <P>
            If you have questions about these terms, please use the ResearchAI application to
            contact us. Contact details will be added here when the product is commercially
            available.
          </P>

          {/* Footer nav */}
          <div
            style={{
              marginTop: "4rem",
              paddingTop: "2rem",
              borderTop: "1px solid var(--border)",
              display: "flex",
              gap: "1.5rem",
              flexWrap: "wrap",
            }}
          >
            <Link href="/" style={{ fontSize: "0.875rem", color: "var(--muted)", textDecoration: "none" }}>
              ← Home
            </Link>
            <Link href="/privacy" style={{ fontSize: "0.875rem", color: "var(--accent)", textDecoration: "none" }}>
              Privacy Policy →
            </Link>
          </div>
        </article>
      </main>

      <Footer />
    </div>
  );
}
