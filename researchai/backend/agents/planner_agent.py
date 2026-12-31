import logging
from pathlib import Path
from schemas.research import ResearchPlan
from services.llm import LLMProvider

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
logger = logging.getLogger(__name__)

class ResearchPlannerAgent:
    def __init__(self, llm_provider: LLMProvider):
        self.llm = llm_provider
        prompt_file = PROMPTS_DIR / "planner.md"
        self.system_prompt = prompt_file.read_text(encoding="utf-8") if prompt_file.exists() else "You are an expert scientific research planner."

    async def plan(self, research_question: str, domain: str = "Artificial Intelligence") -> ResearchPlan:
        user_prompt = f"""Generate an executable scientific research plan for the following investigation:
Research Question: "{research_question}"
Target Domain: "{domain}"

Ensure your plan provides concrete objectives, multi-angle literature search queries, needed evidence types, preliminary experiment candidates, and quantitative evaluation metrics.
"""
        try:
            return await self.llm.structured_generate(
                schema=ResearchPlan,
                prompt=user_prompt,
                system_prompt=self.system_prompt,
                max_tokens=1024,
            )
        except Exception as exc:
            logger.warning("Planner LLM failed; using deterministic plan fallback (%s).", type(exc).__name__)
            # Deterministic academic fallback
            return ResearchPlan(
                research_question=research_question,
                domain=domain,
                objectives=[
                    f"Investigate empirical performance of {research_question[:40]}",
                    "Establish standardized evaluation benchmarks and baseline comparisons",
                    "Analyze robustness and failure modes under stress conditions"
                ],
                search_queries=[
                    f"{domain} {research_question[:40]}",
                    f"{research_question[:30]} baselines benchmarks",
                    f"{research_question[:30]} evaluation metrics limitations",
                    f"{research_question[:30]} state of the art"
                ],
                required_evidence=["datasets", "baselines", "empirical_results", "limitations"],
                candidate_experiments=[
                    "Baseline vs Proposed method comparison across 3 random seeds",
                    "Ablation study removing core verification components",
                    "Latency and resource consumption profiling"
                ],
                evaluation_metrics=["accuracy", "f1_score", "latency_ms", "citation_precision"],
                potential_challenges=["Baseline availability", "Variance across random seeds", "Dataset bias"]
            )
