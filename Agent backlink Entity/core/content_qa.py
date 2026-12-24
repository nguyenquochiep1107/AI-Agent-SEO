"""Deterministic content, entity, link, media and policy QA."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping

from .content_engine import ContentPackage
from .duplicate_checker import DuplicateResult
from .media_production import MediaValidationResult, MediaValidator
from .models import ALLOWED_PLATFORMS, canonical_hash


@dataclass(frozen=True)
class QAReport:
    status: str
    instance_id: str
    revision: int
    content_hash: str
    hard_failures: tuple[str, ...]
    review_items: tuple[str, ...]
    passed_checks: tuple[str, ...]
    skill_id: str = "S13"
    skill_version: str = "0.1.0"
    input_hash: str = ""
    guard_refs: tuple[str, ...] = (
        "core/content_qa.py",
        "core/media_production.py",
        "core/duplicate_checker.py",
    )


class ContentQA:
    FORBIDDEN_ACTIONS = ("auto-reply", "auto reply", "auto-like", "autolike", "upvote", "follow farm", "captcha bypass")

    def __init__(self, media_validator: MediaValidator | None = None, min_utility_characters: int = 30) -> None:
        self.media_validator = media_validator or MediaValidator()
        self.min_utility_characters = min_utility_characters

    def evaluate(
        self,
        package: ContentPackage,
        policy: Mapping[str, Any] | None = None,
        duplicate: DuplicateResult | None = None,
    ) -> QAReport:
        failures: list[str] = []
        reviews: list[str] = []
        passed: list[str] = []
        if package.platform not in ALLOWED_PLATFORMS:
            failures.append("PLATFORM_NOT_ALLOWLISTED")
        else:
            passed.append("PLATFORM_ALLOWLIST")
        if package.link_count > 1:
            failures.append("TARGET_LINK_COUNT_OVER_ONE")
        else:
            passed.append(f"TARGET_LINK_COUNT_{package.link_count}")
        if package.link_mode == "NO_LINK" and package.target_url:
            failures.append("NO_LINK_WITH_TARGET")
        utility_text = _remove_urls(package.text).strip()
        if len(utility_text) < self.min_utility_characters:
            failures.append("CONTENT_NOT_USEFUL_WITHOUT_LINK")
        else:
            passed.append("UTILITY_WITHOUT_LINK")
        if any(term in package.text.lower() for term in self.FORBIDDEN_ACTIONS):
            failures.append("FORBIDDEN_AUTOMATION_ACTION")
        else:
            passed.append("FORBIDDEN_ACTION_SCAN")
        if not package.disclosure.strip():
            reviews.append("DISCLOSURE_MISSING")
        else:
            passed.append("DISCLOSURE_PRESENT")
        self._platform_checks(package, failures, reviews, passed)
        if policy is None or policy.get("verdict") != "PASS":
            reviews.append("POLICY_NOT_PASS")
        else:
            passed.append("POLICY_PASS")
        if duplicate is not None:
            if duplicate.status == "EXACT":
                failures.append("EXACT_DUPLICATE")
            elif duplicate.status == "NEAR_REVIEW":
                reviews.append("NEAR_DUPLICATE_REVIEW")
            else:
                passed.append("DUPLICATE_DISTINCT")
        for media in package.media:
            media_result = self.media_validator.validate(media)
            if media_result.status != "PASS":
                failures.extend(media_result.reason_codes)
            else:
                passed.append(f"MEDIA_{media_result.media_id}")
        if failures:
            status = "FAIL"
        elif reviews:
            status = "NEEDS_REVIEW"
        else:
            status = "PASS"
        return QAReport(status, package.instance_id, package.revision, package.content_hash, tuple(sorted(set(failures))), tuple(sorted(set(reviews))), tuple(sorted(set(passed))), input_hash=canonical_hash({"content_hash": package.content_hash, "policy": dict(policy or {}), "duplicate": duplicate.status if duplicate else None}))

    @staticmethod
    def _platform_checks(package: ContentPackage, failures: list[str], reviews: list[str], passed: list[str]) -> None:
        fields = package.structured_payload
        if package.platform == "pinterest":
            if not package.title.strip():
                failures.append("PINTEREST_TITLE_MISSING")
            if not fields.get("alt_text", "").strip():
                failures.append("PINTEREST_ALT_MISSING")
            if not package.media:
                failures.append("PINTEREST_MEDIA_MISSING")
        elif package.platform == "tumblr":
            if not fields.get("blocks"):
                failures.append("TUMBLR_BLOCKS_MISSING")
        elif package.platform == "band":
            if not fields.get("community_disclosure"):
                reviews.append("BAND_DISCLOSURE_REVIEW")
        if package.platform == "linkedin" and not package.disclosure.strip():
            reviews.append("LINKEDIN_AFFILIATION_REVIEW")
        if package.text.strip():
            passed.append("PLATFORM_PAYLOAD_PRESENT")


def _remove_urls(text: str) -> str:
    return re.sub(r"https?://\S+", "", text)
