import threading
import time
from types import SimpleNamespace

import httpx
import pytest
from groq import RateLimitError

from config import settings
from models.llm_usage import LLMQuotaSnapshot
from services.llm_errors import LLMQuotaExceededError, LLMUnavailableError
from services import llm
from services.llm_quota import quota_manager


def test_quota_limits_apply_safety_margin(monkeypatch):
    monkeypatch.setattr(settings, "LLM_QUOTA_SAFETY_MARGIN", 0.2)
    monkeypatch.setattr(settings, "LLM_TOKENS_PER_MINUTE_LIMIT", 100)
    monkeypatch.setattr(settings, "LLM_TOKENS_PER_DAY_LIMIT", None)
    monkeypatch.setattr(settings, "LLM_REQUESTS_PER_MINUTE_LIMIT", None)
    monkeypatch.setattr(settings, "LLM_REQUESTS_PER_DAY_LIMIT", None)

    quota_manager.check_request("test-provider", "test-model", 40, 40)

    with pytest.raises(LLMQuotaExceededError, match="tokens per minute"):
        quota_manager.check_request("test-provider", "test-model", 40, 41)


def test_provider_quota_headers_are_persisted():
    quota_manager.record(
        "test-provider",
        "test-model",
        headers={
            "x-ratelimit-remaining-requests": "12",
            "x-ratelimit-reset-requests": "30s",
            "x-ratelimit-remaining-tokens": "900",
            "x-ratelimit-reset-tokens": "1m",
        },
        usage=SimpleNamespace(prompt_tokens=20, completion_tokens=30),
        succeeded=True,
        status_code=200,
    )

    snapshot = next(
        item
        for item in quota_manager.snapshot()
        if item["provider"] == "test-provider" and item["model"] == "test-model"
    )
    assert snapshot["remaining_requests"] == 12
    assert snapshot["remaining_tokens"] == 900
    assert snapshot["requests_reset_at"] is not None
    assert snapshot["tokens_reset_at"] is not None


def test_circuit_breaker_opens_after_configured_failures(monkeypatch):
    monkeypatch.setattr(settings, "LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD", 2)

    quota_manager.record(
        "test-provider",
        "test-model",
        succeeded=False,
        status_code=503,
    )
    quota_manager.record(
        "test-provider",
        "test-model",
        succeeded=False,
        status_code=503,
    )

    with pytest.raises(LLMUnavailableError, match="temporarily unavailable"):
        quota_manager.check_request("test-provider", "test-model", 1, 1)


def test_qwen_quota_cooldown_expires(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_ENABLE_MODEL_COOLDOWN", True)
    quota_manager.record(
        "groq",
        "qwen/qwen3.8-27b",
        headers={"retry-after": "30"},
        succeeded=False,
        status_code=429,
    )

    with pytest.raises(LLMQuotaExceededError, match="temporarily unavailable") as exc:
        quota_manager.check_request("groq", "qwen/qwen3.8-27b", 1, 1)
    assert exc.value.retry_after_seconds is not None

    with quota_manager._session_factory() as session:
        snapshot = session.get(LLMQuotaSnapshot, ("groq", "qwen/qwen3.8-27b"))
        snapshot.circuit_open_until = time.time() - 1
        session.commit()

    quota_manager.check_request("groq", "qwen/qwen3.8-27b", 1, 1)


def test_groq_otpm_retry_delay_from_error_body_is_persisted(monkeypatch):
    monkeypatch.setattr(settings, "LLM_MAX_RETRIES", 0)
    provider_message = (
        "Rate limit reached for model qwen/qwen3.8-27b on output tokens per minute "
        "(OTPM): Limit 1000, Used 864, Requested 389. Please try again in 15.18s."
    )
    provider_response = httpx.Response(
        429,
        request=httpx.Request(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions",
        ),
        json={"error": {"message": provider_message}},
    )
    rate_limit_error = RateLimitError(
        "Error code: 429",
        response=provider_response,
        body=provider_response.json(),
    )

    class FakeCompletions:
        def create(self, **kwargs):
            raise rate_limit_error

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    with_raw_response=FakeCompletions()
                )
            )

    monkeypatch.setattr(llm, "Groq", FakeGroq)

    with pytest.raises(RateLimitError):
        llm.groq_chat_completion(
            "test-key",
            model="qwen/qwen3.8-27b",
            messages=[{"role": "user", "content": "Return JSON."}],
            max_tokens=50,
        )

    with pytest.raises(LLMQuotaExceededError) as exc:
        quota_manager.check_request("groq", "qwen/qwen3.8-27b", 1, 1)
    assert 15.0 <= exc.value.retry_after_seconds <= 15.2


def test_qwen_output_budget_uses_provider_reported_remaining_tokens(monkeypatch):
    monkeypatch.setattr(settings, "LLM_QUOTA_SAFETY_MARGIN", 0.2)
    monkeypatch.setattr(settings, "LLM_MAX_RETRIES", 0)
    quota_manager.record(
        "groq",
        "qwen/qwen3.8-27b",
        headers={
            "x-ratelimit-remaining-tokens": "900",
            "x-ratelimit-reset-tokens": "60s",
        },
        succeeded=True,
        status_code=200,
    )
    captured = {}
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content='{"ok":true}'),
                finish_reason="stop",
            )
        ],
        usage=None,
    )

    class FakeCompletions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(headers={}, parse=lambda: response)

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    with_raw_response=FakeCompletions()
                )
            )

    monkeypatch.setattr(llm, "Groq", FakeGroq)
    llm.groq_chat_completion(
        "test-key",
        model="qwen/qwen3.8-27b",
        messages=[{"role": "user", "content": "x" * 400}],
        max_completion_tokens=12000,
    )

    # 900 reported tokens less the 20% safety margin and 100 estimated prompt tokens.
    assert captured["max_completion_tokens"] == 620


def test_qwen_does_not_send_when_reported_tokens_cannot_cover_prompt(monkeypatch):
    monkeypatch.setattr(settings, "LLM_QUOTA_SAFETY_MARGIN", 0.2)
    quota_manager.record(
        "groq",
        "qwen/qwen3.8-27b",
        headers={
            "x-ratelimit-remaining-tokens": "100",
            "x-ratelimit-reset-tokens": "60s",
        },
        succeeded=True,
        status_code=200,
    )
    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    with_raw_response=SimpleNamespace(
                        create=lambda **args: pytest.fail(
                            "quota preflight must prevent the provider request"
                        )
                    )
                )
            )

    monkeypatch.setattr(llm, "Groq", FakeGroq)

    with pytest.raises(LLMQuotaExceededError, match="insufficient provider-reported"):
        llm.groq_chat_completion(
            "test-key",
            model="qwen/qwen3.8-27b",
            messages=[{"role": "user", "content": "x" * 400}],
            max_completion_tokens=12000,
        )


def test_concurrent_reservations_cannot_overspend_model_quota(monkeypatch):
    monkeypatch.setattr(settings, "LLM_QUOTA_SAFETY_MARGIN", 0.0)
    monkeypatch.setattr(settings, "LLM_TOKENS_PER_MINUTE_LIMIT", 100)
    monkeypatch.setattr(settings, "LLM_TOKENS_PER_DAY_LIMIT", None)
    monkeypatch.setattr(settings, "LLM_REQUESTS_PER_MINUTE_LIMIT", None)
    monkeypatch.setattr(settings, "LLM_REQUESTS_PER_DAY_LIMIT", None)
    results = []
    results_lock = threading.Lock()

    def reserve_request():
        try:
            result = quota_manager.reserve("groq", "qwen/qwen3.8-27b", 10, 50)
        except LLMQuotaExceededError:
            result = None
        with results_lock:
            results.append(result)

    threads = [threading.Thread(target=reserve_request) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=2)

    reservations = [result for result in results if result]
    assert len(reservations) == 1
    assert all(not thread.is_alive() for thread in threads)

    quota_manager.release_reservation(reservations[0])
