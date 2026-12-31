from __future__ import annotations

import math
import re
import threading
import time
import uuid
from typing import Any, Optional

from sqlalchemy import func

from config import settings
from database import SessionLocal
from models.llm_usage import LLMQuotaSnapshot, LLMUsageEvent
from services.llm_errors import LLMQuotaExceededError, LLMUnavailableError


def _header_int(headers: Any, name: str) -> Optional[int]:
    try:
        value = headers.get(name)
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _duration_seconds(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass

    total = 0.0
    matches = re.findall(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h)", value, re.IGNORECASE)
    if not matches:
        return None
    scales = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0}
    for amount, unit in matches:
        total += float(amount) * scales[unit.casefold()]
    return total


def _effective_limit(limit: Optional[int]) -> Optional[int]:
    if limit is None:
        return None
    return math.floor(limit * (1.0 - settings.LLM_QUOTA_SAFETY_MARGIN))


class LLMQuotaManager:
    """Persists usage and provider-reported quota windows without hardcoded quotas."""

    def __init__(self, session_factory=SessionLocal):
        self._session_factory = session_factory
        self._reservation_lock = threading.RLock()
        self._reservations: dict[str, tuple[str, str, int, int]] = {}

    def check_request(
        self,
        provider: str,
        model: str,
        estimated_prompt_tokens: int,
        output_tokens: int,
    ) -> None:
        with self._reservation_lock:
            reserved_requests, reserved_tokens = self._pending_usage(provider, model)
            self._check_request(
                provider,
                model,
                estimated_prompt_tokens,
                output_tokens,
                reserved_requests,
                reserved_tokens,
            )

    def reserve(
        self,
        provider: str,
        model: str,
        estimated_prompt_tokens: int,
        output_tokens: int,
    ) -> str:
        reservation_id, _ = self._reserve(
            provider,
            model,
            estimated_prompt_tokens,
            output_tokens,
            cap_to_reported_quota=False,
        )
        return reservation_id

    def reserve_with_output_budget(
        self,
        provider: str,
        model: str,
        estimated_prompt_tokens: int,
        requested_output_tokens: int,
    ) -> tuple[str, int]:
        return self._reserve(
            provider,
            model,
            estimated_prompt_tokens,
            requested_output_tokens,
            cap_to_reported_quota=True,
        )

    def _reserve(
        self,
        provider: str,
        model: str,
        estimated_prompt_tokens: int,
        output_tokens: int,
        cap_to_reported_quota: bool,
    ) -> tuple[str, int]:
        with self._reservation_lock:
            reserved_requests, reserved_tokens = self._pending_usage(provider, model)
            if cap_to_reported_quota:
                output_tokens = self._reported_output_budget(
                    provider,
                    model,
                    estimated_prompt_tokens,
                    output_tokens,
                    reserved_tokens,
                )
            self._check_request(
                provider,
                model,
                estimated_prompt_tokens,
                output_tokens,
                reserved_requests,
                reserved_tokens,
            )
            reservation_id = uuid.uuid4().hex
            self._reservations[reservation_id] = (
                provider,
                model,
                estimated_prompt_tokens,
                output_tokens,
            )
            return reservation_id, output_tokens

    def _reported_output_budget(
        self,
        provider: str,
        model: str,
        estimated_prompt_tokens: int,
        requested_output_tokens: int,
        reserved_tokens: int,
    ) -> int:
        now = time.time()
        with self._session_factory() as session:
            snapshot = session.get(LLMQuotaSnapshot, (provider, model))
            if (
                not snapshot
                or snapshot.remaining_tokens is None
                or not snapshot.tokens_reset_at
                or snapshot.tokens_reset_at <= now
            ):
                return requested_output_tokens

            safe_remaining = _effective_limit(snapshot.remaining_tokens) or 0
            available_output_tokens = (
                safe_remaining - reserved_tokens - estimated_prompt_tokens
            )
            if available_output_tokens <= 0:
                raise LLMQuotaExceededError(
                    f"{provider} model '{model}' has insufficient provider-reported "
                    "token quota for an output.",
                    retry_after_seconds=snapshot.tokens_reset_at - now,
                )
            return min(requested_output_tokens, available_output_tokens)

    def release_reservation(self, reservation_id: Optional[str]) -> None:
        if reservation_id:
            with self._reservation_lock:
                self._reservations.pop(reservation_id, None)

    def _pending_usage(self, provider: str, model: str) -> tuple[int, int]:
        pending = [
            reservation
            for reservation in self._reservations.values()
            if reservation[0] == provider and reservation[1] == model
        ]
        return len(pending), sum(item[2] + item[3] for item in pending)

    def _check_request(
        self,
        provider: str,
        model: str,
        estimated_prompt_tokens: int,
        output_tokens: int,
        reserved_requests: int,
        reserved_tokens: int,
    ) -> None:
        now = time.time()
        with self._session_factory() as session:
            snapshot = session.get(LLMQuotaSnapshot, (provider, model))
            cooldown_enabled = provider != "groq" or settings.GROQ_ENABLE_MODEL_COOLDOWN
            if (
                cooldown_enabled
                and snapshot
                and snapshot.circuit_open_until
                and snapshot.circuit_open_until > now
            ):
                retry_after = max(0.0, snapshot.circuit_open_until - now)
                latest_event = (
                    session.query(LLMUsageEvent.status_code)
                    .filter(
                        LLMUsageEvent.provider == provider,
                        LLMUsageEvent.model == model,
                    )
                    .order_by(LLMUsageEvent.occurred_at.desc())
                    .first()
                )
                message = (
                    f"{provider} model '{model}' is temporarily unavailable; "
                    f"retry after {max(1, math.ceil(retry_after))} seconds."
                )
                if provider == "groq" and latest_event and latest_event[0] == 429:
                    raise LLMQuotaExceededError(
                        message,
                        retry_after_seconds=retry_after,
                    )
                raise LLMUnavailableError(message)
            if snapshot and snapshot.circuit_open_until:
                snapshot.circuit_open_until = None
                snapshot.consecutive_failures = 0
                session.commit()

            if snapshot:
                if (
                    snapshot.remaining_requests is not None
                    and snapshot.remaining_requests <= reserved_requests
                    and snapshot.requests_reset_at
                    and snapshot.requests_reset_at > now
                ):
                    raise LLMQuotaExceededError(
                        f"{provider} model '{model}' has no provider-reported requests remaining.",
                        retry_after_seconds=snapshot.requests_reset_at - now,
                    )
                if (
                    snapshot.remaining_tokens is not None
                    and snapshot.tokens_reset_at
                    and snapshot.tokens_reset_at > now
                ):
                    safe_tokens = max(
                        0,
                        (_effective_limit(snapshot.remaining_tokens) or 0)
                        - reserved_tokens,
                    )
                    estimated_total = estimated_prompt_tokens + output_tokens
                    if estimated_total > safe_tokens:
                        raise LLMQuotaExceededError(
                            f"{provider} model '{model}' has insufficient provider-reported token quota.",
                            retry_after_seconds=snapshot.tokens_reset_at - now,
                        )

            minute_count, minute_tokens = self._usage_since(session, provider, model, now - 60)
            day_count, day_tokens = self._usage_since(session, provider, model, now - 86400)
            limits = (
                (
                    minute_count + reserved_requests,
                    1,
                    settings.LLM_REQUESTS_PER_MINUTE_LIMIT,
                    "requests per minute",
                ),
                (
                    day_count + reserved_requests,
                    1,
                    settings.LLM_REQUESTS_PER_DAY_LIMIT,
                    "requests per day",
                ),
                (
                    minute_tokens + reserved_tokens,
                    estimated_prompt_tokens + output_tokens,
                    settings.LLM_TOKENS_PER_MINUTE_LIMIT,
                    "tokens per minute",
                ),
                (
                    day_tokens + reserved_tokens,
                    estimated_prompt_tokens + output_tokens,
                    settings.LLM_TOKENS_PER_DAY_LIMIT,
                    "tokens per day",
                ),
            )
            for used, requested, limit, label in limits:
                safe_limit = _effective_limit(limit)
                if safe_limit is not None and used + requested > safe_limit:
                    raise LLMQuotaExceededError(
                        f"Configured {label} safety limit reached for {provider}."
                    )

    @staticmethod
    def _usage_since(session, provider: str, model: str, since: float) -> tuple[int, int]:
        row = (
            session.query(
                func.count(LLMUsageEvent.id),
                func.coalesce(
                    func.sum(LLMUsageEvent.prompt_tokens + LLMUsageEvent.completion_tokens),
                    0,
                ),
            )
            .filter(
                LLMUsageEvent.provider == provider,
                LLMUsageEvent.model == model,
                LLMUsageEvent.occurred_at >= since,
            )
            .one()
        )
        return int(row[0]), int(row[1])

    def record(
        self,
        provider: str,
        model: str,
        headers: Any = None,
        usage: Any = None,
        succeeded: bool = True,
        status_code: Optional[int] = None,
        reservation_id: Optional[str] = None,
    ) -> None:
        now = time.time()
        headers = headers or {}
        request_key = uuid.uuid4().hex

        with self._reservation_lock:
            reservation = (
                self._reservations.pop(reservation_id, None)
                if reservation_id
                else None
            )
            prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
            completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
            if reservation and not (prompt_tokens or completion_tokens):
                prompt_tokens = reservation[2]
                completion_tokens = reservation[3]

            with self._session_factory() as session:
                snapshot = session.get(LLMQuotaSnapshot, (provider, model))
                if snapshot is None:
                    snapshot = LLMQuotaSnapshot(
                        provider=provider,
                        model=model,
                        consecutive_failures=0,
                        updated_at=now,
                    )
                    session.add(snapshot)

                remaining_requests = _header_int(headers, "x-ratelimit-remaining-requests")
                remaining_tokens = _header_int(headers, "x-ratelimit-remaining-tokens")
                requests_reset = _duration_seconds(
                    headers.get("x-ratelimit-reset-requests")
                )
                tokens_reset = _duration_seconds(headers.get("x-ratelimit-reset-tokens"))
                if remaining_requests is not None:
                    snapshot.remaining_requests = remaining_requests
                    snapshot.requests_reset_at = now + (requests_reset or 0)
                if remaining_tokens is not None:
                    snapshot.remaining_tokens = remaining_tokens
                    snapshot.tokens_reset_at = now + (tokens_reset or 0)

                if succeeded:
                    snapshot.consecutive_failures = 0
                    snapshot.circuit_open_until = None
                else:
                    snapshot.consecutive_failures += 1
                    cooldown_enabled = (
                        provider != "groq" or settings.GROQ_ENABLE_MODEL_COOLDOWN
                    )
                    if cooldown_enabled and status_code in (403, 404, 429):
                        retry_after = _duration_seconds(headers.get("retry-after"))
                        cooldown = (
                            retry_after
                            or requests_reset
                            or tokens_reset
                            or settings.LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS
                        )
                        snapshot.circuit_open_until = now + cooldown
                    elif cooldown_enabled and (
                        snapshot.consecutive_failures
                        >= settings.LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD
                    ):
                        snapshot.circuit_open_until = (
                            now + settings.LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS
                        )

                snapshot.updated_at = now
                session.add(
                    LLMUsageEvent(
                        request_key=request_key,
                        provider=provider,
                        model=model,
                        occurred_at=now,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        succeeded=succeeded,
                        status_code=status_code,
                    )
                )
                session.query(LLMUsageEvent).filter(
                    LLMUsageEvent.occurred_at < now - 86400
                ).delete(synchronize_session=False)
                session.commit()

    def snapshot(self) -> list[dict[str, Any]]:
        now = time.time()
        with self._session_factory() as session:
            rows = session.query(LLMQuotaSnapshot).order_by(
                LLMQuotaSnapshot.provider,
                LLMQuotaSnapshot.model,
            ).all()
            return [
                {
                    "provider": row.provider,
                    "model": row.model,
                    "remaining_requests": (
                        row.remaining_requests
                        if not row.requests_reset_at or row.requests_reset_at > now
                        else None
                    ),
                    "remaining_tokens": (
                        row.remaining_tokens
                        if not row.tokens_reset_at or row.tokens_reset_at > now
                        else None
                    ),
                    "requests_reset_at": row.requests_reset_at,
                    "tokens_reset_at": row.tokens_reset_at,
                    "circuit_open_until": row.circuit_open_until,
                    "updated_at": row.updated_at,
                }
                for row in rows
            ]


quota_manager = LLMQuotaManager()
