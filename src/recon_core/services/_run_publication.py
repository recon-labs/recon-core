"""Finalize public run output without changing the sealed execution outcome."""

from recon_core.artifacts.run_result_writer import (
    _RUN_RESULTS_FILENAME,
    _publish_result,
    _ResultPublicationError,
)
from recon_core.check_engine.models import CheckStatus
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.services._run_lifecycle import _InvocationOutcome
from recon_core.services._run_result_projection import (
    _prepare_run_envelope,
    _prepare_structural_scope,
)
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
    structural_scope = None
    written = False
    try:
        structural_scope = _prepare_structural_scope(outcome)
        if outcome.result_destination is not None:
            snapshot = _prepare_run_envelope(
                outcome, generated_at=generated_at, structural_scope=structural_scope
            )
            _publish_result(outcome.result_destination, snapshot)
            written = True
    except Exception as error:
        if outcome.result_destination is not None:
            diagnostics += _publication_failure(
                cleanup_uncertain=isinstance(error, _ResultPublicationError)
                and error.cleanup_uncertain
            )
        else:
            diagnostics += (
                Diagnostic(
                    code="RC_RUNTIME_RUN_INTERNAL_ERROR",
                    severity=DiagnosticSeverity.ERROR,
                    message="Run result projection failed.",
                    resource_type="run_invocation",
                    resource_name="result_projection",
                    hint="Inspect the recorded invocation stage locally.",
                ),
            )
        if category not in {ExitCategory.VALIDATION_ERROR, ExitCategory.CONFIGURATION_ERROR}:
            category = ExitCategory.RUNTIME_ERROR

    scope = structural_scope["scope"] if structural_scope is not None else None
    counts = structural_scope["summary"] if structural_scope is not None else None
    reconciliation = (
        structural_scope["reconciliation_status"] if structural_scope is not None else None
    ) or "unknown"
    planned = scope["planned_check_count"] if scope is not None else None
    finalized = scope["finalized_check_count"] if scope is not None else None
    executed = scope["executed_check_count"] if scope is not None else None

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
        f"planned: {_count_label(planned)}; "
        f"finalized: {_count_label(finalized)}; executed: {_count_label(executed)}; "
        f"attempted: {_count_label(outcome.execution_facts.attempted_check_count)}.\n"
        f"Checks: {status_counts}.\n"
        f"{publication}."
    )
    return ServiceResult(category, message, diagnostics)
