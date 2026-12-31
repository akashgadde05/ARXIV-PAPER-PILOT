from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime

class ProjectStatus(str, Enum):
    CREATED = "CREATED"
    PLANNING = "PLANNING"
    LITERATURE_SEARCH = "LITERATURE_SEARCH"
    EVIDENCE_ANALYSIS = "EVIDENCE_ANALYSIS"
    GAP_ANALYSIS = "GAP_ANALYSIS"
    HYPOTHESIS_GENERATION = "HYPOTHESIS_GENERATION"
    EXPERIMENT_DESIGN = "EXPERIMENT_DESIGN"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    EVALUATING = "EVALUATING"
    VERIFYING = "VERIFYING"
    REPORT_GENERATION = "REPORT_GENERATION"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PAUSED = "PAUSED"

class EvidenceType(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    INFERRED = "INFERRED"
    UNVERIFIED = "UNVERIFIED"
    CONTRADICTED = "CONTRADICTED"

class IssueSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"

# ── Research Plan Schema ──
class ResearchPlan(BaseModel):
    research_question: str
    domain: str
    objectives: List[str] = Field(default_factory=list)
    search_queries: List[str] = Field(default_factory=list)
    required_evidence: List[str] = Field(default_factory=list)
    candidate_experiments: List[str] = Field(default_factory=list)
    evaluation_metrics: List[str] = Field(default_factory=list)
    potential_challenges: List[str] = Field(default_factory=list)

# ── Paper & Evidence Schemas ──
class PaperSchema(BaseModel):
    id: str
    title: str
    authors: List[str]
    abstract: str
    year: str
    url: str
    doi: Optional[str] = None
    venue: Optional[str] = None
    citation_count: Optional[int] = None
    source: str = "arxiv"
    relevance_score: Optional[float] = 1.0
    why_relevant: Optional[str] = None

class EvidenceSchema(BaseModel):
    id: Optional[str] = None
    paper_id: str
    chunk_id: Optional[str] = None
    claim: str
    evidence_text: str
    evidence_type: EvidenceType = EvidenceType.SUPPORTED
    confidence: float = Field(ge=0.0, le=1.0, default=0.85)
    citation: str
    page_number: Optional[int] = None

# ── Gap Schema ──
class ResearchGapSchema(BaseModel):
    id: Optional[str] = None
    category: str
    description: str
    supporting_paper_ids: List[str] = Field(default_factory=list)
    supporting_evidence: List[str] = Field(default_factory=list)
    why_unresolved: str
    potential_contribution: str
    novelty_score: float = Field(ge=0.0, le=1.0, default=0.8)
    confidence: float = Field(ge=0.0, le=1.0, default=0.8)

# ── Hypothesis Schema ──
class HypothesisSchema(BaseModel):
    id: Optional[str] = None
    statement: str
    motivation: str
    independent_variables: List[str] = Field(default_factory=list)
    dependent_variables: List[str] = Field(default_factory=list)
    control_variables: List[str] = Field(default_factory=list)
    expected_outcome: str
    null_hypothesis: str
    required_dataset: str
    required_baselines: List[str] = Field(default_factory=list)
    evaluation_metrics: List[str] = Field(default_factory=list)
    potential_risks: List[str] = Field(default_factory=list)
    novelty: float = Field(ge=0.0, le=1.0, default=0.85)
    feasibility: float = Field(ge=0.0, le=1.0, default=0.8)
    testability: float = Field(ge=0.0, le=1.0, default=0.9)
    status: str = "PROPOSED"

# ── Experiment Specification & Results ──
class ExperimentSpecSchema(BaseModel):
    id: Optional[str] = None
    name: str
    objective: str
    hypothesis_id: Optional[str] = None
    dataset: str
    baseline_models: List[str] = Field(default_factory=list)
    proposed_method: str
    metrics: List[str] = Field(default_factory=list)
    ablations: List[str] = Field(default_factory=list)
    seed: int = 42
    repetitions: int = 3
    code: Optional[str] = None

class MetricResult(BaseModel):
    metric_name: str
    metric_value: float
    baseline_value: Optional[float] = None
    delta: Optional[float] = None
    standard_deviation: Optional[float] = None
    is_statistically_significant: Optional[bool] = None

class ExperimentResultSchema(BaseModel):
    experiment_id: str
    status: str
    metrics: List[MetricResult] = Field(default_factory=list)
    logs: str = ""
    plot_artifacts: List[str] = Field(default_factory=list)
    duration_seconds: float = 0.0

# ── Verification / Critic Schemas ──
class VerificationIssue(BaseModel):
    severity: IssueSeverity
    claim_or_target: str
    description: str
    recommendation: str

class VerificationReportSchema(BaseModel):
    overall_status: str  # "PASS", "NEEDS_REVISION", "FAIL"
    quality_score: float = Field(ge=0.0, le=100.0)
    issues: List[VerificationIssue] = Field(default_factory=list)
    supported_claims_count: int = 0
    unsupported_claims_count: int = 0
    citation_fidelity_score: float = 1.0

# ── Project Schemas ──
class ProjectCreate(BaseModel):
    title: str
    research_question: str
    domain: Optional[str] = "Artificial Intelligence"

class ProjectResponse(BaseModel):
    id: str
    user_id: str
    title: str
    research_question: str
    domain: str
    status: ProjectStatus
    quality_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
