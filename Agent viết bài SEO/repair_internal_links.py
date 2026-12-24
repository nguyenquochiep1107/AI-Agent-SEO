"""Audit and safely repair Agent 1 internal links on WordPress Production."""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any, Iterable

import requests

from content_plan import content_plan_manifest_sha256, load_content_plan_posts
from internal_link_policy import audit_internal_links, insert_related_post_links
from publisher_categories import resolve_category_id
from publisher_common import redact_secrets
from safety import SafetyError, get_safety_config, load_project_env


AGENT1_BINDING_META = "_fuwa3e_agent1_post_code"
POST_FIELDS = "id,slug,status,date,categories,content,title,meta"


class InternalLinkRepairError(RuntimeError):
    """Raised when identity, policy, or readback is not verified."""


class Agent1InternalLinkRepair:
    def __init__(self, project_path: str | Path = ".") -> None:
        self.project = Path(project_path).resolve()
        load_project_env(self.project)
        self.base_url = os.getenv("WP_BASE_URL", "").strip().rstrip("/")
        if self.base_url != "https://fuwa.com.vn":
            raise InternalLinkRepairError("WP_BASE_URL must be exactly https://fuwa.com.vn")
        username = os.getenv("WP_USERNAME", "").strip()
        password = os.getenv("WP_APPLICATION_PASSWORD", "").strip()
        if not username or not password:
            raise InternalLinkRepairError("WordPress credentials are missing")
        self.auth = (username, password)

    def _request(self, session: requests.Session, method: str, url: str, **kwargs: Any) -> requests.Response:
        try:
            return session.request(method, url, timeout=(10, 30), allow_redirects=False, **kwargs)
        except requests.RequestException as exc:
            raise InternalLinkRepairError(f"{method} {url} failed; no retry was attempted") from exc

    @staticmethod
    def _comparable_content(value: str) -> str:
        """Ignore WordPress-only blank-line serialization differences."""
        value = value.replace("\r\n", "\n").replace("\r", "\n")
        value = re.sub(r"\n+", "\n", value).strip()
        return re.sub(r">\s+<", "><", value)

    def _get_posts(self, session: requests.Session) -> list[dict[str, Any]]:
        posts: list[dict[str, Any]] = []
        for page in range(1, 11):
            response = self._request(
                session,
                "GET",
                f"{self.base_url}/wp-json/wp/v2/posts",
                params={
                    "context": "edit",
                    "status": "any",
                    "per_page": 100,
                    "page": page,
                    "orderby": "id",
                    "order": "desc",
                    "_fields": POST_FIELDS,
                },
                auth=self.auth,
            )
            if response.status_code != 200:
                raise InternalLinkRepairError(f"WordPress Post GET returned HTTP {response.status_code}")
            payload = response.json()
            if not isinstance(payload, list):
                raise InternalLinkRepairError("WordPress Post GET returned an invalid list")
            posts.extend(item for item in payload if isinstance(item, dict))
            if len(payload) < 100:
                break
        return posts

    @staticmethod
    def _post_code(post: dict[str, Any]) -> str:
        meta = post.get("meta") if isinstance(post.get("meta"), dict) else {}
        return str(meta.get(AGENT1_BINDING_META, "")).strip()

    def _approved_posts(self, session: requests.Session) -> tuple[list[Any], dict[str, dict[str, Any]], dict[str, int]]:
        plans = load_content_plan_posts(self.project)
        plan_by_code = {plan.post_code: plan for plan in plans}
        category_ids: dict[str, int] = {}
        for plan in plans:
            category_ids[plan.category] = resolve_category_id(self.project, plan.category)[0]
        live_by_code: dict[str, dict[str, Any]] = {}
        # Read every allowed Post status from the authenticated REST
        # collection, then bind by the registered Agent 1 metadata. No Post
        # ID is hard-coded and slug/title are only secondary checks.
        for post in self._get_posts(session):
            code = self._post_code(post)
            if code not in plan_by_code:
                continue
            if code in live_by_code:
                raise InternalLinkRepairError(f"multiple WordPress Posts are bound to {code}")
            live_by_code[code] = post
        missing = sorted(set(plan_by_code) - set(live_by_code))
        if missing:
            raise InternalLinkRepairError(f"WordPress binding is missing for: {missing}")
        for code, post in live_by_code.items():
            plan = plan_by_code[code]
            expected_category = category_ids[plan.category]
            title_data = post.get("title") if isinstance(post.get("title"), dict) else {}
            title = str(title_data.get("raw") or title_data.get("rendered") or "").strip()
            if post.get("type") not in {None, "post"}:
                raise InternalLinkRepairError(f"{code} is not a WordPress Post")
            if expected_category not in (post.get("categories") or []):
                raise InternalLinkRepairError(f"{code} does not belong to Content Plan category {plan.category}")
            if post.get("status") not in {"draft", "future", "publish"}:
                raise InternalLinkRepairError(f"{code} has unsupported status {post.get('status')}")
            post["_agent1_title"] = title
            post["_agent1_category_id"] = expected_category
        return plans, live_by_code, category_ids

    def _plan(self, session: requests.Session, post_codes: Iterable[str] | None = None) -> dict[str, Any]:
        plans, live_by_code, _ = self._approved_posts(session)
        requested = set(post_codes or [plan.post_code for plan in plans])
        plan_by_code = {plan.post_code: plan for plan in plans}
        unknown = requested - set(plan_by_code)
        if unknown:
            raise InternalLinkRepairError(f"unknown Content Plan code(s): {sorted(unknown)}")
        selected_codes = [plan.post_code for plan in plans if plan.post_code in requested]
        code_to_category = {code: int(post["_agent1_category_id"]) for code, post in live_by_code.items()}
        slug_to_code = {str(post.get("slug", "")): code for code, post in live_by_code.items()}
        code_to_post = {
            code: {"slug": post["slug"], "title": post["_agent1_title"]}
            for code, post in live_by_code.items()
        }
        items: list[dict[str, Any]] = []
        for code in selected_codes:
            post = live_by_code[code]
            current = str((post.get("content") or {}).get("raw", ""))
            issues = audit_internal_links(
                current,
                source_code=code,
                code_to_category=code_to_category,
                slug_to_code=slug_to_code,
            )
            repaired = insert_related_post_links(current, source_code=code, code_to_post=code_to_post)
            post["_repaired_content"] = repaired
            items.append({
                "post_code": code,
                "post_id": int(post["id"]),
                "status": post["status"],
                "category_id": int(post["_agent1_category_id"]),
                "current_issue_count": len(issues),
                "issues": [issue.issue for issue in issues],
                "content_changed": self._comparable_content(repaired) != self._comparable_content(current),
                "internal_links_after": audit_internal_links(
                    repaired,
                    source_code=code,
                    code_to_category=code_to_category,
                    slug_to_code=slug_to_code,
                ),
            })
        return {
            "plans": plans,
            "live_by_code": live_by_code,
            "selected_codes": selected_codes,
            "manifest_sha256": content_plan_manifest_sha256(
                self.project,
                [plan_by_code[code] for code in selected_codes],
                schedule_time="09:00",
            ),
            "items": items,
        }

    def preflight(self, *, session: requests.Session, post_codes: Iterable[str] | None = None) -> dict[str, Any]:
        try:
            plan = self._plan(session, post_codes)
            blocked = [
                item for item in plan["items"]
                if item["internal_links_after"]
            ]
            return {
                "ready": not blocked,
                "manifest_sha256": plan["manifest_sha256"],
                "post_codes": plan["selected_codes"],
                "items": plan["items"],
                "status": "INTERNAL_LINK_PREFLIGHT_READY" if not blocked else "INTERNAL_LINK_PREFLIGHT_BLOCKED",
            }
        except (OSError, requests.RequestException, InternalLinkRepairError, SafetyError) as exc:
            return {"ready": False, "status": "INTERNAL_LINK_PREFLIGHT_BLOCKED", "reason": redact_secrets(exc)}

    def execute(self, *, session: requests.Session, post_codes: Iterable[str] | None = None) -> dict[str, Any]:
        try:
            plan = self._plan(session, post_codes)
            blocked = [item for item in plan["items"] if item["internal_links_after"]]
            if blocked:
                return {"ready": False, "status": "INTERNAL_LINK_REPAIR_BLOCKED", "items": plan["items"], "reason": "post-repair link policy is not clean"}
            config = get_safety_config()
            writes = 0
            results: list[dict[str, Any]] = []
            for code in plan["selected_codes"]:
                post = plan["live_by_code"][code]
                current = str((post.get("content") or {}).get("raw", ""))
                repaired = str(post["_repaired_content"])
                if self._comparable_content(repaired) == self._comparable_content(current):
                    results.append({"post_code": code, "post_id": int(post["id"]), "status": "NO_CHANGE"})
                    continue
                target = f"{self.base_url}/wp-json/wp/v2/posts/{int(post['id'])}"
                config.assert_production_internal_link_repair_allowed(
                    target=target,
                    post_id=int(post["id"]),
                    post_code=code,
                    status=str(post["status"]),
                    fields={"content"},
                    manifest_sha256=plan["manifest_sha256"],
                    request_count=writes,
                )
                writes += 1
                try:
                    response = self._request(session, "POST", target, json={"content": repaired}, auth=self.auth)
                except InternalLinkRepairError as exc:
                    verify = self._request(session, "GET", target, params={"context": "edit", "_fields": POST_FIELDS}, auth=self.auth)
                    if verify.status_code != 200 or str((verify.json().get("content") or {}).get("raw", "")) != repaired:
                        raise InternalLinkRepairError(f"{code} update outcome unclear; GET did not verify and no retry was attempted") from exc
                    results.append({"post_code": code, "post_id": int(post["id"]), "status": "REPAIRED_VERIFIED", "ambiguous": True})
                    continue
                if response.status_code not in {200, 201}:
                    raise InternalLinkRepairError(f"{code} content update returned HTTP {response.status_code}")
                verify = self._request(session, "GET", target, params={"context": "edit", "_fields": POST_FIELDS}, auth=self.auth)
                if verify.status_code != 200:
                    raise InternalLinkRepairError(f"{code} readback returned HTTP {verify.status_code}")
                actual = verify.json()
                actual_raw = str((actual.get("content") or {}).get("raw", ""))
                if (
                    actual_raw != repaired
                    or actual.get("status") != post["status"]
                    or actual.get("slug") != post.get("slug")
                    or actual.get("categories") != post.get("categories")
                ):
                    raise InternalLinkRepairError(f"{code} readback changed content policy or protected identity")
                results.append({"post_code": code, "post_id": int(post["id"]), "status": "REPAIRED_VERIFIED", "ambiguous": False})
            return {"status": "INTERNAL_LINK_REPAIR_VERIFIED", "write_executed": bool(writes), "write_count": writes, "manifest_sha256": plan["manifest_sha256"], "results": results, "items": plan["items"]}
        except (OSError, requests.RequestException, InternalLinkRepairError, SafetyError) as exc:
            return {"status": "INTERNAL_LINK_REPAIR_BLOCKED", "write_executed": False, "reason": redact_secrets(exc)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--post-code", action="append", dest="post_codes")
    args = parser.parse_args(argv)
    try:
        repair = Agent1InternalLinkRepair(Path(__file__).resolve().parent)
        with requests.Session() as session:
            result = repair.execute(session=session, post_codes=args.post_codes) if args.execute else repair.preflight(session=session, post_codes=args.post_codes)
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return 0 if result.get("ready", result.get("status") == "INTERNAL_LINK_REPAIR_VERIFIED") else 2
    except (OSError, InternalLinkRepairError) as exc:
        print(f"INTERNAL_LINK_REPAIR_BLOCKED: {redact_secrets(exc)}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
