from sqlalchemy import Boolean, Column, Float, Integer, String, UniqueConstraint

from database import Base


class LLMQuotaSnapshot(Base):
    __tablename__ = "llm_quota_snapshots"

    provider = Column(String(32), primary_key=True)
    model = Column(String(160), primary_key=True)
    remaining_requests = Column(Integer, nullable=True)
    remaining_tokens = Column(Integer, nullable=True)
    requests_reset_at = Column(Float, nullable=True)
    tokens_reset_at = Column(Float, nullable=True)
    consecutive_failures = Column(Integer, nullable=False, default=0)
    circuit_open_until = Column(Float, nullable=True)
    updated_at = Column(Float, nullable=False)


class LLMUsageEvent(Base):
    __tablename__ = "llm_usage_events"
    __table_args__ = (
        UniqueConstraint("request_key", name="uq_llm_usage_request_key"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    request_key = Column(String(64), nullable=False)
    provider = Column(String(32), nullable=False, index=True)
    model = Column(String(160), nullable=False, index=True)
    occurred_at = Column(Float, nullable=False, index=True)
    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)
    succeeded = Column(Boolean, nullable=False)
    status_code = Column(Integer, nullable=True)
