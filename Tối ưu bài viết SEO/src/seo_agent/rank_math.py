"""Fail-closed Rank Math Focus Keyword resolution for Agent 2.

The keyword workbook is not authoritative for the primary keyword. This module
accepts an explicit readback/export mapping only; it does not select a keyword
by volume, row order, or ranking.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .agent2_brief import Agent2ArticleTarget


class RankMathResolutionError(ValueError):
    """Raised when a Rank Math readback/export is invalid."""


@dataclass(frozen=True)
class FocusKeywordResolution:
    url: str
    status: str
    focus_keyword: str | None
    source: str
    message: str


class RankMathFocusKeywordProvider(Protocol):
    def resolve(self, url: str) -> FocusKeywordResolution:
        """Return an explicit Rank Math value or a non-verified status."""


class UnconfiguredRankMathProvider:
    """Default provider; never guesses and never contacts WordPress."""

    def resolve(self, url: str) -> FocusKeywordResolution:
        return FocusKeywordResolution(
            url=url,
            status="NOT_CONFIGURED",
            focus_keyword=None,
            source="RANK_MATH",
            message="Chưa có read-only Rank Math/WordPress connection; không suy diễn từ workbook.",
        )


class RankMathExportProvider:
    """Read an explicit JSON export created from Rank Math readback.

    The JSON shape is ``{"url": "focus keyword"}``. The mapping is treated as
    verified input only because the user supplied it as a Rank Math export; the
    provider never derives a primary keyword from the keyword workbook.
    """

    def __init__(self, mapping_path: str | Path) -> None:
        path = Path(mapping_path)
        if not path.is_file():
            raise RankMathResolutionError(f"Không tìm thấy Rank Math mapping: {path}")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RankMathResolutionError(f"Rank Math mapping không đọc được: {path}") from exc
        if not isinstance(payload, dict):
            raise RankMathResolutionError("Rank Math mapping phải là JSON object URL → Focus Keyword")
        self.mapping = {
            str(url).rstrip("/"): str(value).strip()
            for url, value in payload.items()
            if str(url).strip() and str(value).strip()
        }
        self.path = path

    def resolve(self, url: str) -> FocusKeywordResolution:
        key = url.rstrip("/")
        keyword = self.mapping.get(key)
        if not keyword:
            return FocusKeywordResolution(
                url=url,
                status="NOT_FOUND",
                focus_keyword=None,
                source="RANK_MATH_EXPORT",
                message="URL chưa có Focus Keyword trong Rank Math export.",
            )
        return FocusKeywordResolution(
            url=url,
            status="VERIFIED",
            focus_keyword=keyword,
            source="RANK_MATH_EXPORT",
            message=f"Đọc từ mapping được cung cấp: {self.path}",
        )


def resolve_target_focus_keyword(
    target: Agent2ArticleTarget,
    provider: RankMathFocusKeywordProvider,
) -> FocusKeywordResolution:
    """Apply only a verified resolver result to an existing target."""
    result = provider.resolve(target.url)
    if result.status == "VERIFIED" and result.focus_keyword:
        target.focus_keyword = result.focus_keyword
        parts = [part.strip() for part in re.split(r"[,;\n]+", result.focus_keyword) if part.strip()]
        target.focus_keyword_status = "VERIFIED_MULTIPLE_REVIEW" if len(dict.fromkeys(part.casefold() for part in parts)) > 1 else "VERIFIED"
        target.focus_keyword_source = result.source
    return result

