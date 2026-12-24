"""Read Rank Math metadata and prepare guarded update plans.

Reads use the existing WordPress/WooCommerce APIs. Writes are intentionally
blocked by default and require the safety gates in ``safety.py``. This module
does not install or modify Rank Math.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import requests

from safety import (
    ALLOWED_RANK_MATH_FIELDS,
    PRODUCTION_AGENT1_BINDING_FIELDS,
    PRODUCTION_AGENT1_POST_CODE_META_KEY,
    PRODUCTION_RANK_MATH_ALLOWED_FIELDS,
    PRODUCTION_RANK_MATH_ROUTE,
    SafetyError,
    assert_staging_target,
    get_safety_config,
    load_project_env,
    validate_rank_math_updates,
)
from content_plan import ContentPlanError, load_content_plan_post
from publisher_identity import PublisherIdentity, PublisherIdentityError, verify_wordpress_identity


TIMEOUT_SECONDS = 20


class RankMathMetadataClient:
    def __init__(
        self,
        project_path: str | Path = ".",
        *,
        batch_manifest_sha256: str | None = None,
        batch_request_state: dict[str, int] | None = None,
    ) -> None:
        load_project_env(project_path)
        self.project_path = Path(project_path)
        self.wp_base_url = os.environ["WP_BASE_URL"].rstrip("/")
        self.wp_auth = (os.environ["WP_USERNAME"], os.environ["WP_APPLICATION_PASSWORD"])
        self.wc_base_url = os.environ["WC_BASE_URL"].rstrip("/")
        self.wc_auth = (os.environ["WC_CONSUMER_KEY"], os.environ["WC_CONSUMER_SECRET"])
        configured_bridge_base = (
            os.getenv("RANK_MATH_AGENT1_BRIDGE_BASE_URL", "").strip()
            or os.getenv("RANK_MATH_BRIDGE_BASE_URL", "").strip()
        ).rstrip("/")
        # The Agent 1 Bridge has a fixed route on the configured WordPress
        # origin. This default avoids a silent fallback to core post meta when
        # the optional URL variables are absent, without editing .env.
        self.bridge_base_url = configured_bridge_base or f"{self.wp_base_url}{PRODUCTION_RANK_MATH_ROUTE}"
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        self.batch_manifest_sha256 = batch_manifest_sha256
        self.batch_request_state = batch_request_state

    def _get(self, url: str, auth: tuple[str, str], **params: Any) -> requests.Response:
        response = self.session.get(
            url,
            auth=auth,
            params=params or None,
            timeout=TIMEOUT_SECONDS,
            allow_redirects=False,
        )
        if 300 <= response.status_code < 400:
            raise SafetyError("redirect detected; credentials were not forwarded")
        response.raise_for_status()
        return response

    def _read_post_payload(self, post_id: int) -> dict[str, Any]:
        response = self._get(
            f"{self.wp_base_url}/wp-json/wp/v2/posts/{int(post_id)}",
            self.wp_auth,
            context="edit",
        )
        payload = response.json()
        if not isinstance(payload, dict) or payload.get("id") != int(post_id):
            raise SafetyError("WordPress returned a different Post ID than requested")
        return payload

    def _assert_edit_capability(self) -> None:
        response = self._get(
            f"{self.wp_base_url}/wp-json/wp/v2/users/me",
            self.wp_auth,
            context="edit",
        )
        payload = response.json()
        capabilities = payload.get("capabilities", {}) if isinstance(payload, dict) else {}
        if capabilities.get("edit_posts") is not True:
            raise SafetyError("authenticated account lacks edit_posts capability")

    def _bridge_endpoint(self, post_id: int) -> str:
        bridge_base = self.bridge_base_url or f"{self.wp_base_url}{PRODUCTION_RANK_MATH_ROUTE}"
        return f"{bridge_base.rstrip('/')}/{int(post_id)}"

    @staticmethod
    def _fields_from_meta(meta: Any) -> dict[str, dict[str, Any]]:
        values: dict[str, Any] = {}
        if isinstance(meta, dict):
            values.update(meta)
        elif isinstance(meta, list):
            for item in meta:
                if isinstance(item, dict) and item.get("key"):
                    values[str(item["key"])] = item.get("value")

        result = {}
        for field in ALLOWED_RANK_MATH_FIELDS:
            if field not in values:
                result[field] = {"state": "not_exposed"}
            elif values[field] in (None, "", []):
                result[field] = {"state": "not_set"}
            else:
                result[field] = {"state": "readable", "value": values[field]}
        return result

    def read_post(self, post_id: int) -> dict[str, Any]:
        payload = self._read_post_payload(post_id)
        return {
            "http_status": 200,
            "object_type": "post",
            "object_id": payload.get("id"),
            "metadata": self._fields_from_meta(payload.get("meta")),
        }

    def read_post_focus_keyword(
        self,
        post_id: int,
        *,
        expected_post_code: str | None = None,
    ) -> dict[str, Any]:
        """Read the Focus Keyword from the private bridge when available.

        Core Posts REST is retained as a read-only fallback, but a missing core
        field is reported as ``not_exposed`` rather than being treated as an
        empty Rank Math value.
        """
        if not self.bridge_base_url:
            return self.read_post(post_id)["metadata"]["rank_math_focus_keyword"]
        response = self._get(self._bridge_endpoint(post_id), self.wp_auth)
        payload = response.json()
        if not isinstance(payload, dict) or payload.get("post_id") != int(post_id):
            raise SafetyError("Rank Math bridge returned a different Post ID than requested")
        if payload.get("post_type") != "post" or payload.get("status") != "draft":
            raise SafetyError("Rank Math bridge did not confirm an editable Draft Post")
        if expected_post_code is not None and payload.get("post_code") != expected_post_code:
            raise SafetyError("Rank Math bridge Post code binding does not match the requested Content Plan row")
        metadata = payload.get("meta", {})
        field = metadata.get("rank_math_focus_keyword") if isinstance(metadata, dict) else None
        if not isinstance(field, dict):
            field = {"state": "not_exposed"}
        return {
            **field,
            "post_id": int(payload["post_id"]),
            "post_type": payload["post_type"],
            "status": payload["status"],
            "post_code": payload.get("post_code"),
            "binding_state": payload.get("binding_state", "unknown"),
        }

    def bind_existing_agent1_post_code(
        self,
        post_code: str,
        post_id: int,
        *,
        identity: PublisherIdentity,
        request_count: int = 0,
    ) -> dict[str, Any]:
        """Attach an Agent 1 code to one legacy Draft, without changing its content.

        This migration path writes only ``_fuwa3e_agent1_post_code`` through the
        registered WordPress REST meta field. A separate, one-run Safety opt-in
        is required. Ambiguous POST results are checked by GET and never retried.
        """
        plan = load_content_plan_post(self.project_path, post_code)
        if identity.post_code != post_code or identity.post_id != int(post_id):
            raise SafetyError("Publisher handoff code/Post ID mapping does not match the binding request")
        if identity.focus_keyword != plan.focus_keyword:
            raise SafetyError("Publisher handoff Focus Keyword does not match the Content Plan")
        self._assert_edit_capability()
        post = self._read_post_payload(post_id)
        try:
            verify_wordpress_identity(identity, post)
        except PublisherIdentityError as exc:
            raise SafetyError(str(exc)) from exc

        state = self.read_post_focus_keyword(post_id)
        if state.get("post_code") == post_code and state.get("binding_state") == "bound":
            return {"status": "AGENT1_POST_CODE_ALREADY_BOUND", "post_code": post_code, "post_id": int(post_id)}
        if state.get("post_code") is not None or state.get("binding_state") != "not_bound":
            raise SafetyError("Bridge did not confirm that this Draft is unbound")

        wp_url = f"{self.wp_base_url}/wp-json/wp/v2/posts/{int(post_id)}"
        binding_meta = {PRODUCTION_AGENT1_POST_CODE_META_KEY: post_code}
        config = get_safety_config()
        config.assert_production_agent1_binding_allowed(
            target=wp_url,
            post_id=int(post_id),
            post_code=post_code,
            status=str(post.get("status")),
            fields=set(PRODUCTION_AGENT1_BINDING_FIELDS),
            meta=binding_meta,
            request_count=request_count,
        )

        try:
            response = self.session.post(
                wp_url,
                auth=self.wp_auth,
                json={"meta": binding_meta},
                timeout=TIMEOUT_SECONDS,
                allow_redirects=False,
            )
        except requests.RequestException:
            try:
                readback = self.read_post_focus_keyword(post_id, expected_post_code=post_code)
                if readback.get("binding_state") == "bound":
                    return {
                        "status": "AGENT1_POST_CODE_VERIFIED_AFTER_UNCLEAR_RESPONSE",
                        "post_code": post_code,
                        "post_id": int(post_id),
                        "request_attempts": 1,
                    }
            except (requests.RequestException, ValueError, SafetyError):
                pass
            return {
                "status": "AGENT1_POST_CODE_NOT_VERIFIED",
                "reason": "binding POST outcome was unclear; GET only was attempted, no retry was sent",
                "post_code": post_code,
                "post_id": int(post_id),
                "request_attempts": 1,
            }

        if response.status_code not in {200, 201}:
            try:
                readback = self.read_post_focus_keyword(post_id, expected_post_code=post_code)
                if readback.get("binding_state") == "bound":
                    return {
                        "status": "AGENT1_POST_CODE_VERIFIED_AFTER_ERROR_RESPONSE",
                        "post_code": post_code,
                        "post_id": int(post_id),
                        "request_attempts": 1,
                    }
            except (requests.RequestException, ValueError, SafetyError):
                pass
            return {
                "status": "AGENT1_POST_CODE_NOT_VERIFIED",
                "reason": f"WordPress returned HTTP {response.status_code}; GET only was attempted",
                "post_code": post_code,
                "post_id": int(post_id),
                "request_attempts": 1,
            }

        try:
            readback = self.read_post_focus_keyword(post_id, expected_post_code=post_code)
        except (requests.RequestException, ValueError, SafetyError):
            return {
                "status": "AGENT1_POST_CODE_NOT_VERIFIED",
                "reason": "Bridge GET readback failed after binding POST",
                "post_code": post_code,
                "post_id": int(post_id),
                "request_attempts": 1,
            }
        if readback.get("binding_state") != "bound":
            return {
                "status": "AGENT1_POST_CODE_NOT_VERIFIED",
                "reason": "Bridge GET did not confirm the persisted code-to-Post binding",
                "post_code": post_code,
                "post_id": int(post_id),
                "request_attempts": 1,
            }
        return {
            "status": "AGENT1_POST_CODE_BOUND_VERIFIED",
            "post_code": post_code,
            "post_id": int(post_id),
            "request_attempts": 1,
        }

    def update_post_focus_keyword(
        self,
        post_code: str,
        post_id: int,
        *,
        expected_slug: str | None = None,
        expected_title: str | None = None,
        identity: PublisherIdentity | None = None,
        request_count: int = 0,
    ) -> dict[str, Any]:
        """Safely update and verify one Draft Post's Rank Math Focus Keyword.

        The keyword is always loaded from the approved Content Plan row. The
        method performs a GET preflight, sends at most one bridge POST, and
        performs GET-only readback after the request. It never writes core
        ``meta`` directly and never retries an unclear result.
        """
        plan = load_content_plan_post(self.project_path, post_code)
        if identity is None:
            if not expected_slug or not expected_title:
                raise SafetyError("Publisher handoff slug and title are required before Rank Math update")
            identity = PublisherIdentity(
                post_code=post_code,
                post_id=int(post_id),
                focus_keyword=plan.focus_keyword,
                title=expected_title,
                slug=expected_slug,
                status="draft",
                source="runtime publisher handoff",
            )
        if identity.post_code != post_code or identity.post_id != int(post_id):
            raise SafetyError("Publisher handoff code/Post ID mapping does not match the requested update")
        if identity.focus_keyword != plan.focus_keyword:
            raise SafetyError("Publisher handoff Focus Keyword does not match Content Plan")
        self._assert_edit_capability()
        payload = self._read_post_payload(post_id)
        try:
            verify_wordpress_identity(identity, payload)
        except PublisherIdentityError as exc:
            raise SafetyError(str(exc)) from exc
        bridge_url = self._bridge_endpoint(post_id)
        config = get_safety_config()
        fields = set(PRODUCTION_RANK_MATH_ALLOWED_FIELDS)
        batch_manifest_sha256 = getattr(self, "batch_manifest_sha256", None)
        batch_request_state = getattr(self, "batch_request_state", None)
        if batch_manifest_sha256 is not None:
            if batch_request_state is None:
                raise SafetyError("batch Rank Math state is required for a manifest-bound request")
            batch_request_count = int(batch_request_state.get("count", 0))
            config.assert_production_batch_rank_math_allowed(
                target=bridge_url,
                post_id=int(post_id),
                post_code=post_code,
                status=str(payload.get("status")),
                fields=fields,
                manifest_sha256=batch_manifest_sha256,
                request_count=batch_request_count,
            )
            request_attempts = batch_request_count + 1
            batch_request_state["count"] = request_attempts
        else:
            if request_count != 0:
                raise SafetyError("Rank Math update has already been attempted in this run")
            request_attempts = request_count + 1
        if batch_manifest_sha256 is None and config.production_rank_math_draft_only:
            config.assert_production_rank_math_draft_allowed(
                target=bridge_url,
                post_id=int(post_id),
                post_code=post_code,
                status=str(payload.get("status")),
                fields=fields,
                request_count=request_count,
            )
        elif batch_manifest_sha256 is None:
            config.assert_write_allowed(
                target=bridge_url,
                fields=fields,
                allowed_fields=PRODUCTION_RANK_MATH_ALLOWED_FIELDS,
            )
            assert_staging_target(bridge_url, os.getenv("STAGING_BASE_URL", ""))

        update_payload = {
            "post_code": post_code,
            "expected_slug": identity.slug,
            "expected_title": identity.title,
            "meta": {"rank_math_focus_keyword": plan.focus_keyword},
        }
        # A read of the private bridge confirms route availability, Draft state,
        # edit authorization, and the persisted code-to-Post binding before POST.
        self.read_post_focus_keyword(post_id, expected_post_code=post_code)
        try:
            response = self.session.post(
                bridge_url,
                auth=self.wp_auth,
                json=update_payload,
                timeout=TIMEOUT_SECONDS,
                allow_redirects=False,
            )
        except requests.RequestException:
            try:
                readback_state = self.read_post_focus_keyword(post_id, expected_post_code=post_code)
                readback = str(readback_state.get("state", "unknown"))
            except (requests.RequestException, ValueError, SafetyError):
                readback = "failed"
            return {
                "status": "RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED",
                "reason": f"update request outcome was unclear; GET readback={readback}; no retry was attempted",
                "post_code": post_code,
                "post_id": int(post_id),
                "request_attempts": request_attempts,
            }

        if response.status_code not in {200, 201}:
            try:
                readback_state = self.read_post_focus_keyword(post_id, expected_post_code=post_code)
                readback = str(readback_state.get("state", "unknown"))
            except (requests.RequestException, ValueError, SafetyError):
                readback = "failed"
            return {
                "status": "RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED",
                "reason": f"bridge returned HTTP {response.status_code}; GET readback={readback}",
                "post_code": post_code,
                "post_id": int(post_id),
                "request_attempts": request_attempts,
            }

        try:
            readback = self.read_post_focus_keyword(post_id, expected_post_code=post_code)
        except (requests.RequestException, ValueError, SafetyError):
            return {
                "status": "RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED",
                "reason": "Rank Math readback failed after update",
                "post_code": post_code,
                "post_id": int(post_id),
                "request_attempts": request_attempts,
            }
        actual = str(readback.get("value", "")).strip() if isinstance(readback, dict) else ""
        if actual != plan.focus_keyword:
            return {
                "status": "RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED",
                "reason": "readback did not match the Content Plan Focus Keyword",
                "post_code": post_code,
                "post_id": int(post_id),
                "expected": plan.focus_keyword,
                "request_attempts": request_attempts,
            }
        return {
            "status": "RANK_MATH_FOCUS_KEYWORD_VERIFIED",
            "post_code": post_code,
            "post_id": int(post_id),
            "focus_keyword": actual,
            "request_attempts": request_attempts,
        }

    def read_product(self, product_id: int) -> dict[str, Any]:
        base = self.wc_base_url
        if "/wp-json/wc/v3" not in base:
            base += "/wp-json/wc/v3"
        response = self._get(
            f"{base}/products/{int(product_id)}",
            self.wc_auth,
        )
        payload = response.json()
        return {
            "http_status": response.status_code,
            "object_type": "product",
            "object_id": payload.get("id"),
            "metadata": self._fields_from_meta(payload.get("meta_data")),
        }

    @staticmethod
    def prepare_update_plan(object_type: str, object_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        if object_type not in {"post", "product"}:
            raise ValueError("object_type must be post or product")
        clean_updates = validate_rank_math_updates(updates)
        return {
            "object_type": object_type,
            "object_id": int(object_id),
            "fields": sorted(clean_updates),
            "sanitized_values": clean_updates,
            "write_method": "POST" if object_type == "post" else "PUT",
        }

    def write(self, object_type: str, object_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        """Prepared write path. It raises before any request under default settings."""
        clean_updates = validate_rank_math_updates(updates)
        get_safety_config().assert_write_allowed(
            target=f"{object_type}:{object_id}",
            fields=set(clean_updates),
            allowed_fields=ALLOWED_RANK_MATH_FIELDS,
        )
        if not self.bridge_base_url:
            raise SafetyError(
                "RANK_MATH_BRIDGE_BASE_URL is required; direct core meta writes are disabled"
            )
        assert_staging_target(
            self.bridge_base_url,
            os.getenv("STAGING_BASE_URL", ""),
        )
        url = f"{self.bridge_base_url}/{int(object_id)}"
        response = self.session.post(
            url,
            auth=self.wp_auth,
            json={"meta": clean_updates},
            timeout=TIMEOUT_SECONDS,
            allow_redirects=False,
        )
        response.raise_for_status()
        return {"http_status": response.status_code, "object_type": object_type, "object_id": int(object_id)}


if __name__ == "__main__":
    print("Rank Math metadata client prepared. No write request is executed by this module.")
