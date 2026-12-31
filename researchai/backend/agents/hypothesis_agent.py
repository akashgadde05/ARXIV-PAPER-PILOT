from pathlib import Path
import logging
from typing import List
from pydantic import BaseModel, Field
from schemas.research import HypothesisSchema, ResearchGapSchema
from services.llm import LLMProvider

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
logger = logging.getLogger(__name__)

class HypothesisListResponse(BaseModel):
    hypotheses: List[HypothesisSchema] = Field(default_factory=list)

class ScientificHypothesisAgent:
    def __init__(self, llm_provider: LLMProvider):
        self.llm = llm_provider
        prompt_file = PROMPTS_DIR / "hypothesis.md"
        self.system_prompt = prompt_file.read_text(encoding="utf-8") if prompt_file.exists() else "You are an expert scientific hypothesis generator."

    async def generate_hypotheses(
        self,
        research_question: str,
        gaps: List[ResearchGapSchema]
    ) -> List[HypothesisSchema]:
        gaps_summary = "\n\n".join(
            f"Gap [{g.category}]: {g.description}\nWhy Unresolved: {g.why_unresolved}\nPotential Contribution: {g.potential_contribution}"
            for g in gaps[:4]
        )

        user_prompt = f"""Formulate 2 to 4 rigorous, falsifiable scientific hypotheses to address the following research problem and identified gaps.
Research Question: "{research_question}"

Identified Gaps:
{gaps_summary}

Each hypothesis must explicitly define:
- `statement`: Precise, testable proposition
- `motivation`: Grounded theoretical or empirical reason
- `independent_variables`: Variables to manipulate
- `dependent_variables`: Variables to measure
- `control_variables`: Variables held constant
- `expected_outcome`: Projected empirical result
- `null_hypothesis`: Stated condition under which hypothesis is falsified
- `required_dataset`: Suggested public or standard benchmark dataset
- `required_baselines`: Minimum competitive baseline algorithms
- `evaluation_metrics`: Primary quantitative metrics
- `novelty`, `feasibility`, `testability`: Scores from 0.0 to 1.0
"""
        try:
            res = await self.llm.structured_generate(
                schema=HypothesisListResponse,
                prompt=user_prompt,
                system_prompt=self.system_prompt,
                max_tokens=1536,
            )
            if res.hypotheses:
                return res.hypotheses
            raise ValueError("LLM returned empty hypotheses list")
        except Exception as exc:
            logger.warning("Hypothesis LLM failed; using fallback hypotheses (%s).", type(exc).__name__)
            # Deterministic academic fallback
            return [
                HypothesisSchema(
                    statement=f"Integrating retrieval-aware verification into domain RAG reduces unsupported factual claims by at least 25% relative to unverified generation while maintaining retrieval latency under 500ms.",
                    motivation="Verifying retrieved claims against extracted paper evidence prior to synthesis enforces factual grounding and suppresses hallucinated statements.",
                    independent_variables=["Verification module presence", "Retrieval reranker weighting"],
                    dependent_variables=["Factual hallucination rate", "Answer faithfulness score", "End-to-end latency (ms)"],
                    control_variables=["Base LLM model", "Embedding model", "Prompt template", "Evaluation dataset"],
                    expected_outcome="Statistically significant improvement (p < 0.05) in citation correctness and groundedness.",
                    null_hypothesis="There is no statistically significant difference in factual accuracy between verified and unverified RAG outputs.",
                    required_dataset="PubMedQA / HotpotQA",
                    required_baselines=["Standard Dense RAG", "BM25 Keyword RAG"],
                    evaluation_metrics=["faithfulness_score", "factual_accuracy", "latency_ms"],
                    potential_risks=["Increased inference latency", "False negative claim rejection"],
                    novelty=0.86,
                    feasibility=0.88,
                    testability=0.95
                )
            ]
