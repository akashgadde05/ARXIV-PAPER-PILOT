from __future__ import annotations

from typing import Optional


class LLMError(RuntimeError):
    """Base error for provider and generation failures."""


class EmptyCompletionError(LLMError):
    def __init__(
        self,
        message: str,
        finish_reason: Optional[str] = None,
        completion_tokens: int = 0,
    ):
        super().__init__(message)
        self.finish_reason = finish_reason
        self.completion_tokens = completion_tokens


class LLMConfigurationError(LLMError):
    pass


class LLMQuotaExceededError(LLMError):
    def __init__(
        self,
        message: str,
        retry_after_seconds: Optional[float] = None,
    ):
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class LLMUnavailableError(LLMError):
    pass


class LLMFallbackError(LLMUnavailableError):
    pass


class StructuredOutputError(LLMError):
    pass
