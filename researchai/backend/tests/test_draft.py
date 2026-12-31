"""
Tests for the multi-pass draft generation pipeline.

Each test targets the same contract as before:
  - no fabricated empirical results in any output
  - scaffold fallback when GROQ_API_KEY is absent
  - citation integrity helpers work correctly
  - response shape is complete and correct
  - LaTeX output is well-formed and contains no cite{} commands
  - originality review never claims to certify novelty
"""
import json
import re

from routers import draft as draft_router


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_section_json(overrides: dict | None = None) -> str:
    """Return a valid section JSON response as the LLM would produce it."""
    base = {
        "text": (
            "This proposal will investigate the stated research problem. "
            "The identified gap motivates the following approach. "
            "No empirical results are available at this stage."
        ),
        "confidence": "medium",
    }
    base.update(overrides or {})
    return json.dumps(base)


def _make_frame_json() -> str:
    return json.dumps({
        "gap": "The specific gap is unresolved.",
        "proposed_approach": "This work will develop a new method.",
        "expected_contribution": "A reproducible method addressing the stated gap.",
        "differentiator": "Unlike prior work, this proposal addresses X.",
    })


# ── 1. Scaffold fallback when no API key ──────────────────────────────────────

def test_no_api_key_produces_scaffold_sections(monkeypatch):
    """When GROQ_API_KEY is empty every section must fall back to scaffold."""
    monkeypatch.setattr(draft_router, "GROQ_API_KEY", "")

    result = draft_router._run_draft_pipeline(
        "Study nonlinear aggregation in graph neural networks.",
        [],
        "Researcher",
    )

    assert result["generation_mode"] == "scaffold"
    assert result["ai_powered"] is False
    assert "Evaluation Plan" in result["sections"]
    # Scaffold must not claim experiments were run.
    assert "demonstrate" not in result["sections"]["Evaluation Plan"].lower() or \
           "experiments" not in result["sections"]["Evaluation Plan"].lower()
    # Fabrication check on every section.
    for name, text in result["sections"].items():
        assert not draft_router._FABRICATED_FINDINGS.search(text), \
            f"Scaffold section '{name}' contains a fabricated finding."


# ── 2. Fabricated findings in LLM response are rejected and replaced ──────────

def test_fabricated_findings_replaced_by_scaffold(monkeypatch):
    """If the LLM injects a fabricated result it must be caught and replaced."""
    monkeypatch.setattr(draft_router, "GROQ_API_KEY", "test-key")
    call_count = {"n": 0}

    def fake_groq(messages, max_tokens, temperature=0.35):
        call_count["n"] += 1
        # First call is ContributionFramer — return a valid frame.
        if call_count["n"] == 1:
            resp = type("R", (), {
                "choices": [type("C", (), {
                    "message": type("M", (), {"content": _make_frame_json()})()
                })()]
            })()
            return resp
        # For the Evaluation Plan section inject a fabricated result.
        content = _make_section_json({
            "text": "Experiments demonstrate a 24% improvement over the baseline."
        })
        resp = type("R", (), {
            "choices": [type("C", (), {
                "message": type("M", (), {"content": content})()
            })()]
        })()
        return resp

    monkeypatch.setattr(draft_router, "groq_chat_completion_with_fallback", fake_groq)

    result = draft_router._run_draft_pipeline(
        "Study nonlinear aggregation in graph neural networks.",
        [],
        "Researcher",
    )

    eval_text = result["sections"].get("Evaluation Plan", "")
    assert "24% improvement" not in eval_text
    assert not draft_router._FABRICATED_FINDINGS.search(eval_text), \
        "Fabricated finding survived into Evaluation Plan."


# ── 3. Citation helpers ───────────────────────────────────────────────────────

def test_audit_flags_out_of_range_citation():
    """A bracket citation index beyond the evidence block count must be flagged."""
    blocks = [
        draft_router.EvidenceBlock(
            index=1,
            title="Graph Aggregation Methods",
            year="2024",
            authors=["A. Author"],
            abstract_excerpt="Evidence from the source paper.",
            shared_terms=["graph"],
        )
    ]
    issues = draft_router._audit_section("Prior work established this method [2].", blocks)
    assert any("2" in issue and "does not correspond" in issue for issue in issues)


def test_audit_accepts_valid_in_range_citation():
    """A bracket citation within the evidence block range must not be flagged."""
    blocks = [
        draft_router.EvidenceBlock(
            index=1,
            title="Graph Aggregation Methods",
            year="2024",
            authors=["A. Author"],
            abstract_excerpt="Evidence from the source paper.",
            shared_terms=["graph"],
        )
    ]
    issues = draft_router._audit_section("Supported claim [1].", blocks)
    citation_issues = [i for i in issues if "does not correspond" in i]
    assert citation_issues == []


def test_audit_flags_author_year_citation():
    """Author-year citations must be flagged; only bracket notation is allowed."""
    issues = draft_router._audit_section(
        "As shown by Smith et al. (2023), the method works.",
        [],
    )
    assert any("author-year" in i.lower() or "bracket" in i.lower() for i in issues)


# ── 4. Evidence linker ────────────────────────────────────────────────────────

def test_evidence_linker_ranks_by_term_overlap():
    """Papers with more shared terms with the problem should rank higher."""
    problem = "privacy preserving graph neural network learning"
    papers = [
        draft_router.DraftPaper(
            title="Unrelated Topic",
            abstract="This paper is about image classification with CNNs.",
            year="2023",
        ),
        draft_router.DraftPaper(
            title="Privacy in Graph Learning",
            abstract="This paper studies privacy for graph neural network learning.",
            year="2024",
        ),
    ]
    blocks = draft_router._build_evidence_blocks(problem, papers)
    # The privacy/graph paper should rank first.
    assert blocks[0].title == "Privacy in Graph Learning"


def test_evidence_linker_caps_at_max_blocks():
    """EvidenceLinker must never return more than MAX_EVIDENCE_BLOCKS entries."""
    papers = [
        draft_router.DraftPaper(title=f"Paper {i}", abstract=f"Abstract {i}", year="2024")
        for i in range(20)
    ]
    blocks = draft_router._build_evidence_blocks("test problem", papers)
    assert len(blocks) <= draft_router.MAX_EVIDENCE_BLOCKS


def test_string_paper_included_with_empty_excerpt():
    """String-only papers must appear in evidence blocks with empty abstract_excerpt."""
    blocks = draft_router._build_evidence_blocks("neural network graph", ["Just a title"])
    assert any(b.abstract_excerpt == "" and b.title == "Just a title" for b in blocks)


# ── 5. Contribution framer fallback ──────────────────────────────────────────

def test_contribution_framer_fallback_when_llm_unavailable(monkeypatch):
    """When GROQ_API_KEY is empty ContributionFramer must return a valid fallback frame."""
    monkeypatch.setattr(draft_router, "GROQ_API_KEY", "")
    frame = draft_router._build_contribution_frame("Study graph aggregation.", [])
    assert frame.gap
    assert frame.proposed_approach
    assert frame.expected_contribution
    assert frame.differentiator


# ── 6. LaTeX output ───────────────────────────────────────────────────────────

def test_latex_uses_bibitem_not_cite():
    r"""cite{} must never appear in generated LaTeX — only bibitem{}."""
    paper = draft_router.DraftPaper(
        title="Graph Aggregation Methods",
        authors=["A. Author"],
        abstract="Evidence text.",
        year="2024",
        url="https://arxiv.org/abs/2401.12345",
    )
    results = {
        name: draft_router.SectionResult(
            text=f"Proposal text for {name}.",
            confidence="medium",
            generation_mode="scaffold",
            audit_issues=[],
        )
        for name in draft_router.SECTION_WORD_BUDGETS
    }
    quality = draft_router.DraftQuality(
        overall_mode="scaffold",
        evidence_coverage=0.5,
        sections_ai=0,
        sections_scaffold=len(results),
        total_sections=len(results),
        per_section={n: "medium" for n in results},
    )
    frame = draft_router.ContributionFrame(
        gap="Gap.",
        proposed_approach="Approach.",
        expected_contribution="Contribution.",
        differentiator="Differentiator.",
    )
    latex = draft_router._build_latex("Title", "Author", results, [paper], quality, frame)

    assert r"\cite{" not in latex
    assert r"\bibitem{ref1}" in latex
    assert "A. Author" in latex
    assert "2024" in latex
    assert "No empirical results are included" in latex


def test_latex_missing_papers_shows_verification_notice():
    """When no papers are supplied the LaTeX must include a verification notice."""
    results = {
        name: draft_router.SectionResult(
            text="Placeholder.", confidence="low", generation_mode="scaffold", audit_issues=[]
        )
        for name in draft_router.SECTION_WORD_BUDGETS
    }
    quality = draft_router.DraftQuality(
        overall_mode="scaffold", evidence_coverage=0.0,
        sections_ai=0, sections_scaffold=len(results), total_sections=len(results),
        per_section={n: "low" for n in results},
    )
    frame = draft_router.ContributionFrame(
        gap="g", proposed_approach="p", expected_contribution="e", differentiator="d"
    )
    latex = draft_router._build_latex("T", "A", results, [], quality, frame)
    assert "No source papers were supplied" in latex


# ── 7. Originality review ─────────────────────────────────────────────────────

def test_originality_review_never_certifies_novelty():
    """The disclaimer must explicitly say novelty cannot be certified."""
    frame = draft_router.ContributionFrame(
        gap="g", proposed_approach="p", expected_contribution="e", differentiator="d"
    )
    review = draft_router._build_originality_review(
        "Study privacy-preserving graph learning.", [], frame
    )
    assert "cannot certify" in review["disclaimer"]
    assert "novelty_score" not in review


def test_originality_review_source_summary_counts():
    """Source summary must count abstracts and complete metadata correctly."""
    frame = draft_router.ContributionFrame(
        gap="g", proposed_approach="p", expected_contribution="e", differentiator="d"
    )
    papers = [
        draft_router.DraftPaper(
            id="2401.12345",
            title="Privacy in Graph Learning",
            authors=["A. Author"],
            abstract="This paper studies privacy for graph learning.",
            year="2024",
            url="https://arxiv.org/abs/2401.12345",
        )
    ]
    review = draft_router._build_originality_review(
        "Study privacy-preserving graph learning.", papers, frame
    )
    assert review["source_summary"]["total"] == 1
    assert review["source_summary"]["abstracts_available"] == 1
    assert review["source_summary"]["complete_metadata"] == 1
    assert len(review["review_checks"]) == 4
    assert "cannot certify novelty" in review["disclaimer"]


def test_originality_review_shared_terms_extracted():
    """Shared terms between problem and abstract must be extracted correctly."""
    frame = draft_router.ContributionFrame(
        gap="g", proposed_approach="p", expected_contribution="e", differentiator="d"
    )
    papers = [
        draft_router.DraftPaper(
            id="x",
            title="Privacy in Graph Learning",
            authors=["A. Author"],
            abstract="This paper studies privacy for graph learning.",
            year="2024",
            url="https://example.com",
        )
    ]
    review = draft_router._build_originality_review(
        "Study privacy-preserving graph learning.", papers, frame
    )
    shared = review["sources"][0]["shared_terms"]
    assert "privacy" in shared
    assert "graph" in shared
    assert "learning" in shared


# ── 8. Full endpoint shape ────────────────────────────────────────────────────

def test_generate_endpoint_response_shape(client, monkeypatch):
    """The /draft/generate endpoint must return all required top-level keys."""
    monkeypatch.setattr(draft_router, "GROQ_API_KEY", "")

    response = client.post(
        "/draft/generate",
        json={"problem_statement": "Study nonlinear aggregation in graph neural networks."},
    )

    assert response.status_code == 200
    payload = response.json()

    # Required keys from both old and new contract.
    for key in (
        "latex", "title", "author", "sections",
        "ai_powered", "generation_mode", "originality_review",
        "quality", "contribution_frame", "section_metadata",
    ):
        assert key in payload, f"Missing key: '{key}'"

    assert "Evaluation Plan" in payload["sections"]
    assert "No empirical results are included" in payload["latex"]
    assert "cannot certify" in payload["originality_review"]["disclaimer"]
    assert payload["generation_mode"] in ("ai", "partial", "scaffold")
    assert isinstance(payload["quality"]["evidence_coverage"], float)

    # contribution_frame must have all four pillars.
    cf = payload["contribution_frame"]
    for pillar in ("gap", "proposed_approach", "expected_contribution", "differentiator"):
        assert pillar in cf and cf[pillar], f"contribution_frame missing '{pillar}'"


def test_generate_endpoint_with_structured_paper(client, monkeypatch):
    """Structured paper metadata must appear in the LaTeX bibliography."""
    monkeypatch.setattr(draft_router, "GROQ_API_KEY", "")

    response = client.post(
        "/draft/generate",
        json={
            "problem_statement": "Study nonlinear aggregation in graph neural networks.",
            "papers": [
                {
                    "id": "2401.12345",
                    "title": "Graph Aggregation Methods",
                    "authors": ["A. Author"],
                    "abstract": "Studies graph aggregation and reports evaluation setup.",
                    "year": "2024",
                    "url": "https://arxiv.org/abs/2401.12345",
                    "source": "arXiv",
                }
            ],
        },
    )

    assert response.status_code == 200
    latex = response.json()["latex"]
    assert "A. Author" in latex
    assert "2024" in latex
    assert "https://arxiv.org/abs/2401.12345" in latex
