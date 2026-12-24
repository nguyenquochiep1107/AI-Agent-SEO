"""Preflight the configured live SERP provider without making a network call."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import ConfigError, load_settings
from .models import Provenance
from .providers import CodexWebResearchBundle, LiveProviderUnavailable, LiveSerpProvider


def run_serp_preflight(
    config_path: str | Path,
    *,
    serp_credentials_file: str | Path,
    web_research_file: str | Path | None = None,
    out_dir: str | Path,
) -> dict[str, Any]:
    """Validate live SERP mode, credentials and budget without charging a provider."""

    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "status": "SERP_PROVIDER_PREFLIGHT_BLOCKED",
        "config": str(config_path),
        "credentials_file": str(serp_credentials_file),
        "no_network": True,
        "no_cms_write": True,
    }
    try:
        settings = load_settings(config_path)
        if settings.provenance_mode is not Provenance.LIVE:
            raise ConfigError("SERP live preflight cần provenance_mode=LIVE")
        provider_name = settings.serp.provider.casefold()
        if provider_name == "codex_web":
            if not web_research_file:
                raise LiveProviderUnavailable("codex_web cần --web-research-file")
            bundle = CodexWebResearchBundle(web_research_file)
            payload.update({
                "status": "SERP_PROVIDER_READY",
                "provider": "codex_web",
                "web_research_file": str(web_research_file),
                "target_count": len(bundle.targets),
            })
            (output / "serp-preflight.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            return payload
        if provider_name in {"fixture", "", "live"}:
            raise LiveProviderUnavailable("SERP live preflight không chấp nhận provider fixture")
        if not settings.budget.allow_paid_calls:
            raise LiveProviderUnavailable("Cần bật budget.allow_paid_calls trước live SERP")
        if settings.budget.max_cost_per_job_usd <= 0 or settings.budget.max_cost_per_day_usd <= 0:
            raise LiveProviderUnavailable("Cần đặt max_cost_per_job_usd và max_cost_per_day_usd lớn hơn 0")
        LiveSerpProvider(
            settings.serp.provider,
            credentials_file=serp_credentials_file,
            allow_paid_calls=settings.budget.allow_paid_calls,
            max_results=settings.serp.organic_limit,
        )
    except (ConfigError, LiveProviderUnavailable) as exc:
        payload.update({"error_code": "BLOCKED_PROVIDER_CONFIG", "error": str(exc)})
    else:
        payload.update({
            "status": "SERP_PROVIDER_READY",
            "provider": settings.serp.provider,
            "max_cost_per_job_usd": settings.budget.max_cost_per_job_usd,
            "max_cost_per_day_usd": settings.budget.max_cost_per_day_usd,
            "max_requests_per_job": settings.budget.max_requests_per_job,
        })
    (output / "serp-preflight.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload
