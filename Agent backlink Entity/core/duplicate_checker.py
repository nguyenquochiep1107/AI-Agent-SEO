"""Deterministic exact/near duplicate detection for local payload history."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Iterable, Mapping

from .models import canonical_hash


@dataclass(frozen=True)
class DuplicateResult:
    status: str
    payload_hash: str
    matched_id: str | None = None
    similarity: float = 0.0
    reason: str = ""
    skill_id: str = "S14"
    skill_version: str = "0.1.0"
    guard_refs: tuple[str, ...] = ("core/duplicate_checker.py", "core/models.py")


class DuplicateChecker:
    def __init__(self, near_threshold: float = 0.85, ignored_tokens: Iterable[str] = ()) -> None:
        if not 0 < near_threshold <= 1:
            raise ValueError("near_threshold must be between 0 and 1")
        self.near_threshold = near_threshold
        self.ignored_tokens = {self._normalize_token(token) for token in ignored_tokens if token}

    def check(self, payload: Mapping[str, Any], history: Iterable[tuple[str, Mapping[str, Any]]]) -> DuplicateResult:
        payload_hash = canonical_hash(dict(payload))
        current_tokens = self._tokens(payload)
        best_id: str | None = None
        best_similarity = 0.0
        for item_id, previous in history:
            if canonical_hash(dict(previous)) == payload_hash:
                return DuplicateResult("EXACT", payload_hash, item_id, 1.0, "canonical payload hash matches")
            previous_tokens = self._tokens(previous)
            similarity = self._similarity(current_tokens, previous_tokens)
            if similarity > best_similarity:
                best_id, best_similarity = item_id, similarity
        if best_id is not None and best_similarity >= self.near_threshold:
            return DuplicateResult("NEAR_REVIEW", payload_hash, best_id, best_similarity, "lexical similarity exceeds review threshold")
        return DuplicateResult("DISTINCT", payload_hash, None, best_similarity, "no exact or near duplicate")

    def _tokens(self, payload: Mapping[str, Any]) -> set[str]:
        values: list[str] = []
        for key, value in payload.items():
            if key.lower() in {"url", "link", "target_url", "media_url"}:
                continue
            if isinstance(value, (str, int, float)):
                values.append(str(value))
            elif isinstance(value, list):
                values.extend(str(item) for item in value if isinstance(item, (str, int, float)))
        tokens: set[str] = set()
        for value in values:
            for token in re.findall(r"[\wÀ-ỹ]+", value.lower(), re.UNICODE):
                normalized = self._normalize_token(token)
                if normalized and normalized not in self.ignored_tokens:
                    tokens.add(normalized)
        return tokens

    @staticmethod
    def _normalize_token(token: str) -> str:
        return re.sub(r"\s+", " ", token.strip().lower())

    @staticmethod
    def _similarity(left: set[str], right: set[str]) -> float:
        if not left or not right:
            return 0.0
        return len(left & right) / len(left | right)
