"""Internal scan-budget classification for grain-key safety execution."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from recon_core.check_engine.models import CheckReason
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import _with_run_projection

SCAN_ESTIMATE_UNKNOWN: Final = "RC_RUNTIME_SCAN_ESTIMATE_UNKNOWN"
SCAN_ESTIMATE_UNSUPPORTED: Final = "RC_RUNTIME_SCAN_ESTIMATE_UNSUPPORTED"
SCAN_BUDGET_EXCEEDED: Final = "RC_RUNTIME_SCAN_BUDGET_EXCEEDED"
UNSAFE_SCAN_PREFLIGHT: Final = "RC_RUNTIME_UNSAFE_SCAN_PREFLIGHT"
BOUNDED_LOCAL_SCAN_REQUIRED: Final = "RC_RUNTIME_BOUNDED_LOCAL_SCAN_REQUIRED"
BOUNDED_LOCAL_SCAN_ALLOWED: Final = "RC_RUNTIME_BOUNDED_LOCAL_SCAN_ALLOWED"


class ScanExecutionEnvironment(StrEnum):
    """Internal environment classes for scan-budget policy."""

    LOCAL_DEV = "local_dev"
    PRODUCTION = "production"


class ScanEstimateState(StrEnum):
    """Internal scan-estimate states used by the bounded grain-key policy."""

    PRESENT = "present"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"
    UNSUPPORTED = "unsupported"
    MALFORMED = "malformed"
    OVER_BUDGET = "over_budget"
    UNSAFE_PREFLIGHT = "unsafe_preflight"


@dataclass(frozen=True, slots=True)
class ScanBudgetContext:
    """Inputs needed to decide whether a key-safety scan may run."""

    environment: ScanExecutionEnvironment
    relation_backed: bool
    bounded: bool
    estimate_state: ScanEstimateState = ScanEstimateState.UNKNOWN


@dataclass(frozen=True, slots=True)
class ScanBudgetDecision:
    """Allow/block decision for a scan-heavy key-safety check."""

    allowed: bool
    classification: str
    message: str
    reason: CheckReason | None = None
    diagnostics: tuple[Diagnostic, ...] = ()


def classify_scan_budget(context: ScanBudgetContext) -> ScanBudgetDecision:
    """Classify whether the bounded grain-key scan-budget policy permits execution."""
    return _classify_scan_budget(context, label="Grain-key safety")


def _classify_scan_budget(context: ScanBudgetContext, *, label: str) -> ScanBudgetDecision:
    if context.estimate_state is ScanEstimateState.UNSAFE_PREFLIGHT:
        return _blocked_decision(
            reason=CheckReason.UNSAFE_SCAN_PREFLIGHT,
            diagnostic_code=UNSAFE_SCAN_PREFLIGHT,
            message=(
                f"{label} scan is not executable because scan "
                "preflight would execute or profile the query."
            ),
            hint=("Use only non-executing scan estimates or the internal local/dev scan guard."),
        )

    if context.estimate_state is ScanEstimateState.OVER_BUDGET:
        return _blocked_decision(
            reason=CheckReason.SCAN_BUDGET_EXCEEDED,
            diagnostic_code=SCAN_BUDGET_EXCEEDED,
            message=f"{label} scan is not executable because scan budget is exceeded.",
            hint="Reduce the scan scope or adjust the applicable configured limit, if supported.",
        )

    if (
        context.environment is ScanExecutionEnvironment.LOCAL_DEV
        and context.relation_backed
        and context.bounded
    ):
        diagnostic = Diagnostic(
            code=BOUNDED_LOCAL_SCAN_ALLOWED,
            severity=DiagnosticSeverity.INFO,
            message=(
                f"{label} scan is allowed because the internal "
                "bounded local/dev relation-backed scan guard passed."
            ),
            resource_type="runtime_policy",
            hint=(
                f"This classification is internal to the current {label.lower()} "
                "execution phase."
            ),
        )
        return ScanBudgetDecision(
            allowed=True,
            classification="bounded_local",
            message="Bounded local/dev relation-backed scan may execute.",
            diagnostics=(_with_run_projection(diagnostic, diagnostic),),
        )

    if context.environment is ScanExecutionEnvironment.LOCAL_DEV:
        return _bounded_local_required_decision(label=label)

    if context.estimate_state is ScanEstimateState.UNKNOWN:
        return _blocked_decision(
            reason=CheckReason.SCAN_ESTIMATE_UNKNOWN,
            diagnostic_code=SCAN_ESTIMATE_UNKNOWN,
            message=f"{label} scan is not executable because scan estimate is unknown.",
            hint=("Use the internal local/dev scan guard or a later supported estimate policy."),
        )

    if context.estimate_state in {
        ScanEstimateState.UNAVAILABLE,
        ScanEstimateState.UNSUPPORTED,
        ScanEstimateState.MALFORMED,
    }:
        return _blocked_decision(
            reason=CheckReason.SCAN_ESTIMATE_UNSUPPORTED,
            diagnostic_code=SCAN_ESTIMATE_UNSUPPORTED,
            message=(
                f"{label} scan is not executable because scan "
                "estimation is unavailable, unsupported, or malformed."
            ),
            hint=("Use the internal local/dev scan guard or a later compatible adapter policy."),
        )

    return _bounded_local_required_decision(label=label)


def missing_scan_budget_decision() -> ScanBudgetDecision:
    """Return the fail-closed decision used when no key-safety scan decision exists."""
    return classify_scan_budget(
        ScanBudgetContext(
            environment=ScanExecutionEnvironment.PRODUCTION,
            relation_backed=True,
            bounded=False,
            estimate_state=ScanEstimateState.UNKNOWN,
        )
    )


def _bounded_local_required_decision(*, label: str) -> ScanBudgetDecision:
    return _blocked_decision(
        reason=CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED,
        diagnostic_code=BOUNDED_LOCAL_SCAN_REQUIRED,
        message=(
            f"{label} scan is not executable because this phase allows "
            "only internal bounded local/dev relation-backed execution."
        ),
        hint=(
            "Use a context that passes the internal local/dev scan guard or wait "
            "for later scan-budget settings."
        ),
    )


def _blocked_decision(
    *,
    reason: CheckReason,
    diagnostic_code: str,
    message: str,
    hint: str,
) -> ScanBudgetDecision:
    diagnostic = Diagnostic(
        code=diagnostic_code,
        severity=DiagnosticSeverity.ERROR,
        message=message,
        hint=hint,
    )
    return ScanBudgetDecision(
        allowed=False,
        classification="not_executable",
        reason=reason,
        message=message,
        diagnostics=(_with_run_projection(diagnostic, diagnostic),),
    )


def _aggregate_scan_budget_decision(decision: ScanBudgetDecision) -> ScanBudgetDecision:
    """Reconstruct safe aggregate wording using the shared classification policy."""
    bounded_context = ScanBudgetContext(
        environment=ScanExecutionEnvironment.LOCAL_DEV,
        relation_backed=True,
        bounded=True,
    )
    if (
        type(decision) is ScanBudgetDecision
        and decision.allowed is True
        and decision == classify_scan_budget(bounded_context)
    ):
        return _classify_scan_budget(bounded_context, label="Aggregate")
    states: dict[CheckReason | None, ScanEstimateState] = {
        CheckReason.SCAN_ESTIMATE_UNKNOWN: ScanEstimateState.UNKNOWN,
        CheckReason.SCAN_ESTIMATE_UNSUPPORTED: ScanEstimateState.UNSUPPORTED,
        CheckReason.SCAN_BUDGET_EXCEEDED: ScanEstimateState.OVER_BUDGET,
        CheckReason.UNSAFE_SCAN_PREFLIGHT: ScanEstimateState.UNSAFE_PREFLIGHT,
        CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED: ScanEstimateState.PRESENT,
    }
    return _classify_scan_budget(
        ScanBudgetContext(
            environment=ScanExecutionEnvironment.PRODUCTION,
            relation_backed=True,
            bounded=False,
            estimate_state=states.get(
                (
                    decision.reason
                    if type(decision) is ScanBudgetDecision and type(decision.reason) is CheckReason
                    else None
                ),
                ScanEstimateState.UNKNOWN,
            ),
        ),
        label="Aggregate",
    )
