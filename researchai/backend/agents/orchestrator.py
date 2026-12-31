import asyncio
import logging
from typing import Dict, Any, List, Optional, TypedDict
from langgraph.graph import StateGraph, END

from schemas.research import (
    ProjectStatus, ResearchPlan, PaperSchema, EvidenceSchema,
    ResearchGapSchema, HypothesisSchema, ExperimentSpecSchema,
    ExperimentResultSchema, VerificationReportSchema
)
from services.llm import get_llm_provider
from config import settings
from services.literature.aggregator import LiteratureAggregator
from services.rag.evidence_extractor import EvidenceExtractionAgent
from .planner_agent import ResearchPlannerAgent
from .gap_agent import ResearchGapAgent
from .hypothesis_agent import ScientificHypothesisAgent
from .experiment_designer_agent import ExperimentDesignerAgent
from .critic_agent import AdversarialCriticAgent

logger = logging.getLogger("researchai.agents.orchestrator")

class ResearchState(TypedDict):
    project_id: str
    research_question: str
    domain: str
    status: str
    plan: Optional[Dict[str, Any]]
    papers: List[Dict[str, Any]]
    evidence: List[Dict[str, Any]]
    gaps: List[Dict[str, Any]]
    hypotheses: List[Dict[str, Any]]
    approved_hypothesis: Optional[Dict[str, Any]]
    experiment_spec: Optional[Dict[str, Any]]
    experiment_result: Optional[Dict[str, Any]]
    verification_report: Optional[Dict[str, Any]]
    iteration_count: int
    requires_human_approval: bool
    error: Optional[str]


class AutonomousResearchOrchestrator:
    def __init__(self):
        self.llm = get_llm_provider()
        self.planner = ResearchPlannerAgent(self.llm)
        self.aggregator = LiteratureAggregator()
        self.evidence_extractor = EvidenceExtractionAgent(self.llm)
        self.gap_agent = ResearchGapAgent(self.llm)
        self.hypothesis_agent = ScientificHypothesisAgent(self.llm)
        self.experiment_designer = ExperimentDesignerAgent(self.llm)
        self.critic_agent = AdversarialCriticAgent(self.llm)
        self.graph = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(ResearchState)

        # Register nodes
        workflow.add_node("plan", self._plan_node)
        workflow.add_node("literature", self._literature_node)
        workflow.add_node("evidence", self._evidence_node)
        workflow.add_node("gaps", self._gaps_node)
        workflow.add_node("hypotheses", self._hypotheses_node)
        workflow.add_node("experiment_design", self._experiment_design_node)
        workflow.add_node("critic_review", self._critic_review_node)

        # Define linear and conditional edges
        workflow.set_entry_point("plan")
        workflow.add_edge("plan", "literature")
        workflow.add_edge("literature", "evidence")
        workflow.add_edge("evidence", "gaps")
        workflow.add_edge("gaps", "hypotheses")
        workflow.add_edge("hypotheses", "experiment_design")
        workflow.add_edge("experiment_design", "critic_review")

        # Critic routing: if PASS -> END; if NEEDS_REVISION and iteration < 2 -> loop back to hypotheses; else END
        def critic_router(state: ResearchState) -> str:
            report = state.get("verification_report") or {}
            status = report.get("overall_status", "PASS")
            iterations = state.get("iteration_count", 0)
            if status == "NEEDS_REVISION" and iterations < 2:
                logger.info(f"Critic requested revision (iteration {iterations}). Looping back to hypotheses.")
                return "hypotheses"
            return END

        workflow.add_conditional_edges("critic_review", critic_router, {"hypotheses": "hypotheses", END: END})

        return workflow.compile()

    async def _plan_node(self, state: ResearchState) -> Dict[str, Any]:
        logger.info(f"[{state['project_id']}] Running Planner Agent...")
        plan = await self.planner.plan(state["research_question"], state.get("domain", "AI"))
        return {
            "plan": plan.model_dump(),
            "status": ProjectStatus.PLANNING.value
        }

    async def _literature_node(self, state: ResearchState) -> Dict[str, Any]:
        logger.info(f"[{state['project_id']}] Running Literature Agent...")
        plan_dict = state.get("plan") or {}
        queries = plan_dict.get("search_queries") or [state["research_question"]]
        
        discovered = []
        for q in queries[:2]:
            papers = await self.aggregator.search_all(q, max_per_source=5)
            discovered.extend(papers)
            
        # Deduplicate
        seen = set()
        unique = []
        for p in discovered:
            if p["title"] not in seen:
                seen.add(p["title"])
                unique.append(p)
                
        return {
            "papers": unique[:10],
            "status": ProjectStatus.LITERATURE_SEARCH.value
        }

    async def _evidence_node(self, state: ResearchState) -> Dict[str, Any]:
        logger.info(f"[{state['project_id']}] Running Evidence Agent...")
        papers = state.get("papers") or []
        evidence_list = []
        
        for p in papers[:3]:
            chunks = [{"chunk_id": f"{p['id']}_abs", "page_number": 1, "section": "Abstract", "chunk_text": p.get("abstract", "")}]
            extracted = await self.evidence_extractor.extract_from_chunks(
                paper_id=p["id"],
                paper_title=p["title"],
                chunks=chunks,
                research_question=state["research_question"]
            )
            evidence_list.extend([e.model_dump() for e in extracted])
            
        return {
            "evidence": evidence_list,
            "status": ProjectStatus.EVIDENCE_ANALYSIS.value
        }

    async def _gaps_node(self, state: ResearchState) -> Dict[str, Any]:
        logger.info(f"[{state['project_id']}] Running Gap Analysis Agent...")
        gaps = await self.gap_agent.analyze_gaps(
            research_question=state["research_question"],
            papers=state.get("papers") or [],
            evidence=state.get("evidence") or []
        )
        return {
            "gaps": [g.model_dump() for g in gaps],
            "status": ProjectStatus.GAP_ANALYSIS.value
        }

    async def _hypotheses_node(self, state: ResearchState) -> Dict[str, Any]:
        logger.info(f"[{state['project_id']}] Running Hypothesis Agent...")
        if state.get("iteration_count", 0) > 0 and settings.RESEARCH_LOOP_COOLDOWN_SECONDS > 0:
            await asyncio.sleep(settings.RESEARCH_LOOP_COOLDOWN_SECONDS)
        gaps_objs = [ResearchGapSchema(**g) for g in state.get("gaps", [])]
        hypotheses = await self.hypothesis_agent.generate_hypotheses(
            research_question=state["research_question"],
            gaps=gaps_objs
        )
        approved = hypotheses[0] if hypotheses else None
        return {
            "hypotheses": [h.model_dump() for h in hypotheses],
            "approved_hypothesis": approved.model_dump() if approved else None,
            "iteration_count": state.get("iteration_count", 0) + 1,
            "status": ProjectStatus.HYPOTHESIS_GENERATION.value
        }

    async def _experiment_design_node(self, state: ResearchState) -> Dict[str, Any]:
        logger.info(f"[{state['project_id']}] Running Experiment Designer Agent...")
        approved_dict = state.get("approved_hypothesis")
        if not approved_dict:
            return {"status": ProjectStatus.EXPERIMENT_DESIGN.value}
            
        hypothesis = HypothesisSchema(**approved_dict)
        spec = await self.experiment_designer.design_experiment(hypothesis)
        return {
            "experiment_spec": spec.model_dump(),
            "status": ProjectStatus.AWAITING_APPROVAL.value,
            "requires_human_approval": True
        }

    async def _critic_review_node(self, state: ResearchState) -> Dict[str, Any]:
        logger.info(f"[{state['project_id']}] Running Adversarial Critic Agent...")
        hypothesis = HypothesisSchema(**state["approved_hypothesis"]) if state.get("approved_hypothesis") else HypothesisSchema(
            statement="Baseline statement", motivation="", expected_outcome="", null_hypothesis="", required_dataset="Benchmark"
        )
        spec = ExperimentSpecSchema(**state["experiment_spec"]) if state.get("experiment_spec") else None
        evidence_objs = [EvidenceSchema(**e) for e in state.get("evidence", [])]
        
        report = await self.critic_agent.review_research(
            research_question=state["research_question"],
            hypothesis=hypothesis,
            experiment_spec=spec,
            experiment_result=None,
            evidence_list=evidence_objs
        )
        return {
            "verification_report": report.model_dump(),
            "status": ProjectStatus.EVALUATING.value if report.overall_status == "PASS" else ProjectStatus.PLANNING.value
        }

    async def execute_cycle(self, initial_state: ResearchState) -> ResearchState:
        """Executes the autonomous LangGraph research loop."""
        final_state = await self.graph.ainvoke(initial_state)
        return final_state
