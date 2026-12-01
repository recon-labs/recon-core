"""Finalize public run output without changing the sealed execution outcome."""

from recon_core.artifacts.run_result_writer import (
    _RUN_RESULTS_FILENAME,
    _publish_result,
    _ResultPublicationError,
)
from recon_core.check_engine.models import CheckStatus, RunStatus
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.services._run_lifecycle import _InvocationOutcome
from recon_core.services._run_result_projection import _prepare_run_envelope
from recon_core.services.results import ExitCategory, ServiceResult


def _publication_failure(*, cleanup_uncertain: bool) -> tuple[Diagnostic, ...]:
    diagnostics: tuple[Diagnostic, ...] = (
        Diagnostic(
            code="RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED",
            severity=DiagnosticSeverity.ERROR,
            message="Required run result publication failed.",
            resource_type="run_results",
            hint="Inspect the configured target and available storage locally.",
        ),
    )
    if cleanup_uncertain:
        diagnostics += (
            Diagnostic(
                code="RC_RUNTIME_RUN_RESULT_CLEANUP_UNCERTAIN",
                severity=DiagnosticSeverity.ERROR,
                message="Temporary result file cleanup could not be confirmed.",
                resource_type="run_results",
                hint="Inspect temporary files locally; do not remove unverified files.",
            ),
        )
    return diagnostics


def _count_label(value: int | None) -> str:
    return "unknown" if value is None else str(value)


def _finalize_run_publication(outcome: _InvocationOutcome, *, generated_at: str) -> ServiceResult:
    primary = outcome.service_result
    category = primary.exit_category
    diagnostics = primary.diagnostics
    scope = outcome.scope_facts
    known_empty = (
        scope.planned_check_count == 0 and outcome.plan is None and outcome.run_result is None
    )
    trusted_result = outcome.run_result if scope.complete is True else None
    reconciliation = (
        trusted_result.status.value
        if trusted_result is not None
        else RunStatus.NO_CHECKS.value
        if known_empty
        else "unknown"
    )
    finalized = scope.finalized_check_count if trusted_result is not None or known_empty else None
    executed = scope.executed_check_count if trusted_result is not None or known_empty else None
    counts: dict[str, int] | None = None
    written = False
    if outcome.result_destination is not None:
        try:
            snapshot = _prepare_run_envelope(outcome, generated_at=generated_at)
            counts = snapshot["summary"]
            _publish_result(outcome.result_destination, snapshot)
            written = True
        except Exception as error:
            diagnostics += _publication_failure(
                cleanup_uncertain=isinstance(error, _ResultPublicationError)
                and error.cleanup_uncertain
            )
            if category not in {ExitCategory.VALIDATION_ERROR, ExitCategory.CONFIGURATION_ERROR}:
                category = ExitCategory.RUNTIME_ERROR

    status_counts = ", ".join(
        f"{status.value}={_count_label(counts[status.value] if counts is not None else None)}"
        for status in CheckStatus
    )
    publication = f"{_RUN_RESULTS_FILENAME} written" if written else "Run result not written"
    message = (
        f"{primary.message or 'Run finished.'}\n"
        f"Invocation: {outcome.run_id}; execution: {outcome.status.value}; "
        f"reconciliation: {reconciliation}; primary: {primary.exit_category.value}; "
        f"command: {category.value}; "
        f"planned: {_count_label(scope.planned_check_count)}; "
        f"finalized: {_count_label(finalized)}; executed: {_count_label(executed)}; "
        f"attempted: {_count_label(outcome.execution_facts.attempted_check_count)}.\n"
        f"Checks: {status_counts}.\n"
        f"{publication}."
    )
    return ServiceResult(category, message, diagnostics)
