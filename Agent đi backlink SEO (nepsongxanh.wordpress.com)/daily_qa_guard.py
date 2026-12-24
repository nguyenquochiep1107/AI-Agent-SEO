"""Fail-closed daily QA guard for already scheduled Agent 2 campaign posts.

The guard performs an authenticated GET before every decision. Posts that fail
the current Writer QA are moved to Draft with one explicit POST and then GET
verified. Ambiguous POST results are reconciled by GET and are never retried.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import unicodedata
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import wordpress_publisher as wp


WORD_RE = re.compile(r"[0-9A-Za-zÀ-ỹĐđ]+(?:[-'][0-9A-Za-zÀ-ỹĐđ]+)*", re.UNICODE)
BAD_BRAND_RE = re.compile(r"Fuwa3E|Fuwa3e")


class ContentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.text: list[str] = []
        self.paragraphs: list[str] = []
        self.headings: list[tuple[str, str]] = []
        self.links: list[str] = []
        self.images: list[str] = []
        self.figure_count = 0
        self._block_tag: str | None = None
        self._block_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.casefold()
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1
        if self.hidden:
            return
        data = dict(attrs)
        if tag in {"p", "h2", "h3"}:
            self._block_tag = tag
            self._block_text = []
        elif tag == "a" and data.get("href"):
            self.links.append(str(data["href"]).strip())
        elif tag == "img" and data.get("src"):
            self.images.append(str(data["src"]).strip())
        elif tag == "figure":
            self.figure_count += 1

    def handle_endtag(self, tag: str) -> None:
        tag = tag.casefold()
        if tag in {"script", "style", "noscript"}:
            self.hidden = max(0, self.hidden - 1)
            return
        if self.hidden:
            return
        if tag == self._block_tag:
            value = _normalise(" ".join(self._block_text))
            if tag == "p" and value:
                self.paragraphs.append(value)
            elif tag in {"h2", "h3"} and value:
                self.headings.append((tag, value))
            self._block_tag = None
            self._block_text = []

    def handle_data(self, data: str) -> None:
        if self.hidden:
            return
        value = data.strip()
        if value:
            self.text.append(value)
            if self._block_tag:
                self._block_text.append(value)


def _normalise(value: Any) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", html.unescape(str(value or "")))).strip()


def _payload_content(payload: dict[str, Any]) -> str:
    value = payload.get("content", "")
    if isinstance(value, dict):
        value = value.get("raw") or value.get("rendered") or value.get("value") or ""
    return str(value or "")


def _category_ids(value: Any) -> set[int]:
    result: set[int] = set()
    if isinstance(value, dict):
        values = value.values()
    elif isinstance(value, list):
        values = value
    else:
        values = []
    for item in values:
        if isinstance(item, dict):
            try:
                result.add(int(item.get("ID") or item.get("id")))
            except (TypeError, ValueError):
                pass
    return result


def _featured_id(payload: dict[str, Any]) -> int:
    value = payload.get("featured_image") or payload.get("post_thumbnail") or 0
    if isinstance(value, dict):
        value = value.get("ID") or value.get("id") or 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _audit_payload(package: dict[str, Any], payload: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    title = _normalise(payload.get("title"))
    body = _payload_content(payload)
    parser = ContentParser()
    parser.feed(body)
    visible = _normalise(" ".join(parser.text))
    word_count = len(WORD_RE.findall(visible))
    h2 = [text for tag, text in parser.headings if tag == "h2"]
    h3 = [text for tag, text in parser.headings if tag == "h3"]
    paragraph_keys = [_normalise(p).casefold() for p in parser.paragraphs if len(_normalise(p)) >= 80]
    counts = Counter(paragraph_keys)
    repeated_paragraphs = sum(count - 1 for count in counts.values() if count > 1)
    target_url = str(package["target_url"]).rstrip("/") + "/"
    target_links = sum(1 for link in parser.links if link.rstrip("/") + "/" == target_url)
    internal_links = [link for link in parser.links if link.startswith(wp.SITE_URL + "/")]
    expected_media = [str(value) for value in package.get("media_urls", [])]
    missing_media = [url for url in expected_media if url not in body]
    category_ids = _category_ids(payload.get("categories"))
    featured_id = _featured_id(payload)

    failures: list[str] = []
    if BAD_BRAND_RE.search(title) or BAD_BRAND_RE.search(body):
        failures.append("BRAND_CASING_ERROR")
    if title != _normalise(package.get("title")):
        failures.append("TITLE_READBACK_MISMATCH")
    if str(payload.get("slug", "")).strip() != str(package.get("slug", "")).strip():
        failures.append("SLUG_READBACK_MISMATCH")
    if not 1900 <= word_count <= 2100:
        failures.append("WORD_COUNT_OUT_OF_RANGE")
    if repeated_paragraphs:
        failures.append("REPEATED_PARAGRAPHS")
    if len(h2) != 5 or len(h3) != 8:
        failures.append("HEADING_STRUCTURE_INVALID")
    if not h2 or "kết luận" not in h2[-1].casefold():
        failures.append("CONCLUSION_NOT_FINAL_H2")
    if parser.figure_count != 4 or len(parser.images) != 4:
        failures.append("IMAGE_PLACEMENT_COUNT_INVALID")
    if target_links != 1:
        failures.append("TARGET_LINK_COUNT_INVALID")
    if not internal_links:
        failures.append("INTERNAL_LINK_MISSING")
    if missing_media:
        failures.append("MEDIA_URL_READBACK_MISMATCH")
    if int(package.get("category_id", 0)) not in category_ids:
        failures.append("CATEGORY_READBACK_MISMATCH")
    if featured_id != int(package.get("featured_media_id", 0)):
        failures.append("FEATURED_MEDIA_READBACK_MISMATCH")

    metrics = {
        "visible_word_count": word_count,
        "paragraph_count": len(parser.paragraphs),
        "repeated_paragraph_count": repeated_paragraphs,
        "h2_count": len(h2),
        "h3_count": len(h3),
        "figure_count": parser.figure_count,
        "image_count": len(parser.images),
        "target_link_count": target_links,
        "internal_link_count": len(internal_links),
        "category_ids": sorted(category_ids),
        "featured_media_id": featured_id,
        "missing_media_count": len(missing_media),
    }
    return failures, metrics


def _get_post(post_id: int, token: str) -> tuple[dict[str, Any], int]:
    fields = "ID,site_ID,title,status,URL,slug,content,modified,date,categories,featured_image,post_thumbnail"
    endpoint = f"{wp.POSTS_ENDPOINT}{post_id}?{urlencode({'context': 'edit', 'fields': fields})}"
    payload, http_status = wp._get_json(endpoint, token)
    if not isinstance(payload, dict) or int(payload.get("ID", 0)) != post_id:
        raise wp.PublisherError(f"GET readback did not confirm Post ID {post_id}")
    return payload, http_status


def _package_index(root: Path) -> dict[str, tuple[dict[str, Any], Path]]:
    result: dict[str, tuple[dict[str, Any], Path]] = {}
    for path in root.rglob("article_package.json"):
        try:
            package = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            continue
        instance_id = str(package.get("instance_id", ""))
        if instance_id:
            result[instance_id] = package, path
    return result


def run(allocation_path: Path, packages_root: Path, planned_date: str, audit_path: Path) -> dict[str, Any]:
    allocation = json.loads(allocation_path.read_text(encoding="utf-8"))
    instances = [item for item in allocation["instances"] if item.get("planned_date") == planned_date]
    packages = _package_index(packages_root)
    _, token = wp._load_publisher_context()
    readbacks: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    changed = False

    for instance in instances:
        instance_id = str(instance["instance_id"])
        post_id = int(instance.get("wp_post_id") or 0)
        if not post_id or instance_id not in packages:
            failures.append({"instance_id": instance_id, "post_id": post_id or None, "error": "MISSING_POST_ID_OR_PACKAGE"})
            continue
        package, package_path = packages[instance_id]
        try:
            before, preflight_http = _get_post(post_id, token)
            qa_failures, metrics = _audit_payload(package, before)
            before_status = str(before.get("status", ""))
            post_http: int | None = None
            reconciled_after_error = False

            if qa_failures and before_status != "draft":
                try:
                    response, post_http = wp._post_form(
                        f"{wp.POSTS_ENDPOINT}{post_id}",
                        {"status": "draft", "publicize": "false"},
                        token,
                    )
                    if not isinstance(response, dict) or int(response.get("ID", 0)) != post_id:
                        raise wp.PublisherError("Draft response did not confirm expected Post ID")
                except wp.PublisherError:
                    reconciled_after_error = True
                after, readback_http = _get_post(post_id, token)
                if str(after.get("status", "")) != "draft":
                    raise wp.PublisherError("POST result was ambiguous and GET did not verify Draft; no retry sent")
            else:
                after, readback_http = before, preflight_http

            final_status = str(after.get("status", ""))
            if qa_failures and final_status == "draft":
                workflow_status = "NEEDS_REVISION"
                summary = (
                    "NEEDS_REVISION; daily authenticated GET audit failed: "
                    + ", ".join(qa_failures)
                    + "; GET→POST draft→GET verified; no blind retry"
                )
                instance["status"] = workflow_status
                instance["permalink"] = f"{wp.SITE_URL}/?p={post_id}"
                instance["note"] = summary
                changed = True
            elif qa_failures:
                workflow_status = "WRITEBACK_PENDING"
                summary = "WRITEBACK_PENDING; QA failed but Draft status was not verified"
            else:
                workflow_status = str(instance.get("status", "READBACK_VERIFIED"))
                summary = "QA PASS; authenticated GET readback verified; no write sent"

            readbacks.append(
                {
                    "instance_id": instance_id,
                    "post_id": post_id,
                    "post_code": instance.get("post_code"),
                    "status": final_status,
                    "status_before": before_status,
                    "workflow_status": workflow_status,
                    "permalink": after.get("URL") or f"{wp.SITE_URL}/?p={post_id}",
                    "backlink": "" if final_status == "draft" else (after.get("URL") or ""),
                    "slug": after.get("slug") or package.get("slug"),
                    "target_url": package.get("target_url"),
                    "anchor": package.get("anchor", ""),
                    "rel": package.get("rel", ""),
                    "angle": package.get("qa_report", {}).get("angle", package.get("title", "")),
                    "qa_failures": qa_failures,
                    "qa_metrics": metrics,
                    "qa_summary": summary,
                    "reviewer": "Claude Agent 2 QA",
                    "verified_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "preflight_http": preflight_http,
                    "post_http": post_http,
                    "readback_http": readback_http,
                    "reconciled_after_error": reconciled_after_error,
                    "package_path": str(package_path),
                }
            )
        except Exception as exc:  # safe per-instance isolation
            failures.append({"instance_id": instance_id, "post_id": post_id, "error": str(exc)})

    audit = {
        "audit_date": planned_date,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "site_id": wp.SITE_ID,
        "planned_instance_count": len(instances),
        "readbacks": readbacks,
        "failures": failures,
        "token_or_secret_recorded": False,
    }
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if changed:
        backup = allocation_path.with_name(allocation_path.stem + f".pre-qa-{planned_date.replace('-', '')}.bak.json")
        if not backup.exists():
            shutil.copy2(allocation_path, backup)
        allocation_path.write_text(json.dumps(allocation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return audit


def main() -> int:
    parser = argparse.ArgumentParser(description="Authenticated daily QA guard for scheduled Agent 2 posts")
    parser.add_argument("--allocation", type=Path, required=True)
    parser.add_argument("--packages-root", type=Path, required=True)
    parser.add_argument("--planned-date", required=True)
    parser.add_argument("--audit-output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.allocation, args.packages_root, args.planned_date, args.audit_output)
    print(
        json.dumps(
            {
                "audit_date": result["audit_date"],
                "planned_instance_count": result["planned_instance_count"],
                "readback_count": len(result["readbacks"]),
                "failure_count": len(result["failures"]),
                "draft_count": sum(1 for item in result["readbacks"] if item["status"] == "draft"),
                "qa_fail_count": sum(1 for item in result["readbacks"] if item["qa_failures"]),
                "token_or_secret_recorded": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if not result["failures"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
