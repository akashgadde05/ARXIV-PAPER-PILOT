import pytest
import asyncio
from schemas.research import (
    ResearchPlan, ResearchGapSchema, HypothesisSchema,
    ExperimentSpecSchema, VerificationReportSchema, ProjectStatus
)
from services.llm import MockProvider
from agents.planner_agent import ResearchPlannerAgent
from agents.gap_agent import ResearchGapAgent
from agents.hypothesis_agent import ScientificHypothesisAgent
from agents.experiment_designer_agent import ExperimentDesignerAgent
from agents.critic_agent import AdversarialCriticAgent
from agents.orchestrator import AutonomousResearchOrchestrator, ResearchState

def test_planner_agent_plan_generation():
    llm = MockProvider(canned_response="{}")
    planner = ResearchPlannerAgent(llm)
    plan = asyncio.run(planner.plan(
        research_question="Can retrieval-aware verification reduce hallucinations in domain-specific RAG?",
        domain="Artificial Intelligence"
    ))
    assert isinstance(plan, ResearchPlan)
    assert len(plan.objectives) > 0
    assert len(plan.search_queries) > 0
    assert "accuracy" in plan.evaluation_metrics

def test_gap_agent_categorization():
    llm = MockProvider(canned_response="{}")
    gap_agent = ResearchGapAgent(llm)
    gaps = asyncio.run(gap_agent.analyze_gaps(
        research_question="Can retrieval-aware verification reduce hallucinations in domain-specific RAG?",
        papers=[{"id": "p1", "title": "Paper 1", "abstract": "Study on hallucinations."}],
        evidence=[{"citation": "Paper 1", "claim": "High error rate", "confidence": 0.9}]
    ))
    assert len(gaps) >= 1
    assert any("gap" in g.category.lower() for g in gaps)
    assert gaps[0].novelty_score > 0.0

def test_hypothesis_agent_variable_specification():
    llm = MockProvider(canned_response="{}")
    hypo_agent = ScientificHypothesisAgent(llm)
    gaps = [
        ResearchGapSchema(
            category="Evaluation gap",
            description="Lack of adversarial verification in RAG.",
            why_unresolved="No standardized benchmarks with variance reporting.",
            potential_contribution="Develop verification-grounded evaluation."
        )
    ]
    hypotheses = asyncio.run(hypo_agent.generate_hypotheses(
        research_question="Can retrieval-aware verification reduce hallucinations in domain-specific RAG?",
        gaps=gaps
    ))
    assert len(hypotheses) >= 1
    h = hypotheses[0]
    assert len(h.independent_variables) > 0
    assert len(h.dependent_variables) > 0
    assert h.null_hypothesis != ""

def test_experiment_designer_executable_code():
    llm = MockProvider(canned_response="{}")
    designer = ExperimentDesignerAgent(llm)
    hypothesis = HypothesisSchema(
        statement="Verification reduces factual errors by 25%.",
        motivation="Verifying claims grounds answers in evidence.",
        independent_variables=["Verification module"],
        dependent_variables=["Error rate", "Latency"],
        control_variables=["Base model"],
        expected_outcome="Statistically significant improvement.",
        null_hypothesis="No difference in error rate.",
        required_dataset="PubMedQA",
        required_baselines=["Standard RAG"]
    )
    spec = asyncio.run(designer.design_experiment(hypothesis))
    assert isinstance(spec, ExperimentSpecSchema)
    assert spec.seed == 42
    assert spec.repetitions >= 3
    assert "accuracy" in spec.code

def test_critic_agent_adversarial_review():
    llm = MockProvider(canned_response="{}")
    critic = AdversarialCriticAgent(llm)
    hypothesis = HypothesisSchema(
        statement="Verification reduces factual errors.",
        motivation="", expected_outcome="", null_hypothesis="", required_dataset="Benchmark"
    )
    spec = ExperimentSpecSchema(
        name="Test Exp", objective="Test", dataset="Dataset",
        baseline_models=["BM25 Baseline"], proposed_method="Verified RAG",
        metrics=["accuracy"], ablations=[], seed=42, repetitions=3
    )
    report = asyncio.run(critic.review_research(
        research_question="Does verification work?",
        hypothesis=hypothesis,
        experiment_spec=spec,
        experiment_result=None,
        evidence_list=[]
    ))
    assert isinstance(report, VerificationReportSchema)
    assert report.quality_score > 0.0

def test_langgraph_orchestrator_loop():
    """Tests the LangGraph state machine with a mocked LiteratureAggregator to avoid live network calls."""
    from unittest.mock import patch, AsyncMock

    mock_papers = [
        {
            "id": "p1",
            "title": "RAG Hallucination Study",
            "abstract": "Examines hallucinations in retrieval-augmented generation systems.",
            "authors": ["Author A"],
            "year": "2023",
            "url": "https://arxiv.org/abs/p1",
            "source": "arxiv",
            "citation_count": 10,
            "doi": None,
            "venue": "arXiv"
        }
    ]

    initial_state: ResearchState = {
        "project_id": "proj_test_loop",
        "research_question": "Can retrieval-aware verification reduce hallucinations in domain-specific RAG?",
        "domain": "Natural Language Processing",
        "status": ProjectStatus.CREATED.value,
        "plan": None,
        "papers": [],
        "evidence": [],
        "gaps": [],
        "hypotheses": [],
        "approved_hypothesis": None,
        "experiment_spec": None,
        "experiment_result": None,
        "verification_report": None,
        "iteration_count": 0,
        "requires_human_approval": False,
        "error": None
    }

    # Patch the instance method AFTER orchestrator is built to avoid network calls
    with patch(
        "services.literature.aggregator.LiteratureAggregator.search_all",
        new_callable=AsyncMock,
        return_value=mock_papers
    ):
        orchestrator = AutonomousResearchOrchestrator()
        # Also patch the already-constructed aggregator instance
        orchestrator.aggregator.search_all = AsyncMock(return_value=mock_papers)
        final_state = asyncio.run(orchestrator.execute_cycle(initial_state))

    assert final_state["plan"] is not None, "Planner must produce a research plan"
    assert len(final_state["hypotheses"]) > 0, "Hypothesis agent must return at least one hypothesis"
    assert final_state["experiment_spec"] is not None, "Experiment designer must produce a spec"
    assert final_state["verification_report"] is not None, "Critic must produce a verification report"
    assert final_state["status"] in [
        ProjectStatus.EVALUATING.value,
        ProjectStatus.AWAITING_APPROVAL.value,
        ProjectStatus.PLANNING.value,
        ProjectStatus.HYPOTHESIS_GENERATION.value
    ]

def test_human_approval_gate_endpoint(client):
    create_res = client.post("/projects/", json={
        "title": "Approval Test Project",
        "research_question": "Test Question",
        "domain": "AI"
    }, headers={"X-User-Id": "test-user"})
    proj_id = create_res.json()["id"]

    approve_res = client.post("/autonomous/approve", json={
        "project_id": proj_id,
        "decision": "APPROVE"
    })
    assert approve_res.status_code == 200
    assert approve_res.json()["new_status"] == ProjectStatus.EXECUTING.value
