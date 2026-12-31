from __future__ import annotations

import asyncio
import concurrent.futures
import hashlib
import os
import json
import logging
import time
import re
import random
import threading
from collections import OrderedDict
from types import SimpleNamespace
from typing import Type, TypeVar, Optional, Any, Dict
from abc import ABC, abstractmethod
import httpx
from pydantic import BaseModel
from groq import APIError, Groq, RateLimitError
from config import DEFAULT_GROQ_FALLBACK_MODELS, settings
from services.llm_errors import (
    EmptyCompletionError,
    LLMConfigurationError,
    LLMFallbackError,
    LLMQuotaExceededError,
    LLMUnavailableError,
    StructuredOutputError,
)
from services.llm_quota import quota_manager

T = TypeVar("T", bound=BaseModel)
_GROQ_REQUEST_LIMIT = threading.BoundedSemaphore(settings.GROQ_MAX_CONCURRENT_REQUESTS)
_INFLIGHT_LOCK = threading.Lock()
_INFLIGHT: dict[str, concurrent.futures.Future] = {}
_STRUCTURED_CACHE_LOCK = threading.Lock()
_STRUCTURED_CACHE: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
# Models that require reasoning_effort/reasoning_format to suppress chain-of-thought tokens.
_GPT_OSS_MODELS = frozenset({"openai/gpt-oss-20b", "openai/gpt-oss-120b"})
_QWEN_MODEL = "qwen/qwen3.8-27b"
_MODEL_COMPLETION_LIMITS = {_QWEN_MODEL: 1536}
_MODEL_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
logger = logging.getLogger(__name__)


def _configured_gemini_api_key() -> Optional[str]:
    if not settings.LLM_ENABLE_GEMINI_FALLBACK:
        return None
    return _usable_api_key(settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", ""))


def _usable_api_key(value: Optional[str]) -> Optional[str]:
    api_key = (value or "").strip()
    if not api_key or api_key.casefold().startswith(("your_", "replace_", "placeholder")):
        return None
    return api_key


def has_configured_llm_provider(groq_api_key: Optional[str] = None) -> bool:
    groq_key = _usable_api_key(
        groq_api_key
        if groq_api_key is not None
        else settings.GROQ_API_KEY or os.environ.get("GROQ_API_KEY", "")
    )
    return groq_key is not None or _configured_gemini_api_key() is not None


def configured_provider_status() -> Dict[str, bool]:
    return {
        "groq": _usable_api_key(settings.GROQ_API_KEY or os.environ.get("GROQ_API_KEY", "")) is not None,
        "gemini": _configured_gemini_api_key() is not None,
    }


def groq_request_deduplication_enabled() -> bool:
    groq_setting = settings.GROQ_ENABLE_REQUEST_DEDUPLICATION
    if groq_setting is not None and (
        "GROQ_ENABLE_REQUEST_DEDUPLICATION" in settings.model_fields_set
        or not groq_setting
    ):
        return groq_setting
    if "LLM_ENABLE_REQUEST_DEDUPLICATION" in settings.model_fields_set:
        return settings.LLM_ENABLE_REQUEST_DEDUPLICATION
    return bool(groq_setting)


def _validate_groq_model_id(model: str) -> str:
    normalized = model.strip().removeprefix("groq/")
    if not _MODEL_ID_PATTERN.fullmatch(normalized):
        raise LLMConfigurationError(f"Invalid Groq model identifier: {model!r}.")
    return normalized


def configured_groq_fallback_models(primary_model: Optional[str] = None) -> tuple[str, ...]:
    configured_list = (settings.GROQ_FALLBACK_MODELS or "").strip()
    fallback_list_explicit = (
        "GROQ_FALLBACK_MODELS" in settings.model_fields_set
        or configured_list != DEFAULT_GROQ_FALLBACK_MODELS
    )
    legacy_fallback_explicit = "GROQ_FALLBACK_MODEL" in settings.model_fields_set
    if configured_list and (
        fallback_list_explicit or not legacy_fallback_explicit
    ):
        candidates = configured_list.split(",")
    elif settings.GROQ_FALLBACK_MODEL:
        candidates = [settings.GROQ_FALLBACK_MODEL]
    elif configured_list:
        candidates = configured_list.split(",")
    else:
        candidates = []

    normalized_primary = _validate_groq_model_id(
        primary_model
        or settings.GROQ_PRIMARY_MODEL
        or settings.GROQ_MODEL
        or settings.DEFAULT_LLM_MODEL
    )
    fallbacks = []
    seen = {normalized_primary}
    for candidate in candidates:
        model = _validate_groq_model_id(candidate)
        if model not in seen:
            fallbacks.append(model)
            seen.add(model)
    return tuple(fallbacks)


def _groq_fallback_models(primary_model: str) -> tuple[str, ...]:
    return configured_groq_fallback_models(primary_model)


def _resolve_model(model: str) -> str:
    return _validate_groq_model_id(
        model
        or settings.GROQ_PRIMARY_MODEL
        or settings.GROQ_MODEL
        or settings.DEFAULT_LLM_MODEL
    )


def _model_output_limit(model: str) -> int:
    return min(
        settings.LLM_MAX_OUTPUT_TOKENS,
        _MODEL_COMPLETION_LIMITS.get(model, settings.LLM_MAX_OUTPUT_TOKENS),
    )


def _require_completion_text(response: Any, model: str) -> Any:
    choices = getattr(response, "choices", None) or []
    message = getattr(choices[0], "message", None) if choices else None
    content = getattr(message, "content", None)
    if not isinstance(content, str) or not content.strip():
        finish_reason = getattr(choices[0], "finish_reason", None) if choices else None
        raise EmptyCompletionError(
            f"Model '{model}' returned empty content (finish_reason={finish_reason or 'unknown'}).",
            finish_reason=finish_reason,
            completion_tokens=_usage_value(getattr(response, "usage", None), "completion_tokens"),
        )
    return response


def _usage_value(usage: Any, name: str) -> int:
    if usage is None:
        return 0
    value = usage.get(name, 0) if isinstance(usage, dict) else getattr(usage, name, 0)
    return int(value or 0)


def _is_rate_limit_error(error: Exception) -> bool:
    response = getattr(error, "response", None)
    return (
        isinstance(error, RateLimitError)
        or getattr(error, "status_code", None) == 429
        or getattr(response, "status_code", None) == 429
    )


def _is_model_unavailable_error(error: Exception) -> bool:
    response = getattr(error, "response", None)
    status_code = getattr(error, "status_code", None) or getattr(response, "status_code", None)
    return status_code in (403, 404)


def _retry_after_seconds(error: Exception) -> Optional[float]:
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", {}) or {}
    retry_header = headers.get("retry-after") or headers.get("Retry-After")
    if retry_header:
        try:
            return max(0.0, float(retry_header))
        except (TypeError, ValueError):
            duration = str(retry_header)
            matches = re.findall(
                r"(\d+(?:\.\d+)?)\s*(ms|milliseconds?|seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h)?",
                duration,
                flags=re.IGNORECASE,
            )
            if matches:
                scales = {
                    "ms": 0.001, "millisecond": 0.001, "milliseconds": 0.001,
                    "s": 1.0, "sec": 1.0, "secs": 1.0, "second": 1.0,
                    "seconds": 1.0, "m": 60.0, "min": 60.0, "mins": 60.0,
                    "minute": 60.0, "minutes": 60.0, "h": 3600.0,
                    "hr": 3600.0, "hrs": 3600.0, "hour": 3600.0, "hours": 3600.0,
                }
                return sum(
                    float(amount) * scales[(unit or "s").casefold()]
                    for amount, unit in matches
                )

    message_parts = [str(error)]
    body = getattr(error, "body", None)
    if body:
        message_parts.append(str(body))
    message = " ".join(message_parts)
    delay_match = re.search(
        r"(?:try again in|retry after)\s*((?:\d+(?:\.\d+)?\s*(?:ms|milliseconds?|seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h)?\s*)+)",
        message,
        flags=re.IGNORECASE,
    )
    if not delay_match:
        return None
    matches = re.findall(
        r"(\d+(?:\.\d+)?)\s*(ms|milliseconds?|seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h)?",
        delay_match.group(1),
        flags=re.IGNORECASE,
    )
    scales = {
        "ms": 0.001, "millisecond": 0.001, "milliseconds": 0.001,
        "s": 1.0, "sec": 1.0, "secs": 1.0, "second": 1.0,
        "seconds": 1.0, "m": 60.0, "min": 60.0, "mins": 60.0,
        "minute": 60.0, "minutes": 60.0, "h": 3600.0, "hr": 3600.0,
        "hrs": 3600.0, "hour": 3600.0, "hours": 3600.0,
    }
    return sum(
        float(amount) * scales[(unit or "s").casefold()]
        for amount, unit in matches
    )


def _error_status_code(error: Exception) -> Optional[int]:
    response = getattr(error, "response", None)
    return getattr(error, "status_code", None) or getattr(response, "status_code", None)


def _error_headers(error: Exception) -> Any:
    response = getattr(error, "response", None)
    return getattr(response, "headers", {}) or {}


def _quota_error_headers(error: Exception) -> dict[str, Any]:
    headers = dict(_error_headers(error))
    retry_after = _retry_after_seconds(error)
    if retry_after is not None and not any(
        name.casefold() == "retry-after" for name in headers
    ):
        headers["retry-after"] = str(retry_after)
    return headers


def provider_retry_after_seconds(error: Exception) -> Optional[float]:
    return _retry_after_seconds(error)


def _is_retryable_error(error: Exception) -> bool:
    status_code = _error_status_code(error)
    return (
        status_code in (500, 502, 503, 504)
        or isinstance(
            error,
            (httpx.TimeoutException, httpx.TransportError, TimeoutError, ConnectionError),
        )
    )


def groq_chat_completion(api_key: str, **completion_args: Any) -> Any:
    """Make one quota-checked Groq request and capture its response headers."""
    if not api_key:
        raise LLMConfigurationError("Groq API key is not configured.")

    completion_args = {
        key: value for key, value in completion_args.items() if value is not None
    }
    requested_tokens = int(
        completion_args.pop("max_completion_tokens", None)
        or completion_args.pop("max_tokens", None)
        or settings.LLM_MAX_TOKENS
    )
    completion_args.pop("max_tokens", None)
    completion_args["model"] = _resolve_model(str(completion_args.get("model", "")))
    requested_output_tokens = min(
        max(1, requested_tokens),
        _model_output_limit(completion_args["model"]),
    )
    completion_args["max_completion_tokens"] = requested_output_tokens
    model = completion_args["model"]
    if model in _GPT_OSS_MODELS:
        completion_args.setdefault("reasoning_effort", "low")
        completion_args.setdefault("reasoning_format", "hidden")
    elif model == _QWEN_MODEL:
        completion_args.setdefault("reasoning_effort", "none")

    client = Groq(
        api_key=api_key,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=0,
    )
    messages = completion_args.get("messages", [])
    estimated_prompt_tokens = max(1, sum(len(str(item.get("content", ""))) for item in messages) // 4)
    started_at = time.perf_counter()
    for attempt in range(settings.LLM_MAX_RETRIES + 1):
        _GROQ_REQUEST_LIMIT.acquire()
        reservation_id = None
        try:
            if model == _QWEN_MODEL:
                reservation_id, output_tokens = quota_manager.reserve_with_output_budget(
                    "groq",
                    model,
                    estimated_prompt_tokens,
                    requested_output_tokens,
                )
                completion_args["max_completion_tokens"] = output_tokens
            else:
                output_tokens = requested_output_tokens
                reservation_id = quota_manager.reserve(
                    "groq",
                    model,
                    estimated_prompt_tokens,
                    output_tokens,
                )
        except BaseException:
            _GROQ_REQUEST_LIMIT.release()
            raise

        logger.info(
            "LLM quota reservation provider=groq model=%s state=reserved "
            "estimated_prompt_tokens=%d output_tokens=%d",
            model,
            estimated_prompt_tokens,
            output_tokens,
        )
        try:
            raw_response = client.chat.completions.with_raw_response.create(**completion_args)
            response = raw_response.parse()
            headers = raw_response.headers
            choices = getattr(response, "choices", None) or []
            message = getattr(choices[0], "message", None) if choices else None
            content = getattr(message, "content", None)
            usage = getattr(response, "usage", None)
            if not isinstance(content, str) or not content.strip():
                finish_reason = getattr(choices[0], "finish_reason", None) if choices else None
                logger.warning(
                    "LLM response provider=groq model=%s latency_ms=%.1f "
                    "prompt_tokens=%d completion_tokens=%d finish_reason=%s empty=true",
                    model,
                    (time.perf_counter() - started_at) * 1000.0,
                    _usage_value(usage, "prompt_tokens"),
                    _usage_value(usage, "completion_tokens"),
                    finish_reason or "unknown",
                )
                quota_manager.record(
                    "groq",
                    model,
                    headers,
                    usage,
                    succeeded=False,
                    status_code=200,
                    reservation_id=reservation_id,
                )
                raise EmptyCompletionError(
                    f"Groq model '{model}' returned empty content "
                    f"(finish_reason={finish_reason or 'unknown'}).",
                    finish_reason=finish_reason,
                    completion_tokens=_usage_value(usage, "completion_tokens"),
                )
            quota_manager.record(
                "groq",
                model,
                headers,
                usage,
                succeeded=True,
                status_code=200,
                reservation_id=reservation_id,
            )
            logger.info(
                "LLM response provider=groq model=%s latency_ms=%.1f prompt_tokens=%d "
                "completion_tokens=%d total_tokens=%d finish_reason=%s",
                model,
                (time.perf_counter() - started_at) * 1000.0,
                _usage_value(usage, "prompt_tokens"),
                _usage_value(usage, "completion_tokens"),
                _usage_value(usage, "total_tokens"),
                getattr(choices[0], "finish_reason", "unknown"),
            )
            logger.info("LLM selected model provider=groq model=%s", model)
            return SimpleNamespace(
                choices=choices,
                usage=usage,
                model=model,
                provider="groq",
                headers=headers,
            )
        except Exception as exc:
            if isinstance(exc, EmptyCompletionError):
                raise
            status_code = _error_status_code(exc)
            logger.warning(
                "LLM response failed provider=groq model=%s latency_ms=%.1f "
                "prompt_tokens=%d completion_tokens=%d status=%s error=%s",
                model,
                (time.perf_counter() - started_at) * 1000.0,
                _usage_value(getattr(exc, "usage", None), "prompt_tokens"),
                _usage_value(getattr(exc, "usage", None), "completion_tokens"),
                status_code or "unavailable",
                type(exc).__name__,
            )
            error_headers = _quota_error_headers(exc)
            retry_after = _retry_after_seconds(exc)
            quota_manager.record(
                "groq",
                model,
                error_headers,
                getattr(exc, "usage", None),
                succeeded=False,
                status_code=status_code,
                reservation_id=reservation_id,
            )
            if not _is_retryable_error(exc) or attempt >= settings.LLM_MAX_RETRIES:
                raise
            if retry_after is None:
                retry_after = min(2 ** attempt, 8) + random.uniform(0.0, 0.25)
            if retry_after > settings.LLM_MAX_RETRY_DELAY_SECONDS:
                raise
            logger.warning(
                "LLM transient failure provider=groq model=%s status=%s retry=%s delay=%.2fs",
                model,
                status_code or "unavailable",
                attempt + 1,
                retry_after,
            )
        finally:
            quota_manager.release_reservation(reservation_id)
            _GROQ_REQUEST_LIMIT.release()
        time.sleep(retry_after)

    raise LLMUnavailableError(f"Groq model '{model}' exhausted its retry attempts.")


async def _gemini_generate(
    prompt: str,
    system_prompt: Optional[str],
    max_tokens: int,
    temperature: float,
) -> LLMResponse:
    api_key = _configured_gemini_api_key()
    if not api_key:
        raise LLMConfigurationError("Gemini API key is not configured.")
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    response = await asyncio.to_thread(
        _gemini_chat_completion,
        api_key,
        {
            "messages": messages,
            "max_completion_tokens": max_tokens,
            "temperature": temperature,
        },
    )
    usage = response.usage
    return LLMResponse(
        text=response.choices[0].message.content,
        usage=LLMUsage(
            provider="gemini",
            model=settings.GEMINI_MODEL,
            prompt_tokens=_usage_value(usage, "prompt_tokens"),
            completion_tokens=_usage_value(usage, "completion_tokens"),
            total_tokens=_usage_value(usage, "total_tokens"),
        ),
    )


def _gemini_chat_completion(api_key: str, completion_args: Dict[str, Any]) -> Any:
    if not api_key:
        raise LLMConfigurationError("Gemini API key is not configured.")
    model = settings.GEMINI_MODEL
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    messages = completion_args.get("messages", [])
    system_prompt = "\n".join(
        message.get("content", "")
        for message in messages
        if message.get("role") == "system"
    )
    contents = [
        {
            "role": "model" if message.get("role") == "assistant" else "user",
            "parts": [{"text": message.get("content", "")}],
        }
        for message in messages
        if message.get("role") in ("user", "assistant")
    ]
    output_tokens = min(
        int(
            completion_args.get("max_completion_tokens")
            or completion_args.get("max_tokens")
            or settings.LLM_MAX_TOKENS
        ),
        settings.LLM_MAX_OUTPUT_TOKENS,
    )
    generation_config: Dict[str, Any] = {
        "maxOutputTokens": output_tokens,
        "temperature": completion_args.get("temperature", settings.LLM_TEMPERATURE),
    }
    if completion_args.get("response_format"):
        generation_config["responseMimeType"] = "application/json"
    if model.startswith("gemini-2.5"):
        generation_config["thinkingConfig"] = {"thinkingBudget": 0}
    payload: Dict[str, Any] = {
        "contents": contents,
        "generationConfig": generation_config,
    }
    if system_prompt:
        payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    prompt_size = sum(len(str(item.get("content", ""))) for item in messages) // 4
    started_at = time.perf_counter()
    for attempt in range(settings.LLM_MAX_RETRIES + 1):
        quota_manager.check_request("gemini", model, max(1, prompt_size), output_tokens)
        try:
            with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
                response = client.post(
                    url,
                    headers={"x-goog-api-key": api_key},
                    json=payload,
                )
                response.raise_for_status()
            result = response.json()
            candidates = result.get("candidates") or []
            parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
            text = "".join(part.get("text", "") for part in parts).strip()
            usage_info = result.get("usageMetadata") or {}
            usage = SimpleNamespace(
                prompt_tokens=usage_info.get("promptTokenCount", 0),
                completion_tokens=usage_info.get("candidatesTokenCount", 0),
                total_tokens=usage_info.get("totalTokenCount", 0),
            )
            if not text:
                finish_reason = (
                    candidates[0].get("finishReason")
                    if candidates and isinstance(candidates[0], dict)
                    else None
                )
                quota_manager.record(
                    "gemini",
                    model,
                    response.headers,
                    usage,
                    succeeded=False,
                    status_code=response.status_code,
                )
                raise EmptyCompletionError(
                    f"Gemini model '{model}' returned empty content "
                    f"(finish_reason={finish_reason or 'unknown'}).",
                    finish_reason=finish_reason,
                    completion_tokens=_usage_value(usage, "completion_tokens"),
                )
            quota_manager.record(
                "gemini",
                model,
                response.headers,
                usage,
                succeeded=True,
                status_code=response.status_code,
            )
            logger.info(
                "LLM response provider=gemini model=%s latency_ms=%.1f prompt_tokens=%d "
                "completion_tokens=%d total_tokens=%d",
                model,
                (time.perf_counter() - started_at) * 1000.0,
                _usage_value(usage, "prompt_tokens"),
                _usage_value(usage, "completion_tokens"),
                _usage_value(usage, "total_tokens"),
            )
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=text),
                        finish_reason=(candidates[0].get("finishReason") if candidates else None),
                    )
                ],
                usage=usage,
                model=model,
                provider="gemini",
                headers=response.headers,
            )
        except EmptyCompletionError:
            raise
        except Exception as exc:
            status_code = _error_status_code(exc)
            quota_manager.record(
                "gemini",
                model,
                _error_headers(exc),
                succeeded=False,
                status_code=status_code,
            )
            if not _is_retryable_error(exc) or attempt >= settings.LLM_MAX_RETRIES:
                raise
            retry_after = _retry_after_seconds(exc)
            if retry_after is None:
                retry_after = min(2 ** attempt, 8) + random.uniform(0.0, 0.25)
            if retry_after > settings.LLM_MAX_RETRY_DELAY_SECONDS:
                raise
            logger.warning(
                "LLM transient failure provider=gemini model=%s status=%s retry=%d",
                model,
                status_code or "unavailable",
                attempt + 1,
            )
            time.sleep(retry_after)

    raise LLMUnavailableError(f"Gemini model '{model}' exhausted its retry attempts.")


def _request_groq_model(api_key: str, model: str, args: Dict[str, Any]) -> Any:
    request_args = dict(args)
    request_args["model"] = model
    response = groq_chat_completion(api_key, **request_args)
    try:
        response = _require_completion_text(response, model)
        return _annotate_completion(response, model, "groq")
    except EmptyCompletionError as exc:
        requested_tokens = int(
            request_args.get("max_completion_tokens")
            or request_args.get("max_tokens")
            or settings.LLM_MAX_TOKENS
        )
        output_limit = _model_output_limit(model)
        if exc.finish_reason != "length" or requested_tokens >= output_limit:
            raise
        retry_args = dict(request_args)
        retry_args.pop("max_tokens", None)
        retry_args["max_completion_tokens"] = output_limit
        logger.warning(
            "LLM output truncated provider=groq model=%s retry_tokens=%d used_tokens=%d",
            model,
            output_limit,
            exc.completion_tokens,
        )
        response = groq_chat_completion(api_key, **retry_args)
        response = _require_completion_text(response, model)
        return _annotate_completion(response, model, "groq")


def _annotate_completion(response: Any, model: str, provider: str) -> Any:
    return SimpleNamespace(
        choices=response.choices,
        usage=getattr(response, "usage", None),
        model=getattr(response, "model", None) or model,
        provider=getattr(response, "provider", None) or provider,
        headers=getattr(response, "headers", {}),
    )


def _completion_key(api_key: str, args: Dict[str, Any]) -> str:
    material = {
        "key": hashlib.sha256(api_key.encode("utf-8")).hexdigest(),
        "args": args,
    }
    return hashlib.sha256(
        json.dumps(material, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def _run_completion_chain(api_key: str, completion_args: Dict[str, Any]) -> Any:
    primary_model = _resolve_model(str(completion_args.get("model", "")))
    args = dict(completion_args)
    args["model"] = primary_model
    errors: list[Exception] = []

    if api_key:
        previous_error = "primary model"
        for model in (primary_model, *_groq_fallback_models(primary_model)):
            try:
                logger.info(
                    "LLM model selection provider=groq model=%s fallback_reason=%s",
                    model,
                    previous_error,
                )
                logger.info(
                    "LLM request provider=groq model=%s output_budget=%s",
                    model,
                    args.get("max_completion_tokens", args.get("max_tokens")),
                )
                return _request_groq_model(api_key, model, args)
            except Exception as exc:
                if not (
                    _is_retryable_error(exc)
                    or _is_rate_limit_error(exc)
                    or _is_model_unavailable_error(exc)
                    or isinstance(exc, (EmptyCompletionError, LLMQuotaExceededError, LLMUnavailableError))
                ):
                    raise
                errors.append(exc)
                quota_unavailable = _is_rate_limit_error(exc) or isinstance(
                    exc, LLMQuotaExceededError
                )
                cooldown_active = isinstance(exc, LLMUnavailableError) or (
                    _is_model_unavailable_error(exc)
                    and settings.GROQ_ENABLE_MODEL_COOLDOWN
                ) or (
                    _is_rate_limit_error(exc)
                    and settings.GROQ_ENABLE_MODEL_COOLDOWN
                ) or (
                    isinstance(exc, LLMQuotaExceededError)
                    and exc.retry_after_seconds is not None
                )
                logger.warning(
                    "LLM model skipped provider=groq model=%s quota_available=%s "
                    "cooldown_active=%s error=%s status=%s",
                    model,
                    "false" if quota_unavailable else "unknown",
                    cooldown_active,
                    type(exc).__name__,
                    _error_status_code(exc) or "unavailable",
                )
                previous_error = type(exc).__name__
    elif not _configured_gemini_api_key():
        raise LLMConfigurationError("No valid Groq or Gemini API key is configured.")

    gemini_api_key = _configured_gemini_api_key()
    if gemini_api_key:
        try:
            logger.info("LLM fallback provider=gemini model=%s", settings.GEMINI_MODEL)
            return _gemini_chat_completion(gemini_api_key, args)
        except Exception as exc:
            errors.append(exc)
            logger.warning(
                "LLM model failed provider=gemini model=%s error=%s status=%s",
                settings.GEMINI_MODEL,
                type(exc).__name__,
                _error_status_code(exc) or "unavailable",
            )

    if not errors:
        raise LLMConfigurationError("No LLM provider is configured.")
    if _is_rate_limit_error(errors[-1]) or isinstance(errors[-1], LLMQuotaExceededError):
        raise errors[-1]
    raise LLMFallbackError(
        "All configured LLM providers failed to return a usable completion."
    ) from errors[-1]


def groq_chat_completion_with_fallback(api_key: str, **completion_args: Any) -> Any:
    """Run the single bounded Groq/Gemini provider chain."""
    api_key = _usable_api_key(api_key) or ""
    if not api_key and not _configured_gemini_api_key():
        raise LLMConfigurationError("No valid Groq or Gemini API key is configured.")

    last_quota_error: Optional[LLMQuotaExceededError] = None
    if groq_request_deduplication_enabled():
        for attempt in range(3):
            try:
                key = _completion_key(api_key, completion_args)
                with _INFLIGHT_LOCK:
                    future = _INFLIGHT.get(key)
                    is_owner = future is None
                    if future is None:
                        future = concurrent.futures.Future()
                        _INFLIGHT[key] = future

                if not is_owner:
                    return future.result()
                try:
                    result = _run_completion_chain(api_key, completion_args)
                    future.set_result(result)
                    return result
                except LLMQuotaExceededError as exc:
                    future.set_exception(exc)
                    last_quota_error = exc
                    if attempt >= 2:
                        raise
                    delay = exc.retry_after_seconds
                    if delay is None:
                        delay = 5.0 * (attempt + 1)
                    delay = min(max(1.0, float(delay)), 30.0)
                    logger.warning(
                        "LLM quota retry scheduled attempt=%d delay=%.2fs",
                        attempt + 2,
                        delay,
                    )
                    time.sleep(delay)
                except BaseException as exc:
                    future.set_exception(exc)
                    raise
                finally:
                    with _INFLIGHT_LOCK:
                        _INFLIGHT.pop(key, None)
            except LLMQuotaExceededError:
                raise
        if last_quota_error is not None:
            raise last_quota_error

    if not groq_request_deduplication_enabled():
        for attempt in range(3):
            try:
                return _run_completion_chain(api_key, completion_args)
            except LLMQuotaExceededError as exc:
                last_quota_error = exc
                if attempt >= 2:
                    raise
                delay = exc.retry_after_seconds
                if delay is None:
                    delay = 5.0 * (attempt + 1)
                delay = min(max(1.0, float(delay)), 30.0)
                logger.warning(
                    "LLM quota retry scheduled attempt=%d delay=%.2fs",
                    attempt + 2,
                    delay,
                )
                time.sleep(delay)
        if last_quota_error is not None:
            raise last_quota_error


class LLMUsage(BaseModel):
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    estimated_cost_usd: float = 0.0

class LLMResponse(BaseModel):
    text: str
    usage: LLMUsage
    raw: Optional[Dict[str, Any]] = None


def _strict_schema_or_none(node: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(node, dict) or "$ref" in node or "$defs" in node:
        return None
    supported = {
        "type", "properties", "required", "items", "enum", "anyOf",
        "additionalProperties", "title", "description",
    }
    if any(key not in supported for key in node):
        return None
    result: Dict[str, Any] = {}
    for key, value in node.items():
        if key in {"title", "description"}:
            continue
        if key == "properties":
            properties = {}
            for name, child in value.items():
                normalized = _strict_schema_or_none(child)
                if normalized is None:
                    return None
                properties[name] = normalized
            result[key] = properties
        elif key == "items":
            normalized = _strict_schema_or_none(value)
            if normalized is None:
                return None
            result[key] = normalized
        elif key == "anyOf":
            variants = [_strict_schema_or_none(child) for child in value]
            if any(variant is None for variant in variants):
                return None
            result[key] = variants
        elif key == "additionalProperties":
            if value is not False:
                return None
            result[key] = False
        else:
            result[key] = value
    if result.get("type") == "object":
        properties = result.get("properties", {})
        result["required"] = list(properties)
        result["additionalProperties"] = False
    return result


def _response_format_for_schema(schema: Dict[str, Any], name: str) -> Dict[str, Any]:
    strict_schema = _strict_schema_or_none(schema)
    if strict_schema is None:
        return {"type": "json_object"}
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)[:64] or "structured_output"
    return {
        "type": "json_schema",
        "json_schema": {
            "name": safe_name,
            "strict": True,
            "schema": strict_schema,
        },
    }


def _schema_outline(node: Any) -> Any:
    if isinstance(node, dict):
        return {
            key: _schema_outline(value)
            for key, value in node.items()
            if key in {
                "type", "properties", "required", "items", "enum",
                "anyOf", "additionalProperties",
            }
        }
    if isinstance(node, list):
        return [_schema_outline(value) for value in node]
    return node


def _structured_cache_get(key: str, schema: Type[T]) -> Optional[T]:
    now = time.monotonic()
    with _STRUCTURED_CACHE_LOCK:
        entry = _STRUCTURED_CACHE.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at <= now:
            del _STRUCTURED_CACHE[key]
            return None
        _STRUCTURED_CACHE.move_to_end(key)
        return schema.model_validate(value)


def _structured_cache_put(key: str, value: Dict[str, Any]) -> None:
    with _STRUCTURED_CACHE_LOCK:
        _STRUCTURED_CACHE[key] = (
            time.monotonic() + settings.LLM_CACHE_TTL_SECONDS,
            value,
        )
        _STRUCTURED_CACHE.move_to_end(key)
        while len(_STRUCTURED_CACHE) > settings.LLM_CACHE_MAX_ENTRIES:
            _STRUCTURED_CACHE.popitem(last=False)


class LLMProvider(ABC):
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        pass

    async def structured_generate(
        self,
        schema: Type[T],
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        retries: Optional[int] = None,
    ) -> T:
        """Return a schema-validated value, repairing malformed JSON at most once."""
        schema_json = schema.model_json_schema()
        response_format = _response_format_for_schema(schema_json, schema.__name__)
        cache_material = {
            "provider": type(self).__name__,
            "model": model or settings.DEFAULT_LLM_MODEL,
            "schema": schema_json,
            "prompt": prompt,
            "system_prompt": system_prompt,
            "temperature": temperature if temperature is not None else settings.LLM_TEMPERATURE,
            "max_tokens": max_tokens or settings.LLM_MAX_OUTPUT_TOKENS,
        }
        cache_key = hashlib.sha256(
            json.dumps(cache_material, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()

        if settings.LLM_ENABLE_RESPONSE_CACHE:
            cached = _structured_cache_get(cache_key, schema)
            if cached is not None:
                logger.info("LLM structured cache hit provider=%s", type(self).__name__)
                return cached

        schema_text = json.dumps(schema_json, ensure_ascii=False, separators=(",", ":"))
        first_prompt = (
            f"{prompt}\n\nReturn only a JSON object matching this schema:\n{schema_text}"
            "\nDo not add markdown or commentary."
        )
        repair_schema = json.dumps(_schema_outline(schema_json), ensure_ascii=False)
        structured_system_prompt = (
            f"{system_prompt or 'You are an AI research scientist.'} "
            "Return only valid JSON with no conversational filler."
        )
        max_attempts = min(
            settings.LLM_MAX_RETRIES,
            retries if retries is not None else settings.LLM_MAX_RETRIES,
        ) + 1
        last_error = "no response"

        for attempt in range(max_attempts):
            repair_prompt = (
                first_prompt
                if attempt == 0
                else (
                    f"{prompt}\n\nThe preceding JSON failed validation: {last_error}. "
                    f"Return corrected JSON matching this concise schema shape: {repair_schema}"
                )
            )
            response = await self.generate(
                prompt=repair_prompt,
                system_prompt=structured_system_prompt,
                model=model,
                temperature=temperature if temperature is not None else 0.2,
                max_tokens=max_tokens or settings.LLM_MAX_OUTPUT_TOKENS,
                response_format=response_format,
            )
            raw_text = response.text.strip()
            if not raw_text:
                last_error = "provider returned empty content"
                logger.warning(
                    "LLM structured output empty provider=%s model=%s attempt=%d",
                    response.usage.provider,
                    response.usage.model,
                    attempt + 1,
                )
                continue

            cleaned = re.sub(r"^```(?:json)?\s*", "", raw_text, flags=re.IGNORECASE)
            cleaned = re.sub(r"\s*```$", "", cleaned).strip()
            try:
                data = json.loads(cleaned)
                result = schema.model_validate(data)
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                last_error = type(exc).__name__
                logger.warning(
                    "LLM structured output validation failed provider=%s model=%s "
                    "attempt=%d error=%s",
                    response.usage.provider,
                    response.usage.model,
                    attempt + 1,
                    last_error,
                )
                continue

            logger.info(
                "LLM structured output validated provider=%s model=%s schema=%s attempt=%d",
                response.usage.provider,
                response.usage.model,
                schema.__name__,
                attempt + 1,
            )
            if settings.LLM_ENABLE_RESPONSE_CACHE:
                _structured_cache_put(cache_key, result.model_dump(mode="json"))
            return result

        raise StructuredOutputError(
            f"Could not produce valid {schema.__name__} output after {max_attempts} "
            f"attempt(s); last failure: {last_error}."
        )


class GroqProvider(LLMProvider):
    def __init__(self, api_key: Optional[str] = None, force_gemini: bool = False):
        self.api_key = (
            ""
            if force_gemini
            else _usable_api_key(
                api_key or settings.GROQ_API_KEY or os.environ.get("GROQ_API_KEY", "")
            )
            or ""
        )
        self.client = self.api_key or None

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        active_model = _resolve_model(
            model
            or settings.GROQ_PRIMARY_MODEL
            or settings.GROQ_MODEL
            or settings.DEFAULT_LLM_MODEL
        )
        t0 = time.perf_counter()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        response = await asyncio.to_thread(
            groq_chat_completion_with_fallback,
            self.api_key,
            model=active_model,
            messages=messages,
            temperature=temperature if temperature is not None else settings.LLM_TEMPERATURE,
            max_completion_tokens=max_tokens or settings.LLM_MAX_OUTPUT_TOKENS,
            response_format=response_format,
        )
        usage_info = getattr(response, "usage", None)
        provider_name = getattr(response, "provider", "groq")
        response_model = getattr(response, "model", active_model)
        prompt_tokens = _usage_value(usage_info, "prompt_tokens")
        completion_tokens = _usage_value(usage_info, "completion_tokens")
        total_tokens = _usage_value(usage_info, "total_tokens") or (prompt_tokens + completion_tokens)
        text = response.choices[0].message.content.strip()
        if not text:
            raise EmptyCompletionError(
                f"{provider_name} model '{response_model}' returned empty content."
            )
        return LLMResponse(
            text=text,
            usage=LLMUsage(
                provider=provider_name,
                model=response_model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            ),
        )


class MockProvider(LLMProvider):
    """Deterministic provider for testing and fallback scenarios."""
    def __init__(self, canned_response: str = "{}"):
        self.canned_response = canned_response

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        if not self.canned_response.strip():
            raise EmptyCompletionError("Mock provider returned empty content.")
        return LLMResponse(
            text=self.canned_response,
            usage=LLMUsage(
                provider="mock",
                model=model or "mock-model",
                prompt_tokens=len(prompt) // 4,
                completion_tokens=len(self.canned_response) // 4,
                total_tokens=(len(prompt) + len(self.canned_response)) // 4,
                latency_ms=5.0,
                estimated_cost_usd=0.0
            )
        )


def get_llm_provider(provider_type: Optional[str] = None) -> LLMProvider:
    ptype = (provider_type or settings.DEFAULT_LLM_PROVIDER).lower()
    if ptype == "groq":
        return GroqProvider()
    if ptype == "gemini":
        return GroqProvider(force_gemini=True)
    if ptype == "mock":
        return MockProvider()
    raise LLMConfigurationError(f"Unsupported LLM provider '{ptype}'.")
