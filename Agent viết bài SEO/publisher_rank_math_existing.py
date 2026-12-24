"""Update Rank Math Focus Keyword for one already verified Agent 1 Draft.

The command requires a local Publisher Preview verification report so a Post
ID cannot be used as a substitute for the ``Mã bài``/slug/title handoff. The
separate Rank Math Safety gate remains disabled by default; this module does
not install a bridge or write WordPress during import.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from content_plan import ContentPlanError
from publisher_identity import PublisherIdentityError, identity_from_verified_report
from publisher_preview_draft import redact_secrets
from rank_math_metadata_client import RankMathMetadataClient
from safety import SafetyError, load_project_env


DEFAULT_DRAFT = Path("outputs/agent-1/POST-001/run-2026-11-05-v1.1/DRAFT.md")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post-code", required=True)
    parser.add_argument("--post-id", required=True, type=int)
    parser.add_argument("--draft-path", type=Path, required=True)
    parser.add_argument("--handoff-report", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    project = Path(__file__).resolve().parent
    try:
        load_project_env(project)
        identity = identity_from_verified_report(
            project,
            args.post_code,
            args.draft_path,
            args.handoff_report,
            expected_post_id=args.post_id,
        )
        result = RankMathMetadataClient(project).update_post_focus_keyword(
            args.post_code,
            args.post_id,
            identity=identity,
        )
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("status") == "RANK_MATH_FOCUS_KEYWORD_VERIFIED" else 2
    except (ContentPlanError, PublisherIdentityError, SafetyError, OSError) as exc:
        print(f"RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED: {redact_secrets(exc)}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
