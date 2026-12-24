"""Prepare, but do not execute, a safe WooCommerce product update test."""

from __future__ import annotations

from typing import Any

from safety import ALLOWED_PRODUCT_UPDATE_FIELDS, get_safety_config, validate_rank_math_updates


def prepare_product_update(product_id: int, field: str, new_value: str) -> dict[str, Any]:
    if field not in ALLOWED_PRODUCT_UPDATE_FIELDS:
        raise ValueError(f"only {sorted(ALLOWED_PRODUCT_UPDATE_FIELDS)} may be changed")
    if not isinstance(new_value, str) or not new_value.strip():
        raise ValueError("new_value must be a non-empty string")
    return {
        "dry_run": get_safety_config().dry_run,
        "product_id": int(product_id),
        "allowed_field": field,
        "value_length": len(new_value.strip()),
        "required_preconditions": [
            "WP_ENVIRONMENT=staging",
            "BACKUP_CONFIRMED=true",
            "WRITE_CONFIRMATION=YES",
            "TEST_PRODUCT_ID identifies a non-public test product",
        ],
        "read_before": [
            "name", "regular_price", "sale_price", "sku", "type", "variations", "images", field,
        ],
        "write": f"PUT /wp-json/wc/v3/products/{int(product_id)} with only {field}",
        "read_after": "GET the product and compare the allowed field plus all protected fields",
        "rollback": f"PUT the original {field} value only if the before/after guard detects an unexpected change",
    }


def update_product(*args: Any, **kwargs: Any) -> None:
    """Reserved for an approved staging run; no write is enabled here."""
    get_safety_config().assert_write_allowed(
        target="woocommerce-product",
        fields={"description"},
        allowed_fields=ALLOWED_PRODUCT_UPDATE_FIELDS,
    )
    raise RuntimeError("product update implementation is intentionally not executed in this preparation step")


if __name__ == "__main__":
    print("Product update test plan prepared. DRY_RUN=true blocks PUT.")
