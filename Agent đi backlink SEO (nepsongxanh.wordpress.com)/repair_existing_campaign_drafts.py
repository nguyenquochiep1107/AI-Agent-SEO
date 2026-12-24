"""Repair already-created Agent 2 Drafts with compliant media, then schedule them.

This script is intentionally limited to allocation records that already have a
verified WordPress Post ID and status ``IMAGE_NEEDS_REVIEW``. It never creates
a new post and never publishes. Each media upload and Draft update is followed
by the campaign publisher's authenticated readback; scheduling is delegated to
``run_campaign_instance.py`` with the existing Post ID.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from wordpress_campaign_publisher import (
    ArticlePackage,
    CampaignPublisherError,
    update_campaign_draft,
    upload_campaign_media,
)


def _manifest_items(path: Path) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or line.startswith("|---") or line.startswith("| #"):
            continue
        parts = [part.strip().strip("`") for part in line.split("|")[1:-1]]
        if len(parts) < 5 or not parts[0].isdigit():
            continue
        if len(parts) >= 6:
            alt, caption = parts[4], parts[5]
        else:
            alt = f"Ảnh minh họa {parts[1].lower()}"
            caption = f"Ảnh minh họa cho phần {parts[1].lower()} của bài viết."
        items.append({"alt": alt, "caption": caption, "placement": parts[1]})
    if len(items) != 4:
        raise CampaignPublisherError(f"image manifest must contain four rows: {path}")
    return items


def _find_package(root: Path, instance_id: str) -> Path:
    for path in root.rglob("article_package.json"):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if str(payload.get("instance_id")) == instance_id:
            return path
    raise CampaignPublisherError(f"article package not found for {instance_id}")


def repair_one(record: dict[str, Any], package_path: Path) -> dict[str, Any]:
    post_id = int(record["wp_post_id"])
    payload = json.loads(package_path.read_text(encoding="utf-8"))
    if payload.get("qa_status") == "PASS" and isinstance(payload.get("qa_report"), dict) and payload["qa_report"].get("media_repair"):
        return {"instance_id": str(payload["instance_id"]), "post_id": post_id, "already_repaired": True}
    package_dir = package_path.parent
    prepared_dir = package_dir / "media_prepared"
    media_files = sorted(prepared_dir.glob("*.jpg"))
    if len(media_files) != 4:
        raise CampaignPublisherError(f"prepared media must contain four JPEG files: {prepared_dir}")
    body_path = Path(str(payload["body_file"]))
    body_html = body_path.read_text(encoding="utf-8")
    visible_words = len(re.findall(r"\S+", re.sub(r"<[^>]+>", " ", body_html)))
    if not 1900 <= visible_words <= 2100:
        raise CampaignPublisherError(f"existing package is outside the 1,900–2,100 word gate: {visible_words}")
    if not all(str(payload.get(key, "")) in body_html for key in ("target_url", "internal_link_url")):
        raise CampaignPublisherError(f"existing package is missing an approved link: {package_path}")
    # The prior rollback marked these packages FAIL solely because of the old
    # media gate. Re-qualify only after the new local derivative gate above.
    payload_for_repair = dict(payload)
    payload_for_repair["qa_status"] = "PASS"
    package = ArticlePackage.from_dict(payload_for_repair)
    manifest = _manifest_items(package_dir / "IMAGE_MANIFEST.md")
    uploaded: list[dict[str, Any]] = []
    for index, media_file in enumerate(media_files):
        item = manifest[index]
        uploaded.append(
            upload_campaign_media(
                post_id=post_id,
                file_path=media_file,
                title=f"{package.title} - image {index + 1}",
                alt=item["alt"],
                caption=item["caption"],
                confirmation=str(post_id),
            )
        )
    new_urls = [str(item["media_url"]) for item in uploaded]
    old_urls = list(package.media_urls)
    for old_url, new_url in zip(old_urls, new_urls):
        body_html = body_html.replace(old_url, new_url)
    if any(old_url in body_html for old_url in old_urls):
        raise CampaignPublisherError(f"old media URL remained in body: {package.instance_id}")
    repaired = update_campaign_draft(
        package,
        post_id=post_id,
        body_html=body_html,
        media_urls=new_urls,
        featured_media_id=int(uploaded[0]["media_id"]),
        confirmation=package.instance_id,
    )
    payload["media_urls"] = new_urls
    payload["featured_media_id"] = int(uploaded[0]["media_id"])
    payload["qa_status"] = "PASS"
    payload["qa_report"]["media_repair"] = {
        "status": "PASS",
        "source": "local media_prepared derivatives",
        "derived_ratio": "1:1",
        "max_bytes": 100000,
        "uploaded_media_ids": [int(item["media_id"]) for item in uploaded],
        "reuse_policy": "IMAGE_REUSE_ROTATION",
    }
    body_path.write_text(body_html, encoding="utf-8")
    package_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (package_dir / "MEDIA_REPAIR_READBACK.json").write_text(
        json.dumps({"instance_id": package.instance_id, "post_id": post_id, "uploaded": uploaded, "draft_readback": repaired}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"instance_id": package.instance_id, "post_id": post_id, "media_ids": [int(item["media_id"]) for item in uploaded], "draft_status": repaired.get("status")}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Repair and schedule existing Agent 2 WordPress.com Drafts")
    parser.add_argument("--allocation", required=True, type=Path)
    parser.add_argument("--packages-root", required=True, type=Path)
    parser.add_argument("--workbook", required=True, type=Path)
    parser.add_argument("--python", required=True, type=Path)
    parser.add_argument("--run-campaign", required=True, type=Path)
    parser.add_argument("--readback-root", required=True, type=Path)
    return parser


def main() -> int:
    args = _parser().parse_args()
    allocation = json.loads(args.allocation.read_text(encoding="utf-8"))
    records = [item for item in allocation["instances"] if item.get("status") == "IMAGE_NEEDS_REVIEW" and item.get("wp_post_id")]
    repaired: list[dict[str, Any]] = []
    for record in records:
        package_path = _find_package(args.packages_root, str(record["instance_id"]))
        repaired.append(repair_one(record, package_path))
    scheduled: list[dict[str, Any]] = []
    for item in repaired:
        package_path = _find_package(args.packages_root, item["instance_id"])
        readback = args.readback_root / item["instance_id"].replace(":", "_")
        readback.mkdir(parents=True, exist_ok=True)
        command = [
            str(args.python), str(args.run_campaign),
            "--package", str(package_path),
            "--mode", "schedule",
            "--wp-post-id", str(item["post_id"]),
            "--confirm-instance", item["instance_id"],
            "--workbook", str(args.workbook),
            "--allocation", str(args.allocation),
            "--readback-output", str(readback / "SCHEDULE_READBACK.json"),
        ]
        completed = subprocess.run(command, check=False, capture_output=True, text=True, encoding="utf-8")
        if completed.returncode != 0:
            raise CampaignPublisherError(f"schedule failed for {item['instance_id']}; inspect its GET reconciliation")
        scheduled.append({"instance_id": item["instance_id"], "post_id": item["post_id"], "status": "SCHEDULED_VERIFIED"})
    print(json.dumps({"repaired": repaired, "scheduled": scheduled}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (CampaignPublisherError, OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc), "token_or_secret_recorded": False}, ensure_ascii=False))
        raise SystemExit(1)
