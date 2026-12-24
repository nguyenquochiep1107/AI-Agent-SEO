"""Fail-closed local validation for all not-yet-executed campaign packages."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from run_campaign_instance import _assert_local_media_gate
from wordpress_campaign_publisher import ArticlePackage, _require_package


def validate(allocation_path: Path, packages_root: Path) -> dict[str, object]:
    allocation = json.loads(allocation_path.read_text(encoding="utf-8"))
    planned = {str(item["instance_id"]) for item in allocation["instances"] if item.get("status") == "PLANNED"}
    packages = {}
    for path in packages_root.rglob("article_package.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if str(payload.get("instance_id")) in planned:
            packages[str(payload["instance_id"])] = path
    errors: list[dict[str, str]] = []
    for instance_id in sorted(planned):
        path = packages.get(instance_id)
        if path is None:
            errors.append({"instance_id": instance_id, "error": "missing package"})
            continue
        try:
            package = ArticlePackage.from_dict(json.loads(path.read_text(encoding="utf-8")))
            _require_package(package, confirmation=instance_id, operation="schedule")
            _assert_local_media_gate(path, package)
            if not 1900 <= int(json.loads(path.read_text(encoding="utf-8")).get("qa_report", {}).get("visible_word_count", 0)) <= 2100:
                raise ValueError("word count outside 1,900–2,100")
        except Exception as exc:  # validation report must include every failed instance
            errors.append({"instance_id": instance_id, "error": str(exc)})
    return {"planned": len(planned), "packages": len(packages), "errors": errors, "ready": not errors and len(packages) == len(planned)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--allocation", required=True, type=Path)
    parser.add_argument("--packages-root", required=True, type=Path)
    args = parser.parse_args()
    result = validate(args.allocation, args.packages_root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
