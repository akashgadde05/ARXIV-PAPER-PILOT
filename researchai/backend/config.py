from pathlib import Path
import re
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

_GROQ_MODEL_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
DEFAULT_GROQ_FALLBACK_MODELS = "openai/gpt-oss-120b,qwen/qwen3.8-27b"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore"
    )

    PROJECT_NAME: str = "ResearchAI - Autonomous Research Scientist"
    VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"
    CORS_ALLOWED_ORIGINS: str = "http://localhost:3000"
    
    # LLM Settings
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    GROQ_PRIMARY_MODEL: Optional[str] = None
    GROQ_FALLBACK_MODEL: Optional[str] = None
    GROQ_FALLBACK_MODELS: Optional[str] = DEFAULT_GROQ_FALLBACK_MODELS
    GROQ_MAX_CONCURRENT_REQUESTS: int = Field(default=1, ge=1, le=64)
    GROQ_ENABLE_MODEL_COOLDOWN: bool = True
    GROQ_ENABLE_REQUEST_DEDUPLICATION: Optional[bool] = True
    PROBLEM_GENERATION_MODEL: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    DEFAULT_LLM_PROVIDER: str = "groq"
    DEFAULT_LLM_MODEL: str = "openai/gpt-oss-20b"
    LLM_TEMPERATURE: float = 0.3
    LLM_MAX_TOKENS: int = 600
    LLM_MAX_OUTPUT_TOKENS: int = Field(default=3072, ge=128, le=32768)
    LLM_PROBLEM_MAX_OUTPUT_TOKENS: int = Field(default=1536, ge=128, le=32768)
    LLM_GAP_MAX_OUTPUT_TOKENS: int = Field(default=1024, ge=128, le=32768)
    LLM_LITERATURE_MAX_OUTPUT_TOKENS: int = Field(default=2048, ge=128, le=32768)
    LLM_METHODOLOGY_MAX_OUTPUT_TOKENS: int = Field(default=1536, ge=128, le=32768)
    LLM_REPORT_MAX_OUTPUT_TOKENS: int = Field(default=3072, ge=128, le=32768)
    LLM_TIMEOUT_SECONDS: int = Field(default=60, ge=1, le=300)
    LLM_MAX_RETRIES: int = Field(default=1, ge=0, le=3)
    LLM_MAX_RETRY_DELAY_SECONDS: int = Field(default=60, ge=1, le=3600)
    LLM_ENABLE_GEMINI_FALLBACK: bool = True
    LLM_ENABLE_RESPONSE_CACHE: bool = True
    LLM_CACHE_TTL_SECONDS: int = Field(default=300, ge=1, le=86400)
    LLM_CACHE_MAX_ENTRIES: int = Field(default=256, ge=1, le=10000)
    LLM_ENABLE_REQUEST_DEDUPLICATION: bool = True
    LLM_QUOTA_SAFETY_MARGIN: float = Field(default=0.2, ge=0.0, le=0.9)
    LLM_REQUESTS_PER_MINUTE_LIMIT: Optional[int] = Field(default=None, ge=1)
    LLM_REQUESTS_PER_DAY_LIMIT: Optional[int] = Field(default=None, ge=1)
    LLM_TOKENS_PER_MINUTE_LIMIT: Optional[int] = Field(default=None, ge=1)
    LLM_TOKENS_PER_DAY_LIMIT: Optional[int] = Field(default=None, ge=1)
    LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = Field(default=3, ge=1, le=20)
    LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS: int = Field(default=30, ge=1, le=3600)
    RESEARCH_LOOP_COOLDOWN_SECONDS: float = 0.5
    DRAFT_SECTION_TEMPERATURE: float = 0.35
    
    # Database Settings
    DATABASE_URL: str = "sqlite:///./researchai.db"
    
    # Storage & Sandbox Settings
    SANDBOX_TIMEOUT_SECONDS: int = 120
    SANDBOX_MAX_MEMORY_MB: int = 1024
    ARTIFACTS_DIR: str = "./artifacts"
    
    # Supabase / Auth Settings
    SUPABASE_URL: Optional[str] = None
    SUPABASE_ANON_KEY: Optional[str] = None
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None

    @field_validator(
        "GROQ_MODEL",
        "GROQ_PRIMARY_MODEL",
        "GROQ_FALLBACK_MODEL",
        "PROBLEM_GENERATION_MODEL",
        "DEFAULT_LLM_MODEL",
    )
    @classmethod
    def validate_groq_model_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        model_id = value.strip()
        if not _GROQ_MODEL_ID.fullmatch(model_id):
            raise ValueError(f"Invalid Groq model identifier: {value!r}")
        return model_id

    @field_validator("GROQ_FALLBACK_MODELS")
    @classmethod
    def validate_groq_fallback_models(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        models = [model.strip() for model in value.split(",")]
        if any(not _GROQ_MODEL_ID.fullmatch(model) for model in models):
            raise ValueError("GROQ_FALLBACK_MODELS must be a comma-separated list of valid model IDs.")
        return ",".join(models)


settings = Settings()
