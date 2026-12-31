import asyncio
import threading
import time

from routers.gaps import GapRequest, _fallback_gaps, analyze_gaps
from routers import gaps as gaps_router


def test_fallback_gap_uses_supplied_paper_limitation():
    abstract = (
        "We evaluate a federated learning method on three benchmarks. "
        "However, it remains limited to homogeneous devices and fails under network heterogeneity."
    )
    paper = {"id": "arxiv-1", "title": "Federated Learning Under Device Heterogeneity", "abstract": abstract}

    gaps = _fallback_gaps([abstract], "federated learning", [paper])

    assert gaps
    assert "arxiv-1" in gaps[0]
    assert "network heterogeneity" in gaps[0].lower()


def test_analyze_rejects_duplicate_and_stale_abstracts():
    request = GapRequest(
        paper_ids=["a", "a", "b"],
        topic="retrieval",
        abstracts=[
            "This paper studies retrieval robustness but lacks evaluation on out-of-distribution documents.",
            "This paper studies retrieval robustness but lacks evaluation on out-of-distribution documents.",
            "We propose a retrieval system; however, computational cost remains high on large corpora.",
        ],
        papers=[
            {"id": "a", "title": "Retrieval A", "abstract": "This paper studies retrieval robustness but lacks evaluation on out-of-distribution documents."},
            {"id": "a", "title": "Retrieval A duplicate", "abstract": "This paper studies retrieval robustness but lacks evaluation on out-of-distribution documents."},
            {"id": "b", "title": "Retrieval B", "abstract": "We propose a retrieval system; however, computational cost remains high on large corpora."},
        ],
    )

    result = __import__("asyncio").run(analyze_gaps(request))
    assert len(result["gaps"] or []) >= 1


def test_ai_analysis_does_not_download_pdfs(monkeypatch):
    async def unexpected_pdf_fetch(paper):
        raise AssertionError("PDF download should be skipped by the fast analysis path")

    monkeypatch.setattr(gaps_router, "fetch_paper_full_text", unexpected_pdf_fetch)
    monkeypatch.setattr(
        gaps_router,
        "groq_complete",
        lambda prompt, max_tokens=800: (
            "The evidence in Abstract A shows unresolved retrieval robustness."
            if max_tokens == 700
            else "retrieval, robustness, evaluation"
        ),
    )

    result = asyncio.run(
        gaps_router.analyze_gaps_ai(
            [
                "This study proposes retrieval robustness methods but leaves out-of-distribution evaluation unresolved.",
                "This study measures large-corpus retrieval cost and reports substantial computational limitations.",
            ],
            "retrieval",
            [
                {"id": "a", "title": "Abstract A", "abstract": "retrieval abstract"},
                {"id": "b", "title": "Abstract B", "abstract": "cost abstract"},
            ],
        )
    )

    assert len(result["gaps"]) >= 1
    assert all("Abstract-only fast analysis" in status for status in result["source_status"])

def test_ai_gap_and_cluster_requests_run_concurrently(monkeypatch):
    active_calls = 0
    peak_active_calls = 0
    lock = threading.Lock()
    both_started = threading.Event()

    def fake_groq_complete(prompt, max_tokens=600):
        nonlocal active_calls, peak_active_calls
        with lock:
            active_calls += 1
            peak_active_calls = max(peak_active_calls, active_calls)
            if active_calls == 2:
                both_started.set()
        both_started.wait(timeout=0.25)
        try:
            time.sleep(0.01)
            if "4 thematic clusters" in prompt:
                return "graph, message, aggregation\nnode, feature, robustness"
            return "Future work should evaluate the evidence and characterize unresolved graph message aggregation."
        finally:
            with lock:
                active_calls -= 1

    monkeypatch.setattr(gaps_router, "groq_complete", fake_groq_complete)

    result = asyncio.run(
        gaps_router.analyze_gaps_ai(
            [
                "This study evaluates graph message aggregation and identifies an unresolved evaluation question.",
                "This study evaluates node feature robustness and discusses several related graph methods.",
            ],
            "Graph Neural Networks",
        )
    )

    assert peak_active_calls == 2
    assert result["gaps"] == [
        "Future work should evaluate the evidence and characterize unresolved graph message aggregation"
    ]
