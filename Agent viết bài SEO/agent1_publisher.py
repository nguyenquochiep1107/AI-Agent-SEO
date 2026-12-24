"""Reusable Agent 1 Publisher for any code in the approved Content Plan.

The default mode is local plan-only. ``--execute`` is required for REST
traffic, and the Safety gates still require a one-execution opt-in before any
Production write. This module never publishes or schedules a Post.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import requests

from agent1_quality_gate import QualityGateError, assert_agent1_quality_gate
from content_plan import ContentPlanError, ContentPlanPost, load_content_plan_post
from image_pipeline import MediaPlan, build_media_plan
from media_publisher import MediaPublisher, MediaPublisherError
from publisher_categories import PublisherCategoryError, resolve_category_id
from publisher_identity import PublisherIdentity, PublisherIdentityError, identity_from_draft, verify_wordpress_identity
from publisher_common import (
    PublisherError as PublisherPreviewError,
    api_call,
    exact_title_matches,
    markdown_to_wordpress,
    parse_draft_source,
    post_reference,
    redact_secrets,
    require_status,
)
from rank_math_metadata_client import RankMathMetadataClient
from safety import (
    PRODUCTION_DRAFT_ALLOWED_FIELDS,
    PRODUCTION_DRAFT_UPDATE_FIELDS,
    PRODUCTION_AGENT1_POST_CODE_META_KEY,
    SafetyError,
    get_safety_config,
    load_project_env,
)


MANAGED_IMAGE_FIGURE = re.compile(
    r'<figure\b[^>]*class="[^"]*\bwp-block-image\b[^"]*"[^>]*>.*?</figure>',
    re.DOTALL,
)
INTERNAL_TOC_LINK = re.compile(r'<a href="(#[^"]+)">([^<]*)</a>')
GENERATED_HEADING_ID = re.compile(r'(<h[2-4])\s+id="[^"]+"')


@dataclass(frozen=True)
class PublisherWorkItem:
    post_code: str
    plan: ContentPlanPost
    identity: PublisherIdentity
    content: str
    draft_path: str
    media_plan: MediaPlan


def resolve_draft_path(project: Path, post_code: str, explicit: Path | None = None) -> Path:
    if explicit is not None:
        path = explicit if explicit.is_absolute() else project / explicit
        if not path.is_file():
            raise PublisherPreviewError(f"draft file not found: {path}")
        return path
    root = project / "outputs" / "agent-1" / post_code
    candidates = [path for path in root.rglob("DRAFT.md") if path.is_file()] if root.is_dir() else []
    if not candidates:
        raise PublisherPreviewError(f"no DRAFT.md found for {post_code}")
    return max(candidates, key=lambda path: path.stat().st_mtime)


class Agent1Publisher:
    def __init__(self, project_path: str | Path = ".") -> None:
        self.project = Path(project_path).resolve()
        load_project_env(self.project)

    def prepare(self, post_code: str, draft_path: str | Path | None = None) -> PublisherWorkItem:
        if not re.fullmatch(r"POST-[0-9]{3,}", post_code):
            raise PublisherIdentityError("post code must match POST-###")
        source = resolve_draft_path(self.project, post_code, Path(draft_path) if draft_path else None)
        quality = assert_agent1_quality_gate(source)
        plan = load_content_plan_post(self.project, post_code)
        title, body, slug = parse_draft_source(source)
        identity = identity_from_draft(self.project, post_code, source)
        if identity.title != title or identity.slug != slug or identity.focus_keyword != plan.focus_keyword:
            raise PublisherIdentityError("draft, Content Plan, and Publisher identity do not match")
        content = markdown_to_wordpress(body)
        media_plan = build_media_plan(source.parent)
        return PublisherWorkItem(
            post_code=post_code,
            plan=plan,
            identity=identity,
            content=content,
            draft_path=str(source),
            media_plan=media_plan,
        )

    @staticmethod
    def _base_url() -> str:
        base = os.getenv("WP_BASE_URL", "").strip().rstrip("/")
        if base != "https://fuwa.com.vn":
            raise PublisherPreviewError("WP_BASE_URL must be exactly https://fuwa.com.vn")
        return base

    def _session(self) -> requests.Session:
        username = os.getenv("WP_USERNAME", "").strip()
        password = os.getenv("WP_APPLICATION_PASSWORD", "").strip()
        if not username or not password:
            raise PublisherPreviewError("WP_USERNAME or WP_APPLICATION_PASSWORD is missing")
        session = requests.Session()
        session.auth = (username, password)
        return session

    def preflight(
        self,
        session: requests.Session,
        item: PublisherWorkItem,
    ) -> tuple[dict[str, Any], list[dict[str, Any]], int]:
        base = self._base_url()
        api_root = f"{base}/wp-json"
        posts_url = f"{api_root}/wp/v2/posts"
        checks: dict[str, Any] = {}

        root = api_call(session, "GET", api_root)
        require_status(root, 200, "GET /wp-json")
        user_response = api_call(session, "GET", f"{api_root}/wp/v2/users/me", params={"context": "edit"})
        user = require_status(user_response, 200, "GET /users/me")
        capabilities = user.get("capabilities", {}) if isinstance(user, dict) else {}
        if capabilities.get("edit_posts") is not True:
            raise SafetyError("authenticated account lacks edit_posts capability")
        checks["authenticated_user"] = {"id": user.get("id"), "role": user.get("roles", [])}

        options = api_call(session, "OPTIONS", posts_url)
        if options.status_code != 200:
            raise PublisherPreviewError(f"OPTIONS /posts returned HTTP {options.status_code}")

        try:
            category_id, category_source = resolve_category_id(self.project, item.plan.category)
        except PublisherCategoryError as exc:
            raise PublisherPreviewError(str(exc)) from exc
        checks["category"] = {
            "name": item.plan.category,
            "id": category_id,
            "resolution": "administrator_supplied_registry",
            "source": category_source,
            "wordpress_readback_required": True,
        }

        slug_response = api_call(
            session,
            "GET",
            posts_url,
            params={"context": "edit", "status": "any", "slug": item.identity.slug, "per_page": 100},
        )
        slug_posts = require_status(slug_response, 200, "GET /posts by slug")
        title_response = api_call(
            session,
            "GET",
            posts_url,
            params={"context": "edit", "status": "any", "search": item.identity.title, "per_page": 100},
        )
        title_posts = require_status(title_response, 200, "GET /posts by title")
        all_candidates: list[dict[str, Any]] = [
            post for post in (slug_posts if isinstance(slug_posts, list) else []) if isinstance(post, dict)
        ]
        for post in exact_title_matches(title_posts, item.identity.title):
            if post.get("id") not in {value.get("id") for value in all_candidates}:
                all_candidates.append(post)
        trashed_candidates = [post for post in all_candidates if post.get("status") == "trash"]
        existing = [post for post in all_candidates if post.get("status") != "trash"]
        checks["duplicate_candidates"] = [post_reference(base, post) for post in existing]
        checks["trashed_candidates_excluded"] = [post_reference(base, post) for post in trashed_candidates]
        return checks, existing, category_id

    def _verify_post(
        self,
        session: requests.Session,
        base: str,
        post_id: int,
        item: PublisherWorkItem,
        category_id: int,
        *,
        require_content_match: bool = True,
        expected_status: str = "draft",
    ) -> dict[str, Any]:
        response = api_call(
            session,
            "GET",
            f"{base}/wp-json/wp/v2/posts/{int(post_id)}",
            params={"context": "edit"},
        )
        post = require_status(response, 200, "GET Post identity")
        verified_identity = PublisherIdentity(
            post_code=item.post_code,
            post_id=int(post_id),
            focus_keyword=item.plan.focus_keyword,
            title=item.identity.title,
            slug=item.identity.slug,
            status=expected_status,
            source=item.draft_path,
        )
        identity_checks = verify_wordpress_identity(verified_identity, post)
        content_data = post.get("content") if isinstance(post.get("content"), dict) else {}
        meta_data = post.get("meta") if isinstance(post.get("meta"), dict) else {}
        identity_checks["category"] = category_id in (post.get("categories") or [])
        identity_checks["post_code_binding"] = meta_data.get(PRODUCTION_AGENT1_POST_CODE_META_KEY) == item.post_code
        identity_checks["content"] = (
            self._canonical_managed_content(str(content_data.get("raw", "")))
            == self._canonical_managed_content(item.content)
        )
        required_checks = identity_checks if require_content_match else {
            key: value for key, value in identity_checks.items() if key != "content"
        }
        if not all(required_checks.values()):
            raise PublisherIdentityError(f"WordPress Post content/category mismatch: {identity_checks}")
        return {
            "post": post_reference(base, post),
            "identity_checks": identity_checks,
            "categories": post.get("categories", []),
            "content_raw_length": len((post.get("content") or {}).get("raw", "")),
            "post_payload": post,
        }

    @staticmethod
    def _canonical_managed_content(content: str) -> str:
        """Compare body text while ignoring only Publisher-owned image figures.

        An existing Agent 1 Draft may already contain figures inserted by the
        Media pipeline.  The comparison keeps all prose, headings, tables and
        external links exact, but removes only those generated figures. It also
        normalizes legacy literal Markdown TOC links so a safe renderer upgrade
        can be applied once without treating the Draft as a different article.
        """
        without_figures = MANAGED_IMAGE_FIGURE.sub("", content)
        without_generated_heading_ids = GENERATED_HEADING_ID.sub(r"\1", without_figures)
        normalized = INTERNAL_TOC_LINK.sub(
            lambda match: f"[{html.unescape(match.group(2))}]({match.group(1)})",
            without_generated_heading_ids,
        )
        normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
        return re.sub(r">\s+<", "><", normalized).strip()

    @staticmethod
    def _select_existing(existing: list[dict[str, Any]], item: PublisherWorkItem) -> dict[str, Any]:
        """Select only one candidate whose slug and title both match exactly."""
        matches: list[dict[str, Any]] = []
        for candidate in existing:
            if candidate.get("slug") != item.identity.slug:
                continue
            if exact_title_matches([candidate], item.identity.title):
                matches.append(candidate)
        if len(matches) != 1:
            raise PublisherIdentityError(
                "WordPress duplicate check did not produce exactly one Post matching both code-derived slug and title"
            )
        return matches[0]

    def run(
        self,
        item: PublisherWorkItem,
        *,
        execute: bool,
        update_existing: bool = False,
        upload_media: bool = False,
        require_rank_math: bool = False,
        batch_manifest_sha256: str | None = None,
        batch_draft_request_count: int = 0,
        session: requests.Session | None = None,
    ) -> dict[str, Any]:
        result: dict[str, Any] = {
            "post_code": item.post_code,
            "focus_keyword": item.plan.focus_keyword,
            "category": item.plan.category,
            "draft_path": item.draft_path,
            "media_plan": item.media_plan.as_dict(),
            "qa_status": "PASS",
            "write_executed": False,
            "publish_readiness": "NOT_READY_FOR_PUBLISH" if item.media_plan.status != "READY" else "DRAFT_PREVIEW_ONLY",
            "warnings": list(item.media_plan.issues),
        }
        if not execute:
            result["status"] = "PLAN_ONLY"
            result["next_action"] = "Review QA/media, then rerun with --execute and one-time Safety opt-in."
            return result

        if require_rank_math:
            # Do not create/update a Draft only to leave its Focus Keyword
            # empty: fail before the first write when its one-run gate is not
            # explicitly valid. The write itself performs stricter ID/route
            # validation after the Draft is verified.
            get_safety_config().assert_production_rank_math_draft_opt_in(post_code=item.post_code)

        active_session = session or self._session()
        base = self._base_url()
        checks, existing, category_id = self.preflight(active_session, item)
        result["preflight"] = checks
        posts_url = f"{base}/wp-json/wp/v2/posts"
        payload = {
            "title": item.identity.title,
            "content": item.content,
            "slug": item.identity.slug,
            "status": "draft",
            "categories": [category_id],
        }
        create_payload = {
            **payload,
            "meta": {PRODUCTION_AGENT1_POST_CODE_META_KEY: item.post_code},
        }

        if existing and not update_existing:
            selected = self._select_existing(existing, item)
            verified = self._verify_post(active_session, base, int(selected["id"]), item, category_id)
            post_id = int(selected["id"])
            result.update(
                {
                    "status": "DRAFT_EXISTS",
                    "post_id": post_id,
                    "existing": verified["post"],
                    "verification": {key: value for key, value in verified.items() if key != "post_payload"},
                    "write_executed": False,
                }
            )
            if upload_media:
                media = MediaPublisher(active_session, base).process(
                    item.media_plan,
                    post_code=item.post_code,
                    post_id=post_id,
                    content=item.content,
                )
                result["media"] = media
                result["write_executed"] = True
            result["rank_math"] = self._maybe_update_rank_math(item, post_id)
            return result

        post_attempts = 0
        if existing:
            selected = self._select_existing(existing, item)
            post_id = int(selected["id"])
            verified = self._verify_post(
                active_session,
                base,
                post_id,
                item,
                category_id,
                require_content_match=False,
            )
            post_payload = verified["post_payload"]
            if post_payload.get("status") != "draft":
                raise SafetyError("existing matching Post is not a Draft")
            update_fields = set(payload)
            config = get_safety_config()
            if batch_manifest_sha256:
                config.assert_production_batch_draft_allowed(
                    target=f"{posts_url}/{post_id}",
                    post_id=post_id,
                    post_code=item.post_code,
                    status="draft",
                    fields=update_fields,
                    meta=None,
                    manifest_sha256=batch_manifest_sha256,
                    request_count=batch_draft_request_count,
                )
            else:
                config.assert_production_draft_update_allowed(
                    target=f"{posts_url}/{post_id}",
                    post_id=post_id,
                    post_code=item.post_code,
                    status="draft",
                    fields=update_fields,
                    request_count=post_attempts,
                )
            post_attempts += 1
            try:
                response = api_call(active_session, "POST", f"{posts_url}/{post_id}", json_payload=payload)
            except PublisherPreviewError as exc:
                # The outcome of a timed-out POST is unknown. Reconcile with a
                # GET only; never send the update again.
                try:
                    verified = self._verify_post(active_session, base, post_id, item, category_id)
                except (PublisherIdentityError, PublisherPreviewError) as verify_exc:
                    raise PublisherPreviewError(
                        f"Draft update outcome was unclear; GET verification failed and no retry was attempted: {verify_exc}"
                    ) from exc
                result["ambiguous_post_reconciled"] = True
                action = "DRAFT_UPDATED"
            else:
                if response.status_code not in {200, 201}:
                    raise PublisherPreviewError(f"Draft update returned HTTP {response.status_code}")
                action = "DRAFT_UPDATED"
        else:
            config = get_safety_config()
            if batch_manifest_sha256:
                config.assert_production_batch_draft_allowed(
                    target=posts_url,
                    post_id=None,
                    post_code=item.post_code,
                    status="draft",
                    fields=set(create_payload),
                    meta=create_payload["meta"],
                    manifest_sha256=batch_manifest_sha256,
                    request_count=batch_draft_request_count,
                )
            else:
                config.assert_production_draft_allowed(
                    target=posts_url,
                    post_id=item.post_code,
                    status="draft",
                    fields=set(create_payload),
                    meta=create_payload["meta"],
                    request_count=post_attempts,
                )
            post_attempts += 1
            try:
                response = api_call(active_session, "POST", posts_url, json_payload=create_payload)
            except PublisherPreviewError as exc:
                # A network timeout can leave the server-side write committed.
                # Query the exact slug/title once and reconcile; do not retry.
                try:
                    _, candidates_after, category_after = self.preflight(active_session, item)
                    selected_after = self._select_existing(candidates_after, item)
                    post_id = int(selected_after["id"])
                    verified = self._verify_post(active_session, base, post_id, item, category_after)
                except (PublisherIdentityError, PublisherPreviewError) as verify_exc:
                    raise PublisherPreviewError(
                        f"Draft creation outcome was unclear; GET verification failed and no retry was attempted: {verify_exc}"
                    ) from exc
                result["ambiguous_post_reconciled"] = True
                action = "DRAFT_CREATED"
            else:
                if response.status_code != 201:
                    raise PublisherPreviewError(f"Draft creation returned HTTP {response.status_code}")
                created = response.json()
                post_id = int(created.get("id")) if isinstance(created, dict) and isinstance(created.get("id"), int) else 0
                if not post_id:
                    raise PublisherPreviewError("Draft creation response did not contain a valid Post ID")
                action = "DRAFT_CREATED"

        verified = self._verify_post(active_session, base, post_id, item, category_id)
        result.update({
            "status": action,
            "post_id": post_id,
            "verification": {key: value for key, value in verified.items() if key != "post_payload"},
            "post_attempts": post_attempts,
            "write_executed": True,
        })
        if upload_media:
            result["media"] = MediaPublisher(active_session, base).process(
                item.media_plan,
                post_code=item.post_code,
                post_id=post_id,
                content=item.content,
            )
        result["rank_math"] = self._maybe_update_rank_math(item, post_id)
        return result

    def _maybe_update_rank_math(self, item: PublisherWorkItem, post_id: int) -> dict[str, Any]:
        rank_math = {"status": "RANK_MATH_FOCUS_KEYWORD_NOT_REQUESTED"}
        config = get_safety_config()
        if config.production_rank_math_draft_only:
            identity = PublisherIdentity(
                post_code=item.post_code,
                post_id=post_id,
                focus_keyword=item.plan.focus_keyword,
                title=item.identity.title,
                slug=item.identity.slug,
                status="draft",
                source=item.draft_path,
            )
            rank_math = RankMathMetadataClient(self.project).update_post_focus_keyword(
                item.post_code,
                post_id,
                identity=identity,
            )
        return rank_math


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post-code", required=True)
    parser.add_argument("--draft-path", type=Path)
    parser.add_argument("--execute", action="store_true", help="perform read preflight and an explicitly gated write")
    parser.add_argument("--update-existing", action="store_true")
    parser.add_argument("--upload-media", action="store_true", help="upload only a verified local Media plan and attach it to the Draft")
    parser.add_argument(
        "--require-rank-math",
        action="store_true",
        help="fail before any Draft write unless Rank Math opt-in is valid and its readback is verified",
    )
    parser.add_argument("--report-path", type=Path)
    args = parser.parse_args(argv)
    try:
        publisher = Agent1Publisher(Path(__file__).resolve().parent)
        item = publisher.prepare(args.post_code, args.draft_path)
        result = publisher.run(
            item,
            execute=args.execute,
            update_existing=args.update_existing,
            upload_media=args.upload_media,
            require_rank_math=args.require_rank_math,
        )
        if args.report_path:
            report = args.report_path if args.report_path.is_absolute() else publisher.project / args.report_path
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
        allowed_status = result.get("status") in {"PLAN_ONLY", "DRAFT_EXISTS", "DRAFT_CREATED", "DRAFT_UPDATED"}
        rank_math_status = (result.get("rank_math") or {}).get("status", "")
        media_status = (result.get("media") or {}).get("status", "")
        verified_writes = not rank_math_status.endswith("NOT_VERIFIED") and not media_status.endswith("NOT_VERIFIED")
        return 0 if allowed_status and verified_writes else 2
    except (SafetyError, ContentPlanError, PublisherIdentityError, QualityGateError, PublisherPreviewError, MediaPublisherError, OSError) as exc:
        print(f"AGENT1_PUBLISHER_BLOCKED: {redact_secrets(exc)}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
