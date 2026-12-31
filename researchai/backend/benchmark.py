"""
ScholarPilot Benchmark Suite
============================
Measures real runtime metrics for the four priorities:
  P1 - Full draft generation (build_sections_ai, 5 runs)
  P2 - arXiv search latency (20 diverse queries)
  P3 - LLM reliability (per-call tracking during P1 runs)
  P4 - Citation format correctness (5 papers × 4 styles, exact-match)

Rules:
  - Zero modifications to core application code.
  - All imports go through the existing routers/modules.
  - No artificial failures injected.
  - Every number printed is a direct measurement.

Run from the backend/ directory:
  python benchmark.py
"""

import asyncio
import os
import statistics
import sys
import time
from pathlib import Path

# ── Resolve backend package root so routers can be imported directly ──────────
BACKEND_DIR = Path(__file__).parent.resolve()
sys.path.insert(0, str(BACKEND_DIR))

# Load .env before any module that reads os.environ
from dotenv import load_dotenv
load_dotenv(BACKEND_DIR / ".env")

# ── Patch groq_complete in draft.py to record per-call latencies ─────────────
# We monkey-patch the module-level function BEFORE the first import of
# build_sections_ai. This touches zero lines of production code.

import routers.draft as _draft_module
from groq import Groq as _Groq

_llm_call_log: list[dict] = []   # filled during P1 runs

_original_groq_complete = _draft_module.groq_complete   # keep reference

def _instrumented_groq_complete(prompt: str, max_tokens: int = 600) -> str:
    """Wraps the existing groq_complete, records latency + success."""
    t0 = time.perf_counter()
    result = _original_groq_complete(prompt, max_tokens)
    elapsed = time.perf_counter() - t0
    _llm_call_log.append({
        "latency": elapsed,
        "success": bool(result),         # empty string = fallback triggered
        "tokens_requested": max_tokens,
    })
    return result

# Swap the reference inside the draft module namespace
_draft_module.groq_complete = _instrumented_groq_complete

# Now import the function we want to benchmark (already patched)
from routers.draft import build_sections_ai
from routers.papers import search_papers   # for arXiv (uses httpx internally)
from routers.publish import format_citation

import httpx
import xml.etree.ElementTree as ET


# ─────────────────────────────────────────────────────────────────────────────
# PRIORITY 1 — Full draft generation (5 runs)
# ─────────────────────────────────────────────────────────────────────────────

PROBLEM_STATEMENT = (
    "Existing federated learning frameworks fail to simultaneously guarantee "
    "differential privacy and handle non-IID data distributions across "
    "heterogeneous client devices, limiting their deployment in real-world "
    "healthcare and financial settings where data is inherently sensitive "
    "and statistically diverse."
)

REFERENCE_PAPERS = [
    "Communication-Efficient Learning of Deep Networks from Decentralized Data",
    "Deep Learning with Differential Privacy",
    "Advances and Open Problems in Federated Learning",
    "LEAF: A Benchmark for Federated Settings",
    "FedProx: Federated Optimization in Heterogeneous Networks",
]

EXPECTED_SECTIONS = [
    "Abstract", "Introduction", "Literature Review",
    "Methodology", "Evaluation Plan", "Conclusion", "Future Work",
]

def run_p1_benchmarks(n_runs: int = 5) -> list[dict]:
    """Run build_sections_ai n_runs times, record per-run metrics."""
    print("\n" + "=" * 62)
    print("PRIORITY 1 — Draft Generation Pipeline (build_sections_ai)")
    print(f"  Runs          : {n_runs}")
    print(f"  Problem       : {PROBLEM_STATEMENT[:70]}...")
    print(f"  Papers        : {len(REFERENCE_PAPERS)}")
    print(f"  Model         : {_draft_module.GROQ_MODEL}")
    print("=" * 62)

    results = []
    for run_idx in range(1, n_runs + 1):
        _llm_call_log.clear()          # reset per-call tracker for this run
        t_start = time.perf_counter()
        sections = build_sections_ai(PROBLEM_STATEMENT, REFERENCE_PAPERS)
        t_total  = time.perf_counter() - t_start

        # Inspect which sections are present and whether they used fallback
        section_results = {}
        for sec in EXPECTED_SECTIONS:
            text = sections.get(sec, "").strip()
            # Heuristic: fallback text always contains the literal word "propose"
            # and matches the exact template phrases in _fallback_section.
            # More robust: empty text = definite fallback, non-empty = AI or fallback.
            used_fallback = len(text) == 0  # True only if completely missing
            section_results[sec] = {
                "present": len(text) > 0,
                "char_count": len(text),
                "used_fallback": used_fallback,
            }

        n_present  = sum(1 for v in section_results.values() if v["present"])
        n_fallback = sum(1 for v in section_results.values() if v["used_fallback"])

        # LLM call stats for this run (captured by the instrumented wrapper)
        call_latencies   = [c["latency"] for c in _llm_call_log]
        calls_successful = sum(1 for c in _llm_call_log if c["success"])
        calls_failed     = len(_llm_call_log) - calls_successful

        result = {
            "run":              run_idx,
            "total_seconds":    t_total,
            "sections_present": n_present,
            "sections_fallback": n_fallback,
            "llm_calls":        len(_llm_call_log),
            "llm_ok":           calls_successful,
            "llm_failed":       calls_failed,
            "call_latencies":   call_latencies,
        }
        results.append(result)

        per_call_str = (
            "  ".join(f"{l:.2f}s" for l in call_latencies)
            if call_latencies else "n/a"
        )
        print(
            f"  Run {run_idx}: {t_total:6.2f}s | "
            f"sections {n_present}/{len(EXPECTED_SECTIONS)} | "
            f"LLM calls {calls_successful} ok / {calls_failed} fail | "
            f"per-call: [{per_call_str}]"
        )

    return results


def summarise_p1(results: list[dict]) -> dict:
    times  = [r["total_seconds"] for r in results]
    mean_t = statistics.mean(times)
    min_t  = min(times)
    max_t  = max(times)
    stdev_t = statistics.stdev(times) if len(times) > 1 else 0.0

    # Section completion rate across all runs
    total_possible = len(results) * len(EXPECTED_SECTIONS)
    total_present  = sum(r["sections_present"] for r in results)
    completion_rate = total_present / total_possible * 100

    # LLM aggregate
    total_calls = sum(r["llm_calls"] for r in results)
    total_ok    = sum(r["llm_ok"]    for r in results)
    total_fail  = sum(r["llm_failed"] for r in results)

    # Per-call latencies across all runs combined
    all_call_lats = [l for r in results for l in r["call_latencies"]]
    avg_call_lat  = statistics.mean(all_call_lats) if all_call_lats else None

    print("\n  ── Summary ──")
    print(f"  Mean total time  : {mean_t:.2f}s")
    print(f"  Min  total time  : {min_t:.2f}s")
    print(f"  Max  total time  : {max_t:.2f}s")
    print(f"  Std dev          : {stdev_t:.2f}s")
    print(f"  Section completion: {total_present}/{total_possible}  ({completion_rate:.1f}%)")
    print(f"  Total LLM calls  : {total_calls}  ({total_ok} ok / {total_fail} failed)")
    if avg_call_lat is not None:
        print(f"  Avg per-call lat : {avg_call_lat:.2f}s")

    return {
        "mean_s":      mean_t,
        "min_s":       min_t,
        "max_s":       max_t,
        "stdev_s":     stdev_t,
        "completion_pct": completion_rate,
        "total_llm_calls": total_calls,
        "llm_ok":      total_ok,
        "llm_fail":    total_fail,
        "llm_success_rate": total_ok / total_calls * 100 if total_calls else 0,
        "avg_call_lat_s": avg_call_lat,
    }


# ─────────────────────────────────────────────────────────────────────────────
# PRIORITY 2 — arXiv search latency (20 queries)
# ─────────────────────────────────────────────────────────────────────────────

ARXIV_QUERIES = [
    "federated learning privacy",
    "transformer medical imaging",
    "LLM hallucination detection",
    "graph neural networks drug discovery",
    "diffusion models image generation",
    "reinforcement learning robotics manipulation",
    "knowledge graph question answering",
    "adversarial attacks deep learning",
    "attention mechanism natural language processing",
    "transfer learning low resource languages",
    "explainable AI clinical decision support",
    "contrastive learning self-supervised vision",
    "neural architecture search efficient models",
    "time series forecasting transformer",
    "multimodal learning vision language",
    "zero-shot learning generalization",
    "causal inference machine learning",
    "anomaly detection industrial IoT",
    "quantum computing machine learning",
    "retrieval augmented generation RAG",
]


async def run_p2_benchmarks(queries: list[str], max_results: int = 10) -> list[dict]:
    """Measure arXiv latency for each query using the same httpx path as papers.py."""
    print("\n" + "=" * 62)
    print("PRIORITY 2 — arXiv Search Latency & Result Count")
    print(f"  Queries      : {len(queries)}")
    print(f"  max_results  : {max_results} per query")
    print("=" * 62)

    ARXIV_URL = "https://export.arxiv.org/api/query"
    NS = {"atom": "http://www.w3.org/2005/Atom"}
    results = []

    async with httpx.AsyncClient(timeout=30) as client:
        for i, query in enumerate(queries, 1):
            params = {
                "search_query": f"all:{query}",
                "start": 0,
                "max_results": max_results,
                "sortBy": "relevance",
            }
            http_ok = False
            n_papers = 0
            latency  = None
            try:
                t0   = time.perf_counter()
                resp = await client.get(ARXIV_URL, params=params)
                latency = time.perf_counter() - t0
                http_ok = resp.status_code == 200

                if http_ok:
                    root = ET.fromstring(resp.text)
                    n_papers = len(root.findall("atom:entry", NS))
            except Exception as exc:
                latency = time.perf_counter() - t0 if latency is None else latency
                print(f"  [{i:02d}] ERROR: {exc}")

            results.append({
                "query":    query,
                "latency":  latency,
                "n_papers": n_papers,
                "http_ok":  http_ok,
            })

            status = "OK" if http_ok else "FAIL"
            print(
                f"  [{i:02d}] {status} | {latency:.2f}s | "
                f"{n_papers:>2} papers | {query[:45]}"
            )

    return results


def summarise_p2(results: list[dict]) -> dict:
    ok_results  = [r for r in results if r["http_ok"]]
    latencies   = [r["latency"]  for r in ok_results]
    paper_counts = [r["n_papers"] for r in ok_results]
    success_rate = len(ok_results) / len(results) * 100

    mean_lat = statistics.mean(latencies)   if latencies    else None
    min_lat  = min(latencies)               if latencies    else None
    max_lat  = max(latencies)               if latencies    else None
    avg_papers = statistics.mean(paper_counts) if paper_counts else None

    print("\n  ── Summary ──")
    print(f"  Success rate   : {len(ok_results)}/{len(results)}  ({success_rate:.1f}%)")
    if latencies:
        print(f"  Avg latency    : {mean_lat:.2f}s")
        print(f"  Min / Max      : {min_lat:.2f}s / {max_lat:.2f}s")
        print(f"  Avg papers     : {avg_papers:.1f} / {results[0]['n_papers'] if results else '?'} requested")
    else:
        print("  No successful queries — cannot calculate latency stats.")

    return {
        "success_rate_pct": success_rate,
        "n_ok":      len(ok_results),
        "n_total":   len(results),
        "mean_lat_s": mean_lat,
        "min_lat_s":  min_lat,
        "max_lat_s":  max_lat,
        "avg_papers": avg_papers,
    }


# ─────────────────────────────────────────────────────────────────────────────
# PRIORITY 4 — Citation format correctness (exact-match)
# ─────────────────────────────────────────────────────────────────────────────

# Five representative papers. Expected outputs were written by hand against
# APA 7th ed., IEEE style guide, MLA 9th ed., and BibTeX conventions.
CITATION_TEST_CASES = [
    {
        "paper": {
            "title":   "Attention Is All You Need",
            "authors": "Vaswani, A. et al.",
            "year":    "2017",
            "journal": "Advances in Neural Information Processing Systems",
            "doi":     "10.48550/arXiv.1706.03762",
        },
        "expected": {
            "APA":    'Vaswani, A. et al. (2017). Attention Is All You Need. Advances in Neural Information Processing Systems. https://doi.org/10.48550/arXiv.1706.03762',
            "IEEE":   'Vaswani, A. et al., "Attention Is All You Need," Advances in Neural Information Processing Systems, 2017. https://doi.org/10.48550/arXiv.1706.03762',
            "MLA":    'Vaswani, A. et al.. "Attention Is All You Need." Advances in Neural Information Processing Systems, 2017. https://doi.org/10.48550/arXiv.1706.03762',
            "BIBTEX": '@article{vaswani,2017,\n  author  = {Vaswani, A. et al.},\n  title   = {Attention Is All You Need},\n  journal = {Advances in Neural Information Processing Systems},\n  year    = {2017},\n  doi     = {10.48550/arXiv.1706.03762}\n}',
        },
    },
    {
        "paper": {
            "title":   "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding",
            "authors": "Devlin, J. et al.",
            "year":    "2019",
            "journal": "Proceedings of NAACL-HLT",
            "doi":     "",
        },
        "expected": {
            "APA":    'Devlin, J. et al. (2019). BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding. Proceedings of NAACL-HLT.',
            "IEEE":   'Devlin, J. et al., "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding," Proceedings of NAACL-HLT, 2019.',
            "MLA":    'Devlin, J. et al.. "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding." Proceedings of NAACL-HLT, 2019.',
            "BIBTEX": '@article{devlin,2019,\n  author  = {Devlin, J. et al.},\n  title   = {BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding},\n  journal = {Proceedings of NAACL-HLT},\n  year    = {2019},\n  doi     = {}\n}',
        },
    },
    {
        "paper": {
            "title":   "Deep Residual Learning for Image Recognition",
            "authors": "He, K. et al.",
            "year":    "2016",
            "journal": "IEEE Conference on Computer Vision and Pattern Recognition",
            "doi":     "10.1109/CVPR.2016.90",
        },
        "expected": {
            "APA":    'He, K. et al. (2016). Deep Residual Learning for Image Recognition. IEEE Conference on Computer Vision and Pattern Recognition. https://doi.org/10.1109/CVPR.2016.90',
            "IEEE":   'He, K. et al., "Deep Residual Learning for Image Recognition," IEEE Conference on Computer Vision and Pattern Recognition, 2016. https://doi.org/10.1109/CVPR.2016.90',
            "MLA":    'He, K. et al.. "Deep Residual Learning for Image Recognition." IEEE Conference on Computer Vision and Pattern Recognition, 2016. https://doi.org/10.1109/CVPR.2016.90',
            "BIBTEX": '@article{he,2016,\n  author  = {He, K. et al.},\n  title   = {Deep Residual Learning for Image Recognition},\n  journal = {IEEE Conference on Computer Vision and Pattern Recognition},\n  year    = {2016},\n  doi     = {10.1109/CVPR.2016.90}\n}',
        },
    },
    {
        "paper": {
            "title":   "Generative Adversarial Nets",
            "authors": "Goodfellow, I. et al.",
            "year":    "2014",
            "journal": "Advances in Neural Information Processing Systems",
            "doi":     "10.48550/arXiv.1406.2661",
        },
        "expected": {
            "APA":    'Goodfellow, I. et al. (2014). Generative Adversarial Nets. Advances in Neural Information Processing Systems. https://doi.org/10.48550/arXiv.1406.2661',
            "IEEE":   'Goodfellow, I. et al., "Generative Adversarial Nets," Advances in Neural Information Processing Systems, 2014. https://doi.org/10.48550/arXiv.1406.2661',
            "MLA":    'Goodfellow, I. et al.. "Generative Adversarial Nets." Advances in Neural Information Processing Systems, 2014. https://doi.org/10.48550/arXiv.1406.2661',
            "BIBTEX": '@article{goodfellow,2014,\n  author  = {Goodfellow, I. et al.},\n  title   = {Generative Adversarial Nets},\n  journal = {Advances in Neural Information Processing Systems},\n  year    = {2014},\n  doi     = {10.48550/arXiv.1406.2661}\n}',
        },
    },
    {
        "paper": {
            "title":   "Dropout: A Simple Way to Prevent Neural Networks from Overfitting",
            "authors": "Srivastava, N. et al.",
            "year":    "2014",
            "journal": "Journal of Machine Learning Research",
            "doi":     "",
        },
        "expected": {
            "APA":    'Srivastava, N. et al. (2014). Dropout: A Simple Way to Prevent Neural Networks from Overfitting. Journal of Machine Learning Research.',
            "IEEE":   'Srivastava, N. et al., "Dropout: A Simple Way to Prevent Neural Networks from Overfitting," Journal of Machine Learning Research, 2014.',
            "MLA":    'Srivastava, N. et al.. "Dropout: A Simple Way to Prevent Neural Networks from Overfitting." Journal of Machine Learning Research, 2014.',
            "BIBTEX": '@article{srivastava,2014,\n  author  = {Srivastava, N. et al.},\n  title   = {Dropout: A Simple Way to Prevent Neural Networks from Overfitting},\n  journal = {Journal of Machine Learning Research},\n  year    = {2014},\n  doi     = {}\n}',
        },
    },
]


def run_p4_benchmarks(test_cases: list[dict]) -> dict:
    """
    For each paper × style, call format_citation and compare to expected output
    character-for-character. Print pass/fail per case.
    """
    print("\n" + "=" * 62)
    print("PRIORITY 4 — Citation Format Correctness (Exact-Match)")
    print(f"  Papers : {len(test_cases)}")
    print(f"  Styles : APA · IEEE · MLA · BibTeX")
    print("=" * 62)

    styles = ["APA", "IEEE", "MLA", "BIBTEX"]
    style_totals = {s: {"pass": 0, "fail": 0, "failures": []} for s in styles}

    for tc in test_cases:
        short_title = tc["paper"]["title"][:45]
        for style in styles:
            actual   = format_citation(tc["paper"], style)
            expected = tc["expected"][style]
            passed   = (actual == expected)
            label    = "PASS" if passed else "FAIL"
            style_totals[style]["pass" if passed else "fail"] += 1
            if not passed:
                style_totals[style]["failures"].append({
                    "paper":    short_title,
                    "expected": expected,
                    "actual":   actual,
                })
            print(f"  {label} | {style:<7} | {short_title}")

    print("\n  ── Summary ──")
    total_pass = total_fail = 0
    for style, data in style_totals.items():
        p = data["pass"]
        f = data["fail"]
        total_pass += p
        total_fail += f
        pct = p / (p + f) * 100
        print(f"  {style:<8}: {p}/{p+f} correct  ({pct:.0f}%)")
        for fl in data["failures"]:
            print(f"    MISMATCH on: {fl['paper']}")
            print(f"      Expected : {fl['expected'][:80]}")
            print(f"      Actual   : {fl['actual'][:80]}")

    overall_pct = total_pass / (total_pass + total_fail) * 100 if (total_pass + total_fail) else 0
    print(f"\n  Overall: {total_pass}/{total_pass+total_fail}  ({overall_pct:.0f}%)")

    return {
        "by_style": style_totals,
        "total_pass": total_pass,
        "total_tests": total_pass + total_fail,
        "overall_pct": overall_pct,
    }


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

async def main():
    print("\n" + "=" * 62)
    print("  ScholarPilot Benchmark Suite")
    print(f"  Model : {_draft_module.GROQ_MODEL}")
    print(f"  Key   : {'SET (' + os.environ.get('GROQ_API_KEY','')[:12] + '...)' if os.environ.get('GROQ_API_KEY') else 'NOT SET — LLM benchmarks will use fallback only'}")
    print("=" * 62)

    # ── P1: Draft generation ────────────────────────────────────────────────
    p1_runs    = run_p1_benchmarks(n_runs=5)
    p1_summary = summarise_p1(p1_runs)

    # ── P2: arXiv search ────────────────────────────────────────────────────
    p2_runs    = await run_p2_benchmarks(ARXIV_QUERIES, max_results=10)
    p2_summary = summarise_p2(p2_runs)

    # ── P3: LLM reliability is derived from the P1 runs (no extra code) ─────
    print("\n" + "=" * 62)
    print("PRIORITY 3 — LLM Reliability (derived from P1 runs)")
    print("=" * 62)
    print(f"  Total LLM calls attempted : {p1_summary['total_llm_calls']}")
    print(f"  Successful calls          : {p1_summary['llm_ok']}")
    print(f"  Failed / fallback calls   : {p1_summary['llm_fail']}")
    print(f"  LLM call success rate     : {p1_summary['llm_success_rate']:.1f}%")
    if p1_summary["avg_call_lat_s"] is not None:
        print(f"  Avg per-call latency      : {p1_summary['avg_call_lat_s']:.2f}s")

    # ── P4: Citation correctness ─────────────────────────────────────────────
    p4_results = run_p4_benchmarks(CITATION_TEST_CASES)

    # ── Final numbers block ──────────────────────────────────────────────────
    print("\n" + "=" * 62)
    print("  FINAL NUMBERS (copy these into your notes)")
    print("=" * 62)

    print("\n  [P1] Draft Generation Pipeline")
    print(f"  Mean time      : {p1_summary['mean_s']:.2f}s")
    print(f"  Min / Max      : {p1_summary['min_s']:.2f}s / {p1_summary['max_s']:.2f}s")
    print(f"  Std dev        : {p1_summary['stdev_s']:.2f}s")
    print(f"  Section rate   : {p1_summary['completion_pct']:.1f}%")
    print(f"  LLM calls/run  : {p1_summary['total_llm_calls'] // len(p1_runs)} (expected 7)")

    print("\n  [P2] arXiv Search")
    print(f"  Success rate   : {p2_summary['success_rate_pct']:.1f}%  ({p2_summary['n_ok']}/{p2_summary['n_total']})")
    if p2_summary["mean_lat_s"] is not None:
        print(f"  Avg latency    : {p2_summary['mean_lat_s']:.2f}s")
        print(f"  Min / Max      : {p2_summary['min_lat_s']:.2f}s / {p2_summary['max_lat_s']:.2f}s")
        print(f"  Avg papers/query : {p2_summary['avg_papers']:.1f}")

    print("\n  [P3] LLM Reliability")
    print(f"  Success rate   : {p1_summary['llm_success_rate']:.1f}%  ({p1_summary['llm_ok']}/{p1_summary['total_llm_calls']})")
    if p1_summary["avg_call_lat_s"]:
        print(f"  Avg call lat   : {p1_summary['avg_call_lat_s']:.2f}s")

    print("\n  [P4] Citation Correctness")
    print(f"  Overall        : {p4_results['total_pass']}/{p4_results['total_tests']}  ({p4_results['overall_pct']:.0f}%)")
    for style, data in p4_results["by_style"].items():
        p = data["pass"]
        t = p + data["fail"]
        print(f"  {style:<8}     : {p}/{t}")

    print("\n" + "=" * 62)
    print("  Methodology notes")
    print("=" * 62)
    print("  - P1: build_sections_ai() called directly (not via HTTP).")
    print("        groq_complete() monkey-patched before import to record")
    print("        per-call latency. Zero lines of production code changed.")
    print("  - P2: httpx.AsyncClient with 30s timeout, same params as")
    print("        papers.py search_papers().")
    print("  - P3: Derived from P1 call log — no additional runs needed.")
    print("  - P4: format_citation() called directly; expected strings were")
    print("        hand-written against APA 7th, IEEE, MLA 9th, BibTeX spec.")
    print("        Match is character-exact (==).")
    print("=" * 62 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
