"""Manifest-bound Batch Draft Publisher for all prepared Agent 1 articles.

The module intentionally stops before the first write when any planned item
cannot be prepared or preflighted. It never finalizes a public/scheduled status;
that is delegated to ``publication_scheduler.py`` after Media and Rank Math.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import requests

from agent1_publisher import Agent1Publisher, PublisherWorkItem
from content_plan import ContentPlanPost, content_plan_manifest_sha256, load_content_plan_posts
from media_publisher import MediaPublisher, MediaPublisherError
from publisher_common import PublisherError
from publisher_identity import PublisherIdentity, PublisherIdentityError
from rank_math_metadata_client import RankMathMetadataClient
from safety import SafetyError


class BatchPublisherError(RuntimeError):
    """Raised when a whole-plan Draft batch is not safe to begin."""


@dataclass(frozen=True)
class PreparedBatchItem:
    plan: ContentPlanPost
    item: PublisherWorkItem


class Agent1BatchDraftPublisher:
    """Create missing Drafts without requiring users to pass each code."""

    def __init__(self, project_path: str | Path = ".") -> None:
        self.project = Path(project_path).resolve()
        self.publisher = Agent1Publisher(self.project)

    def ordered_plan(self, post_codes: Iterable[str] | None = None) -> list[ContentPlanPost]:
        posts = load_content_plan_posts(self.project)
        requested = set(post_codes or [])
        if requested:
            available = {post.post_code for post in posts}
            unknown = requested - available
            if unknown:
                raise BatchPublisherError(f"unknown Content Plan codes: {sorted(unknown)}")
            posts = [post for post in posts if post.post_code in requested]
        return sorted(posts, key=lambda post: (post.publish_date, post.post_code))

    def prepare_all(self, post_codes: Iterable[str] | None = None) -> list[PreparedBatchItem]:
        prepared: list[PreparedBatchItem] = []
        for plan in self.ordered_plan(post_codes):
            item = self.publisher.prepare(plan.post_code)
            if item.plan.publish_date != plan.publish_date:
                raise BatchPublisherError(f"Content Plan changed while preparing {plan.post_code}")
            prepared.append(PreparedBatchItem(plan=plan, item=item))
        return prepared

    def manifest_sha256(self, prepared: list[PreparedBatchItem]) -> str:
        return content_plan_manifest_sha256(
            self.project,
            [value.plan for value in prepared],
            schedule_time="09:00",
        )

    def preflight(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        try:
            prepared = self.prepare_all(post_codes)
        except (OSError, PublisherError, PublisherIdentityError, SafetyError) as exc:
            return {"ready": False, "items": [{"status": "BLOCKED", "reason": str(exc)}]}
        results: list[dict[str, Any]] = []
        for value in prepared:
            try:
                checks, existing, category_id = self.publisher.preflight(session, value.item)
                if existing:
                    selected = self.publisher._select_existing(existing, value.item)
                    verification = self.publisher._verify_post(
                        session,
                        self.publisher._base_url(),
                        int(selected["id"]),
                        value.item,
                        category_id,
                    )
                    results.append({
                        "post_code": value.plan.post_code,
                        "status": "DRAFT_ALREADY_VERIFIED",
                        "preflight": checks,
                        "post_id": int(selected["id"]),
                        "verification": verification["identity_checks"],
                    })
                else:
                    results.append({
                        "post_code": value.plan.post_code,
                        "status": "DRAFT_READY_TO_CREATE",
                        "preflight": checks,
                    })
            except (OSError, PublisherError, PublisherIdentityError, SafetyError) as exc:
                results.append({"post_code": value.plan.post_code, "status": "BLOCKED", "reason": str(exc)})
        return {
            "ready": bool(results) and all(result["status"] != "BLOCKED" for result in results),
            "manifest_sha256": self.manifest_sha256(prepared),
            "post_codes": [value.plan.post_code for value in prepared],
            "items": results,
        }

    def execute(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        preflight = self.preflight(session=session, post_codes=post_codes)
        if not preflight.get("ready"):
            return {**preflight, "status": "BATCH_BLOCKED", "write_executed": False}
        prepared = self.prepare_all(post_codes)
        manifest = str(preflight["manifest_sha256"])
        draft_requests = 0
        results: list[dict[str, Any]] = []
        for value in prepared:
            result = self.publisher.run(
                value.item,
                execute=True,
                update_existing=False,
                batch_manifest_sha256=manifest,
                batch_draft_request_count=draft_requests,
                session=session,
            )
            if result.get("write_executed"):
                draft_requests += 1
            results.append(result)
        return {
            **preflight,
            "status": "BATCH_DRAFTS_VERIFIED",
            "write_executed": bool(draft_requests),
            "draft_request_count": draft_requests,
            "results": results,
        }

    def _verified_draft_records(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
    ) -> tuple[list[PreparedBatchItem], str, list[tuple[PreparedBatchItem, int]]]:
        """Read every prepared item back as the exact Draft to be processed.

        This re-runs identity, category, binding and prose checks after the
        Draft stage.  It happens before the first batch Media or Rank Math
        write, so an unrelated Draft cannot be selected by a later phase.
        """
        prepared = self.prepare_all(post_codes)
        manifest = self.manifest_sha256(prepared)
        records: list[tuple[PreparedBatchItem, int]] = []
        for value in prepared:
            _, existing, category_id = self.publisher.preflight(session, value.item)
            selected = self.publisher._select_existing(existing, value.item)
            post_id = int(selected["id"])
            self.publisher._verify_post(
                session,
                self.publisher._base_url(),
                post_id,
                value.item,
                category_id,
                expected_status="draft",
            )
            records.append((value, post_id))
        return prepared, manifest, records

    def process_media_and_rank_math(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        """Attach authorized assets then write/read back Focus Keywords.

        The method processes the full, already-created Draft list only after
        each Post has been re-verified.  Media and bridge writes use distinct
        manifest-bound Safety gates and global request counters.  A network
        error is never retried as a POST by either underlying client.
        """
        try:
            prepared, manifest, records = self._verified_draft_records(
                session=session,
                post_codes=post_codes,
            )
            rank_reader = RankMathMetadataClient(self.project)
            # GET preflight confirms bridge route, WordPress authentication,
            # Draft state and code binding before any Media/Rank Math write.
            for value, post_id in records:
                focus_state = rank_reader.read_post_focus_keyword(
                    post_id,
                    expected_post_code=value.plan.post_code,
                )
                if focus_state.get("binding_state") != "bound":
                    raise BatchPublisherError(
                        f"{value.plan.post_code} is not bound to its verified WordPress Draft"
                    )
                if value.item.media_plan.status != "READY" or not value.item.media_plan.assets:
                    raise BatchPublisherError(
                        f"{value.plan.post_code} has no authorized local Media plan"
                    )
        except (OSError, requests.RequestException, PublisherError, PublisherIdentityError, SafetyError, MediaPublisherError, BatchPublisherError) as exc:
            return {"status": "BATCH_BLOCKED", "write_executed": False, "reason": str(exc)}

        media_state = {"count": 0}
        media_client = MediaPublisher(
            session,
            self.publisher._base_url(),
            batch_manifest_sha256=manifest,
            batch_request_state=media_state,
        )
        media_results: list[dict[str, Any]] = []
        try:
            for value, post_id in records:
                media_results.append({
                    "post_code": value.plan.post_code,
                    "post_id": post_id,
                    "result": media_client.process(
                        value.item.media_plan,
                        post_code=value.plan.post_code,
                        post_id=post_id,
                        content=value.item.content,
                    ),
                })
        except (OSError, requests.RequestException, SafetyError, MediaPublisherError) as exc:
            return {
                "status": "BATCH_MEDIA_NOT_VERIFIED",
                "write_executed": bool(media_state["count"]),
                "media_request_count": media_state["count"],
                "media_results": media_results,
                "reason": str(exc),
            }

        rank_state = {"count": 0}
        rank_client = RankMathMetadataClient(
            self.project,
            batch_manifest_sha256=manifest,
            batch_request_state=rank_state,
        )
        rank_results: list[dict[str, Any]] = []
        try:
            for value, post_id in records:
                identity = PublisherIdentity(
                    post_code=value.plan.post_code,
                    post_id=post_id,
                    focus_keyword=value.plan.focus_keyword,
                    title=value.item.identity.title,
                    slug=value.item.identity.slug,
                    status="draft",
                    source=value.item.draft_path,
                )
                result = rank_client.update_post_focus_keyword(
                    value.plan.post_code,
                    post_id,
                    identity=identity,
                )
                if result.get("status") != "RANK_MATH_FOCUS_KEYWORD_VERIFIED":
                    raise BatchPublisherError(
                        f"{value.plan.post_code} Rank Math did not receive a verified readback: {result}"
                    )
                rank_results.append({"post_code": value.plan.post_code, "post_id": post_id, "result": result})
        except (OSError, requests.RequestException, SafetyError, BatchPublisherError) as exc:
            return {
                "status": "BATCH_RANK_MATH_NOT_VERIFIED",
                "write_executed": True,
                "media_request_count": media_state["count"],
                "rank_math_request_count": rank_state["count"],
                "media_results": media_results,
                "rank_math_results": rank_results,
                "reason": str(exc),
            }
        return {
            "status": "BATCH_MEDIA_AND_RANK_MATH_VERIFIED",
            "write_executed": bool(media_state["count"] or rank_state["count"]),
            "manifest_sha256": manifest,
            "post_codes": [value.plan.post_code for value in prepared],
            "media_request_count": media_state["count"],
            "rank_math_request_count": rank_state["count"],
            "media_results": media_results,
            "rank_math_results": rank_results,
        }

    def execute_complete(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
        schedule_time: str = "09:00",
    ) -> dict[str, Any]:
        """Run Draft → Media → Rank Math → final status transition in order."""
        drafts = self.execute(session=session, post_codes=post_codes)
        if drafts.get("status") != "BATCH_DRAFTS_VERIFIED":
            return {"status": "BATCH_BLOCKED", "stage": "draft", "drafts": drafts}
        enrichment = self.process_media_and_rank_math(session=session, post_codes=post_codes)
        if enrichment.get("status") != "BATCH_MEDIA_AND_RANK_MATH_VERIFIED":
            return {"status": "BATCH_BLOCKED", "stage": "media_or_rank_math", "drafts": drafts, "enrichment": enrichment}
        from publication_scheduler import Agent1PublicationScheduler

        finalization = Agent1PublicationScheduler(
            self.project,
            schedule_time=schedule_time,
        ).finalize(session=session, post_codes=post_codes)
        return {
            "status": finalization.get("status", "BATCH_BLOCKED"),
            "drafts": drafts,
            "enrichment": enrichment,
            "finalization": finalization,
        }


class Agent1ScheduledMediaUpdater:
    """Repair Media on already scheduled Agent 1 Posts only.

    This entry point never creates a Post and never changes status/date. It
    requires every existing Post to be read back as ``future`` before the
    first Media write and uses the separate scheduled-Media Safety gate.
    """

    def __init__(self, project_path: str | Path = ".") -> None:
        self.project = Path(project_path).resolve()
        self.publisher = Agent1Publisher(self.project)

    def ordered_plan(self, post_codes: Iterable[str] | None = None) -> list[ContentPlanPost]:
        posts = load_content_plan_posts(self.project)
        requested = set(post_codes or [])
        if requested:
            available = {post.post_code for post in posts}
            unknown = requested - available
            if unknown:
                raise BatchPublisherError(f"unknown Content Plan codes: {sorted(unknown)}")
            posts = [post for post in posts if post.post_code in requested]
        return sorted(posts, key=lambda post: (post.publish_date, post.post_code))

    def prepare_all(self, post_codes: Iterable[str] | None = None) -> list[PreparedBatchItem]:
        return [
            PreparedBatchItem(plan=plan, item=self.publisher.prepare(plan.post_code))
            for plan in self.ordered_plan(post_codes)
        ]

    def manifest_sha256(self, prepared: list[PreparedBatchItem]) -> str:
        return content_plan_manifest_sha256(
            self.project,
            [value.plan for value in prepared],
            schedule_time="09:00",
        )

    def preflight(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        try:
            prepared = self.prepare_all(post_codes)
            manifest = self.manifest_sha256(prepared)
            records: list[tuple[PreparedBatchItem, int, str]] = []
            checks: list[dict[str, Any]] = []
            for value in prepared:
                try:
                    _, existing, category_id = self.publisher.preflight(session, value.item)
                    selected = self.publisher._select_existing(existing, value.item)
                    post_id = int(selected["id"])
                    verification = self.publisher._verify_post(
                        session,
                        self.publisher._base_url(),
                        post_id,
                        value.item,
                        category_id,
                        require_content_match=False,
                        expected_status="future",
                    )
                    current_content = str((verification["post_payload"].get("content") or {}).get("raw", ""))
                    records.append((value, post_id, MediaPublisher.remove_managed_figures(current_content)))
                    checks.append({
                        "post_code": value.plan.post_code,
                        "post_id": post_id,
                        "status": "SCHEDULED_MEDIA_READY",
                        "identity_checks": verification["identity_checks"],
                        "scheduled_at": verification["post_payload"].get("date"),
                    })
                except (OSError, requests.RequestException, PublisherError, PublisherIdentityError, SafetyError, BatchPublisherError) as exc:
                    checks.append({"post_code": value.plan.post_code, "status": "BLOCKED", "reason": str(exc)})
            if not records or any(check.get("status") == "BLOCKED" for check in checks):
                return {
                    "ready": False,
                    "status": "SCHEDULED_MEDIA_BLOCKED",
                    "manifest_sha256": manifest,
                    "post_codes": [value.plan.post_code for value in prepared],
                    "items": checks,
                }
            return {
                "ready": bool(records),
                "manifest_sha256": manifest,
                "post_codes": [value.plan.post_code for value, _, _ in records],
                "items": checks,
                "records": records,
            }
        except (OSError, requests.RequestException, PublisherError, PublisherIdentityError, SafetyError, BatchPublisherError) as exc:
            return {"ready": False, "status": "SCHEDULED_MEDIA_BLOCKED", "write_executed": False, "reason": str(exc)}

    def execute(
        self,
        *,
        session: requests.Session,
        post_codes: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        preflight = self.preflight(session=session, post_codes=post_codes)
        if not preflight.get("ready"):
            return preflight
        records = preflight.pop("records")
        manifest = str(preflight["manifest_sha256"])
        media_state = {"count": 0}
        media_client = MediaPublisher(
            session,
            self.publisher._base_url(),
            batch_manifest_sha256=manifest,
            batch_request_state=media_state,
            expected_post_status="future",
        )
        results: list[dict[str, Any]] = []
        try:
            for value, post_id, current_content in records:
                result = media_client.process(
                    value.item.media_plan,
                    post_code=value.plan.post_code,
                    post_id=post_id,
                    content=current_content,
                )
                results.append({"post_code": value.plan.post_code, "post_id": post_id, "result": result})
        except (OSError, requests.RequestException, SafetyError, MediaPublisherError) as exc:
            return {
                **preflight,
                "status": "SCHEDULED_MEDIA_NOT_VERIFIED",
                "write_executed": bool(media_state["count"]),
                "media_request_count": media_state["count"],
                "results": results,
                "reason": str(exc),
            }
        return {
            **preflight,
            "status": "SCHEDULED_MEDIA_VERIFIED",
            "write_executed": bool(media_state["count"]),
            "media_request_count": media_state["count"],
            "results": results,
        }

