"""Publish ONE QA-passed backlink article to nepsongxanh immediately (user-approved test).

Usage (from the agent folder):
  python publish_now.py --config test2\\config.json IMG1 IMG2 IMG3 IMG4

IMG1..4 are already-reviewed images (e.g. from cf_generate_image.py). The script
re-checks 1:1 / <=100 KB, uploads them, fills the body template, runs the QA
guard, creates a Draft, reads it back, publishes, reads it back. Nothing is
retried on error. The workbook is not touched.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import daily_qa_guard as qa
import wordpress_publisher as legacy
from media_prepare import prepare_image
from wordpress_campaign_publisher import ArticlePackage, create_campaign_draft, publish_campaign_post

AGENT_DIR = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("images", nargs=4, type=Path)
    args = parser.parse_args(argv)
    config_path = args.config if args.config.is_absolute() else AGENT_DIR / args.config
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    run_dir = AGENT_DIR / "outputs" / "agent-2" / "monthly" / "202612" / "test" / datetime.now().strftime("%Y%m%dT%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    report: dict = {"instance_id": cfg["instance_id"], "run_dir": str(run_dir)}

    prepared = [prepare_image(src, run_dir / "media_prepared" / f"image-{i}.jpg") for i, src in enumerate(args.images, start=1)]
    report["media_prepared"] = prepared

    _, token = legacy._load_publisher_context()
    uploads = []
    for record, media in zip(prepared, cfg["media"]):
        response, status = legacy._post_multipart(
            legacy.MEDIA_ENDPOINT,
            file_path=Path(record["derived"]),
            fields={"attrs[0][title]": media["title"], "attrs[0][alt]": media["alt"], "attrs[0][caption]": media["caption"]},
            access_token=token,
        )
        item = response["media"][0]
        uploads.append({"media_id": int(item["ID"]), "media_url": item.get("URL"), "http_status": status})
    report["media_uploaded"] = uploads

    template = cfg["body_template"]
    template_path = Path(template) if Path(template).is_absolute() else AGENT_DIR / template
    body = template_path.read_text(encoding="utf-8")
    for index, upload in enumerate(uploads, start=1):
        body = body.replace("{{IMG%d}}" % index, upload["media_url"])
    (run_dir / "body.html").write_text(body, encoding="utf-8")

    package_dict = {
        key: cfg[key]
        for key in ("instance_id", "campaign_id", "post_code", "title", "slug", "target_url", "anchor", "rel", "internal_link_url", "category_id", "category_name")
    }
    package_dict.update(
        {
            "body_html": body,
            "media_urls": [u["media_url"] for u in uploads],
            "featured_media_id": uploads[0]["media_id"],
            "qa_status": "PASS",
            "target_status": "publish",
        }
    )
    failures, metrics = qa._audit_payload(
        package_dict,
        {"title": cfg["title"], "slug": cfg["slug"], "content": body, "categories": {cfg["category_name"]: {"ID": cfg["category_id"]}}, "featured_image": uploads[0]["media_id"]},
    )
    report["local_qa"] = {"failures": failures, "metrics": metrics}
    report_path = run_dir / "TEST_REPORT.json"
    if failures:
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"error": "local QA failed", "failures": failures}, ensure_ascii=False))
        return 1
    (run_dir / "article_package.json").write_text(
        json.dumps({**package_dict, "body_html": None, "body_file": str(run_dir / "body.html"), "image_prompts": [m.get("prompt") for m in cfg["media"]]}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    package = ArticlePackage.from_dict(package_dict)
    draft = create_campaign_draft(package, confirmation=cfg["instance_id"])
    report["draft"] = {k: draft.get(k) for k in ("operation", "post_id", "status", "url")}
    published = publish_campaign_post(package, post_id=int(draft["post_id"]), confirmation=cfg["instance_id"])
    report["published"] = {k: published.get(k) for k in ("operation", "post_id", "status", "url", "date", "category_names", "featured_media_ids", "target_link_count", "internal_link_count", "media_count")}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["published"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
