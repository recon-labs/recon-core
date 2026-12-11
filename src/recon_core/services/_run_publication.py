"""Finalize public run output without changing the sealed execution outcome."""

from dataclasses import dataclass, field
from typing import Literal

from recon_core.artifacts._evidence_publication import (
    _claim_evidence_namespaces,
    _CsvReceipt,
    _discard_empty_owned_namespace,
    _EvidenceRootPlan,
    _OwnedEvidenceNamespace,
    _preflight_evidence_batch,
    _publish_owned_csv_batch,
    _publish_owned_report_result,
    _ReportReceipt,
    _ReportReceiptContext,
    _rollback_unpublished_receipts,
)
from recon_core.artifacts.run_result_writer import (
    _RUN_RESULTS_FILENAME,
    _publish_result,
    _publish_v2_result,
    _ResultPublicationError,
)
from recon_core.check_engine.models import CheckStatus
from recon_core.config._evidence_policy import _EvidenceMode, _EvidencePolicy, _EvidenceRequirement
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import _with_run_projection
from recon_core.evidence._html_report import _ReportDetail, _ReportView
from recon_core.services._run_lifecycle import _InvocationOutcome
from recon_core.services._run_result_projection import (
    _derive_evidence_details,
    _EvidenceCommandFacts,
    _prepare_evidence_details,
    _prepare_report_view,
    _prepare_run_envelope,
    _prepare_structural_scope,
    _prepare_v2_run_envelope,
    _trusted_evidence_records,
    _validate_v2_run_envelope,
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


def _evidence_cleanup_diagnostic(
    resource_type: str, resource_name: str | None, severity: DiagnosticSeverity
) -> Diagnostic:
    cleanup = Diagnostic(
        code="RC_EVIDENCE_CLEANUP_UNCERTAIN",
        severity=severity,
        message="Evidence file cleanup could not be confirmed.",
        resource_type=resource_type,
        resource_name=resource_name,
        hint="Inspect the configured evidence destination locally; do not remove unverified files.",
    )
    return _with_run_projection(cleanup, cleanup)


def _ordered_evidence_diagnostics(*groups: tuple[Diagnostic, ...]) -> tuple[Diagnostic, ...]:
    """Merge only owner-authored evidence events, in check then report order."""

    def order(diagnostic: Diagnostic) -> tuple[int, int]:
        if diagnostic.resource_type == "failure_details":
            assert diagnostic.resource_name is not None
            return (0, int(diagnostic.resource_name.removeprefix("check-")))
        return (1, 0)

    return tuple(sorted((diag for group in groups for diag in group), key=order))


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
        or (report_cleanup_uncertain and report_status not in ("failed", "unavailable"))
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
            diagnostics.append(
                _evidence_cleanup_diagnostic(resource_type, resource_name, diag.severity)
            )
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


@dataclass(frozen=True, slots=True)
class _LocalEvidenceFacts:
    """Actual evidence publication facts for the later required JSON commit."""

    details: dict[int, _ReportDetail] = field(repr=False)
    csv_receipts: tuple[_CsvReceipt, ...] = field(repr=False)
    failed_csv_refs: tuple[int, ...]
    report_status: str
    report_receipt: _ReportReceipt | None = field(repr=False)
    command: _EvidenceCommandFacts = field(repr=False)


def _rollback_uncertainty_diagnostics(
    outcome: _InvocationOutcome,
    csv_receipts: tuple[_CsvReceipt, ...],
    report_receipt: _ReportReceipt | None,
    *,
    extra_csv: tuple[int, ...] = (),
    extra_report: bool = False,
) -> tuple[Diagnostic, ...]:
    uncertain_csv, uncertain_report = _rollback_unpublished_receipts(
        outcome.run_id, csv_receipts, report_receipt
    )
    policy = outcome.evidence_policy
    assert policy is not None
    diagnostics = tuple(
        _evidence_cleanup_diagnostic(
            "failure_details",
            f"check-{ref}",
            DiagnosticSeverity.ERROR
            if policy.failure_details is _EvidenceRequirement.REQUIRED
            else DiagnosticSeverity.WARNING,
        )
        for ref in sorted(set(uncertain_csv) | set(extra_csv))
    )
    if uncertain_report or extra_report:
        diagnostics += (
            _evidence_cleanup_diagnostic(
                "html_report",
                None,
                DiagnosticSeverity.ERROR
                if policy.report is _EvidenceRequirement.REQUIRED
                else DiagnosticSeverity.WARNING,
            ),
        )
    return diagnostics


class _EvidenceHandoffError(ValueError):
    """Required publication failure before the complete facts can be handed off."""

    def __init__(self, diagnostics: tuple[Diagnostic, ...]) -> None:
        super().__init__("Invalid run result snapshot.")
        self.diagnostics = diagnostics


def _publish_local_evidence(outcome: _InvocationOutcome) -> _LocalEvidenceFacts:
    """Use the sealed owner facts, not a second execution or public finalizer.

    The sealed invocation supplies the observed project root for verified report links.
    Public activation and the required JSON commit are later lifecycle steps.
    """
    policy = outcome.evidence_policy
    roots = outcome.evidence_roots
    destination = outcome.result_destination
    if (
        type(policy) is not _EvidencePolicy
        or policy.mode is not _EvidenceMode.LOCAL_ARTIFACTS
        or type(roots) is not _EvidenceRootPlan
        or destination is None
    ):
        raise ValueError("Invalid run result snapshot.")
    report_enabled = policy.report is not _EvidenceRequirement.DISABLED
    if report_enabled:
        if (
            outcome.configured_report_root is None
            or (
                roots.report is not None and roots.report.original != outcome.configured_report_root
            )
            or (roots.report is None and not roots.report_failed)
        ):
            raise ValueError("Invalid run result snapshot.")
    elif roots.report is not None or roots.report_failed:
        raise ValueError("Invalid run result snapshot.")

    scope = _prepare_structural_scope(outcome)
    records = _trusted_evidence_records(outcome, scope, policy)
    sealed = outcome.evidence if records else None
    plan = _preflight_evidence_batch(roots, destination, outcome.run_id, sealed)
    batch = _claim_evidence_namespaces(plan)
    csv = _publish_owned_csv_batch(batch, sealed)
    report_receipt: _ReportReceipt | None = None
    report_uncertain = batch.report_cleanup_uncertain
    report_resolved = False
    report_status = "failed" if batch.report_failed else "disabled"
    try:
        details = _prepare_evidence_details(
            outcome,
            scope,
            failed_csv_refs=csv.failed_csv_refs,
            csv_receipts=csv.csv_receipts,
        )

        def prepare_view(namespace: _OwnedEvidenceNamespace) -> _ReportView:
            assert namespace.report is not None
            project = outcome.project_root_observation
            if project is None or project.missing:
                raise ValueError("Report project context unavailable.")
            project.verify()
            context = _ReportReceiptContext(
                namespace.report,
                csv.csv_receipts[0].bundle if csv.csv_receipts else None,
                project.original,
                project.chain[-1][1],
                csv.csv_receipts,
                project_observation=project,
            )
            return _prepare_report_view(outcome, scope, details, receipt_context=context)

        if report_enabled:
            report = _publish_owned_report_result(batch, csv, prepare_view)
            report_status = report.status
            report_receipt = report.receipt
            report_uncertain = report.cleanup_uncertain
            report_resolved = True
        command = _resolve_evidence_command(
            outcome,
            details,
            report_status=report_status,
            cleanup_uncertain_csv_refs=csv.cleanup_uncertain_csv_refs,
            report_cleanup_uncertain=report_uncertain,
        )
        return _LocalEvidenceFacts(
            details, csv.csv_receipts, csv.failed_csv_refs, report_status, report_receipt, command
        )
    except Exception:
        # The finalizer has not received the receipts yet. Do not abandon
        # successful siblings or an unused independently owned report bundle.
        if not report_resolved:
            csv_bundles = {receipt.bundle.directory_identity for receipt in csv.csv_receipts}
            for namespace in batch.namespaces:
                if (
                    namespace.report is not None
                    and namespace.report.directory_identity not in csv_bundles
                    and not _discard_empty_owned_namespace(namespace)
                ):
                    report_uncertain = True
        cleanup = _rollback_uncertainty_diagnostics(
            outcome,
            csv.csv_receipts,
            report_receipt,
            extra_csv=csv.cleanup_uncertain_csv_refs,
            extra_report=report_uncertain,
        )
        # The observed failed attempts and unavailable details remain facts
        # even when written receipts cannot support an authoritative snapshot.
        # Derive statuses only; never publish these unverified written facts.
        try:
            observed_details = _derive_evidence_details(scope, policy, records, csv.failed_csv_refs)
            observed = _resolve_evidence_command(
                outcome, observed_details, report_status=report_status
            ).result.diagnostics
        except Exception:
            # Invalid owner facts cannot establish further diagnostics. The
            # required snapshot failure and actual cleanup uncertainty remain.
            observed = ()
        raise _EvidenceHandoffError(_ordered_evidence_diagnostics(observed, cleanup)) from None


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


def _finalize_run_publication(
    outcome: _InvocationOutcome, *, generated_at: str, artifact_version: Literal[1, 2] = 1
) -> ServiceResult:
    """Finalize the approved public v2 path and retain the historical v1 test seam."""
    primary = outcome.service_result
    category = primary.exit_category
    diagnostics = primary.diagnostics
    structural_scope = None
    written = False
    evidence: _LocalEvidenceFacts | None = None
    try:
        structural_scope = _prepare_structural_scope(outcome)
        if outcome.result_destination is not None:
            if artifact_version == 2:
                facts = _publish_local_evidence(outcome)
                evidence = facts
                category = facts.command.result.exit_category
                diagnostics += facts.command.result.diagnostics
                candidate = _prepare_v2_run_envelope(
                    outcome,
                    generated_at=generated_at,
                    details=facts.details,
                    report_status=facts.report_status,
                    csv_receipts=facts.csv_receipts,
                    report_receipt=facts.report_receipt,
                    failed_csv_refs=facts.failed_csv_refs,
                    command=facts.command,
                )
                _publish_v2_result(
                    outcome.result_destination,
                    candidate,
                    before_replace=lambda: _validate_v2_run_envelope(
                        candidate,
                        outcome=outcome,
                        details=facts.details,
                        report_status=facts.report_status,
                        csv_receipts=facts.csv_receipts,
                        report_receipt=facts.report_receipt,
                        failed_csv_refs=facts.failed_csv_refs,
                        command=facts.command,
                    ),
                )
            else:
                snapshot = _prepare_run_envelope(
                    outcome, generated_at=generated_at, structural_scope=structural_scope
                )
                _publish_result(outcome.result_destination, snapshot)
            written = True
    except Exception as error:
        if evidence is not None:
            diagnostics = primary.diagnostics + _ordered_evidence_diagnostics(
                evidence.command.result.diagnostics,
                _rollback_uncertainty_diagnostics(
                    outcome, evidence.csv_receipts, evidence.report_receipt
                ),
            )
        elif isinstance(error, _EvidenceHandoffError):
            diagnostics += error.diagnostics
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
