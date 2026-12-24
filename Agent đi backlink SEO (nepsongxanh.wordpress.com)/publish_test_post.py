"""One-off TEST: publish one QA-passed backlink article to nepsongxanh now.

User-requested exception to the daily rule (2026-12-11). Steps:
  1. crop/compress the 4 chosen images to 1:1 <=100 KB (media_prepare)
  2. upload them to the nepsongxanh media library
  3. fill the body template, run the QA guard locally
  4. create Draft -> GET readback -> publish -> GET readback
The workbook is NOT touched (test only). Nothing is retried on errors.

Usage (from the agent folder):
  python publish_test_post.py IMG1 IMG2 IMG3 IMG4
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import daily_qa_guard as qa
import wordpress_publisher as legacy
from media_prepare import prepare_image
from wordpress_campaign_publisher import ArticlePackage, create_campaign_draft, publish_campaign_post

AGENT_DIR = Path(__file__).resolve().parent
TITLE = "Tự ủ eco enzyme từ vỏ trái cây: cách làm đúng và những giới hạn cần biết"
SLUG = "tu-u-eco-enzyme-tu-vo-trai-cay"
TARGET_URL = "https://fuwa.com.vn/eco-enzyme-fuwa3e-vai-tro-cong-thuc/"
ANCHOR = "eco enzyme FUWA3E"
INTERNAL = "https://nepsongxanh.wordpress.com/2026/12/04/san-pham-than-thien-voi-moi-truong-la-gi/"
CATEGORY = (52185190, "Sống xanh")
INSTANCE = "TEST-2026-12-11:DEC-001:001"
MEDIA_TEXT = [
    ("Vỏ trái cây cho mẻ ủ eco enzyme", "Vỏ dứa và vỏ cam chuẩn bị cho mẻ ủ eco enzyme tại nhà", "Vỏ trái cây là nguyên liệu chính của một mẻ eco enzyme tự ủ."),
    ("Bình ủ eco enzyme", "Bình nhựa đựng hỗn hợp vỏ trái cây, đường và nước đang lên men", "Dùng bình nhựa có nắp vặn và chừa khoảng trống cho khí sinh ra."),
    ("Pha loãng eco enzyme", "Pha loãng eco enzyme với nước để lau bề mặt trong nhà", "Luôn pha loãng trước khi dùng và thử trên một vùng nhỏ."),
    ("Đọc nhãn sản phẩm làm sạch", "Đọc nhãn sản phẩm làm sạch có thành phần lên men trước khi mua", "Với sản phẩm làm sẵn, nhãn và hướng dẫn là nguồn thông tin quan trọng nhất."),
]


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print("Usage: python publish_test_post.py IMG1 IMG2 IMG3 IMG4")
        return 2
    run_dir = AGENT_DIR / "outputs" / "agent-2" / "monthly" / "202612" / "test" / datetime.now().strftime("%Y%m%dT%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    report: dict = {"instance_id": INSTANCE, "run_dir": str(run_dir)}

    prepared = []
    for index, source in enumerate(argv, start=1):
        record = prepare_image(Path(source), run_dir / "media_prepared" / f"image-{index}.jpg")
        prepared.append(record)
    report["media_prepared"] = prepared

    _, token = legacy._load_publisher_context()
    uploads = []
    for record, (title, alt, caption) in zip(prepared, MEDIA_TEXT):
        response, status = legacy._post_multipart(
            legacy.MEDIA_ENDPOINT,
            file_path=Path(record["derived"]),
            fields={"attrs[0][title]": title, "attrs[0][alt]": alt, "attrs[0][caption]": caption},
            access_token=token,
        )
        item = response["media"][0]
        uploads.append({"media_id": int(item["ID"]), "media_url": item.get("URL"), "http_status": status})
    report["media_uploaded"] = uploads

    body = (AGENT_DIR / "test_body_template.html").read_text(encoding="utf-8")
    for index, upload in enumerate(uploads, start=1):
        body = body.replace("{{IMG%d}}" % index, upload["media_url"])
    (run_dir / "body.html").write_text(body, encoding="utf-8")

    package_dict = {
        "instance_id": INSTANCE,
        "campaign_id": "TEST-2026-12-11",
        "post_code": "DEC-001",
        "title": TITLE,
        "body_html": body,
        "target_url": TARGET_URL,
        "anchor": ANCHOR,
        "rel": "nofollow",
        "slug": SLUG,
        "media_urls": [u["media_url"] for u in uploads],
        "category_id": CATEGORY[0],
        "category_name": CATEGORY[1],
        "featured_media_id": uploads[0]["media_id"],
        "internal_link_url": INTERNAL,
        "qa_status": "PASS",
        "target_status": "publish",
    }
    failures, metrics = qa._audit_payload(
        package_dict,
        {"title": TITLE, "slug": SLUG, "content": body, "categories": {CATEGORY[1]: {"ID": CATEGORY[0]}}, "featured_image": uploads[0]["media_id"]},
    )
    report["local_qa"] = {"failures": failures, "metrics": metrics}
    if failures:
        (run_dir / "TEST_REPORT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"error": "local QA failed", "failures": failures}, ensure_ascii=False))
        return 1
    (run_dir / "article_package.json").write_text(json.dumps({**package_dict, "body_html": None, "body_file": str(run_dir / "body.html")}, ensure_ascii=False, indent=2), encoding="utf-8")

    package = ArticlePackage.from_dict(package_dict)
    draft = create_campaign_draft(package, confirmation=INSTANCE)
    report["draft"] = {k: draft.get(k) for k in ("operation", "post_id", "status", "url")}
    published = publish_campaign_post(package, post_id=int(draft["post_id"]), confirmation=INSTANCE)
    report["published"] = {k: published.get(k) for k in ("operation", "post_id", "status", "url", "date", "category_names", "featured_media_ids", "target_link_count", "internal_link_count", "media_count")}
    (run_dir / "TEST_REPORT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["published"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
