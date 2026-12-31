import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Text, Integer, Float, Boolean,
    DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from database import Base

def generate_uuid() -> str:
    return str(uuid.uuid4())

def utc_now():
    return datetime.now(timezone.utc)

class Project(Base):
    __tablename__ = "research_projects"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(128), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    research_question = Column(Text, nullable=False)
    domain = Column(String(100), default="Artificial Intelligence")
    status = Column(String(50), default="CREATED", nullable=False)
    plan = Column(JSON, nullable=True)
    quality_score = Column(Float, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    # Relationships
    papers = relationship("Paper", back_populates="project", cascade="all, delete-orphan")
    evidence = relationship("Evidence", back_populates="project", cascade="all, delete-orphan")
    gaps = relationship("ResearchGap", back_populates="project", cascade="all, delete-orphan")
    hypotheses = relationship("Hypothesis", back_populates="project", cascade="all, delete-orphan")
    experiments = relationship("Experiment", back_populates="project", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="project", cascade="all, delete-orphan")
    citations = relationship("Citation", back_populates="project", cascade="all, delete-orphan")


class Paper(Base):
    __tablename__ = "papers"

    id = Column(String(64), primary_key=True)  # arXiv ID or custom ID
    project_id = Column(String(36), ForeignKey("research_projects.id"), nullable=False, index=True)
    title = Column(Text, nullable=False)
    authors = Column(JSON, nullable=False)  # List[str]
    abstract = Column(Text, nullable=False)
    year = Column(String(10), default="N/A")
    doi = Column(String(100), nullable=True)
    arxiv_id = Column(String(64), nullable=True)
    url = Column(String(255), nullable=False)
    venue = Column(String(255), nullable=True)
    citation_count = Column(Integer, default=0)
    source = Column(String(50), default="arxiv")
    pdf_url = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="papers")
    chunks = relationship("PaperChunk", back_populates="paper", cascade="all, delete-orphan")
    evidence = relationship("Evidence", back_populates="paper", cascade="all, delete-orphan")


class PaperChunk(Base):
    __tablename__ = "paper_chunks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    paper_id = Column(String(64), ForeignKey("papers.id"), nullable=False, index=True)
    page_number = Column(Integer, nullable=True)
    section = Column(String(100), nullable=True)
    chunk_text = Column(Text, nullable=False)
    embedding = Column(JSON, nullable=True)  # Store vector embedding
    metadata_json = Column(JSON, nullable=True)

    paper = relationship("Paper", back_populates="chunks")


class Evidence(Base):
    __tablename__ = "evidence"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("research_projects.id"), nullable=False, index=True)
    paper_id = Column(String(64), ForeignKey("papers.id"), nullable=False, index=True)
    chunk_id = Column(String(36), ForeignKey("paper_chunks.id"), nullable=True)
    claim = Column(Text, nullable=False)
    evidence_text = Column(Text, nullable=False)
    evidence_type = Column(String(50), default="SUPPORTED")  # SUPPORTED, INFERRED, CONTRADICTED
    confidence = Column(Float, default=0.85)
    citation = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="evidence")
    paper = relationship("Paper", back_populates="evidence")


class ResearchGap(Base):
    __tablename__ = "research_gaps"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("research_projects.id"), nullable=False, index=True)
    category = Column(String(100), default="Generalization")
    description = Column(Text, nullable=False)
    supporting_evidence = Column(JSON, default=list)
    supporting_paper_ids = Column(JSON, default=list)
    why_unresolved = Column(Text, nullable=True)
    potential_contribution = Column(Text, nullable=True)
    confidence = Column(Float, default=0.8)
    novelty_score = Column(Float, default=0.8)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="gaps")


class Hypothesis(Base):
    __tablename__ = "hypotheses"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("research_projects.id"), nullable=False, index=True)
    statement = Column(Text, nullable=False)
    motivation = Column(Text, nullable=False)
    expected_outcome = Column(Text, nullable=False)
    null_hypothesis = Column(Text, nullable=False)
    independent_variables = Column(JSON, default=list)
    dependent_variables = Column(JSON, default=list)
    control_variables = Column(JSON, default=list)
    required_dataset = Column(String(100), nullable=True)
    required_baselines = Column(JSON, default=list)
    evaluation_metrics = Column(JSON, default=list)
    potential_risks = Column(JSON, default=list)
    confidence = Column(Float, default=0.85)
    status = Column(String(50), default="PROPOSED")  # PROPOSED, APPROVED, REJECTED, VALIDATED
    created_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="hypotheses")
    experiments = relationship("Experiment", back_populates="hypothesis")


class Experiment(Base):
    __tablename__ = "experiments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("research_projects.id"), nullable=False, index=True)
    hypothesis_id = Column(String(36), ForeignKey("hypotheses.id"), nullable=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    code = Column(Text, nullable=True)
    code_hash = Column(String(64), nullable=True)
    dataset = Column(String(100), nullable=True)
    seed = Column(Integer, default=42)
    config = Column(JSON, nullable=True)
    status = Column(String(50), default="QUEUED")  # QUEUED, RUNNING, SUCCESS, FAILED, CANCELLED
    logs = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    project = relationship("Project", back_populates="experiments")
    hypothesis = relationship("Hypothesis", back_populates="experiments")
    results = relationship("ExperimentResult", back_populates="experiment", cascade="all, delete-orphan")


class ExperimentResult(Base):
    __tablename__ = "experiment_results"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    experiment_id = Column(String(36), ForeignKey("experiments.id"), nullable=False, index=True)
    metric_name = Column(String(100), nullable=False)
    metric_value = Column(Float, nullable=False)
    baseline_value = Column(Float, nullable=True)
    delta = Column(Float, nullable=True)
    artifact_path = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=utc_now)

    experiment = relationship("Experiment", back_populates="results")


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("research_projects.id"), nullable=False, index=True)
    agent_name = Column(String(100), nullable=False)
    input_data = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    status = Column(String(50), default="SUCCESS")
    latency_ms = Column(Float, default=0.0)
    token_usage = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="agent_runs")


class Citation(Base):
    __tablename__ = "citations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("research_projects.id"), nullable=False, index=True)
    paper_id = Column(String(64), ForeignKey("papers.id"), nullable=False)
    citation_key = Column(String(100), nullable=False)
    style = Column(String(20), default="IEEE")
    formatted_text = Column(Text, nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    project = relationship("Project", back_populates="citations")
