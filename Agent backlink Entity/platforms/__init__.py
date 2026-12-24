"""Platform adapter contracts only; live adapters begin in Phase 4."""

from .base_adapter import (
    ALLOWED_PLATFORM_KEYS,
    Capability,
    CapabilityManifest,
    ContractOnlyAdapter,
    PlatformAdapter,
)

__all__ = [
    "ALLOWED_PLATFORM_KEYS",
    "Capability",
    "CapabilityManifest",
    "ContractOnlyAdapter",
    "PlatformAdapter",
]
