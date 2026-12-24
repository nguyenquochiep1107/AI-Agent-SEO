"""Metadata-only repair of already optimised Agent 2 posts (rules 62-64, 2026-12-14).

Only SEO Title and Meta Description (Rank Math) are touched, through the same
publisher adapter and gates as the daily batch: Sheet1 URL scope, Post ID and
permalink identity, content hash freshness, Focus Keyword unchanged, backup,
GET/public readback and cache refresh. Dry-run is the default; a live write
needs ``confirm=True``. Content, Focus Keyword, URL, status and taxonomy are
never written. Sheet2 is not modified here; the report lists what changed.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .agent2_brief import load_agent2_keyword_map
from .batch import _metadata_candidate, _select_primary_keyword, metadata_issues
from .wordpress_post_writer import (
    WordPressPostWriteError,
    WordPressPostWriteTest,
    expected_focus_keyword_from_readback,
)
from .wordpress_rank_math import WordPressConnectionError, WordPressRankMathProvider


def _load_preferred(path: str | Path | None) -> dict[str, dict[str, str]]:
    if not path:
        return {}
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict) or payload.get("provenance") != "AGENT_WRITTEN":
        raise ValueError("Metadata file phải có provenance=AGENT_WRITTEN")
    targets = payload.get("targets")
    if not isinstance(targets, dict):
        raise ValueError("Metadata file thiếu targets")
    return {
        str(url).rstrip("/"): {
            "seo_title": str((value or {}).get("seo_title") or "").strip(),
            "meta_description": str((value or {}).get("meta_description") or "").strip(),
        }
        for url, value in targets.items()
    }


def repair_metadata(
    *,
    workbook: str | Path,
    urls: list[str],
    wp_env_file: str | Path,
    out_dir: str | Path,
    metadata_file: str | Path | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    targets = {target.url.rstrip("/"): target for target in load_agent2_keyword_map(workbook).targets}
    preferred_by_url = _load_preferred(metadata_file)
    writer = WordPressPostWriteTest(wp_env_file)
    rank_provider = WordPressRankMathProvider.from_env_file(wp_env_file)
    results: list[dict[str, Any]] = []
    for raw_url in urls:
        url = raw_url.strip().rstrip("/")
        item: dict[str, Any] = {"url": url, "cms_writes": 0}
        results.append(item)
        target = targets.get(url)
        if target is None:
            item.update(status="BLOCKED_NOT_IN_SHEET1", error="URL không có trong Sheet1_Input")
            continue
        job_dir = out / hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
        job_dir.mkdir(parents=True, exist_ok=True)
        item["artifact_dir"] = str(job_dir)
        try:
            post_id = writer.resolve_post_id(url)
            post = writer.get_post_for_edit(post_id)
            content_sha256 = hashlib.sha256(writer._raw_content(post).encode("utf-8")).hexdigest()
            readback = rank_provider.resolve(url)
            rank = {"status": readback.status, "value": readback.focus_keyword}
            queries = target.keywords
            roles = _select_primary_keyword(target, queries, rank)
            current = writer._public_seo(url, fresh=True)
            current_issues = metadata_issues(current, roles["primary"], roles["secondary"])
            preferred = preferred_by_url.get(url, {})
            candidate = _metadata_candidate(current, roles["primary"], roles["secondary"], preferred=preferred)
            candidate_issues = metadata_issues(candidate, roles["primary"], roles["secondary"])
            item.update({
                "post_id": post_id,
                "content_sha256": content_sha256,
                "sheet1_queries": queries,
                "rank_math": rank,
                "primary_keyword": roles["primary"],
                "primary_keyword_source": roles["source"],
                "secondary_keywords": roles["secondary"],
                "focus_keyword_warning": roles["warning"],
                "current": current,
                "current_issues": current_issues,
                "candidate": candidate,
                "candidate_issues": candidate_issues,
            })
            (job_dir / "METADATA_REPAIR_PLAN.json").write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if not current_issues:
                item["status"] = "SKIP_ALREADY_COMPLIANT"
                continue
            for field in ("seo_title", "meta_description"):
                if preferred.get(field) and candidate[field] != preferred[field]:
                    candidate_issues.append(f"{field} do agent viết không đạt quy tắc nên không được dùng")
            if candidate_issues:
                item.update(status="BLOCKED_METADATA_INVALID", error="; ".join(candidate_issues))
                continue
            if candidate == current:
                item["status"] = "SKIP_NO_CHANGE"
                continue
            if not confirm:
                item["status"] = "DRY_RUN_READY"
                continue
            # Same contract as the daily batch (DECISIONS 65): primary for the
            # Title/Meta check, full verified Focus Keyword for the guard.
            receipt = writer.write_rank_math_metadata(
                post_id=post_id, url=url,
                seo_title=candidate["seo_title"], meta_description=candidate["meta_description"],
                focus_keyword=roles["primary"], expected_content_sha256=content_sha256,
                output_dir=job_dir / "publish-metadata",
                expected_focus_keyword=expected_focus_keyword_from_readback(rank.get("status"), rank.get("value")),
            )
            item["metadata_receipt"] = receipt
            item["cms_writes"] = 0 if receipt.get("post_sent") is False else 1
            cache = writer.refresh_post_cache_after_metadata(
                post_id=post_id, url=url, expected_content_sha256=content_sha256,
                seo_title=candidate["seo_title"], meta_description=candidate["meta_description"],
                output_dir=job_dir / "cache-refresh",
            )
            item["cache_receipt"] = cache
            item["status"] = "METADATA_REPAIR_VERIFIED"
        except (WordPressPostWriteError, WordPressConnectionError, OSError, ValueError) as exc:
            item.update(status="BLOCKED", error=str(exc))
    summary = {
        "status": "METADATA_REPAIR_COMPLETE" if confirm else "METADATA_REPAIR_DRY_RUN",
        "confirm": confirm,
        "results": results,
        "cms_writes": sum(int(item.get("cms_writes") or 0) for item in results),
        "no_content_write": True,
        "no_focus_keyword_write": True,
        "tracker_updated": False,
    }
    (out / "metadata-repair.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary
