import asyncio
import json
import threading
import time
from types import SimpleNamespace

import pytest
import httpx
from groq import RateLimitError

from routers import problems as problem_router
from services.llm import LLMFallbackError, LLMQuotaExceededError


def _paragraph(domain: str, gap: str) -> str:
    return (
        f"Research in {domain} has developed methods for representing complex inputs, but "
        f"the supplied research gap specifically identifies {gap}. This evidence motivates "
        "a focused investigation without assuming a general methodological deficiency. "
        "The unresolved question is how the identified technical mechanism affects the "
        "quality and reliability of learned representations under relevant operating "
        "conditions. A rigorous study should formalize the mechanism, distinguish its "
        "contribution from established components, and compare a carefully designed "
        "alternative with an appropriate comparison. Evaluation should use a design suited "
        "to the stated domain, with controlled ablations that isolate the proposed change. "
        "Such an analysis could assess the potential impact of the mechanism on the target "
        "capability, where it is useful, and what trade-offs it introduces. The resulting "
        "evidence would clarify the relationship between the identified gap and measurable "
        "system behaviour. A reproducible evaluation and explicit limitations would provide "
        "a useful contribution for subsequent work, while avoiding claims beyond the supplied "
        "evidence."
    )


def _llm_response(title: str, objective: str, domain: str, gap: str) -> str:
    return json.dumps(
        {
            "title": title,
            "paragraph": _paragraph(domain, gap),
            "research_objective": objective,
        }
    )


def test_build_gap_context_keeps_fields_separate_and_excludes_uncited_papers():
    gap = "Paper alpha reports linear message aggregation; nonlinear node interactions remain unexamined (alpha-1)."
    papers = [
        {
            "id": "alpha-1",
            "title": "Linear Message Aggregation for Graph Models",
            "abstract": (
                "The model uses linear message aggregation. It also examines clinical deployment."
            ),
        },
        {
            "id": "beta-2",
            "title": "Unrelated Medical Image Segmentation",
            "abstract": "An unrelated abstract that must not enter this problem context.",
        },
    ]

    context = problem_router.build_gap_context(gap, "Graph Neural Networks", papers)

    assert context == {
        "research_domain": "Graph Neural Networks",
        "paper_title": "Linear Message Aggregation for Graph Models",
        "research_gap": gap,
        "supporting_evidence": "The model uses linear message aggregation.",
        "abstract": "The model uses linear message aggregation. It also examines clinical deployment.",
    }


def test_problem_generation_context_is_bounded():
    gap = "The graph model lacks nonlinear node interactions in message aggregation."
    context = problem_router.build_gap_context(
        gap,
        "Graph Neural Networks",
        [{
            "id": "paper-1",
            "title": "Graph Aggregation Research",
            "abstract": "Graph message aggregation " * 500,
        }],
    )

    assert len(context["abstract"]) <= problem_router.MAX_ABSTRACT_CONTEXT_CHARS
    assert len(context["supporting_evidence"]) <= problem_router.MAX_SUPPORTING_EVIDENCE_CHARS


def test_problem_generator_uses_fast_model_and_bounded_output(monkeypatch):
    captured = {}

    def fake_completion(api_key, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="{}"))]
        )

    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(problem_router, "GROQ_MODEL", "openai/gpt-oss-20b")
    monkeypatch.setattr(
        problem_router,
        "groq_chat_completion_with_fallback",
        fake_completion,
    )

    problem_router.groq_complete({
        "research_domain": "Graph Neural Networks",
        "paper_title": "Graph Aggregation Research",
        "research_gap": "Nonlinear aggregation remains unexamined.",
        "supporting_evidence": "The source describes linear aggregation.",
        "abstract": "The source describes linear aggregation.",
    })

    assert captured["model"] == problem_router.GROQ_MODEL
    assert captured["model"] == "openai/gpt-oss-20b"
    assert captured["max_tokens"] == problem_router.settings.LLM_PROBLEM_MAX_OUTPUT_TOKENS


def test_batch_prompt_includes_feedback_and_open_question_rules(monkeypatch):
    captured = {}

    def fake_completion(api_key, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"problems":[]}' ))]
        )

    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        problem_router,
        "groq_chat_completion_with_fallback",
        fake_completion,
    )

    context = {
        "research_domain": "Graph Neural Networks",
        "research_gap": "Nonlinear aggregation remains unexamined.",
        "supporting_evidence": "Linear aggregation is documented.",
    }
    problem_router.groq_complete_all(
        [context],
        [1],
        {1: "Condense the statement and remove unsupported claims."},
    )

    prompt = captured["messages"][0]["content"]
    assert "100-130 words" in prompt
    assert "open questions" in prompt
    assert "Fix for gap 1:" in prompt
    assert "real-world" in prompt
    assert "No citations" in prompt


def test_bad_gap_does_not_kill_valid_batch_gaps(monkeypatch):
    domain = "Graph Neural Networks"
    gaps = [
        "Gap one nonlinear aggregation remains unevaluated.",
        "Gap two temporal graph memory remains unmeasured.",
        "Gap three graph robustness remains untested.",
        "Gap four graph explanations remain unexplained.",
    ]
    calls = []

    def fake_batch(contexts, gap_ids=None, feedback=None):
        calls.append(list(gap_ids or range(1, len(contexts) + 1)))
        problems = []
        for gap_id in gap_ids or range(1, len(contexts) + 1):
            if gap_id == 2:
                continue
            problem = _llm_response(
                f"Specific Graph Neural Networks Problem {gap_id}",
                f"Evaluate the gap-specific mechanism for graph neural network gap {gap_id}.",
                domain,
                gaps[gap_id - 1],
            )
            item = json.loads(problem)
            problems.append({
                "gap_id": gap_id,
                "title": item["title"],
                "statement": item["paragraph"],
                "research_objective": item["research_objective"],
            })
        return json.dumps({"problems": problems})

    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(problem_router, "groq_complete_all", fake_batch)

    statements = problem_router.generate_problems_ai(gaps, domain)

    assert [statement.gap_number for statement in statements] == [1, 3, 4]
    assert calls == [[1, 2, 3], [4], [2]]


def test_provider_empty_completion_is_not_retried_as_invalid_json(monkeypatch):
    gap = "Graph attention aggregation omits temporal context and needs evaluation."
    calls = []

    def fail_with_empty_completion(context, feedback=""):
        calls.append(feedback)
        raise problem_router.EmptyCompletionError(
            "Groq model 'openai/gpt-oss-20b' returned an empty completion."
        )

    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        problem_router,
        "groq_complete_all",
        lambda contexts, gap_ids=None, feedback=None: (_ for _ in ()).throw(
            problem_router.EmptyCompletionError(
                "Groq model 'openai/gpt-oss-20b' returned an empty completion."
            )
        ),
    )

    with pytest.raises(problem_router.ProblemGenerationError, match="No problem passed validation"):
        problem_router.generate_problems_ai([gap], "Graph Neural Networks")

    assert calls == []


def test_unverified_acronym_expansion_is_rejected():
    source = "DANNs use linear neural signal processing."

    assert problem_router._unverified_acronym_expansion(
        "Deep Adaptive Neural Networks (DANNs) use nonlinear processing.",
        source,
    ) == "Deep Adaptive Neural Networks"
    assert problem_router._unverified_acronym_expansion(
        "DANNs use linear neural signal processing.",
        source,
    ) is None


def test_common_prose_is_not_mistaken_for_acronym_expansion():
    source = "AP measures pollutant concentration."

    assert problem_router._unverified_acronym_expansion(
        "The method compares and pollutant concentrations using AP.",
        source,
    ) is None
    assert problem_router._unverified_acronym_expansion(
        "The method may and potentially preserve AP measurements.",
        source,
    ) is None


def test_generation_processes_each_gap_independently_and_preserves_numbering(monkeypatch):
    domain = "Graph Neural Networks"
    gaps = [
        "Gap one: nonlinear graph message aggregation is not evaluated (paper-1).",
        "Gap two: graph model robustness under feature corruption remains unexplored (paper-2).",
        "Gap three: temporal graph updates lack scalable memory analysis (paper-3).",
        "Gap four: graph explanation fidelity under distribution shift is unmeasured (paper-4).",
    ]
    papers = [
        {
            "id": f"paper-{i}",
            "title": f"Source Paper {i}: Graph Research",
            "abstract": f"Original abstract for graph research source {i}.",
        }
        for i in range(1, 5)
    ]
    titles = [
        "Nonlinear Message Aggregation in Graph Neural Networks",
        "Feature Corruption Robustness for Graph Neural Networks",
        "Memory-Efficient Temporal Graph Neural Networks",
        "Explanation Fidelity under Graph Distribution Shift",
    ]
    objectives = [
        "Evaluate nonlinear aggregation mechanisms in graph neural network message passing.",
        "Measure graph neural network robustness under controlled feature corruption.",
        "Develop and assess memory-efficient temporal graph update methods.",
        "Quantify graph explanation fidelity under controlled distribution shifts.",
    ]
    captured_contexts = []

    def fake_groq_complete_all(contexts, gap_ids=None, feedback=None):
        captured_contexts.extend(contexts)
        problems = []
        for index, context in enumerate(contexts, start=1):
            if gap_ids is not None and index not in gap_ids:
                continue
            problem = json.loads(_llm_response(titles[index - 1], objectives[index - 1], domain, gaps[index - 1]))
            problems.append({
                "gap_id": index,
                "title": problem["title"],
                "statement": problem["paragraph"],
                "research_objective": problem["research_objective"],
            })
        return json.dumps({"problems": problems})

    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(problem_router, "groq_complete_all", fake_groq_complete_all)

    statements = problem_router.generate_problems_ai(gaps, domain, papers)

    assert [statement.gap_number for statement in statements] == [1, 2, 3, 4]
    unique_contexts = {context["research_gap"]: context for context in captured_contexts}
    assert [unique_contexts[gap]["research_gap"] for gap in gaps] == gaps
    assert [unique_contexts[gap]["paper_title"] for gap in gaps] == [
        paper["title"] for paper in papers
    ]
    assert [unique_contexts[gap]["abstract"] for gap in gaps] == [
        paper["abstract"] for paper in papers
    ]
    assert all(statement.title != paper["title"] for statement, paper in zip(statements, papers))


def test_concurrent_generation_preserves_gap_order(monkeypatch):
    domain = "Graph Neural Networks"
    gaps = [
        "Nonlinear graph message aggregation remains unevaluated.",
        "Temporal graph update memory requirements remain unmeasured.",
    ]
    responses = {
        gaps[0]: _llm_response(
            "Nonlinear Graph Message Aggregation",
            "Evaluate nonlinear graph message aggregation mechanisms.",
            domain,
            gaps[0],
        ),
        gaps[1]: _llm_response(
            "Temporal Graph Update Memory",
            "Measure memory requirements for temporal graph update methods.",
            domain,
            gaps[1],
        ),
    }
    call_count = 0

    def fake_groq_complete_all(contexts, gap_ids=None, feedback=None):
        nonlocal call_count
        call_count += 1
        problems = []
        for index, context in enumerate(contexts, start=1):
            if gap_ids is not None and index not in gap_ids:
                continue
            problem = json.loads(responses[context["research_gap"]])
            problems.append({
                "gap_id": index,
                "title": problem["title"],
                "statement": problem["paragraph"],
                "research_objective": problem["research_objective"],
            })
        return json.dumps({"problems": problems})

    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(problem_router, "groq_complete_all", fake_groq_complete_all)

    statements = asyncio.run(
        problem_router.generate_problems_concurrently(gaps, domain)
    )

    assert call_count == 1
    assert [statement.gap_number for statement in statements] == [1, 2]
    assert [statement.title for statement in statements] == [
        "Nonlinear Graph Message Aggregation",
        "Temporal Graph Update Memory",
    ]


def test_quality_validation_rejects_generic_filler_and_source_title():
    context = problem_router.build_gap_context(
        "Graph message aggregation omits nonlinear node interactions (paper-1).",
        "Graph Neural Networks",
        [{"id": "paper-1", "title": "Source Paper: Graph Message Aggregation", "abstract": ""}],
    )
    valid = problem_router.GeneratedProblem(
        title="Nonlinear Node Interactions in Graph Aggregation",
        paragraph=_paragraph(context["research_domain"], context["research_gap"]),
        research_objective="Evaluate nonlinear node interactions in graph message aggregation.",
    )
    problem_router._validate_problem(valid, context)

    with pytest.raises(ValueError, match="generic filler"):
        problem_router._validate_problem(
            valid.model_copy(update={"paragraph": valid.paragraph + " This area remains critically understudied."}),
            context,
        )

    with pytest.raises(ValueError, match="repeat a source paper title"):
        problem_router._validate_problem(
            valid.model_copy(update={"title": context["paper_title"]}),
            context,
        )

    with pytest.raises(ValueError, match="not specific"):
        problem_router._validate_problem(
            valid.model_copy(update={"title": "Climate Forecasting with Satellite Imaging"}),
            context,
        )

    with pytest.raises(ValueError, match="unsupported citation"):
        problem_router._validate_problem(
            valid.model_copy(update={"paragraph": valid.paragraph + " Prior studies [42] report the same."}),
            context,
        )

    with pytest.raises(ValueError, match="literature-wide claim"):
        problem_router._validate_problem(
            valid.model_copy(
                update={
                    "paragraph": valid.paragraph
                    + " Existing studies often assume these structures remain stable."
                }
            ),
            context,
        )

    with pytest.raises(ValueError, match="unsupported causal claim"):
        problem_router._validate_problem(
            valid.model_copy(
                update={"paragraph": valid.paragraph + " This produces performance degradation."}
            ),
            context,
        )

    problem_router._validate_problem(
        valid.model_copy(
            update={"paragraph": valid.paragraph + " This may lead to performance degradation."}
        ),
        context,
    )


def test_invalid_batch_is_retried_for_missing_gap(monkeypatch):
    gap = "Graph attention aggregation omits temporal context and needs evaluation."
    calls = []

    def fake_groq_complete_all(contexts, gap_ids=None, feedback=None):
        calls.append(gap_ids)
        if len(calls) == 1:
            return json.dumps({"problems": []})
        return json.dumps({
            "problems": [{
                "gap_id": 1,
                "title": "Temporal Context in Graph Attention Aggregation",
                "statement": _paragraph("Graph Neural Networks", gap),
                "research_objective": "Evaluate temporal context in graph attention aggregation.",
            }]
        })

    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(problem_router, "groq_complete_all", fake_groq_complete_all)

    result = problem_router.generate_problems_ai([gap], "Graph Neural Networks")

    assert len(result) == 1
    assert calls == [[1], [1]]


def test_invalid_gap_returns_meaningful_generation_error(monkeypatch):
    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")

    with pytest.raises(problem_router.ProblemGenerationError, match="gap 1"):
        problem_router.generate_problems_ai(["Graph"], "Graph Neural Networks")

    with pytest.raises(problem_router.ProblemGenerationError, match="only a paper title"):
        problem_router.generate_problems_ai(
            ["Graph Neural Network Analysis"],
            "Graph Neural Networks",
            [{"title": "Graph Neural Network Analysis"}],
        )


def test_generate_endpoint_returns_structured_problem(client, monkeypatch):
    domain = "Graph Neural Networks"
    gap = "Graph message aggregation omits nonlinear node interactions (paper-1)."
    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        problem_router,
        "groq_complete_all",
        lambda contexts, gap_ids=None, feedback=None: json.dumps({
            "problems": [{
                "gap_id": 1,
                "title": "Nonlinear Node Interactions in Graph Aggregation",
                "statement": _paragraph(domain, gap),
                "research_objective": "Evaluate nonlinear node interactions in graph message aggregation.",
            }]
        }),
    )

    response = client.post(
        "/problems/generate",
        json={"gaps": [gap], "topic": domain, "papers": []},
    )

    assert response.status_code == 200
    result = response.json()["problems"][0]
    assert result["gap_number"] == 1
    assert result["title"] == "Nonlinear Node Interactions in Graph Aggregation"
    assert result["research_objective"].startswith("Evaluate nonlinear")


def test_generate_endpoint_reports_missing_groq_key(client, monkeypatch):
    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "")

    response = client.post(
        "/problems/generate",
        json={
            "gaps": ["Graph message aggregation omits nonlinear node interactions."],
            "topic": "Graph Neural Networks",
        },
    )

    assert response.status_code == 503
    assert "Groq or Gemini API key" in response.json()["detail"]


def test_generate_endpoint_returns_gateway_error_for_provider_fallback_failure(
    client,
    monkeypatch,
):
    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")

    async def fail_generation(*args, **kwargs):
        raise LLMFallbackError("Groq model fallbacks and Gemini fallback failed.")

    monkeypatch.setattr(
        problem_router,
        "generate_problems_concurrently",
        fail_generation,
    )
    response = client.post(
        "/problems/generate",
        json={
            "gaps": ["Graph message aggregation omits nonlinear node interactions."],
            "topic": "Graph Neural Networks",
        },
    )

    assert response.status_code == 503
    assert "model fallbacks" in response.json()["detail"]


def test_quota_failure_is_not_retried_as_invalid_problem_json(monkeypatch):
    calls = []

    def fail_for_quota(*args, **kwargs):
        calls.append(1)
        raise LLMQuotaExceededError("configured token quota reached")

    monkeypatch.setattr(problem_router, "groq_complete", fail_for_quota)

    with pytest.raises(LLMQuotaExceededError, match="token quota"):
        problem_router._generate_problem_for_gap(
            1,
            {"research_gap": "Graph aggregation omits nonlinear node interactions."},
            set(),
            threading.Lock(),
        )

    assert len(calls) == 1


def test_generate_endpoint_exposes_groq_rate_limit_and_retry_after(client, monkeypatch):
    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    provider_message = "Rate limit reached for this model; try again in 30 seconds."
    provider_response = httpx.Response(
        429,
        request=httpx.Request(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions",
        ),
        headers={"retry-after": "30"},
        json={"error": {"message": provider_message}},
    )
    rate_limit_error = RateLimitError(
        "Error code: 429",
        response=provider_response,
        body=provider_response.json(),
    )

    async def raise_rate_limit(*args, **kwargs):
        raise rate_limit_error

    monkeypatch.setattr(
        problem_router,
        "generate_problems_concurrently",
        raise_rate_limit,
    )

    response = client.post(
        "/problems/generate",
        json={
            "gaps": ["Graph message aggregation omits nonlinear node interactions."],
            "topic": "Graph Neural Networks",
        },
    )

    assert response.status_code == 429
    assert provider_message in response.json()["detail"]
    assert "Retry after 30" in response.json()["detail"]
    assert response.headers["retry-after"] == "30"


def test_generate_endpoint_parses_retry_after_from_quota_error_body(client, monkeypatch):
    monkeypatch.setattr(problem_router, "GROQ_API_KEY", "test-key")
    provider_message = (
        "Rate limit reached for model qwen/qwen3.8-27b. "
        "Please try again in 15.18s."
    )
    provider_response = httpx.Response(
        429,
        request=httpx.Request(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions",
        ),
        json={"error": {"message": provider_message}},
    )
    rate_limit_error = RateLimitError(
        "Error code: 429",
        response=provider_response,
        body=provider_response.json(),
    )

    async def raise_rate_limit(*args, **kwargs):
        raise rate_limit_error

    monkeypatch.setattr(
        problem_router,
        "generate_problems_concurrently",
        raise_rate_limit,
    )
    response = client.post(
        "/problems/generate",
        json={
            "gaps": ["Graph message aggregation omits nonlinear node interactions."],
            "topic": "Graph Neural Networks",
        },
    )

    assert response.status_code == 429
    assert response.headers["retry-after"] == "16"
    assert "Retry after 16 seconds" in response.json()["detail"]


def test_batch_generation_returns_provider_failure_without_queued_calls(monkeypatch):
    domain = "Graph Neural Networks"
    gaps = [
        f"Graph message gap {index} leaves nonlinear interactions unevaluated (paper-{index})."
        for index in range(1, 5)
    ]
    calls = []

    def fake_batch(contexts, gap_ids=None, feedback=None):
        calls.append(len(contexts))
        raise RuntimeError("Groq rate limit")

    monkeypatch.setattr(problem_router, "groq_complete_all", fake_batch)

    async def verify_fail_fast_cancellation():
        with pytest.raises(RuntimeError, match="Groq rate limit"):
            await problem_router.generate_problems_concurrently(gaps, domain)
        await asyncio.sleep(0.15)

    asyncio.run(verify_fail_fast_cancellation())
    assert calls == [4]
