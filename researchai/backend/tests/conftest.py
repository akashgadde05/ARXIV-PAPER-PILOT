import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from main import app
from database import Base, get_db
from config import settings
from services.llm_quota import quota_manager
from models.llm_usage import LLMQuotaSnapshot, LLMUsageEvent

TEST_DB_URL = "sqlite:///:memory:"
engine = create_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    Base.metadata.create_all(bind=engine)
    quota_manager._session_factory = TestingSessionLocal
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(autouse=True)
def clear_llm_quota_state(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_FALLBACK_MODELS", "openai/gpt-oss-120b")
    monkeypatch.setattr(settings, "GROQ_ENABLE_REQUEST_DEDUPLICATION", True)
    with TestingSessionLocal() as session:
        session.query(LLMUsageEvent).delete()
        session.query(LLMQuotaSnapshot).delete()
        session.commit()


@pytest.fixture
def db_session():
    session = TestingSessionLocal()
    yield session
    session.close()

@pytest.fixture
def client():
    return TestClient(app)
