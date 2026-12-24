"""Finalize verified Agent 1 Drafts as scheduled or past-due public Posts.

This module deliberately does not create content or Posts. It is the final
status transition after Writer, Quality Gate, Media Publisher and Rank Math
have already completed on an exactly verified Draft.
"""

from __future__ import annotations

import re
import time as time_module
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Callable, Iterable

import requests

from agent1_publisher import Agent1Publisher, PublisherWorkItem
from content_plan import ContentPlanPost, content_plan_manifest_sha256, load_content_plan_posts
from publisher_common import PublisherError, api_call, post_reference, require_status
from publisher_identity import PublisherIdentityError
from rank_math_metadata_client import RankMathMetadataClient
from safety import (
    PRODUCTION_PUBLISH_PAST_DUE_ALLOWED_FIELDS,
    PRODUCTION_SCHEDULE_ALLOWED_FIELDS,
    SafetyError,
    get_safety_config,
)


DEFAULT_SCHEDULE_TIME = "09:00"
TIME_PATTERN = re.compile(r"^(?P<hour>[01]\d|2[0-3]):(?P<minute>[0-5]\d)$")


class PublicationScheduleError(RuntimeError):
    """Raised when a Draft cannot be safely finalized."""


@dataclass(frozen=True)
class FinalizationPlan:
    post_code: str
    planned_date: date
    scheduled_at: datetime
    action: str


def parse_schedule_time(value: str) -> time:
    match = TIME_PATTERN.fullmatch(value.strip())
    if not match:
        raise PublicationScheduleError("schedule time must use HH:MM in the WordPress site timezone")
    return time(hour=int(match.group("hour")), minute=int(match.group("minute")))


class Agent1PublicationScheduler:
    """Verify and transition pre-existing Agent 1 Drafts in plan order."""

    def __init__(
        self,
        project_path: str | Path = ".",
        *,
        schedule_time: str = DEFAULT_SCHEDULE_TIME,
        now: Callable[[], datetime] = datetime.now,
        rank_math_reader: Callable[[PublisherWorkItem, int], dict[str, Any]] | None = None,
    ) -> None:
        self.project = Path(project_path).resolve()
        self.publisher = Agent1Publisher(self.project)
        self.schedule_time_text = schedule_time
        self.schedule_time = parse_schedule_time(schedule_time)
        self.now = now
        self.rank_math_reader = rank_math_reader
        self.schedule_requests = 0
        self.past_due_publish_requests = 0

    def ordered_plan(self, post_codes: Iterable[str] | None = None) -> list[ContentPlanPost]:
        posts = load_content_plan_posts(self.project)
        requested = set(post_codes or [])
        if requested:
            actual = {post.post_code for post in posts}
            unknown = requested - actual
            if unknown:
                raise PublicationScheduleError(f"unknown Content Plan codes: {sorted(unknown)}")
            posts = [post for post in posts if post.post_code in requested]
        return sorted(posts, key=lambda post: (post.publish_date, post.post_code))

    def manifest_sha256(self, posts: list[ContentPlanPost]) -> str:
        return content_plan_manifest_sha256(
            self.project,
            posts,
            schedule_time=self.schedule_time_text,
        )

    def finalization_plan(self, post: ContentPlanPost, *, now: datetime | None = None) -> FinalizationPlan:
        current = now or self.now()
        scheduled_at = datetime.combine(post.publish_date, self.schedule_time)
        if post.publish_date < current.date():
            action = "PUBLISH_PAST_DUE"
        elif scheduled_at > current:
            action = "SCHEDULE"
        else:
            raise PublicationScheduleError(
                f"{post.post_code} has reached today's scheduled time without an explicit same-day publish policy"
            )
        return FinalizationPlan(
            post_code=post.post_code,
            planned_date=post.publish_date,
            scheduled_at=scheduled_at,
            action=action,
        )

    def _rank_math_state(self, item: PublisherWorkItem, post_id: int) -> dict[str, Any]:
        if self.rank_math_reader is not None:
            result = self.rank_math_reader(item, post_id)
        else:
            result = RankMathMetadataClient(self.project).read_post_focus_keyword(
                post_id,
                expected_post_code=item.post_code,
            )
        if not isinstance(result, dict):
            raise PublicationScheduleError("Rank Math readback did not return an object")
        if result.get("binding_state") != "bound":
            raise PublicationScheduleError("Rank Math bridge did not confirm Agent 1 Post-code binding")
        if str(result.get("value", "")).strip() != item.plan.focus_keyword:
            raise PublicationScheduleError("Rank Math Focus Keyword does not match the Content Plan")
        return result

    @staticmethod
    def _verify_media(item: PublisherWorkItem, post: dict[str, Any]) -> dict[str, Any]:
        if item.media_plan.status != "READY" or not item.media_plan.assets:
            raise PublicationScheduleError("IMAGE_NEEDS_REVIEW: local Media plan is not ready")
        featured_media = post.get("featured_media")
        if not isinstance(featured_media, int) or featured_media <= 0:
            raise PublicationScheduleError("Draft does not have a verified Featured Image")
        content = str((post.get("content") or {}).get("raw", ""))
        figure_count = len(re.findall(r'<figure\b[^>]*\bwp-block-image\b', content, flags=re.IGNORECASE))
        if figure_count < len(item.media_plan.assets):
            raise PublicationScheduleError("Draft content does not contain every required verified image figure")
        return {"featured_media": featured_media, "figure_count": figure_count}

    def _draft_for_plan(
        self,
        session: requests.Session,
        plan: ContentPlanPost,
    ) -> tuple[PublisherWorkItem, dict[str, Any], int, dict[str, Any], int]:
        item = self.publisher.prepare(plan.post_code)
        if item.plan.publish_date != plan.publish_date:
            raise PublicationScheduleError("Content Plan date changed during batch preparation")
        base = self.publisher._base_url()
        _, existing, category_id = self.publisher.preflight(session, item)
        if not existing:
            raise PublicationScheduleError(f"{plan.post_code} does not have a verified Draft")
        selected = self.publisher._select_existing(existing, item)
        post_id = int(selected["id"])
        verification = self.publisher._verify_post(
            session,
            base,
            post_id,
            item,
            category_id,
            expected_status="draft",
        )
        post = verification["post_payload"]
        return item, post, post_id, verification, category_id

    def preflight(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        posts = self.ordered_plan(post_codes)
        manifest = self.manifest_sha256(posts)
        checks: list[dict[str, Any]] = []
        for plan in posts:
            try:
                item, post, post_id, verification, _ = self._draft_for_plan(session, plan)
                rank_math = self._rank_math_state(item, post_id)
                media = self._verify_media(item, post)
                checks.append(
                    {
                        "post_code": plan.post_code,
                        "status": "READY_FOR_FINALIZATION",
                        "post": post_reference(self.publisher._base_url(), post),
                        "identity_checks": verification["identity_checks"],
                        "rank_math": rank_math,
                        "media": media,
                        "finalization": self.finalization_plan(plan).__dict__ | {"planned_date": plan.publish_date.isoformat(), "scheduled_at": self.finalization_plan(plan).scheduled_at.isoformat()},
                    }
                )
            except (PublicationScheduleError, PublisherError, PublisherIdentityError, SafetyError, OSError) as exc:
                checks.append({"post_code": plan.post_code, "status": "BLOCKED", "reason": str(exc)})
        ready = all(check.get("status") == "READY_FOR_FINALIZATION" for check in checks)
        return {
            "manifest_sha256": manifest,
            "schedule_time": self.schedule_time_text,
            "post_codes": [post.post_code for post in posts],
            "ready": ready,
            "items": checks,
        }

    def _verify_finalized(
        self,
        session: requests.Session,
        item: PublisherWorkItem,
        post_id: int,
        category_id: int,
        *,
        expected_status: str,
        expected_date: datetime | None,
    ) -> dict[str, Any]:
        last_error: Exception | None = None
        # WordPress can return the prior Draft status very briefly after a
        # successful status transition. This is GET-only reconciliation, not a
        # POST retry: at most ten reads over eighteen seconds are permitted
        # before failing. The bounded window covers the observed WordPress
        # status-propagation delay without ever sending a second write.
        for attempt in range(10):
            try:
                verified = self.publisher._verify_post(
                    session,
                    self.publisher._base_url(),
                    post_id,
                    item,
                    category_id,
                    expected_status=expected_status,
                )
                post = verified["post_payload"]
                if expected_date is not None:
                    actual = str(post.get("date", "")).replace("Z", "+00:00")
                    try:
                        actual_date = datetime.fromisoformat(actual).replace(tzinfo=None)
                    except ValueError as exc:
                        raise PublicationScheduleError("WordPress scheduled-date readback is invalid") from exc
                    if actual_date != expected_date:
                        raise PublicationScheduleError("WordPress scheduled-date readback does not match Content Plan")
                return verified
            except (PublisherError, PublisherIdentityError, PublicationScheduleError) as exc:
                last_error = exc
                if attempt < 9:
                    time_module.sleep(2)
        raise PublicationScheduleError(f"WordPress finalization readback failed after GET-only reconciliation: {last_error}")

    def finalize(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        """Finalize every item only after whole-batch preflight passes."""
        preflight = self.preflight(session=session, post_codes=post_codes)
        if not preflight["ready"]:
            return {**preflight, "status": "BATCH_BLOCKED", "write_executed": False}

        posts = self.ordered_plan(post_codes)
        manifest = str(preflight["manifest_sha256"])
        base = self.publisher._base_url()
        results: list[dict[str, Any]] = []
        for plan in posts:
            item, _, post_id, _, category_id = self._draft_for_plan(session, plan)
            finalization = self.finalization_plan(plan)
            target = f"{base}/wp-json/wp/v2/posts/{post_id}"
            config = get_safety_config()
            if finalization.action == "SCHEDULE":
                payload = {"status": "future", "date": finalization.scheduled_at.isoformat(timespec="seconds")}
                config.assert_production_schedule_allowed(
                    target=target,
                    post_id=post_id,
                    post_code=plan.post_code,
                    scheduled_at=finalization.scheduled_at,
                    now=self.now(),
                    fields=set(payload),
                    manifest_sha256=manifest,
                    request_count=self.schedule_requests,
                )
                self.schedule_requests += 1
                expected_status = "future"
                expected_date = finalization.scheduled_at
            else:
                payload = {"status": "publish"}
                config.assert_production_publish_past_due_allowed(
                    target=target,
                    post_id=post_id,
                    post_code=plan.post_code,
                    planned_date=plan.publish_date,
                    today=self.now().date(),
                    fields=set(payload),
                    manifest_sha256=manifest,
                    request_count=self.past_due_publish_requests,
                )
                self.past_due_publish_requests += 1
                expected_status = "publish"
                expected_date = None
            try:
                response = api_call(session, "POST", target, json_payload=payload)
            except PublisherError as exc:
                try:
                    verified = self._verify_finalized(
                        session,
                        item,
                        post_id,
                        category_id,
                        expected_status=expected_status,
                        expected_date=expected_date,
                    )
                except (PublisherError, PublisherIdentityError, PublicationScheduleError) as verify_exc:
                    raise PublicationScheduleError(
                        f"{plan.post_code} finalization outcome was unclear; GET verification failed and no retry was attempted: {verify_exc}"
                    ) from exc
                reconciled = True
            else:
                require_status(response, 200, f"{plan.post_code} finalization POST")
                verified = self._verify_finalized(
                    session,
                    item,
                    post_id,
                    category_id,
                    expected_status=expected_status,
                    expected_date=expected_date,
                )
                reconciled = False
            results.append(
                {
                    "post_code": plan.post_code,
                    "status": "PUBLISHED_VERIFIED" if expected_status == "publish" else "SCHEDULED_VERIFIED",
                    "post": verified["post"],
                    "scheduled_at": finalization.scheduled_at.isoformat(timespec="seconds") if expected_date else None,
                    "ambiguous_post_reconciled": reconciled,
                }
            )
        return {**preflight, "status": "BATCH_FINALIZED", "write_executed": bool(results), "results": results}
