"""Finalize public run output without changing the sealed execution outcome."""

from recon_core.artifacts.run_result_writer import (
    _RUN_RESULTS_FILENAME,
    _publish_result,
    _ResultPublicationError,
)
from recon_core.check_engine.models import CheckStatus
from recon_core.config._evidence_policy import _EvidencePolicy, _EvidenceRequirement
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import _with_run_projection
from recon_core.evidence._html_report import _ReportDetail
from recon_core.services._run_lifecycle import _InvocationOutcome
from recon_core.services._run_result_projection import (
    _EvidenceCommandFacts,
    _prepare_run_envelope,
    _prepare_structural_scope,
)
from recon_core.services.results import ExitCategory, ServiceResult

_EVIDENCE_DIAGNOSTICS = {
    ("failure_details", "unavailable"): (
        "RC_EVIDENCE_DETAIL_UNAVAILABLE",
        "Requested failure details could not be obtained.",
        "Inspect the check outcome and evidence limits locally.",
    ),
    ("failure_details", "failed"): (
        "RC_EVIDENCE_DETAIL_PUBLICATION_FAILED",
        "Failure detail publication failed.",
        "Inspect the configured target, evidence destination and available storage locally.",
    ),
    ("html_report", "unavailable"): (
        "RC_EVIDENCE_REPORT_UNAVAILABLE",
        "Requested report could not be prepared from verified outcome facts.",
        "Inspect the invocation diagnostics locally.",
    ),
    ("html_report", "failed"): (
        "RC_EVIDENCE_REPORT_PUBLICATION_FAILED",
        "Report publication failed.",
        "Inspect the configured report destination and available storage locally.",
    ),
}


def _resolve_evidence_command(
    outcome: _InvocationOutcome,
    details: dict[int, _ReportDetail],
    *,
    report_status: str,
    cleanup_uncertain_csv_refs: tuple[int, ...] = (),
    report_cleanup_uncertain: bool = False,
) -> _EvidenceCommandFacts:
    """Own the command outcome without mutating the sealed comparison result.

    The caller supplies actual writer outcomes. The projection additionally
    checks their applicability, retained evidence, and receipt provenance.
    """
    policy = outcome.evidence_policy
    statuses = ("disabled", "skipped", "unavailable", "written", "failed")
    if (
        type(policy) is not _EvidencePolicy
        or type(details) is not dict
        or any(
            type(ref) is not int
            or ref <= 0
            or type(detail) is not _ReportDetail
            or type(detail.status) is not str
            or detail.status not in statuses
            for ref, detail in details.items()
        )
        or type(report_status) is not str
        or report_status not in statuses
        or type(cleanup_uncertain_csv_refs) is not tuple
        or any(type(ref) is not int or ref <= 0 for ref in cleanup_uncertain_csv_refs)
        or tuple(sorted(set(cleanup_uncertain_csv_refs))) != cleanup_uncertain_csv_refs
        or any(
            ref not in details or details[ref].status != "failed"
            for ref in cleanup_uncertain_csv_refs
        )
        or type(report_cleanup_uncertain) is not bool
        or (report_cleanup_uncertain and report_status != "failed")
    ):
        raise ValueError("Invalid run result snapshot.")

    category = outcome.service_result.exit_category
    diagnostics: list[Diagnostic] = []
    detail_statuses = tuple(sorted((ref, detail.status) for ref, detail in details.items()))

    def failure(
        resource_type: str,
        resource_name: str | None,
        status: str,
        requirement: _EvidenceRequirement,
        cleanup_uncertain: bool,
    ) -> None:
        nonlocal category
        if status not in ("unavailable", "failed"):
            return
        if requirement is _EvidenceRequirement.DISABLED:
            raise ValueError("Invalid run result snapshot.")
        required = requirement is _EvidenceRequirement.REQUIRED
        code, message, hint = _EVIDENCE_DIAGNOSTICS[(resource_type, status)]
        diag = Diagnostic(
            code=code,
            severity=DiagnosticSeverity.ERROR if required else DiagnosticSeverity.WARNING,
            message=message,
            resource_type=resource_type,
            resource_name=resource_name,
            hint=hint,
        )
        diagnostics.append(_with_run_projection(diag, diag))
        if cleanup_uncertain:
            cleanup = Diagnostic(
                code="RC_EVIDENCE_CLEANUP_UNCERTAIN",
                severity=diag.severity,
                message="Evidence file cleanup could not be confirmed.",
                resource_type=resource_type,
                resource_name=resource_name,
                hint=(
                    "Inspect the configured evidence destination locally; "
                    "do not remove unverified files."
                ),
            )
            diagnostics.append(_with_run_projection(cleanup, cleanup))
        if required and category not in {
            ExitCategory.VALIDATION_ERROR,
            ExitCategory.CONFIGURATION_ERROR,
        }:
            category = ExitCategory.RUNTIME_ERROR

    for ref, status in detail_statuses:
        failure(
            "failure_details",
            f"check-{ref}",
            status,
            policy.failure_details,
            ref in cleanup_uncertain_csv_refs,
        )
    failure("html_report", None, report_status, policy.report, report_cleanup_uncertain)
    result = ServiceResult(category, diagnostics=tuple(diagnostics))
    facts = _EvidenceCommandFacts(
        outcome,
        detail_statuses,
        report_status,
        result,
        cleanup_uncertain_csv_refs,
        report_cleanup_uncertain,
    )
    # As with run diagnostic provenance, dataclasses.replace drops owner proof.
    object.__setattr__(facts, "_owner_result", result)
    return facts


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
