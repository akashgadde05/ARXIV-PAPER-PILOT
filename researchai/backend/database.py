import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from config import settings

DATABASE_URL = settings.DATABASE_URL

# Handle SQLite vs Postgres engine arguments
connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    from models.entities import (
        Project, Paper, PaperChunk, Evidence,
        ResearchGap, Hypothesis, Experiment,
        ExperimentResult, AgentRun, Citation
    )
    from models.llm_usage import LLMQuotaSnapshot, LLMUsageEvent
    Base.metadata.create_all(bind=engine)
