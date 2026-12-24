"""Regression tests for Agent 1's per-H2 image and featured-image contract."""

from __future__ import annotations

import unittest
from pathlib import Path

from agent1_batch_writer import (
    ARTICLES,
    REQUIRED_MAJOR_IMAGE_PLACEMENTS,
    _image_selections_for,
    validate_featured_image_uniqueness,
)
from content_plan import load_content_plan_posts


class BatchWriterImageContractTests(unittest.TestCase):
    def test_every_article_has_one_distinct_image_for_each_primary_h2(self) -> None:
        for article in ARTICLES.values():
            selections = _image_selections_for(article)
            self.assertEqual(REQUIRED_MAJOR_IMAGE_PLACEMENTS, tuple(item.placement for item in selections))
            self.assertEqual(4, len({item.asset for item in selections}))

    def test_featured_source_is_unique_inside_each_content_plan_category(self) -> None:
        project = Path(__file__).resolve().parent
        plans = {plan.post_code: plan for plan in load_content_plan_posts(project)}
        validate_featured_image_uniqueness(plans)


if __name__ == "__main__":
    unittest.main()
