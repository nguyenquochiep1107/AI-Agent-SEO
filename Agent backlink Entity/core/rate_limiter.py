"""Bounded request budget and Retry-After handling for read-only adapters."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    reason: str
    remaining: int
    retry_after_seconds: float | None = None


class ReadBudget:
    def __init__(self, max_requests: int) -> None:
        if max_requests < 1:
            raise ValueError("max_requests must be positive")
        self.max_requests = max_requests
        self.used = 0

    def acquire(self) -> RateLimitDecision:
        if self.used >= self.max_requests:
            return RateLimitDecision(False, "READ_BUDGET_EXCEEDED", 0)
        self.used += 1
        return RateLimitDecision(True, "READ_BUDGET_AVAILABLE", self.max_requests - self.used)

    def observe_retry_after(self, value: str | None) -> RateLimitDecision:
        if not value:
            return RateLimitDecision(True, "RETRY_AFTER_UNKNOWN", self.max_requests - self.used)
        try:
            seconds = max(0.0, float(value))
        except ValueError:
            try:
                target = datetime.strptime(value, "%a, %d %b %Y %H:%M:%S GMT").replace(tzinfo=timezone.utc)
                seconds = max(0.0, (target - datetime.now(timezone.utc)).total_seconds())
            except ValueError:
                return RateLimitDecision(False, "RETRY_AFTER_INVALID", self.max_requests - self.used)
        return RateLimitDecision(True, "RETRY_AFTER_RECORDED", self.max_requests - self.used, seconds)
