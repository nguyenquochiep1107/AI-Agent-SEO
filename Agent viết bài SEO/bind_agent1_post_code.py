"""One-time, Safety-gated identity binding for an existing Agent 1 Draft."""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

from publisher_identity import identity_from_draft
from rank_math_metadata_client import RankMathMetadataClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post-code", required=True)
    parser.add_argument("--post-id", type=int, required=True)
    parser.add_argument("--draft-path", type=Path, required=True)
    args = parser.parse_args(argv)

    project = Path(__file__).resolve().parent
    identity = identity_from_draft(project, args.post_code, args.draft_path)
    identity = replace(identity, post_id=args.post_id)
    client = RankMathMetadataClient(project)
    result = client.bind_existing_agent1_post_code(
        args.post_code,
        args.post_id,
        identity=identity,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") in {
        "AGENT1_POST_CODE_ALREADY_BOUND",
        "AGENT1_POST_CODE_BOUND_VERIFIED",
        "AGENT1_POST_CODE_VERIFIED_AFTER_UNCLEAR_RESPONSE",
        "AGENT1_POST_CODE_VERIFIED_AFTER_ERROR_RESPONSE",
    } else 1


if __name__ == "__main__":
    raise SystemExit(main())
