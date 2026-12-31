import pytest
import asyncio
import threading
import time
from types import SimpleNamespace
from pydantic import ValidationError
from config import Settings
from services import llm
from services.llm import GroqProvider, LLMResponse, LLMUsage, MockProvider
from main import parse_cors_origins
from schemas.research import ProjectStatus, ResearchPlan


def test_identical_concurrent_llm_requests_are_coalesced(monkeypatch):
    entered_provider = threading.Event()
    release_provider = threading.Event()
    calls = []

    def fake_chain(api_key, completion_args):
        calls.append(completion_args)
        entered_provider.set()
        assert release_provider.wait(timeout=2)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(message=SimpleNamespace(content="shared response"))
            ],
            usage=None,
            model="test-model",
            provider="groq",
        )

    monkeypatch.setattr(llm, "_run_completion_chain", fake_chain)
    monkeypatch.setattr(llm.settings, "LLM_ENABLE_REQUEST_DEDUPLICATION", True)
    results = []

    def request():
        results.append(
            llm.groq_chat_completion_with_fallback(
                "test-key",
                model="test-model",
                messages=[{"role": "user", "content": "same request"}],
                max_tokens=50,
            )
        )

    first = threading.Thread(target=request)
    second = threading.Thread(target=request)
    first.start()
    assert entered_provider.wait(timeout=2)
    second.start()
    time.sleep(0.02)
    release_provider.set()
    first.join(timeout=2)
    second.join(timeout=2)

    assert not first.is_alive()
    assert not second.is_alive()
    assert len(calls) == 1
    assert [result.choices[0].message.content for result in results] == [
        "shared response",
        "shared response",
    ]


def test_groq_deduplication_setting_overrides_legacy_flag(monkeypatch):
    calls = []

    def fake_chain(api_key, completion_args):
        calls.append(completion_args)
        return "response"

    monkeypatch.setattr(llm, "_run_completion_chain", fake_chain)
    monkeypatch.setattr(llm.settings, "LLM_ENABLE_REQUEST_DEDUPLICATION", True)
    monkeypatch.setattr(llm.settings, "GROQ_ENABLE_REQUEST_DEDUPLICATION", False)

    for _ in range(2):
        llm.groq_chat_completion_with_fallback(
            "test-key",
            model="test-model",
            messages=[{"role": "user", "content": "same request"}],
        )

    assert len(calls) == 2


def test_structured_generation_caches_only_validated_output(monkeypatch):
    valid_json = (
        '{"research_question":"How does verification affect accuracy?",'
        '"domain":"AI","objectives":["Measure verification impact"],'
        '"search_queries":["AI verification"],"required_evidence":["accuracy"],'
        '"candidate_experiments":["Compare verified and unverified systems"],'
        '"evaluation_metrics":["accuracy"],"potential_challenges":["latency"]}'
    )

    class CountingProvider(MockProvider):
        def __init__(self):
            super().__init__(valid_json)
            self.calls = 0

        async def generate(self, *args, **kwargs):
            self.calls += 1
            return await super().generate(*args, **kwargs)

    provider = CountingProvider()
    with llm._STRUCTURED_CACHE_LOCK:
        llm._STRUCTURED_CACHE.clear()
    monkeypatch.setattr(llm.settings, "LLM_ENABLE_RESPONSE_CACHE", True)

    first = asyncio.run(
        provider.structured_generate(ResearchPlan, "Build a verification plan.")
    )
    second = asyncio.run(
        provider.structured_generate(ResearchPlan, "Build a verification plan.")
    )

    assert first == second
    assert provider.calls == 1


def test_settings_use_dotenv_when_process_environment_key_is_empty(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("GROQ_API_KEY=dotenv-test-key\n", encoding="utf-8")
    monkeypatch.setenv("GROQ_API_KEY", "")

    settings = Settings(_env_file=env_file)

    assert settings.GROQ_API_KEY == "dotenv-test-key"


def test_root_health_check(client):
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["agentic"] is True


def test_llm_status_reports_configuration_without_exposing_credentials(client, monkeypatch):
    monkeypatch.setattr(llm.settings, "GROQ_API_KEY", "groq-secret")
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "gemini-secret")
    monkeypatch.setattr(
        llm.settings,
        "GROQ_FALLBACK_MODELS",
        "openai/gpt-oss-120b,qwen/qwen3.8-27b",
    )

    response = client.get("/llm/status")

    assert response.status_code == 200
    status = response.json()
    assert status["configured"] is True
    assert status["providers"] == {"groq": True, "gemini": True}
    assert status["models"]["groq_fallbacks"] == [
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
    ]
    assert "groq-secret" not in response.text
    assert "gemini-secret" not in response.text


def test_settings_validate_configured_groq_model_ids():
    settings = Settings(
        _env_file=None,
        GROQ_PRIMARY_MODEL="openai/gpt-oss-20b",
        GROQ_FALLBACK_MODELS="openai/gpt-oss-120b,qwen/qwen3.8-27b",
    )

    assert settings.GROQ_PRIMARY_MODEL == "openai/gpt-oss-20b"
    assert settings.GROQ_FALLBACK_MODELS == (
        "openai/gpt-oss-120b,qwen/qwen3.8-27b"
    )
    with pytest.raises(ValidationError, match="valid model IDs"):
        Settings(_env_file=None, GROQ_FALLBACK_MODELS="qwen/no model")


def test_cors_origins_require_an_explicit_allowlist():
    assert parse_cors_origins("http://localhost:3000, https://research.example") == [
        "http://localhost:3000",
        "https://research.example",
    ]

    with pytest.raises(ValueError, match="explicit frontend origins"):
        parse_cors_origins("*")

    with pytest.raises(ValueError, match="explicit frontend origins"):
        parse_cors_origins(" , ")

def test_project_crud_lifecycle(client):
    # 1. Create project
    create_payload = {
        "title": "Autonomous Verification in Domain RAG",
        "research_question": "Can retrieval-aware verification reduce hallucinations in domain-specific RAG?",
        "domain": "Natural Language Processing"
    }
    res = client.post("/projects/", json=create_payload, headers={"X-User-Id": "test-user-123"})
    assert res.status_code == 200, res.text
    created = res.json()
    project_id = created["id"]
    assert created["title"] == create_payload["title"]
    assert created["status"] == ProjectStatus.CREATED.value
    assert created["user_id"] == "test-user-123"

    # 2. List projects
    list_res = client.get("/projects/", headers={"X-User-Id": "test-user-123"})
    assert list_res.status_code == 200
    projects_list = list_res.json()
    assert any(p["id"] == project_id for p in projects_list)

    # 3. Get single project
    get_res = client.get(f"/projects/{project_id}", headers={"X-User-Id": "test-user-123"})
    assert get_res.status_code == 200
    detail = get_res.json()
    assert detail["id"] == project_id
    assert detail["papers_count"] == 0

    # 4. Update status
    patch_res = client.patch(
        f"/projects/{project_id}/status?status={ProjectStatus.PLANNING.value}",
        headers={"X-User-Id": "test-user-123"}
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == ProjectStatus.PLANNING.value

    # 5. Delete project
    del_res = client.delete(f"/projects/{project_id}", headers={"X-User-Id": "test-user-123"})
    assert del_res.status_code == 200
    
    # 6. Verify 404 after deletion
    get_again = client.get(f"/projects/{project_id}", headers={"X-User-Id": "test-user-123"})
    assert get_again.status_code == 404

def test_mock_llm_provider_and_structured_generation():
    mock_json = '{"research_question": "What is the effect of verification?", "domain": "AI", "objectives": ["Obj 1"], "search_queries": ["query 1"], "required_evidence": ["metrics"], "candidate_experiments": ["exp 1"], "evaluation_metrics": ["accuracy"], "potential_challenges": ["latency"]}'
    provider = MockProvider(canned_response=mock_json)
    
    plan = asyncio.run(provider.structured_generate(
        schema=ResearchPlan,
        prompt="Create a research plan for AI verification"
    ))
    assert isinstance(plan, ResearchPlan)
    assert plan.domain == "AI"
    assert len(plan.objectives) == 1


def test_groq_request_uses_timeout_and_disables_sdk_retries(monkeypatch):
    captured = {}
    expected_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="response"),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2),
    )

    class FakeCompletions:
        def create(self, **kwargs):
            captured["completion"] = kwargs
            return SimpleNamespace(
                headers={},
                parse=lambda: expected_response,
            )

    class FakeGroq:
        def __init__(self, **kwargs):
            captured["client"] = kwargs
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(with_raw_response=FakeCompletions())
            )

    monkeypatch.setattr(llm, "Groq", FakeGroq)

    # Use a known free-tier model so _resolve_model passes it through unchanged.
    response = llm.groq_chat_completion(
        "test-key",
        model="openai/gpt-oss-20b",
        messages=[],
        max_tokens=10,
    )

    assert response.choices[0].message.content == "response"
    assert captured["client"]["max_retries"] == 0
    assert captured["client"]["timeout"] == llm.settings.LLM_TIMEOUT_SECONDS
    assert captured["completion"]["model"] == "openai/gpt-oss-20b"
    assert captured["completion"]["max_completion_tokens"] == 10


def test_groq_quota_reservation_happens_after_concurrency_slot_is_acquired(monkeypatch):
    events = []
    expected_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="response"),
                finish_reason="stop",
            )
        ],
        usage=None,
    )

    class FakeSemaphore:
        def acquire(self):
            events.append("acquire")

        def release(self):
            events.append("release")

    class FakeCompletions:
        def create(self, **kwargs):
            events.append("request")
            return SimpleNamespace(headers={}, parse=lambda: expected_response)

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    with_raw_response=FakeCompletions()
                )
            )

    def fake_reserve(*args, **kwargs):
        events.append("reserve")
        return "reservation"

    monkeypatch.setattr(llm, "Groq", FakeGroq)
    monkeypatch.setattr(llm, "_GROQ_REQUEST_LIMIT", FakeSemaphore())
    monkeypatch.setattr(
        llm.quota_manager,
        "reserve_with_output_budget",
        lambda *args, **kwargs: (fake_reserve(*args, **kwargs), args[-1]),
    )
    monkeypatch.setattr(llm.quota_manager, "record", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        llm.quota_manager,
        "release_reservation",
        lambda *args, **kwargs: None,
    )

    llm.groq_chat_completion(
        "test-key",
        model="qwen/qwen3.8-27b",
        messages=[{"role": "user", "content": "Return JSON."}],
        max_tokens=50,
    )

    assert events == ["acquire", "reserve", "request", "release"]


def test_configured_model_is_not_rewritten(monkeypatch):
    captured = {}

    class FakeCompletions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                headers={},
                parse=lambda: SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(content="response"),
                            finish_reason="stop",
                        )
                    ],
                    usage=None,
                ),
            )

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(with_raw_response=FakeCompletions())
            )

    monkeypatch.setattr(llm, "Groq", FakeGroq)

    llm.groq_chat_completion(
        "test-key",
        model="provider/model",
        messages=[],
        max_tokens=10,
    )

    assert captured["model"] == "provider/model"
    assert "reasoning_effort" not in captured
    assert "reasoning_format" not in captured


def test_quota_wait_retries_completion_chain_three_times(monkeypatch):
    sleeps = []
    calls = 0

    def fake_chain(api_key, args):
        nonlocal calls
        calls += 1
        raise llm.LLMQuotaExceededError(
            "Groq quota exhausted",
            retry_after_seconds=2,
        )

    monkeypatch.setattr(llm, "_run_completion_chain", fake_chain)
    monkeypatch.setattr(llm.time, "sleep", sleeps.append)
    monkeypatch.setattr(llm.settings, "GROQ_ENABLE_REQUEST_DEDUPLICATION", False)

    with pytest.raises(llm.LLMQuotaExceededError):
        llm.groq_chat_completion_with_fallback(
            "test-key",
            model="openai/gpt-oss-20b",
            messages=[{"role": "user", "content": "Generate a response."}],
        )

    assert calls == 3
    assert sleeps == [2.0, 2.0]


def test_groq_primary_success_does_not_call_fallback_models(monkeypatch):
    calls = []

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="primary response"))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    monkeypatch.setattr(
        llm.settings,
        "GROQ_FALLBACK_MODELS",
        "openai/gpt-oss-120b,qwen/qwen3.8-27b",
    )

    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": "Generate a response."}],
        max_tokens=50,
    )

    assert response.choices[0].message.content == "primary response"
    assert calls == ["openai/gpt-oss-20b"]


def test_groq_model_unavailable_uses_fallback(monkeypatch):
    calls = []

    class ModelUnavailable(Exception):
        status_code = 404

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == "llama-3.3-70b-versatile":
            raise ModelUnavailable("model unavailable")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="fallback text"))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    # Configured model names are preserved; the explicit fallback is used only
    # after the primary model reports an unavailable-model response.
    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": "Generate a response."}],
        max_tokens=150,
    )

    assert response.choices[0].message.content == "fallback text"
    assert calls == ["llama-3.3-70b-versatile", "openai/gpt-oss-120b"]


def test_placeholder_gemini_key_is_not_used_for_fallback(monkeypatch):
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "your_gemini_key_here")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        raise RateLimited("quota reached")

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    monkeypatch.setattr(
        llm,
        "_gemini_chat_completion",
        lambda *args: pytest.fail("placeholder key must not call Gemini"),
    )

    with pytest.raises(RateLimited):
        llm.groq_chat_completion_with_fallback(
            "test-key",
            model="openai/gpt-oss-20b",
            messages=[{"role": "user", "content": "Generate a response."}],
            max_tokens=150,
        )

    assert calls == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]


def test_gemini_chat_sends_api_key_in_header(monkeypatch):
    captured = {}

    class FakeResponse:
        status_code = 200
        headers = {}

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "candidates": [
                    {"content": {"parts": [{"text": "Gemini result"}]}}
                ]
            }

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def post(self, url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return FakeResponse()

    monkeypatch.setattr(llm.httpx, "Client", FakeClient)
    response = llm._gemini_chat_completion(
        "test-gemini-key",
        {
            "messages": [{"role": "user", "content": "Return JSON."}],
            "max_tokens": 100,
        },
    )

    assert response.choices[0].message.content == "Gemini result"
    assert captured["headers"] == {"x-goog-api-key": "test-gemini-key"}
    assert "test-gemini-key" not in captured["url"]
    assert "params" not in captured


def test_groq_rate_limit_is_not_retried_on_the_same_model(monkeypatch):
    sleeps = []
    calls = []

    class RateLimited(Exception):
        status_code = 429

        def __init__(self):
            self.response = SimpleNamespace(
                status_code=429,
                headers={"retry-after": "7.8"},
            )

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                raise RateLimited()
            return SimpleNamespace(headers={}, parse=lambda: expected_response)

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(with_raw_response=FakeCompletions())
            )

    monkeypatch.setattr(llm, "Groq", FakeGroq)
    monkeypatch.setattr(llm.time, "sleep", sleeps.append)

    with pytest.raises(RateLimited):
        llm.groq_chat_completion(
            "test-key",
            model="openai/gpt-oss-20b",
            messages=[{"role": "user", "content": "Return JSON."}],
            max_tokens=150,
        )

    assert sleeps == []
    assert len(calls) == 1
    assert calls[0]["max_completion_tokens"] == 150
    assert calls[0]["messages"][0]["content"] == "Return JSON."


def test_groq_rate_limit_message_delay_is_parsed():
    error = RuntimeError("Please try again in 7.8s")
    assert llm._retry_after_seconds(error) == 7.8
    assert llm._retry_after_seconds(RuntimeError("Retry after 8")) == 8.0


def test_fast_oss_rate_limit_falls_back_to_reasoning_model(monkeypatch):
    calls = []
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(llm.settings, "GROQ_FALLBACK_MODEL", "openai/gpt-oss-120b")

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs)
        if kwargs["model"] == "openai/gpt-oss-20b":
            raise RateLimited("quota reached")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok":true}'))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    response = asyncio.run(
        GroqProvider(api_key="test-key").generate(
            prompt="Return JSON.",
            max_tokens=150,
            model="openai/gpt-oss-20b",
        )
    )

    assert response.text == '{"ok":true}'
    assert response.usage.model == "openai/gpt-oss-120b"
    assert [call["model"] for call in calls] == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
    ]
    assert all(call["max_completion_tokens"] == 150 for call in calls)


def test_both_oss_models_exhausted_then_qwen_succeeds(monkeypatch):
    calls = []
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(
        llm.settings,
        "GROQ_FALLBACK_MODELS",
        "openai/gpt-oss-120b,qwen/qwen3.8-27b",
    )

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        model = kwargs["model"]
        calls.append(model)
        if model != "qwen/qwen3.8-27b":
            raise RateLimited("model quota exhausted")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok":true}'))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": "Return JSON."}],
        max_tokens=100,
    )

    assert response.choices[0].message.content == '{"ok":true}'
    assert response.model == "qwen/qwen3.8-27b"
    assert calls == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
    ]


def test_all_models_exhausted_are_attempted_once(monkeypatch):
    calls = []
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(
        llm.settings,
        "GROQ_FALLBACK_MODELS",
        "openai/gpt-oss-120b,qwen/qwen3.8-27b,qwen/qwen3.8-27b,openai/gpt-oss-20b",
    )

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        raise RateLimited("quota exhausted")

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)

    with pytest.raises(RateLimited):
        llm.groq_chat_completion_with_fallback(
            "test-key",
            model="openai/gpt-oss-20b",
            messages=[{"role": "user", "content": "Return JSON."}],
            max_tokens=100,
        )

    assert calls == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
    ]


def test_qwen_empty_completion_moves_to_controlled_fallback_error(monkeypatch):
    calls = []
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(
        llm.settings,
        "GROQ_FALLBACK_MODELS",
        "openai/gpt-oss-120b,qwen/qwen3.8-27b",
    )

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        model = kwargs["model"]
        calls.append(model)
        if model != "qwen/qwen3.8-27b":
            raise RateLimited("quota exhausted")
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=""),
                    finish_reason="stop",
                )
            ],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)

    with pytest.raises(llm.LLMFallbackError):
        llm.groq_chat_completion_with_fallback(
            "test-key",
            model="openai/gpt-oss-20b",
            messages=[{"role": "user", "content": "Return JSON."}],
            max_tokens=100,
        )

    assert calls == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
    ]


def test_fallback_chain_skips_qwen_while_its_quota_cooldown_is_active(monkeypatch):
    calls = []
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(llm.settings, "GROQ_ENABLE_MODEL_COOLDOWN", True)
    monkeypatch.setattr(
        llm.settings,
        "GROQ_FALLBACK_MODELS",
        "openai/gpt-oss-120b,qwen/qwen3.8-27b",
    )
    llm.quota_manager.record(
        "groq",
        "qwen/qwen3.8-27b",
        headers={"retry-after": "30"},
        succeeded=False,
        status_code=429,
    )

    class RateLimited(Exception):
        status_code = 429

        def __init__(self):
            self.response = SimpleNamespace(
                status_code=429,
                headers={"retry-after": "30"},
            )

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(kwargs["model"])
            raise RateLimited()

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    with_raw_response=FakeCompletions()
                )
            )

    monkeypatch.setattr(llm, "Groq", FakeGroq)
    monkeypatch.setattr(llm.time, "sleep", lambda _seconds: None)

    with pytest.raises(llm.LLMQuotaExceededError):
        llm.groq_chat_completion_with_fallback(
            "test-key",
            model="openai/gpt-oss-20b",
            messages=[{"role": "user", "content": "Return JSON."}],
            max_tokens=50,
        )

    assert calls == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]


def test_qwen_structured_json_is_pydantic_validated(monkeypatch):
    valid_json = (
        '{"research_question":"How does verification affect accuracy?",'
        '"domain":"AI","objectives":["Measure verification impact"],'
        '"search_queries":["AI verification"],"required_evidence":["accuracy"],'
        '"candidate_experiments":["Compare verified and unverified systems"],'
        '"evaluation_metrics":["accuracy"],"potential_challenges":["latency"]}'
    )
    captured = {}

    def fake_groq_request(api_key, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=valid_json))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)

    plan = asyncio.run(
        GroqProvider(api_key="test-key").structured_generate(
            ResearchPlan,
            "Create a verification plan.",
            model="qwen/qwen3.8-27b",
            retries=0,
        )
    )

    assert isinstance(plan, ResearchPlan)
    assert plan.domain == "AI"
    assert captured["model"] == "qwen/qwen3.8-27b"
    assert captured["response_format"]["type"] == "json_schema"


def test_qwen_malformed_structured_json_raises_validation_error(monkeypatch):
    def fake_groq_request(api_key, **kwargs):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="not JSON"))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)

    with pytest.raises(llm.StructuredOutputError, match="valid ResearchPlan"):
        asyncio.run(
            GroqProvider(api_key="test-key").structured_generate(
                ResearchPlan,
                "Return a malformed verification plan for test coverage.",
                model="qwen/qwen3.8-27b",
                retries=0,
            )
        )


def test_qwen_request_uses_supported_token_field_without_oss_only_parameters(monkeypatch):
    captured = {}
    expected_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="Qwen response"),
                finish_reason="stop",
            )
        ],
        usage=None,
    )

    class FakeCompletions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(headers={}, parse=lambda: expected_response)

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(with_raw_response=FakeCompletions())
            )

    monkeypatch.setattr(llm, "Groq", FakeGroq)
    monkeypatch.setattr(llm.settings, "LLM_MAX_OUTPUT_TOKENS", 20000)

    response = llm.groq_chat_completion(
        "test-key",
        model="qwen/qwen3.8-27b",
        messages=[{"role": "user", "content": "Return a response."}],
        max_completion_tokens=20000,
    )

    assert response.choices[0].message.content == "Qwen response"
    assert captured["model"] == "qwen/qwen3.8-27b"
    assert captured["max_completion_tokens"] == 1536
    assert "max_tokens" not in captured
    assert captured["reasoning_effort"] == "none"
    assert "reasoning_format" not in captured


def test_final_oss_rate_limit_uses_gemini_fallback(monkeypatch):
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "test-gemini-key")
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        raise RateLimited("quota reached")

    def fake_gemini_completion(api_key, args):
        assert args["max_completion_tokens"] == 600
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"status":"PASS"}'))],
            usage=None,
            provider="gemini",
            model="gemini-2.5-flash",
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    monkeypatch.setattr(llm, "_gemini_chat_completion", fake_gemini_completion)
    response = asyncio.run(
        GroqProvider(api_key="test-key").generate(
            prompt="Return final report JSON.",
            max_tokens=600,
            model="openai/gpt-oss-20b",
        )
    )

    assert response.usage.provider == "gemini"
    assert calls == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
    ]


def test_intermediate_groq_rate_limit_chain_reaches_gemini(monkeypatch):
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "test-gemini-key")
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        raise RateLimited("quota reached")

    def fake_gemini_completion(api_key, args):
        assert args["max_completion_tokens"] == 150
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok":true}'))],
            usage=None,
            provider="gemini",
            model="gemini-2.5-flash",
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    monkeypatch.setattr(llm, "_gemini_chat_completion", fake_gemini_completion)
    response = asyncio.run(
        GroqProvider(api_key="test-key").generate(
            prompt="Return intermediate JSON.",
            max_tokens=150,
            model="openai/gpt-oss-20b",
        )
    )

    assert response.usage.provider == "gemini"
    assert calls == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
    ]


def test_provider_skips_empty_groq_fallback_completion(monkeypatch):
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "test-gemini-key")
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        model = kwargs["model"]
        calls.append(model)
        if model == "openai/gpt-oss-20b":
            raise RateLimited("quota reached")
        content = ""
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    def fake_gemini_completion(api_key, args):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok":true}'))],
            usage=None,
            provider="gemini",
            model="gemini-2.5-flash",
        )

    monkeypatch.setattr(llm, "_gemini_chat_completion", fake_gemini_completion)
    response = asyncio.run(
        GroqProvider(api_key="test-key").generate(
            prompt="Return intermediate JSON.",
            max_tokens=150,
            model="openai/gpt-oss-20b",
        )
    )

    assert response.text == '{"ok":true}'
    assert response.usage.provider == "gemini"
    assert calls == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
    ]


def test_route_completion_uses_groq_fallback_after_rate_limit(monkeypatch):
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == "openai/gpt-oss-20b":
            raise RateLimited("quota reached")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="fallback text"))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": "Generate a response."}],
        max_tokens=600,
    )

    assert response.choices[0].message.content == "fallback text"
    assert calls == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]


def test_custom_groq_model_uses_fallback_after_rate_limit(monkeypatch):
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == "custom/model":
            raise RateLimited("quota reached")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="fallback text"))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="custom/model",
        messages=[{"role": "user", "content": "Generate a response."}],
        max_tokens=150,
    )

    assert response.choices[0].message.content == "fallback text"
    # Custom model IDs are honored; the configured fallback is used on failure.
    assert calls == ["custom/model", "openai/gpt-oss-120b"]


def test_route_completion_skips_empty_groq_fallback_completion(monkeypatch):
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "test-gemini-key")
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        model = kwargs["model"]
        calls.append(model)
        if model == "openai/gpt-oss-20b":
            raise RateLimited("quota reached")
        content = ""
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    expected = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="usable response"))],
    )
    monkeypatch.setattr(llm, "_gemini_chat_completion", lambda *args: expected)
    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": "Generate a response."}],
        max_tokens=600,
    )

    assert response.choices[0].message.content == "usable response"
    assert calls == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
    ]


def test_truncated_empty_completion_retries_with_full_output_budget(monkeypatch):
    calls = []

    def fake_groq_request(api_key, **kwargs):
        calls.append((kwargs["model"], kwargs["max_completion_tokens"]))
        content = (
            "Recovered response"
            if kwargs["max_completion_tokens"] == llm.settings.LLM_MAX_OUTPUT_TOKENS
            else ""
        )
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=content),
                    finish_reason="stop" if content else "length",
                )
            ],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)

    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": "Generate a problem statement."}],
        max_completion_tokens=500,
    )

    assert response.choices[0].message.content == "Recovered response"
    assert calls == [
        ("openai/gpt-oss-20b", 500),
        ("openai/gpt-oss-20b", llm.settings.LLM_MAX_OUTPUT_TOKENS),
    ]


def test_problem_model_rate_limit_falls_back_to_reasoning_model(monkeypatch):
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        model = kwargs["model"]
        calls.append(model)
        if model == "openai/gpt-oss-20b":
            raise RateLimited("quota reached")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="fallback text"))],
            usage=None,
        )

    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": "Generate a problem statement."}],
        max_tokens=350,
    )

    assert response.choices[0].message.content == "fallback text"
    assert calls == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]


def test_route_completion_uses_gemini_after_groq_fallbacks_fail(monkeypatch):
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "test-gemini-key")
    calls = []

    class RateLimited(Exception):
        status_code = 429

    def fake_groq_request(api_key, **kwargs):
        calls.append(kwargs["model"])
        raise RateLimited("quota reached")

    expected = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Gemini response"))],
        usage=None,
    )
    monkeypatch.setattr(llm, "groq_chat_completion", fake_groq_request)
    monkeypatch.setattr(llm, "_gemini_chat_completion", lambda *args: expected)

    response = llm.groq_chat_completion_with_fallback(
        "test-key",
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": "Generate a response."}],
        max_tokens=150,
    )

    assert response.choices[0].message.content == "Gemini response"
    assert calls == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
    ]


def test_legacy_citation_route_preserved(client):
    payload = {
        "paper": {
            "title": "Attention Is All You Need",
            "authors": "Vaswani et al.",
            "year": "2017",
            "journal": "NeurIPS",
            "doi": "10.48550/arXiv.1706.03762"
        },
        "style": "IEEE"
    }
    res = client.post("/publish/cite", json=payload)
    assert res.status_code == 200
    assert "Vaswani" in res.json()["citation"]
