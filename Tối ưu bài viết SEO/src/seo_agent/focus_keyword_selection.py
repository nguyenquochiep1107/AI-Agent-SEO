"""Select one Rank Math Focus Keyword from verified per-keyword scores.

Rank Math's stored ``rank_math_seo_score`` is the score for the currently
saved configuration.  It is not evidence for the score of another keyword.
This module therefore accepts only an explicit score capture for each
candidate and fails closed when the capture is incomplete or tied.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class FocusKeywordSelectionError(ValueError):
    """Raised when a score capture cannot be used safely."""


def _clean_keyword(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _key(value: str) -> str:
    return _clean_keyword(value).casefold()


@dataclass(frozen=True)
class RankMathKeywordScore:
    keyword: str
    score: float
    source: str
    captured_at: str | None = None
    content_sha256: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FocusKeywordSelection:
    url: str
    status: str
    candidates: tuple[str, ...]
    scores: tuple[RankMathKeywordScore, ...]
    selected_keyword: str | None
    selected_score: float | None
    source: str
    message: str
    captured_at: str
    content_sha256: str | None = None

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["candidates"] = list(self.candidates)
        payload["scores"] = [item.as_dict() for item in self.scores]
        return payload


def split_focus_keywords(value: Any) -> list[str]:
    """Split a Rank Math readback into unique candidate phrases."""
    parts = [_clean_keyword(part) for part in re.split(r"[,;\n]+", str(value or ""))]
    result: list[str] = []
    seen: set[str] = set()
    for part in parts:
        marker = _key(part)
        if part and marker not in seen:
            seen.add(marker)
            result.append(part)
    return result


def _score(value: Any) -> float:
    if isinstance(value, bool):
        raise FocusKeywordSelectionError("Điểm Rank Math không được là boolean")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise FocusKeywordSelectionError(f"Điểm Rank Math không phải số: {value!r}") from exc
    if not math.isfinite(number) or not 0 <= number <= 100:
        raise FocusKeywordSelectionError(f"Điểm Rank Math phải nằm trong 0..100: {value!r}")
    return number


def _captured_at(value: Any) -> str:
    text = _clean_keyword(value)
    if not text:
        return datetime.now(timezone.utc).isoformat()
    try:
        datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise FocusKeywordSelectionError("captured_at phải là ISO-8601") from exc
    return text


def select_highest_rank_math_score(
    url: str,
    candidates: list[str] | tuple[str, ...],
    scores: list[RankMathKeywordScore] | tuple[RankMathKeywordScore, ...],
    *,
    source: str,
    captured_at: str | None = None,
    content_sha256: str | None = None,
) -> FocusKeywordSelection:
    """Select a unique maximum; never break a score tie implicitly."""
    normalized_candidates = tuple(split_focus_keywords(",".join(candidates)))
    if not normalized_candidates:
        raise FocusKeywordSelectionError("Không có ứng viên Focus Keyword để chấm điểm")
    if not source.strip():
        raise FocusKeywordSelectionError("Thiếu nguồn điểm Rank Math")

    normalized_scores: list[RankMathKeywordScore] = []
    score_by_key: dict[str, RankMathKeywordScore] = {}
    for item in scores:
        keyword = _clean_keyword(item.keyword)
        if not keyword:
            raise FocusKeywordSelectionError("Score capture có keyword trống")
        marker = _key(keyword)
        if marker in score_by_key:
            raise FocusKeywordSelectionError(f"Score capture bị lặp keyword: {keyword}")
        score_item = RankMathKeywordScore(
            keyword=keyword,
            score=_score(item.score),
            source=item.source.strip() or source,
            captured_at=item.captured_at or captured_at,
            content_sha256=item.content_sha256 or content_sha256,
        )
        score_by_key[marker] = score_item
        normalized_scores.append(score_item)

    missing = [keyword for keyword in normalized_candidates if _key(keyword) not in score_by_key]
    if missing:
        return FocusKeywordSelection(
            url=url,
            status="RANK_MATH_SCORE_INCOMPLETE",
            candidates=normalized_candidates,
            scores=tuple(normalized_scores),
            selected_keyword=None,
            selected_score=None,
            source=source,
            message=f"Chưa có điểm Rank Math xác thực cho: {', '.join(missing)}",
            captured_at=_captured_at(captured_at),
            content_sha256=content_sha256,
        )

    comparable = [score_by_key[_key(keyword)] for keyword in normalized_candidates]
    highest = max(item.score for item in comparable)
    winners = [item for item in comparable if item.score == highest]
    if len(winners) > 1:
        return FocusKeywordSelection(
            url=url,
            status="RANK_MATH_SCORE_TIE_REVIEW",
            candidates=normalized_candidates,
            scores=tuple(comparable),
            selected_keyword=None,
            selected_score=highest,
            source=source,
            message="Có nhiều keyword cùng điểm cao nhất; cần owner quyết định, không tự chọn theo thứ tự.",
            captured_at=_captured_at(captured_at),
            content_sha256=content_sha256,
        )

    winner = winners[0]
    return FocusKeywordSelection(
        url=url,
        status="RANK_MATH_SINGLE_FOCUS_SELECTED",
        candidates=normalized_candidates,
        scores=tuple(comparable),
        selected_keyword=winner.keyword,
        selected_score=winner.score,
        source=source,
        message="Đã chọn keyword duy nhất có điểm Rank Math cao nhất; chưa ghi WordPress.",
        captured_at=_captured_at(captured_at),
        content_sha256=content_sha256,
    )


class RankMathScoreMapProvider:
    """Read an explicit Rank Math editor score capture from JSON.

    Expected shape::

        {
          "https://fuwa.com.vn/post/": {
            "source": "RANK_MATH_EDITOR_CAPTURE",
            "captured_at": "2026-12-04T10:00:00+07:00",
            "content_sha256": "...",
            "scores": [{"keyword": "...", "score": 82}]
          }
        }

    This is not a heuristic and cannot be replaced by search volume or the
    stored score of another keyword.
    """

    def __init__(self, mapping_path: str | Path) -> None:
        self.path = Path(mapping_path)
        if not self.path.is_file():
            raise FocusKeywordSelectionError(f"Không tìm thấy Rank Math score map: {self.path}")
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise FocusKeywordSelectionError(f"Rank Math score map không đọc được: {self.path}") from exc
        if not isinstance(payload, dict):
            raise FocusKeywordSelectionError("Rank Math score map phải là JSON object URL → record")
        self.mapping = payload

    def scores_for(self, url: str, candidates: list[str]) -> tuple[str, str | None, str | None, list[RankMathKeywordScore]]:
        record = self.mapping.get(url.rstrip("/"))
        if record is None:
            record = self.mapping.get(url)
        if not isinstance(record, dict):
            raise FocusKeywordSelectionError(f"Score map chưa có record cho URL: {url}")
        source = _clean_keyword(record.get("source"))
        captured_at = record.get("captured_at")
        content_sha256 = _clean_keyword(record.get("content_sha256")) or None
        raw_scores = record.get("scores")
        if not isinstance(raw_scores, list):
            raise FocusKeywordSelectionError("Score map phải có mảng scores")
        scores: list[RankMathKeywordScore] = []
        for item in raw_scores:
            if not isinstance(item, dict):
                raise FocusKeywordSelectionError("Mỗi score capture phải là object")
            scores.append(
                RankMathKeywordScore(
                    keyword=_clean_keyword(item.get("keyword")),
                    score=_score(item.get("score")),
                    source=_clean_keyword(item.get("source")) or source,
                    captured_at=_clean_keyword(item.get("captured_at")) or (str(captured_at) if captured_at else None),
                    content_sha256=_clean_keyword(item.get("content_sha256")) or content_sha256,
                )
            )
        return source, str(captured_at) if captured_at is not None else None, content_sha256, scores


def select_highest_sheet1_volume(url: str, candidates: list[str], keyword_rows: list[Any]) -> dict[str, Any]:
    """Choose one existing Rank Math phrase only when Sheet1 has comparable volume.

    A missing match is not zero. Duplicate Sheet1 rows with conflicting volume
    block selection; tied maxima need review. This is a campaign decision, not
    a claim about Rank Math's SEO score or Google's ranking.
    """
    phrases = split_focus_keywords(",".join(candidates))
    if not phrases:
        raise FocusKeywordSelectionError("Rank Math không có Focus Keyword ứng viên")
    volume_by_key: dict[str, float] = {}
    for row in keyword_rows:
        key = _key(row.keyword)
        raw = row.volume
        if raw is None or str(raw).strip() == "":
            continue
        try:
            volume = float(str(raw).strip().replace(",", ""))
        except ValueError:
            continue
        if not math.isfinite(volume) or volume < 0:
            continue
        if key in volume_by_key and volume_by_key[key] != volume:
            return {"url": url, "status": "SHEET1_VOLUME_CONFLICT", "selected_keyword": None,
                    "volumes": [], "message": f"Sheet1 có Volume mâu thuẫn cho {row.keyword}.", "no_cms_write": True}
        volume_by_key[key] = volume
    comparisons = [{"keyword": phrase, "volume": volume_by_key.get(_key(phrase))} for phrase in phrases]
    missing = [item["keyword"] for item in comparisons if item["volume"] is None]
    result: dict[str, Any] = {"url": url, "volumes": comparisons, "selected_keyword": None,
                              "selected_volume": None, "source": "SHEET1_INPUT_VOLUME",
                              "no_cms_write": True}
    if missing:
        result.update(status="SHEET1_VOLUME_INCOMPLETE", message=f"Sheet1 thiếu Volume khớp cho: {', '.join(missing)}")
        return result
    maximum = max(item["volume"] for item in comparisons)
    winners = [item for item in comparisons if item["volume"] == maximum]
    if len(winners) != 1:
        result.update(status="SHEET1_VOLUME_TIE_REVIEW", message="Các Focus Keyword có Volume cao nhất bằng nhau.")
        return result
    result.update(status="SHEET1_VOLUME_SINGLE_FOCUS_SELECTED", selected_keyword=winners[0]["keyword"],
                  selected_volume=maximum,
                  message="Đã chọn Focus Keyword có Volume Sheet1 cao nhất; chưa ghi WordPress.")
    return result
