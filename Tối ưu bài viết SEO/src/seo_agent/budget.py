"""Deterministic request/cost guard used by provider orchestration."""

from __future__ import annotations

from dataclasses import dataclass


class BudgetExceeded(RuntimeError):
    pass


@dataclass(slots=True)
class BudgetLedger:
    max_cost_usd: float = 0.0
    max_requests: int = 40
    reserved_usd: float = 0.0
    spent_usd: float = 0.0
    requests: int = 0

    def reserve(self, *, estimated_cost_usd: float = 0.0, requests: int = 1) -> None:
        if requests < 0 or estimated_cost_usd < 0:
            raise ValueError("Budget estimate không được âm")
        if self.requests + requests > self.max_requests:
            raise BudgetExceeded("Vượt max_requests_per_job; workflow phải dừng an toàn")
        if self.reserved_usd + estimated_cost_usd > self.max_cost_usd:
            raise BudgetExceeded("Vượt max_cost_per_job_usd; paid call bị chặn")
        self.requests += requests
        self.reserved_usd += estimated_cost_usd

    def settle(self, *, actual_cost_usd: float = 0.0) -> None:
        if actual_cost_usd < 0:
            raise ValueError("Actual cost không được âm")
        self.spent_usd += actual_cost_usd
        if self.spent_usd > self.max_cost_usd:
            raise BudgetExceeded("Actual cost vượt budget")

    def as_dict(self) -> dict[str, float | int]:
        return {
            "max_cost_usd": self.max_cost_usd,
            "max_requests": self.max_requests,
            "reserved_usd": self.reserved_usd,
            "spent_usd": self.spent_usd,
            "requests": self.requests,
        }

