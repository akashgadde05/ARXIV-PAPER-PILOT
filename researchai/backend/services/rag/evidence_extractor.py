from typing import List, Dict, Any, Optional
import logging
from pydantic import BaseModel, Field
from schemas.research import EvidenceSchema, EvidenceType
from services.llm import LLMProvider
logger = logging.getLogger(__name__)

class ExtractedEvidenceList(BaseModel):
    items: List[EvidenceSchema] = Field(default_factory=list)

class EvidenceExtractionAgent:
    def __init__(self, llm_provider: LLMProvider):
        self.llm = llm_provider

    async def extract_from_chunks(
        self,
        paper_id: str,
        paper_title: str,
        chunks: List[Dict[str, Any]],
        research_question: Optional[str] = None
    ) -> List[EvidenceSchema]:
        """Extracts structured evidence items linked to specific paper chunks and page numbers."""
        evidence_items: List[EvidenceSchema] = []

        # Focus extraction on key methodology, results, and limitations sections
        key_chunks = [
            c for c in chunks 
            if c.get("section") in ["Methodology", "Results", "Abstract", "Limitations", "Experiments", "General"]
        ][:8]

        if not key_chunks:
            key_chunks = chunks[:5]

        combined_chunk_text = "\n\n".join(
            f"[Page {c.get('page_number', 1)} | Section: {c.get('section', 'General')}]\n{c.get('chunk_text', '')}"
            for c in key_chunks
        )

        prompt = f"""You are an expert scientific evidence extraction agent.
Analyze the following excerpts from the paper "{paper_title}" (ID: {paper_id}).
Research context/question: {research_question or 'General scientific inquiry'}

Extract 3 to 6 precise, evidence-grounded scientific claims from the text.
Each item must contain:
1. `paper_id`: Must be "{paper_id}"
2. `claim`: A clear, factual claim (e.g., 'Method X achieves 89.2% accuracy on benchmark Y')
3. `evidence_text`: Verbatim quote or direct factual excerpt from the paper supporting the claim
4. `evidence_type`: SUPPORTED, PARTIALLY_SUPPORTED, INFERRED, UNVERIFIED, or CONTRADICTED
5. `confidence`: Float between 0.0 and 1.0 representing certainty grounded in the text
6. `citation`: Formatted citation string e.g. "{paper_title}, p. X"
7. `page_number`: Integer page number where the claim appears

Paper Text:
{combined_chunk_text}
"""

        try:
            res = await self.llm.structured_generate(
                schema=ExtractedEvidenceList,
                prompt=prompt,
                system_prompt="You are a rigorous evidence extraction scientist. Extract verifiable empirical claims only.",
                max_tokens=1536,
            )
            evidence_items = res.items
        except Exception as exc:
            logger.warning("Evidence extraction LLM failed; using heuristic extraction (%s).", type(exc).__name__)
            # Resilient fallback: heuristic claim extraction
            for c in key_chunks[:3]:
                text = c.get("chunk_text", "")
                sentences = [s.strip() for s in text.split(".") if len(s.strip()) > 30]
                if sentences:
                    evidence_items.append(EvidenceSchema(
                        paper_id=paper_id,
                        chunk_id=c.get("chunk_id"),
                        claim=f"In {paper_title}: {sentences[0]}.",
                        evidence_text=sentences[0],
                        evidence_type=EvidenceType.SUPPORTED,
                        confidence=0.85,
                        citation=f"{paper_title} (arXiv:{paper_id})",
                        page_number=c.get("page_number", 1)
                    ))

        return evidence_items
