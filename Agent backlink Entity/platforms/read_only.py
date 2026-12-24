"""Six platform-specific read-only adapter profiles and evidence probes.

The default path is local-only. A remote GET requires an explicit client,
token reference, policy snapshot, endpoint evidence and opt-in flag. No write
method is exposed by these adapters.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from core.models import ALLOWED_PLATFORMS, CapabilityStatus
from core.platform_evidence import CapabilityEvidence
from core.policy_snapshot import PolicySnapshot
from core.read_only_http import ReadOnlyHttpClient
from core.token_manager import TokenManager
from platforms.base_adapter import Capability, CapabilityManifest, Operation, ValidationResult


@dataclass(frozen=True)
class ReadOnlyProfile:
    platform: str
    object_model: str
    official_hosts: frozenset[str]
    required_checks: tuple[str, ...]


PROFILES = {
    "pinterest": ReadOnlyProfile("pinterest", "board_pin", frozenset({"api.pinterest.com", "developers.pinterest.com"}), ("account", "board", "section", "owned_pin", "scope", "sandbox_or_production")),
    "x": ReadOnlyProfile("x", "post", frozenset({"api.x.com", "api.twitter.com", "docs.x.com", "developer.x.com"}), ("account", "owned_post", "url_entities", "app_tier_cost", "protected_status", "scope")),
    "threads": ReadOnlyProfile("threads", "container_published_thread", frozenset({"graph.threads.net", "developers.facebook.com"}), ("profile", "owned_thread", "permissions", "container_publish_readback")),
    "tumblr": ReadOnlyProfile("tumblr", "blog_npf_post", frozenset({"api.tumblr.com", "www.tumblr.com", "github.com"}), ("blog", "owned_post", "draft_queue_if_permitted", "npf_readback")),
    "linkedin": ReadOnlyProfile("linkedin", "member_or_organization_post", frozenset({"api.linkedin.com", "www.linkedin.com", "learn.microsoft.com"}), ("member_identity", "urn", "app_product", "w_member_social", "readback_permission")),
    "band": ReadOnlyProfile("band", "band_post", frozenset({"openapi.band.us", "developers.band.us", "band.us"}), ("band_key", "group_permission", "sample_post", "public_visibility")),
}


class ReadOnlyAdapter:
    def __init__(self, profile: ReadOnlyProfile, http_client: ReadOnlyHttpClient | None = None, token_manager: TokenManager | None = None, remote_reads_enabled: bool = False) -> None:
        self.profile = profile
        self.platform = profile.platform
        self.http_client = http_client
        self.token_manager = token_manager
        self.remote_reads_enabled = remote_reads_enabled

    def capabilities(self) -> CapabilityManifest:
        review = Capability(CapabilityStatus.NEEDS_REVIEW, "account, permission, policy and readback evidence required")
        unsupported = Capability(CapabilityStatus.UNSUPPORTED, "read-only adapter never exposes content writes")
        return CapabilityManifest(
            platform=self.platform,
            object_model=self.profile.object_model,
            operations={
                Operation.VALIDATE_ACCOUNT.value: review,
                Operation.VALIDATE_PLACEMENT.value: review,
                Operation.RENDER_CONTENT.value: unsupported,
                Operation.PREFLIGHT.value: review,
                Operation.CREATE_DRAFT.value: unsupported,
                Operation.PUBLISH.value: unsupported,
                Operation.SCHEDULE.value: unsupported,
                Operation.READBACK.value: review,
                Operation.RECONCILE.value: review,
                Operation.DETECT_VISIBILITY.value: review,
            },
            supports_public_verification=review,
            supports_media=review,
            supports_native_draft=unsupported,
            supports_native_schedule=unsupported,
        )

    def validate_account(self, account: Mapping[str, Any]) -> ValidationResult:
        errors = []
        if account.get("platform") != self.platform:
            errors.append("ACCOUNT_PLATFORM_MISMATCH")
        if not account.get("account_id") or not account.get("account_ref"):
            errors.append("ACCOUNT_IDENTITY_MISSING")
        if account.get("enabled") is True:
            errors.append("ACCOUNT_MUST_REMAIN_DISABLED_UNTIL_EVIDENCE")
        return ValidationResult(CapabilityStatus.NEEDS_REVIEW, "ACCOUNT_REVIEW_REQUIRED", {"errors": tuple(errors)})

    def validate_placement(self, placement: Mapping[str, Any]) -> ValidationResult:
        errors = []
        if placement.get("platform") != self.platform:
            errors.append("PLACEMENT_PLATFORM_MISMATCH")
        if not placement.get("placement_id") or not placement.get("placement_type"):
            errors.append("PLACEMENT_IDENTITY_MISSING")
        if placement.get("approval") == "APPROVED":
            errors.append("PHASE4_DOES_NOT_APPROVE_PLACEMENT")
        return ValidationResult(CapabilityStatus.NEEDS_REVIEW, "PLACEMENT_REVIEW_REQUIRED", {"errors": tuple(errors)})

    def probe(
        self,
        account: Mapping[str, Any],
        placement: Mapping[str, Any],
        policy: PolicySnapshot | None,
        endpoints: Mapping[str, str] | None = None,
        token_ref: str | None = None,
        checked_at: str = "",
    ) -> CapabilityEvidence:
        reasons: list[str] = []
        observed: list[str] = []
        refs = tuple(sorted(set(account.get("evidence_refs", ())) | set(placement.get("evidence_refs", ()))))
        if account.get("platform") != self.platform or placement.get("platform") != self.platform:
            reasons.append("PLATFORM_IDENTITY_MISMATCH")
        if self.platform == "linkedin" and placement.get("placement_type") == "organization_page" and account.get("identity_type") == "member":
            reasons.append("LINKEDIN_MEMBER_NOT_ORGANIZATION_IDENTITY")
        if self.platform == "band" and str(placement.get("visibility", "")).upper() == "PRIVATE":
            reasons.append("BAND_PRIVATE_NOT_PUBLIC_BACKLINK")
        if policy is None or policy.verdict != "PASS":
            reasons.append("POLICY_NOT_PASS")
        if not self.remote_reads_enabled:
            reasons.append("REMOTE_READ_DISABLED_BY_DEFAULT")
        if not endpoints:
            reasons.append("READ_ENDPOINTS_NOT_EVIDENCED")
        if token_ref is None:
            reasons.append("TOKEN_REF_MISSING")
        if not reasons and self.http_client and self.token_manager and token_ref:
            resolution, handle = self.token_manager.resolve(token_ref)
            if resolution.status != CapabilityStatus.SUPPORTED or handle is None:
                reasons.append(resolution.reason)
            else:
                for action, url in sorted(endpoints.items()):
                    result, _payload = self.http_client.get_json(url, {"Authorization": handle.authorization_header()})
                    if result.status == CapabilityStatus.SUPPORTED:
                        observed.append(action)
                    else:
                        reasons.append(f"{action.upper()}_{result.reason}")
        status = CapabilityStatus.SUPPORTED if not reasons and set(observed) >= set(self.profile.required_checks) else CapabilityStatus.NEEDS_REVIEW
        readback = "VERIFIED" if any(key.startswith("sample") or key in {"owned_post", "owned_pin", "owned_thread"} for key in observed) else "UNKNOWN"
        visibility = "PRIVATE_COMMUNITY_ONLY" if "BAND_PRIVATE_NOT_PUBLIC_BACKLINK" in reasons else str(placement.get("visibility", "UNKNOWN"))
        return CapabilityEvidence(
            evidence_id=f"{self.platform}:{account.get('account_id', 'unknown')}:{placement.get('placement_id', 'unknown')}",
            platform=self.platform,
            account_id=str(account.get("account_id", "")),
            placement_id=str(placement.get("placement_id", "")),
            account_identity=account.get("remote_account_id") or account.get("account_ref"),
            scopes=tuple(sorted(set(account.get("scopes", ())))),
            supported_actions=self.profile.required_checks,
            observed_actions=tuple(sorted(observed)),
            cost_status=str(account.get("cost_status", "UNKNOWN")),
            readback_status=readback,
            public_visibility=visibility,
            status=status,
            checked_at=checked_at,
            evidence_refs=refs + ((policy.policy_hash,) if policy else ()),
            policy_hash=policy.policy_hash if policy else None,
            reason_codes=tuple(sorted(set(reasons))),
        )


class PinterestReadOnlyAdapter(ReadOnlyAdapter):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(PROFILES["pinterest"], **kwargs)


class XReadOnlyAdapter(ReadOnlyAdapter):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(PROFILES["x"], **kwargs)


class ThreadsReadOnlyAdapter(ReadOnlyAdapter):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(PROFILES["threads"], **kwargs)


class TumblrReadOnlyAdapter(ReadOnlyAdapter):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(PROFILES["tumblr"], **kwargs)


class LinkedInReadOnlyAdapter(ReadOnlyAdapter):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(PROFILES["linkedin"], **kwargs)


class BandReadOnlyAdapter(ReadOnlyAdapter):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(PROFILES["band"], **kwargs)


def build_read_only_registry(**kwargs: Any) -> dict[str, ReadOnlyAdapter]:
    adapters = {
        "pinterest": PinterestReadOnlyAdapter,
        "linkedin": LinkedInReadOnlyAdapter,
        "threads": ThreadsReadOnlyAdapter,
        "x": XReadOnlyAdapter,
        "tumblr": TumblrReadOnlyAdapter,
        "band": BandReadOnlyAdapter,
    }
    if set(adapters) != set(ALLOWED_PLATFORMS):
        raise RuntimeError("read-only registry must cover exactly the six allowlisted platforms")
    return {platform: adapter(**kwargs) for platform, adapter in adapters.items()}
