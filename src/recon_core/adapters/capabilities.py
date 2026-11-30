"""Adapter capability support states and validation."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import StrEnum

from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import _with_run_projection

ADAPTER_CAPABILITY_UNSUPPORTED = "RC_ADAPTER_CAPABILITY_UNSUPPORTED"


class CapabilitySupport(StrEnum):
    """Adapter support state for one capability."""

    UNKNOWN = "unknown"
    UNSUPPORTED = "unsupported"
    NOT_IMPLEMENTED = "not_implemented"
    VERSIONED = "versioned"
    FULL = "full"


@dataclass(frozen=True, slots=True)
class AdapterCapabilities:
    """Declared adapter capabilities."""

    support: Mapping[str, CapabilitySupport]

    def support_for(self, capability: str) -> CapabilitySupport:
        """Return the declared support state for a capability."""
        return self.support.get(capability, CapabilitySupport.UNKNOWN)

    def satisfies(self, capability: str) -> bool:
        """Return whether this adapter currently satisfies a required capability."""
        return self.support_for(capability) is CapabilitySupport.FULL


def validate_required_capabilities(
    *,
    adapter_type: str,
    capabilities: AdapterCapabilities,
    required_capabilities: tuple[str, ...],
) -> tuple[Diagnostic, ...]:
    """Validate that an adapter satisfies required capabilities."""
    diagnostics: list[Diagnostic] = []

    for capability in required_capabilities:
        support = capabilities.support_for(capability)
        if support is CapabilitySupport.FULL:
            continue
        diagnostic = Diagnostic(
            code=ADAPTER_CAPABILITY_UNSUPPORTED,
            severity=DiagnosticSeverity.ERROR,
            message=(
                f"Adapter `{adapter_type}` does not satisfy required capability "
                f"`{capability}`; support state `{_support_state_label(support)}`."
            ),
            resource_type="adapter_capability",
            resource_name=capability,
            hint="Use an adapter that supports this capability or change the check scope.",
        )
        known = _public_capability_name(capability)
        label = f"`{known}`" if known is not None else "with an unverified name"
        diagnostics.append(
            _with_run_projection(
                diagnostic,
                replace(
                    diagnostic,
                    message=(
                        f"Adapter does not satisfy required capability {label}; "
                        f"support state `{_support_state_label(support)}`."
                    ),
                    resource_name=known,
                ),
            )
        )

    return tuple(diagnostics)


def _support_state_label(support: object) -> str:
    if isinstance(support, CapabilitySupport):
        return support.value
    return "invalid support state"


def _public_capability_name(capability: str) -> str | None:
    # Import at validation time: the compiler catalog is the existing name owner.
    from recon_core.compiler.models import AdapterCapability

    try:
        return AdapterCapability(capability).value
    except ValueError:
        return None
