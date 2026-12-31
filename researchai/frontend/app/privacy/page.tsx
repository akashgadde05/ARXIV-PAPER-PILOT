"use client";
import { useEffect } from "react";
import Link from "next/link";
import Footer from "@/components/Footer";

/* ── prose helpers (same pattern as terms page) ───────────────────────────── */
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

function DataRow({ label, value }: { label: string; value: string }) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "180px 1fr",
        gap: "0.5rem 1.5rem",
        padding: "0.75rem 0",
        borderBottom: "1px solid var(--border)",
        alignItems: "baseline",
      }}
    >
      <span style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)" }}>
        {label}
      </span>
      <span style={{ fontSize: "0.875rem", color: "var(--muted)", lineHeight: 1.6 }}>
        {value}
      </span>
    </div>
  );
}

export default function PrivacyPage() {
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
        <Link href="/terms" style={{ fontSize: "0.875rem", color: "var(--muted)", textDecoration: "none" }}>
          Terms of Service →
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
              Privacy Policy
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
              <strong>Draft for review.</strong> This policy has not been reviewed by legal
              counsel. Sections marked <DraftBadge /> contain placeholder language pending
              finalisation. Do not treat this document as a finalised privacy notice.
            </p>
          </div>

          {/* Intro */}
          <P>
            This Privacy Policy describes what information ResearchAI collects, how it is
            used, and what choices you have. ResearchAI is designed to collect the minimum
            information necessary to provide the research workflow.
          </P>

          {/* 1 */}
          <H2>1. Information We Collect</H2>
          <P>ResearchAI collects the following categories of information:</P>

          <div style={{ margin: "1.25rem 0 1.5rem", border: "1px solid var(--border)", borderRadius: "8px", overflow: "hidden" }}>
            <DataRow label="Account email" value="Collected via Supabase authentication when you create an account or sign in with email. Required to identify your session." />
            <DataRow label="OAuth identity" value="If you sign in with Google or GitHub, we receive your name and email from that provider. We do not receive your OAuth password." />
            <DataRow label="Research session data" value="Your active research session (topic, selected papers, identified gaps, problem statements, draft content) is stored in your browser's localStorage. It is not transmitted to our servers except when you explicitly trigger a workflow step." />
            <DataRow label="API request content" value="When you search for papers, run gap analysis, generate a problem statement, or generate a draft, the relevant input is sent to our FastAPI backend to process your request." />
            <DataRow label="Session history" value="Completed workflow steps are stored in server-side memory (in-memory store) associated with your user ID. This data does not persist across server restarts in the current implementation." />
            <div style={{ padding: "0.75rem 0", display: "grid", gridTemplateColumns: "180px 1fr", gap: "0.5rem 1.5rem", alignItems: "baseline" }}>
              <span style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)" }}>Usage data</span>
              <span style={{ fontSize: "0.875rem", color: "var(--muted)", lineHeight: 1.6 }}>
                No analytics or tracking scripts are included in the current implementation.
              </span>
            </div>
          </div>

          {/* 2 */}
          <H2>2. How We Use Your Information</H2>
          <P>Information collected by ResearchAI is used only to:</P>
          <ul style={{ margin: "0 0 1rem", paddingLeft: "1.5rem", display: "flex", flexDirection: "column", gap: "0.375rem" }}>
            <Li>Authenticate your identity and maintain your session.</Li>
            <Li>Process your research workflow requests (paper search, gap analysis, problem generation, draft generation, citation formatting, and AI tutor conversations).</Li>
            <Li>Associate your session history with your account.</Li>
            <Li>Forward your research content to the Groq API to generate AI responses.</Li>
          </ul>
          <P>
            We do not use your information for advertising, profiling, or sale to third parties.
          </P>

          {/* 3 */}
          <H2>3. Third-Party Services</H2>
          <P>ResearchAI integrates with the following third-party services:</P>
          <ul style={{ margin: "0 0 1rem", paddingLeft: "1.5rem", display: "flex", flexDirection: "column", gap: "0.625rem" }}>
            <Li>
              <strong style={{ color: "var(--text)", fontWeight: 600 }}>Supabase</strong> — provides authentication and session management. Your email and OAuth identity are stored in Supabase. Supabase&apos;s own privacy policy governs their handling of that data.
            </Li>
            <Li>
              <strong style={{ color: "var(--text)", fontWeight: 600 }}>Groq</strong> — provides the LLM API used for gap analysis, problem generation, paper drafting, and the AI Tutor. Your research inputs (abstracts, problem statements, questions) are transmitted to Groq to generate responses. Groq&apos;s privacy policy governs their handling of that data.
            </Li>
            <Li>
              <strong style={{ color: "var(--text)", fontWeight: 600 }}>arXiv</strong> — paper metadata and abstracts are retrieved from arXiv&apos;s public API. No personal data is sent to arXiv.
            </Li>
          </ul>

          {/* 4 */}
          <H2>4. Data Storage and Retention <DraftBadge /></H2>
          <P>
            Session history is currently stored in server memory and does not persist across
            server restarts. Authentication data is stored and managed by Supabase. Research
            session state (topic, papers, gaps, draft) is stored in your browser&apos;s
            localStorage and remains on your device.
          </P>
          <P>
            Specific data retention periods have not yet been defined for this product.
            This section will be updated when persistent storage is implemented.
          </P>

          {/* 5 */}
          <H2>5. Cookies and Local Storage</H2>
          <P>
            ResearchAI uses browser cookies for Supabase session authentication. These are
            necessary for the service to function and are not used for tracking or advertising.
            Research workflow state is stored in <code style={{ fontFamily: "monospace", fontSize: "0.875em", background: "var(--surface2)", border: "1px solid var(--border)", padding: "0.1em 0.35em", borderRadius: "3px" }}>localStorage</code>{" "}
            on your device. Clearing your browser&apos;s localStorage will remove your saved session data.
          </P>

          {/* 6 */}
          <H2>6. Your Rights <DraftBadge /></H2>
          <P>
            Depending on your jurisdiction, you may have rights to access, correct, or delete
            personal data we hold about you. To delete your account or request data removal,
            contact us using the details below. Specific data-subject request procedures will
            be defined when the product is commercially available.
          </P>

          {/* 7 */}
          <H2>7. Security <DraftBadge /></H2>
          <P>
            Authentication is handled by Supabase, which provides industry-standard security
            for user credentials. Communication between the frontend and backend uses HTTPS
            where deployed. The backend does not store raw paper content or LLM-generated
            output beyond the current server session.
          </P>
          <P>
            No security certification or compliance claim (SOC 2, GDPR, HIPAA, etc.) is made
            for the current implementation. Do not use ResearchAI to process sensitive personal
            or confidential data.
          </P>

          {/* 8 */}
          <H2>8. Children&apos;s Privacy</H2>
          <P>
            ResearchAI is not directed at children under 13. We do not knowingly collect
            personal information from children under 13. If you believe a child under 13 has
            created an account, please contact us for removal.
          </P>

          {/* 9 */}
          <H2>9. Changes to This Policy</H2>
          <P>
            We may update this Privacy Policy as the product evolves. The date at the top of
            this page reflects the most recent update. Material changes will be indicated
            clearly. Continued use of ResearchAI after changes are posted constitutes
            acceptance of the revised policy.
          </P>

          {/* 10 */}
          <H2>10. Contact</H2>
          <P>
            If you have questions about this Privacy Policy or wish to exercise your data
            rights, please use the ResearchAI application to contact us. Contact details
            will be added here when the product is commercially available.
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
            <Link href="/terms" style={{ fontSize: "0.875rem", color: "var(--accent)", textDecoration: "none" }}>
              Terms of Service →
            </Link>
          </div>
        </article>
      </main>

      <Footer />
    </div>
  );
}
