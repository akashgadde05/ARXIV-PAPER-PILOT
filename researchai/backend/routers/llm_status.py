from fastapi import APIRouter

from config import settings
from services.llm import (
    configured_groq_fallback_models,
    configured_provider_status,
    groq_request_deduplication_enabled,
    has_configured_llm_provider,
)
from services.llm_quota import quota_manager

router = APIRouter()


@router.get("/status")
def llm_status():
    providers = configured_provider_status()
    fallback_models = list(configured_groq_fallback_models())
    return {
        "configured": has_configured_llm_provider(),
        "providers": providers,
        "models": {
            "groq_primary": settings.GROQ_PRIMARY_MODEL or settings.GROQ_MODEL,
            "groq_fallback": fallback_models[0] if fallback_models else None,
            "groq_fallbacks": fallback_models,
            "gemini": settings.GEMINI_MODEL if providers["gemini"] else None,
        },
        "groq_max_concurrent_requests": settings.GROQ_MAX_CONCURRENT_REQUESTS,
        "groq_model_cooldown_enabled": settings.GROQ_ENABLE_MODEL_COOLDOWN,
        "groq_request_deduplication_enabled": groq_request_deduplication_enabled(),
        "quota": quota_manager.snapshot(),
    }
