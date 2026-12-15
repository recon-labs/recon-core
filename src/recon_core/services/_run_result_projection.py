"""Private allowlisted run-result projection; never serialize execution models."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import UnionType
from typing import (
    Final,
    Literal,
    Never,
    TypedDict,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
    is_typeddict,
)
from uuid import UUID

from recon_core._run_control import _StopCause
from recon_core._version import __version__
from recon_core.adapters._project_binding import (
    _EstimateAvailability,
    _NativeAdvisoryCode,
    _NativeControlFact,
)
from recon_core.artifacts._evidence_publication import (
    _CsvReceipt,
    _ReportReceipt,
    _ReportReceiptContext,
    _verified_report_references,
    _verify_snapshot_receipts,
)
from recon_core.artifacts.run_result_writer import _RUN_RESULTS_FILENAME
from recon_core.check_engine.models import (
    CheckReason,
    CheckResult,
    CheckStatus,
    RunResult,
    RunStatus,
    _ComparisonFacts,
)
from recon_core.compiler.ids import (
    build_check_id,
    build_contract_id,
    build_plan_id,
    is_valid_stable_id_part,
)
from recon_core.compiler.models import AdapterCapability, CompiledCheckType
from recon_core.config._evidence_policy import _EvidenceMode, _EvidencePolicy, _EvidenceRequirement
from recon_core.config._local_resource_policy import (
    _ResourceSettingFact,
    _SettingMode,
    _SettingScope,
)
from recon_core.diagnostics.models import Diagnostic, DiagnosticDict, DiagnosticSeverity
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._failure_csv import _prepare_failure_csv_batch
from recon_core.evidence._html_report import (
    _ReportCheck,
    _ReportContract,
    _ReportDetail,
    _ReportView,
)
from recon_core.evidence._models import _GroupUnit, _KeyUnit, _SummaryUnit
from recon_core.evidence._retention import (
    _RetainedCheckEvidence,
    _RetentionReason,
    _SealedEvidence,
    _validate_key_detail_count,
)
from recon_core.services._run_lifecycle import (
    _CheckResourceFacts,
    _CleanupStatus,
    _CompiledRunPlan,
    _dedupe_diagnostics,
    _ExecutionFacts,
    _InvocationOutcome,
    _InvocationStatus,
    _matches_plan,
    _NativeAdmission,
    _PlannedCheck,
    _PlannedContract,
    _RunStage,
)
from recon_core.services.results import ExitCategory, ServiceResult, exit_code_for

_RUN_RESULTS_TYPE: Final = "run_results"
_RUN_RESULTS_VERSION: Final = 1

_KNOWN_CHECK_TYPES = frozenset(kind.value for kind in CompiledCheckType)
_KNOWN_CAPABILITIES = frozenset(capability.value for capability in AdapterCapability)
_KNOWN_NATIVE_ADVISORIES = frozenset(code.value for code in _NativeAdvisoryCode)


class _PublicScope(TypedDict):
    kind: Literal["whole_compiled", "unknown"]
    planned_contract_count: int | None
    planned_check_count: int | None
    finalized_check_count: int | None
    executed_check_count: int | None
    complete: bool | None
    selection: None


_ResourceUnit = Literal["bytes", "threads", "rows", "percent"]


class _PolicySettingProjection(TypedDict):
    setting: str
    scope: str
    mode: str
    requested_value: int | None
    unit: _ResourceUnit | None


class _NativeControlProjection(TypedDict):
    requested: int | None
    adjusted: int | None
    assignment: int | None
    reported_lower: int | None
    reported_upper: int | None
    unit: Literal["bytes", "threads"]


class _NativeControlsProjection(TypedDict):
    source_policy: list[_PolicySettingProjection] | None
    target_policy: list[_PolicySettingProjection] | None
    memory: _NativeControlProjection | None
    threads: _NativeControlProjection | None
    spill: _NativeControlProjection | None
    memory_capacity_known: bool | None
    cpu_capacity_known: bool | None
    spill_capacity_known: bool | None
    estimate: str | None
    readback_verified: bool | None
    physical_enforcement_proven: Literal[False]
    advisory_codes: list[str] | None


class _CheckExecutionProjection(TypedDict):
    adapter_type: Literal["duckdb"] | None
    placement: Literal["same_context"] | None
    required_capabilities: list[str] | None
    unknown_required_capability_count: int | None
    capability_admitted: bool | None
    preliminary_allowed: bool | None
    preliminary_reason: str | None
    admission: str | None
    attempted: bool | None
    native_released: bool | None
    scratch_release: bool | None
    cleanup_status: str | None
    native_execute_attempts: int | None
    native_fetch_attempts: int | None
    native_interrupt_requested: bool | None
    native_calls_returned: bool | None
    native_controls: _NativeControlsProjection | None


class _ProjectedCheckFields(TypedDict):
    check_ref: int
    check_id: str | None
    name: str | None
    check_type: str | None
    status: str
    severity: str
    executed: bool
    reason_code: str | None
    prerequisite_refs: list[int]
    blocked_by_refs: list[int]
    missing_prerequisite_count: int
    diagnostics: list[DiagnosticDict]
    execution: _CheckExecutionProjection
    sink_refs: list[Never]


class _ProjectedCheck(_ProjectedCheckFields):
    artifact_refs: list[Never]


class _ProjectedContractFields(TypedDict):
    contract_ref: int
    contract_id: str | None
    contract_name: str | None
    status: str
    diagnostics: list[DiagnosticDict]


class _ProjectedContract(_ProjectedContractFields):
    check_results: list[_ProjectedCheck]


class _ScopeFields(TypedDict):
    project_name: str | None
    scope: _PublicScope
    reconciliation_status: str | None
    summary: dict[str, int] | None
    diagnostics: list[DiagnosticDict]


class _ScopeProjection(_ScopeFields):
    contract_results: list[_ProjectedContract] | None


class _InvocationProjection(TypedDict):
    started_at: str
    finished_at: str
    elapsed_ns: int
    stage: str
    status: str
    stop_cause: str | None
    timeout_seconds: int | None
    exit_category: str
    exit_code: int


class _RunArtifactReference(TypedDict):
    artifact_type: Literal["run_results"]
    path: Literal["run_results.json"]


class _PublicationProjection(_RunArtifactReference):
    mode: Literal["local_artifacts"]
    required: Literal[True]
    status: Literal["written"]


class _InvocationExecutionProjection(TypedDict):
    attempted_check_count: int | None
    native_execute_attempts: int | None
    native_fetch_attempts: int | None
    peak_active_native_checks: int | None
    actual_scanned_rows: None
    actual_cpu_ns: None
    actual_disk_bytes: None
    actual_transport_bytes: None
    actual_cost: None
    actual_resource_evidence: Literal["unavailable"]
    physical_enforcement_proven: Literal[False]


class _RunEnvelopeFields(TypedDict):
    artifact_type: Literal["run_results"]
    recon_version: str
    generated_at: str
    invocation_id: str
    invocation: _InvocationProjection
    execution: _InvocationExecutionProjection
    publication: _PublicationProjection
    sink_refs: list[Never]


class _PreparedRunEnvelope(_ScopeProjection, _RunEnvelopeFields):
    """Private snapshot candidate; not a publication receipt."""

    artifact_version: Literal[1]
    artifact_refs: list[_RunArtifactReference]


class _V2ArtifactReference(TypedDict):
    artifact_type: Literal["run_results", "html_report", "failure_details"]
    artifact_version: Literal[1, 2]
    root: Literal["target", "report"]
    path: str
    invocation_id: str
    check_ref: int | None


_EvidenceStatus = Literal["disabled", "skipped", "unavailable", "written", "failed"]
_EvidencePolicyValue = Literal["disabled", "optional", "required"]


class _V2DetailProjection(TypedDict):
    status: _EvidenceStatus
    coverage: Literal["complete", "truncated", "unknown", "not_applicable"]
    exported_records: int | None
    omissions: list[Literal["policy", "width", "unsupported", "budget", "unknown"]]
    reason_code: (
        Literal[
            "not_executed",
            "not_failed",
            "acquisition_unavailable",
            "budget_limited",
            "invalid_detail",
            "publication_failed",
        ]
        | None
    )
    artifact_ref: _V2ArtifactReference | None


class _V2Check(_ProjectedCheckFields):
    artifact_refs: list[_V2ArtifactReference]
    evidence: _V2DetailProjection


class _V2Contract(_ProjectedContractFields):
    check_results: list[_V2Check]


class _V2DetailCounts(TypedDict):
    disabled: int
    skipped: int
    unavailable: int
    written: int
    failed: int


class _V2Limits(TypedDict):
    rows_per_check: int
    rows_per_run: int
    bytes_per_check: int
    bytes_per_run: int
    value_bytes: int


class _V2EvidenceProjection(TypedDict):
    report_policy: _EvidencePolicyValue
    failure_details_policy: _EvidencePolicyValue
    report_status: _EvidenceStatus
    report_ref: _V2ArtifactReference | None
    detail_status_counts: _V2DetailCounts | None
    data_classes: list[Literal["keys", "counts", "aggregates", "differences"]]
    limits: _V2Limits | None


class _V2CommandProjection(TypedDict):
    exit_category: Literal[
        "success", "check_failure", "validation_error", "runtime_error", "configuration_error"
    ]
    exit_code: int
    diagnostics: list[DiagnosticDict]


class _PreparedV2RunEnvelope(_ScopeFields, _RunEnvelopeFields):
    """Closed v2 candidate, separate from proof of durable publication."""

    artifact_version: Literal[2]
    contract_results: list[_V2Contract] | None
    artifact_refs: list[_V2ArtifactReference]
    evidence: _V2EvidenceProjection
    command: _V2CommandProjection


def _prepare_run_envelope(
    outcome: _InvocationOutcome,
    *,
    generated_at: str,
    structural_scope: _ScopeProjection | None = None,
) -> _PreparedRunEnvelope:
    """Prepare candidate fields, not proof that a snapshot has been committed."""
    _validate_invocation_metadata(outcome, generated_at)
    if structural_scope is None:
        structural_scope = _prepare_structural_scope(outcome)
    else:
        _require_snapshot(_matches_snapshot_type(structural_scope, _ScopeProjection, {}))
    reference: _RunArtifactReference = {
        "artifact_type": _RUN_RESULTS_TYPE,
        "path": _RUN_RESULTS_FILENAME,
    }
    candidate: _PreparedRunEnvelope = {
        "artifact_type": _RUN_RESULTS_TYPE,
        "artifact_version": _RUN_RESULTS_VERSION,
        "recon_version": __version__,
        "generated_at": generated_at,
        "invocation_id": outcome.run_id,
        "invocation": {
            "started_at": outcome.started_at,
            "finished_at": outcome.finished_at,
            "elapsed_ns": outcome.elapsed_ns,
            "stage": outcome.stage.value,
            "status": outcome.status.value,
            "stop_cause": outcome.stop_cause.value if outcome.stop_cause is not None else None,
            "timeout_seconds": outcome.timeout_seconds,
            "exit_category": outcome.service_result.exit_category.value,
            "exit_code": exit_code_for(outcome.service_result.exit_category),
        },
        **structural_scope,
        "execution": _project_invocation_execution(outcome.execution_facts),
        "publication": {
            "mode": "local_artifacts",
            "required": True,
            "status": "written",
            **reference,
        },
        "artifact_refs": [reference],
        "sink_refs": [],
    }
    _validate_run_envelope(candidate, outcome=outcome)
    return candidate


def _written_omissions(record: _RetainedCheckEvidence) -> tuple[str, ...]:
    """Collect only typed omissions from the already validated retained record."""
    omissions: set[str] = set()

    def observe(value: object) -> None:
        if type(value) is _OmittedValue:
            omissions.add(value.value)

    observe(record.detail.total_units)
    for unit in record.detail.units:
        if isinstance(unit, _KeyUnit | _GroupUnit):
            for value in unit.keys:
                observe(value)
        if isinstance(unit, _KeyUnit):
            observe(unit.occurrences)
        elif isinstance(unit, _SummaryUnit | _GroupUnit):
            observe(unit.source)
            observe(unit.target)
            observe(unit.difference)
    if record.reason is _RetentionReason.BUDGET_LIMITED:
        omissions.add("budget")
    return tuple(item for item in _REPORT_OMISSIONS if item in omissions)


@dataclass(frozen=True, slots=True)
class _EvidenceCommandFacts:
    """Command-owner result bound to the exact sealed invocation and writer outcomes."""

    outcome: _InvocationOutcome = field(repr=False)
    detail_statuses: tuple[tuple[int, str], ...]
    report_status: str
    result: ServiceResult
    cleanup_uncertain_csv_refs: tuple[int, ...] = ()
    report_cleanup_uncertain: bool = False
    _owner_result: ServiceResult | None = field(default=None, init=False, repr=False, compare=False)


def _project_evidence_command(
    outcome: _InvocationOutcome,
    details: dict[int, _ReportDetail],
    report_status: str,
    command: _EvidenceCommandFacts | None,
) -> _V2CommandProjection:
    statuses = tuple(sorted((ref, detail.status) for ref, detail in details.items()))
    failures = sum(status in ("unavailable", "failed") for _, status in statuses) + int(
        report_status in ("unavailable", "failed")
    )
    if command is None:
        _require_snapshot(failures == 0)
        result = ServiceResult(outcome.service_result.exit_category)
    else:
        _require_snapshot(
            type(command) is _EvidenceCommandFacts
            and command.outcome is outcome
            and command.detail_statuses == statuses
            and command.report_status == report_status
            and type(command.result) is ServiceResult
            and command._owner_result is command.result
            and command.result.message is None
            and type(command.result.exit_category) is ExitCategory
            and type(command.result.diagnostics) is tuple
            and type(command.cleanup_uncertain_csv_refs) is tuple
            and all(type(ref) is int and ref > 0 for ref in command.cleanup_uncertain_csv_refs)
            and tuple(sorted(set(command.cleanup_uncertain_csv_refs)))
            == command.cleanup_uncertain_csv_refs
            and all(
                ref in details and details[ref].status == "failed"
                for ref in command.cleanup_uncertain_csv_refs
            )
            and type(command.report_cleanup_uncertain) is bool
            and (not command.report_cleanup_uncertain or report_status in ("failed", "unavailable"))
            and len(command.result.diagnostics)
            == failures
            + len(command.cleanup_uncertain_csv_refs)
            + int(command.report_cleanup_uncertain)
            and all(
                type(diag) is Diagnostic
                and diag._run_public is not None
                and diag._run_public == diag
                for diag in command.result.diagnostics
            )
        )
        result = command.result
    projected: dict[str, object] = {
        "exit_category": result.exit_category.value,
        "exit_code": exit_code_for(result.exit_category),
        "diagnostics": [diag.to_dict() for diag in result.diagnostics],
    }
    _require_snapshot(_matches_snapshot_type(projected, _V2CommandProjection, {}))
    return cast(_V2CommandProjection, projected)


def _trusted_evidence_records(
    outcome: _InvocationOutcome,
    scope: _ScopeProjection,
    policy: _EvidencePolicy,
) -> dict[int, _RetainedCheckEvidence]:
    """A missing or untrusted handoff cannot authorize any writer attempt."""
    sealed = outcome.evidence
    if (
        policy.failure_details is _EvidenceRequirement.DISABLED
        or type(sealed) is not _SealedEvidence
        or sealed.invocation_id != outcome.run_id
        or sealed.policy != policy
    ):
        return {}
    applicable = {
        check["check_ref"]: check["check_type"]
        for contract in scope["contract_results"] or ()
        for check in contract["check_results"]
        if check["executed"] and check["status"] == "fail"
    }
    result = outcome.run_result
    if not applicable or result is None:
        return {}
    checks = tuple(
        check for contract in result.contract_results for check in contract.check_results
    )
    try:
        _prepare_failure_csv_batch(sealed)
        for record in sealed.records:
            if (
                applicable.get(record.check_ref) != record.check_type
                or not 0 < record.check_ref <= len(checks)
            ):
                return {}
            _validate_key_detail_count(
                record.check_type, record.detail, checks[record.check_ref - 1].failure_count
            )
    except ValueError:
        return {}
    return {record.check_ref: record for record in sealed.records}


def _expected_detail(
    check: _ProjectedCheck,
    policy: _EvidencePolicy,
    record: _RetainedCheckEvidence | None,
    failed: bool,
) -> _ReportDetail:
    """Resolve status from comparison applicability, sealed records and writer facts."""
    if policy.failure_details is _EvidenceRequirement.DISABLED:
        return _ReportDetail("disabled", "not_applicable", 0)
    if not check["executed"] or check["status"] != "fail":
        return _ReportDetail(
            "skipped",
            "not_applicable",
            0,
            "not_failed" if check["executed"] else "not_executed",
        )
    if record is None or not record.detail.units:
        reason = "acquisition_unavailable"
        omissions = {"unknown"}
        if record is not None:
            if record.reason is _RetentionReason.BUDGET_LIMITED:
                reason = "budget_limited"
            elif record.reason is _RetentionReason.INVALID_DETAIL:
                reason = "invalid_detail"
            omissions.update(_written_omissions(record))
        return _ReportDetail(
            "unavailable",
            "unknown",
            None,
            reason,
            tuple(item for item in _REPORT_OMISSIONS if item in omissions),
        )
    if failed:
        return _ReportDetail("failed", "unknown", None, "publication_failed", ("unknown",))
    return _ReportDetail(
        "written",
        record.detail.coverage.value,
        len(record.detail.units),
        "budget_limited" if record.reason is _RetentionReason.BUDGET_LIMITED else None,
        _written_omissions(record),
        type(record.detail.total_units) is int,
    )


def _derive_evidence_details(
    scope: _ScopeProjection,
    policy: _EvidencePolicy,
    records: dict[int, _RetainedCheckEvidence],
    failed_csv_refs: tuple[int, ...],
) -> dict[int, _ReportDetail]:
    _require_snapshot(
        type(failed_csv_refs) is tuple
        and all(type(ref) is int and ref > 0 for ref in failed_csv_refs)
        and tuple(sorted(set(failed_csv_refs))) == failed_csv_refs
    )
    failed_refs = set(failed_csv_refs)
    details = {
        check["check_ref"]: _expected_detail(
            check, policy, records.get(check["check_ref"]), check["check_ref"] in failed_refs
        )
        for contract in scope["contract_results"] or ()
        for check in contract["check_results"]
    }
    _require_snapshot(
        failed_refs == {ref for ref, detail in details.items() if detail.status == "failed"}
        and {ref for ref, record in records.items() if record.detail.units}
        == {ref for ref, detail in details.items() if detail.status in ("written", "failed")}
    )
    return details


def _prepare_evidence_details(
    outcome: _InvocationOutcome,
    scope: _ScopeProjection,
    *,
    failed_csv_refs: tuple[int, ...] = (),
    csv_receipts: tuple[_CsvReceipt, ...] = (),
) -> dict[int, _ReportDetail]:
    """Shared detail facts for the report and snapshot, checked against CSV receipts.

    The publication owner must supply its actual failed attempts and receipts.
    No caller-supplied coverage, record count, or omission metadata is needed.
    """
    _validate_invocation_metadata(outcome, outcome.finished_at)
    _require_snapshot(_matches_snapshot_type(scope, _ScopeProjection, {}))
    _validate_structural_scope(scope, outcome)
    policy = outcome.evidence_policy
    _require_snapshot(
        type(policy) is _EvidencePolicy and policy.mode is _EvidenceMode.LOCAL_ARTIFACTS
    )
    assert policy is not None
    records = _trusted_evidence_records(outcome, scope, policy)
    details = _derive_evidence_details(scope, policy, records, failed_csv_refs)
    written = {
        ref: len(records[ref].detail.units)
        for ref, detail in details.items()
        if detail.status == "written"
    }
    try:
        _verify_snapshot_receipts(
            outcome.run_id,
            outcome.result_destination,
            outcome.configured_report_root,
            written,
            {ref: records[ref].encoded_bytes for ref in written},
            csv_receipts,
            None,
            roots=outcome.evidence_roots,
        )
    except ValueError:
        raise ValueError("Invalid run result snapshot.") from None
    return details


def _prepare_v2_run_envelope(
    outcome: _InvocationOutcome,
    *,
    generated_at: str,
    details: dict[int, _ReportDetail],
    report_status: str,
    csv_receipts: tuple[_CsvReceipt, ...] = (),
    report_receipt: _ReportReceipt | None = None,
    failed_csv_refs: tuple[int, ...] = (),
    command: _EvidenceCommandFacts | None = None,
) -> _PreparedV2RunEnvelope:
    """Prepare a private candidate, not proof of a durable snapshot commit.

    The finalizer supplies actual writer outcomes and its bound command facts.
    The candidate is never a replacement for the required JSON commit event.
    """
    policy = outcome.evidence_policy
    _require_snapshot(
        type(policy) is _EvidencePolicy
        and policy.mode is _EvidenceMode.LOCAL_ARTIFACTS
        and type(report_status) is str
        and (
            report_status == "disabled"
            if policy.report is _EvidenceRequirement.DISABLED
            else report_status in ("written", "unavailable", "failed")
        )
        and (
            policy.report is _EvidenceRequirement.DISABLED
            or (
                isinstance(outcome.configured_report_root, Path)
                and outcome.configured_report_root.is_absolute()
            )
        )
        and (report_receipt is not None) == (report_status == "written")
        and type(details) is dict
        and all(type(ref) is int for ref in details)
    )
    assert policy is not None
    primary = _prepare_run_envelope(outcome, generated_at=generated_at)
    records = _trusted_evidence_records(outcome, primary, policy)
    expected_details = _derive_evidence_details(primary, policy, records, failed_csv_refs)
    _require_snapshot(set(details) == set(expected_details))
    contracts: list[dict[str, object]] | None = None
    written: dict[int, int] = {}
    encoded_bytes: dict[int, int] = {}
    csv_refs: list[_V2ArtifactReference] = []
    status_counts: Counter[str] = Counter()
    if primary["contract_results"] is not None:
        contracts = []
        for contract in primary["contract_results"]:
            checks: list[dict[str, object]] = []
            for check in contract["check_results"]:
                ref = check["check_ref"]
                detail = details.get(ref)
                if detail is None:
                    raise ValueError("Invalid run result snapshot.")
                _report_detail_shape(detail)
                record = records.get(ref)
                expected = expected_details[ref]
                _require_snapshot(
                    detail.status == expected.status
                    and detail.coverage == expected.coverage
                    and detail.exported_records == expected.exported_records
                    and detail.reason == expected.reason
                    and detail.omissions == expected.omissions
                    and (detail.total_known is None or detail.total_known == expected.total_known)
                )
                csv_ref: _V2ArtifactReference | None = None
                if detail.status == "written":
                    assert record is not None and detail.exported_records is not None
                    written[ref] = detail.exported_records
                    encoded_bytes[ref] = record.encoded_bytes
                    csv_ref = {
                        "artifact_type": "failure_details",
                        "artifact_version": 1,
                        "root": "target",
                        "path": f"evidence/{outcome.run_id}/check-{ref}.csv",
                        "invocation_id": outcome.run_id,
                        "check_ref": ref,
                    }
                    csv_refs.append(csv_ref)
                status_counts[detail.status] += 1
                checks.append(
                    {
                        **check,
                        "artifact_refs": [csv_ref] if csv_ref is not None else [],
                        "evidence": {
                            "status": detail.status,
                            "coverage": detail.coverage,
                            "exported_records": detail.exported_records,
                            "omissions": list(detail.omissions),
                            "reason_code": detail.reason,
                            "artifact_ref": csv_ref,
                        },
                    }
                )
            contracts.append({**contract, "check_results": checks})
    try:
        _verify_snapshot_receipts(
            outcome.run_id,
            outcome.result_destination,
            outcome.configured_report_root,
            written,
            encoded_bytes,
            csv_receipts,
            report_receipt,
            roots=outcome.evidence_roots,
        )
    except ValueError:
        raise ValueError("Invalid run result snapshot.") from None
    counts: _V2DetailCounts | None = None
    if primary["summary"] is not None:
        counts = {
            "disabled": status_counts["disabled"],
            "skipped": status_counts["skipped"],
            "unavailable": status_counts["unavailable"],
            "written": status_counts["written"],
            "failed": status_counts["failed"],
        }
    reference: _V2ArtifactReference = {
        "artifact_type": "run_results",
        "artifact_version": 2,
        "root": "target",
        "path": _RUN_RESULTS_FILENAME,
        "invocation_id": outcome.run_id,
        "check_ref": None,
    }
    report_ref: _V2ArtifactReference | None = None
    if report_receipt is not None:
        report_ref = {
            "artifact_type": "html_report",
            "artifact_version": 1,
            "root": "report",
            "path": f"evidence/{outcome.run_id}/report.html",
            "invocation_id": outcome.run_id,
            "check_ref": None,
        }
    refs = [reference]
    if report_ref is not None:
        refs.append(report_ref)
    refs.extend(csv_refs)
    limits: _V2Limits | None = None
    classes: list[str] = []
    if policy.failure_details is not _EvidenceRequirement.DISABLED:
        limits = {
            "rows_per_check": policy.limits.rows_per_check,
            "rows_per_run": policy.limits.rows_per_run,
            "bytes_per_check": policy.limits.bytes_per_check,
            "bytes_per_run": policy.limits.bytes_per_run,
            "value_bytes": policy.limits.value_bytes,
        }
        classes = [item.value for item in policy.data_classes]
    candidate: dict[str, object] = {
        **primary,
        "artifact_version": 2,
        "contract_results": contracts,
        "artifact_refs": refs,
        "evidence": {
            "report_policy": policy.report.value,
            "failure_details_policy": policy.failure_details.value,
            "report_status": report_status,
            "report_ref": report_ref,
            "detail_status_counts": counts,
            "data_classes": classes,
            "limits": limits,
        },
        "command": _project_evidence_command(outcome, details, report_status, command),
    }
    _require_snapshot(_matches_snapshot_type(candidate, _PreparedV2RunEnvelope, {}))
    return cast(_PreparedV2RunEnvelope, candidate)


def _validate_v2_run_envelope(
    candidate: _PreparedV2RunEnvelope,
    *,
    outcome: _InvocationOutcome,
    details: dict[int, _ReportDetail],
    report_status: str,
    csv_receipts: tuple[_CsvReceipt, ...] = (),
    report_receipt: _ReportReceipt | None = None,
    failed_csv_refs: tuple[int, ...] = (),
    command: _EvidenceCommandFacts | None = None,
) -> None:
    """Require exact shape and owner truth, not merely matching JSON types."""
    _require_snapshot(_matches_snapshot_type(candidate, _PreparedV2RunEnvelope, {}))
    expected = _prepare_v2_run_envelope(
        outcome,
        generated_at=candidate["generated_at"],
        details=details,
        report_status=report_status,
        csv_receipts=csv_receipts,
        report_receipt=report_receipt,
        failed_csv_refs=failed_csv_refs,
        command=command,
    )
    _require_snapshot(candidate == expected)


def _observed_count(value: int | None) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _project_invocation_execution(facts: _ExecutionFacts) -> _InvocationExecutionProjection:
    return {
        "attempted_check_count": _observed_count(facts.attempted_check_count),
        "native_execute_attempts": _observed_count(facts.native_execute_attempts),
        "native_fetch_attempts": _observed_count(facts.native_fetch_attempts),
        "peak_active_native_checks": _observed_count(facts.peak_active_native_checks),
        "actual_scanned_rows": None,
        "actual_cpu_ns": None,
        "actual_disk_bytes": None,
        "actual_transport_bytes": None,
        "actual_cost": None,
        "actual_resource_evidence": "unavailable",
        "physical_enforcement_proven": False,
    }


def _validate_invocation_metadata(outcome: _InvocationOutcome, generated_at: str) -> None:
    run_id = outcome.run_id
    try:
        if not isinstance(run_id, str) or not run_id.startswith("run-"):
            raise ValueError
        if run_id != f"run-{UUID(hex=run_id[4:]).hex}":
            raise ValueError
        for timestamp in (outcome.started_at, outcome.finished_at, generated_at):
            parsed = datetime.fromisoformat(timestamp)
            if parsed.tzinfo is not UTC or timestamp != parsed.isoformat().replace("+00:00", "Z"):
                raise ValueError
    except (ValueError, TypeError):
        raise ValueError("Invalid run identity or UTC timestamp.") from None
    if (
        type(outcome.elapsed_ns) is not int
        or outcome.elapsed_ns < 0
        or (
            outcome.timeout_seconds is not None
            and (type(outcome.timeout_seconds) is not int or outcome.timeout_seconds <= 0)
        )
        or not isinstance(outcome.stage, _RunStage)
        or not isinstance(outcome.status, _InvocationStatus)
        or (outcome.stop_cause is not None and not isinstance(outcome.stop_cause, _StopCause))
        or not isinstance(outcome.service_result.exit_category, ExitCategory)
    ):
        raise ValueError("Invalid run lifecycle metadata.")


def _project_run_scope(outcome: _InvocationOutcome) -> _ScopeProjection:
    """Project verified record scope, never private retained or foreign records."""
    facts = outcome.scope_facts
    plan = outcome.plan
    result = outcome.run_result
    project_name = _canonical_name(outcome.project_name)
    scope: _PublicScope = {
        "kind": "whole_compiled" if plan is not None else "unknown",
        "planned_contract_count": facts.planned_contract_count,
        "planned_check_count": facts.planned_check_count,
        "finalized_check_count": None,
        "executed_check_count": None,
        "complete": facts.complete,
        "selection": None,
    }
    projection: _ScopeProjection = {
        "project_name": project_name,
        "scope": scope,
        "reconciliation_status": None,
        "summary": None,
        "contract_results": None,
        "diagnostics": [record.to_dict() for record in outcome.service_result.diagnostics],
    }
    if facts.complete is True and plan is not None and result is not None:
        records = _project_contracts(plan, result, project_name, outcome)
        counts = Counter(
            check["status"] for contract in records for check in contract["check_results"]
        )
        scope["finalized_check_count"] = facts.finalized_check_count
        scope["executed_check_count"] = facts.executed_check_count
        projection["reconciliation_status"] = result.status.value
        projection["summary"] = {status.value: counts[status.value] for status in CheckStatus}
        projection["contract_results"] = records
    elif plan is None and result is None and facts.planned_check_count == 0:
        # Only the authoritative empty-loader path supplies a zero without a plan.
        scope["finalized_check_count"] = 0
        scope["executed_check_count"] = 0
        projection["reconciliation_status"] = RunStatus.NO_CHECKS.value
        projection["summary"] = {status.value: 0 for status in CheckStatus}
    return projection


def _prepare_structural_scope(outcome: _InvocationOutcome) -> _ScopeProjection:
    """Prepare the common safe scope independently of any output destination."""
    candidate = _project_run_scope(outcome)
    _require_snapshot(_matches_snapshot_type(candidate, _ScopeProjection, {}))
    _validate_structural_scope(candidate, outcome)
    return candidate


def _attention_check_refs(scope: _ScopeProjection) -> tuple[int, ...]:
    """Index the same safe records; never recalculate their comparison status."""
    return tuple(
        check["check_ref"]
        for contract in scope["contract_results"] or ()
        for check in contract["check_results"]
        if check["status"] in ("fail", "warn", "error", "blocked", "not_executable")
    )


def _project_comparison_facts(outcome: _InvocationOutcome) -> dict[int, _ComparisonFacts]:
    """Report-private extension of the existing trusted structural scope."""
    policy, result, plan = outcome.evidence_policy, outcome.run_result, outcome.plan
    if (
        type(policy) is not _EvidencePolicy
        or policy.report is _EvidenceRequirement.DISABLED
        or outcome.scope_facts.complete is not True
        or type(result) is not RunResult
        or plan is None
        or result.run_id != outcome.run_id
        or result.project_name != plan.project_name
        or not _matches_plan(plan, result)
    ):
        return {}
    resources = {fact.check_id: fact for fact in outcome.resource_facts}
    if len(resources) != len(outcome.resource_facts):
        return {}
    projected: dict[int, _ComparisonFacts] = {}
    for ordinal, check in enumerate(
        (check for contract in result.contract_results for check in contract.check_results), 1
    ):
        if type(check) is not CheckResult:
            continue
        resource = resources.get(check.check_id)
        facts = check._comparison_facts
        if (
            resource is not None
            and resource.confirmed_comparison is not None
            and resource.confirmed_comparison[0] is check
            and resource.confirmed_comparison[1] is facts
            and resource.admission is _NativeAdmission.VERIFIED
            and resource.cleanup_status is _CleanupStatus.COMPLETED
            and check.executed is True
            and check.status in (CheckStatus.PASS, CheckStatus.FAIL)
            and type(facts) is _ComparisonFacts
            and facts.family == check.check_type
        ):
            projected[ordinal] = facts
    return projected


_REPORT_NULL_RULES = {
    "all_admitted_rows": "All admitted rows counted.",
    "null_identity_source": "Null grain identity components on the source side.",
    "null_identity_target": "Null grain identity components on the target side.",
    "duplicate_non_null_source": "Duplicate non-null source grain groups.",
    "duplicate_non_null_target": "Duplicate non-null target grain groups.",
    "non_null_source_exists_in_target": "Non-null source identities checked for target existence.",
    "non_null_target_exists_in_source": "Non-null target identities checked for source existence.",
    "group_presence_and_null_classification": "Group presence and NULL classification.",
    "scalar_both_null_equal_one_null_mismatch": "Both NULL is equal; one NULL is a mismatch.",
}
_REPORT_TOLERANCE = {
    "exact": "Exact comparison; no tolerance applied.",
    "absolute_explicit": "Resolved explicit absolute tolerance.",
    "absolute_default": "Default zero absolute tolerance.",
}
_REPORT_OMISSIONS = ("policy", "width", "unsupported", "budget", "unknown")


def _report_detail_shape(detail: _ReportDetail) -> None:
    """Validate renderer facts without deciding whether a receipt exists."""
    _require_snapshot(
        type(detail) is _ReportDetail
        and type(detail.status) is str
        and type(detail.coverage) is str
        and (detail.reason is None or type(detail.reason) is str)
        and (detail.total_known is None or type(detail.total_known) is bool)
        and type(detail.omissions) is tuple
        and all(type(item) is str for item in detail.omissions)
        and detail.omissions
        == tuple(item for item in _REPORT_OMISSIONS if item in detail.omissions)
    )
    if detail.status in ("disabled", "skipped"):
        _require_snapshot(
            detail.coverage == "not_applicable"
            and type(detail.exported_records) is int
            and detail.exported_records == 0
            and not detail.omissions
            and detail.total_known is None
            and (
                detail.reason is None
                if detail.status == "disabled"
                else detail.reason in ("not_executed", "not_failed")
            )
        )
    elif detail.status == "written":
        _require_snapshot(
            detail.coverage in ("complete", "truncated", "unknown")
            and type(detail.exported_records) is int
            and detail.exported_records > 0
            and detail.reason in (None, "budget_limited")
        )
    else:
        _require_snapshot(
            detail.status in ("unavailable", "failed")
            and detail.coverage == "unknown"
            and detail.exported_records is None
            and detail.total_known is None
            and (
                detail.reason == "publication_failed"
                if detail.status == "failed"
                else detail.reason
                in ("acquisition_unavailable", "budget_limited", "invalid_detail")
            )
        )


def _report_diagnostic_text(records: list[DiagnosticDict]) -> tuple[str, ...]:
    return tuple(
        f"{record['severity'].capitalize()} · {record['code']}: {record['message']}"
        + (f" {record['hint']}" if record["hint"] is not None else "")
        for record in records
    )


def _report_comparison(check: _ProjectedCheck, facts: _ComparisonFacts | None) -> tuple[str, ...]:
    if not check["executed"]:
        return ("Comparison not executed; effective policy not applied.",)
    if facts is None:
        return ("Comparison facts not confirmed; effective policy unknown.",)
    return (
        "Identity: verified grain; CDC not applied."
        if facts.identity_kind == "grain"
        else "Identity: no row identity; CDC not applied.",
        _REPORT_NULL_RULES.get(facts.null_rule, "NULL rule unknown."),
        _REPORT_TOLERANCE.get(facts.tolerance_mode or "", "Tolerance not applicable."),
        *(
            ("Numeric tolerance evaluated.",)
            if facts.numeric_tolerance_evaluated is True
            else ("Numeric tolerance not evaluated on this branch.",)
            if facts.numeric_tolerance_evaluated is False
            else ()
        ),
        "Grouping applied." if facts.grouping_applied else "Grouping not applied.",
        "Full admitted scope compared." if facts.full_admitted_scope else "Scope unknown.",
        "Sampling applied." if facts.sampling_applied else "No sampling applied.",
        "Window applied." if facts.window_applied else "No incremental window applied.",
        "Normalization applied." if facts.normalization_applied else "No normalization applied.",
    )


_REPORT_FAMILY_OUTCOMES = {
    "row_count_diff": ("Row counts agree.", "Row counts differ."),
    "null_source_keys": (
        "No null source grain identity components found.",
        "Source contains null grain identity components.",
    ),
    "null_target_keys": (
        "No null target grain identity components found.",
        "Target contains null grain identity components.",
    ),
    "duplicate_source_keys": (
        "No duplicate non-null source grain identities found.",
        "Source contains duplicate non-null grain identities.",
    ),
    "duplicate_target_keys": (
        "No duplicate non-null target grain identities found.",
        "Target contains duplicate non-null grain identities.",
    ),
    "missing_keys": (
        "All admitted non-null source identities exist in the target.",
        "Non-null source identities are missing from the target.",
    ),
    "extra_keys": (
        "All admitted non-null target identities exist in the source.",
        "Non-null target identities are missing from the source.",
    ),
    "sum_diff": (
        "Scalar SUM comparison passed.",
        "Scalar SUM comparison found a mismatch.",
    ),
    "grouped_aggregate_diff": (
        "Grouped SUM comparison passed.",
        "Grouped SUM comparison found a mismatch.",
    ),
}


def _report_explanation(check: _ProjectedCheck, facts: _ComparisonFacts | None) -> str:
    if check["reason_code"] is not None:
        return check["reason_code"].replace("_", " ").capitalize() + "."
    if facts is not None and check["status"] in ("pass", "fail"):
        outcomes = _REPORT_FAMILY_OUTCOMES.get(facts.family)
        if outcomes is not None:
            return outcomes[0 if check["status"] == "pass" else 1]
    return {
        "pass": "Check passed.",
        "fail": "Check reported a reconciliation mismatch.",
        "warn": "Check returned a warning.",
        "error": "Check returned an error.",
        "skipped": "Check was skipped.",
        "blocked": "Check was blocked.",
        "not_executable": "Check could not execute.",
    }[check["status"]]


def _prepare_report_view(
    outcome: _InvocationOutcome,
    scope: _ScopeProjection,
    details: dict[int, _ReportDetail],
    *,
    receipt_context: _ReportReceiptContext | None = None,
) -> _ReportView:
    """Extend the shared scope with renderer-only categorical facts.

    The caller supplies finalized evidence facts, not retained values. The
    publication owner must establish and revalidate actual receipts before
    supplying written facts. The finalizer uses this view before committing JSON.
    """
    _validate_invocation_metadata(outcome, outcome.finished_at)
    _require_snapshot(_matches_snapshot_type(scope, _ScopeProjection, {}))
    _validate_structural_scope(scope, outcome)
    policy = outcome.evidence_policy
    if type(policy) is not _EvidencePolicy or policy.report is _EvidenceRequirement.DISABLED:
        raise ValueError("Report policy unavailable or disabled.")
    _require_snapshot(type(details) is dict and all(type(ref) is int for ref in details))
    facts = _project_comparison_facts(outcome)
    contracts: list[_ReportContract] = []
    expected_refs: set[int] = set()
    written: dict[int, int] = {}
    for contract in scope["contract_results"] or ():
        checks: list[_ReportCheck] = []
        for check in contract["check_results"]:
            ref = check["check_ref"]
            expected_refs.add(ref)
            if ref not in details:
                raise ValueError("Report evidence facts unavailable.")
            detail = details[ref]
            _report_detail_shape(detail)
            _require_snapshot(
                (detail.status == "disabled")
                is (policy.failure_details is _EvidenceRequirement.DISABLED)
            )
            if detail.status not in ("disabled", "skipped"):
                _require_snapshot(check["executed"] is True and check["status"] == "fail")
            if detail.status == "skipped":
                _require_snapshot(
                    (detail.reason == "not_executed" and not check["executed"])
                    or (
                        detail.reason == "not_failed"
                        and check["executed"]
                        and check["status"] != "fail"
                    )
                )
            if detail.status == "written":
                assert detail.exported_records is not None
                written[ref] = detail.exported_records
            checks.append(
                _ReportCheck(
                    ref=ref,
                    name=check["name"] or f"Check {ref}",
                    check_id=check["check_id"],
                    family=check["check_type"],
                    status=check["status"],
                    executed=check["executed"],
                    explanation=_report_explanation(check, facts.get(ref)),
                    comparison=_report_comparison(check, facts.get(ref)),
                    prerequisites=tuple(check["prerequisite_refs"]),
                    blockers=tuple(check["blocked_by_refs"]),
                    missing_prerequisites=check["missing_prerequisite_count"],
                    diagnostics=_report_diagnostic_text(check["diagnostics"]),
                    detail=detail,
                )
            )
        contracts.append(
            _ReportContract(
                ref=contract["contract_ref"],
                name=contract["contract_name"] or f"Contract {contract['contract_ref']}",
                status=contract["status"],
                checks=tuple(checks),
                diagnostics=_report_diagnostic_text(contract["diagnostics"]),
            )
        )
    _require_snapshot(set(details) == expected_refs)
    references = _verified_report_references(receipt_context, outcome.run_id, written)
    counts = scope["summary"]
    return _ReportView(
        invocation_id=outcome.run_id,
        project_name=scope["project_name"],
        finished_at=outcome.finished_at,
        elapsed_ns=outcome.elapsed_ns,
        invocation_status=outcome.status.value,
        primary_exit=outcome.service_result.exit_category.value,
        primary_code=exit_code_for(outcome.service_result.exit_category),
        scope_kind=scope["scope"]["kind"],
        scope_complete=scope["scope"]["complete"],
        reconciliation=scope["reconciliation_status"],
        planned=scope["scope"]["planned_check_count"],
        finalized=scope["scope"]["finalized_check_count"],
        executed=scope["scope"]["executed_check_count"],
        summary=tuple(counts.items()) if counts is not None else None,
        policy_mode=policy.mode.value,
        report_policy=policy.report.value,
        detail_policy=policy.failure_details.value,
        contracts=tuple(contracts),
        attention_refs=_attention_check_refs(scope),
        diagnostics=_report_diagnostic_text(scope["diagnostics"]),
        references=tuple(references.items()),
    )


def _canonical_name(value: str | None) -> str | None:
    if isinstance(value, str) and is_valid_stable_id_part(value):
        return value
    return None


def _canonical_contract_id(project_name: str | None, contract: _PlannedContract) -> str | None:
    if (
        project_name is not None
        and _canonical_name(contract.contract_name) is not None
        and contract.contract_id == build_contract_id(project_name, contract.contract_name)
    ):
        return contract.contract_id
    return None


def _canonical_check_id(
    project_name: str | None, contract_name: str | None, check: _PlannedCheck
) -> str | None:
    if (
        project_name is not None
        and contract_name is not None
        and _canonical_name(check.name) is not None
        and check.check_id == build_check_id(project_name, contract_name, check.name)
        and check.plan_id == build_plan_id(project_name, contract_name, check.name)
    ):
        return check.check_id
    return None


def _project_contracts(
    plan: _CompiledRunPlan,
    result: RunResult,
    project_name: str | None,
    outcome: _InvocationOutcome,
) -> list[_ProjectedContract]:
    diagnostic_views = outcome.diagnostic_views
    resource_facts = {fact.check_id: fact for fact in outcome.resource_facts}
    attempted_ids = set(outcome.attempted_check_ids)
    unobserved_attempt = None if outcome.execution_facts.attempted_check_count is None else False
    check_refs = {
        check.check_id: index
        for index, check in enumerate(
            (check for contract in plan.contracts for check in contract.checks), start=1
        )
    }
    records: list[_ProjectedContract] = []
    for contract_ref, (planned, actual) in enumerate(
        zip(plan.contracts, result.contract_results, strict=True), start=1
    ):
        contract_id = _canonical_contract_id(project_name, planned)
        contract_name = planned.contract_name if contract_id is not None else None
        records.append(
            {
                "contract_ref": contract_ref,
                "contract_id": contract_id,
                "contract_name": contract_name,
                "status": actual.status.value,
                "diagnostics": _project_diagnostics(actual.diagnostics, diagnostic_views),
                "check_results": [
                    _project_check(
                        project_name,
                        contract_name,
                        check,
                        check_result,
                        check_refs,
                        diagnostic_views,
                        _project_check_execution(
                            check,
                            resource_facts.get(check.check_id),
                            attempted=(
                                True if check.check_id in attempted_ids else unobserved_attempt
                            ),
                        ),
                    )
                    for check, check_result in zip(
                        planned.checks, actual.check_results, strict=True
                    )
                ],
            }
        )
    return records


def _project_check(
    project_name: str | None,
    contract_name: str | None,
    check: _PlannedCheck,
    result: CheckResult,
    check_refs: dict[str, int],
    diagnostic_views: dict[int, Diagnostic],
    execution: _CheckExecutionProjection,
) -> _ProjectedCheck:
    check_id = _canonical_check_id(project_name, contract_name, check)
    prerequisite_refs = [
        check_refs[prerequisite]
        for prerequisite in check.prerequisites
        if prerequisite in check_refs
    ]
    return {
        "check_ref": check_refs[check.check_id],
        "check_id": check_id,
        "name": check.name if check_id is not None else None,
        "check_type": check.check_type if check.check_type in _KNOWN_CHECK_TYPES else None,
        "status": result.status.value,
        "severity": result.severity,
        "executed": result.executed,
        "reason_code": result.reason_code.value if result.reason_code is not None else None,
        "prerequisite_refs": prerequisite_refs,
        "blocked_by_refs": _project_blocked_refs(check, result, check_refs),
        "missing_prerequisite_count": len(check.prerequisites) - len(prerequisite_refs),
        "diagnostics": _project_diagnostics(result.diagnostics, diagnostic_views),
        "execution": execution,
        "artifact_refs": [],
        "sink_refs": [],
    }


def _project_blocked_refs(
    check: _PlannedCheck, result: CheckResult, check_refs: dict[str, int]
) -> list[int]:
    # Only observed blockers that belong to the validated prerequisite plan.
    prerequisite_ids = set(check.prerequisites)
    return [
        check_refs[blocker]
        for blocker in result.blocked_by
        if blocker in prerequisite_ids and blocker in check_refs
    ]


def _project_diagnostics(
    diagnostics: tuple[Diagnostic, ...], diagnostic_views: dict[int, Diagnostic]
) -> list[DiagnosticDict]:
    return [diagnostic_views[id(record)].to_dict() for record in _dedupe_diagnostics(diagnostics)]


def _project_check_execution(
    check: _PlannedCheck, facts: _CheckResourceFacts | None, *, attempted: bool | None
) -> _CheckExecutionProjection:
    required = check.required_capabilities
    known = (
        [capability for capability in required if capability in _KNOWN_CAPABILITIES]
        if required is not None
        else None
    )
    native = facts.native if facts is not None else None
    admission = facts.admission if facts is not None else None
    cleanup = facts.cleanup_status if facts is not None else None
    return {
        "adapter_type": "duckdb" if facts is not None and facts.adapter_type == "duckdb" else None,
        "placement": "same_context" if admission is _NativeAdmission.VERIFIED else None,
        "required_capabilities": known,
        "unknown_required_capability_count": (
            len(required) - len(known) if required is not None and known is not None else None
        ),
        "capability_admitted": facts.capability_admitted if facts is not None else None,
        "preliminary_allowed": facts.preliminary_allowed if facts is not None else None,
        "preliminary_reason": (
            facts.preliminary_reason.value
            if facts is not None and facts.preliminary_reason is not None
            else None
        ),
        "admission": admission.value if admission is not None else None,
        "attempted": attempted,
        "native_released": native.native_released if native is not None else None,
        "scratch_release": native.scratch_release if native is not None else None,
        "cleanup_status": (
            cleanup.value if cleanup is not None else "not_started" if attempted is False else None
        ),
        "native_execute_attempts": (
            _observed_count(native.execute_attempts) if native is not None else None
        ),
        "native_fetch_attempts": (
            _observed_count(native.fetch_attempts) if native is not None else None
        ),
        "native_interrupt_requested": (
            _observed_bool(native.native_interrupt_requested) if native is not None else None
        ),
        "native_calls_returned": (
            _observed_bool(native.native_calls_returned) if native is not None else None
        ),
        "native_controls": _project_native_controls(facts),
    }


def _observed_bool(value: bool | None) -> bool | None:
    return value if type(value) is bool else None


# Publication units describe the normalized policy facts, not additional policy.
_FIXED_UNITS: dict[str, _ResourceUnit] = {
    "managed-memory": "bytes",
    "threads": "threads",
    "spill": "bytes",
    "max-database-mib": "bytes",
    "warn-estimated-input-rows": "rows",
}
_SETTING_MODES = {
    "managed-memory": frozenset({_SettingMode.AUTO, _SettingMode.FIXED, _SettingMode.PERCENT}),
    "threads": frozenset({_SettingMode.AUTO, _SettingMode.FIXED}),
    "spill": frozenset({_SettingMode.AUTO, _SettingMode.FIXED, _SettingMode.PERCENT}),
    "max-database-mib": frozenset({_SettingMode.NONE, _SettingMode.FIXED}),
    "warn-estimated-input-rows": frozenset({_SettingMode.NONE, _SettingMode.FIXED}),
    "scratch-directory": frozenset({_SettingMode.AUTO, _SettingMode.PATH}),
}


def _project_policy(
    facts: tuple[_ResourceSettingFact, ...] | None,
) -> list[_PolicySettingProjection] | None:
    if facts is None:
        return None
    settings: list[_PolicySettingProjection] = []
    seen: set[str] = set()
    for fact in facts:
        if (
            fact.setting in seen
            or not isinstance(fact.scope, _SettingScope)
            or not isinstance(fact.mode, _SettingMode)
            or fact.mode not in _SETTING_MODES.get(fact.setting, ())
        ):
            return None
        seen.add(fact.setting)
        unit: _ResourceUnit | None = None
        value: int | None = None
        if fact.mode in {_SettingMode.FIXED, _SettingMode.PERCENT}:
            value = _observed_count(fact.requested_value)
            if value is None or value <= 0:
                return None
            if fact.mode is _SettingMode.PERCENT:
                if value > 100:
                    return None
                unit = "percent"
            else:
                unit = _FIXED_UNITS[fact.setting]
        settings.append(
            {
                "setting": fact.setting,
                "scope": fact.scope.value,
                "mode": fact.mode.value,
                "requested_value": value,
                "unit": unit,
            }
        )
    return settings


def _project_native_control(
    fact: _NativeControlFact, unit: Literal["bytes", "threads"]
) -> _NativeControlProjection | None:
    requested = _observed_count(fact.requested)
    adjusted = _observed_count(fact.adjusted)
    assignment = _observed_count(fact.assignment)
    lower = _observed_count(fact.reported_lower)
    upper = _observed_count(fact.reported_upper)
    if lower is not None and upper is not None and lower > upper:
        lower = upper = None
    if all(value is None for value in (requested, adjusted, assignment, lower, upper)):
        return None
    return {
        "requested": requested,
        "adjusted": adjusted,
        "assignment": assignment,
        "reported_lower": lower,
        "reported_upper": upper,
        "unit": unit,
    }


def _project_native_controls(facts: _CheckResourceFacts | None) -> _NativeControlsProjection | None:
    if facts is None:
        return None
    native = facts.native
    source_policy = _project_policy(facts.source_policy)
    target_policy = _project_policy(facts.target_policy)
    if native is None and source_policy is None and target_policy is None:
        return None
    return {
        "source_policy": source_policy,
        "target_policy": target_policy,
        "memory": _project_native_control(native.memory, "bytes") if native is not None else None,
        "threads": (
            _project_native_control(native.threads, "threads") if native is not None else None
        ),
        "spill": _project_native_control(native.spill, "bytes") if native is not None else None,
        "memory_capacity_known": (
            _observed_bool(native.memory_capacity_known) if native is not None else None
        ),
        "cpu_capacity_known": (
            _observed_bool(native.cpu_capacity_known) if native is not None else None
        ),
        "spill_capacity_known": (
            _observed_bool(native.spill_capacity_known) if native is not None else None
        ),
        "estimate": (
            native.estimate.value
            if native is not None and isinstance(native.estimate, _EstimateAvailability)
            else None
        ),
        "readback_verified": (
            _observed_bool(native.readback_verified) if native is not None else None
        ),
        "physical_enforcement_proven": False,
        "advisory_codes": (
            list(
                dict.fromkeys(
                    code for code in native.advisory_codes if code in _KNOWN_NATIVE_ADVISORIES
                )
            )
            if native is not None
            else None
        ),
    }


def _matches_snapshot_type(
    value: object, annotation: object, records: dict[object, dict[str, object]]
) -> bool:
    """Check the closed snapshot TypedDict shapes; no arbitrary object serialization."""
    if annotation is int:
        return type(value) is int and value >= 0
    if annotation is str or annotation is bool or annotation is type(None):
        return type(value) is annotation
    if annotation is Never:
        return False
    origin = get_origin(annotation)
    arguments = get_args(annotation)
    if origin is Literal:
        return any(type(value) is type(item) and value == item for item in arguments)
    if origin is UnionType or origin is Union:
        return any(_matches_snapshot_type(value, item, records) for item in arguments)
    if origin is list:
        return type(value) is list and all(
            _matches_snapshot_type(item, arguments[0], records) for item in value
        )
    if origin is dict:
        return type(value) is dict and all(
            _matches_snapshot_type(key, arguments[0], records)
            and _matches_snapshot_type(item, arguments[1], records)
            for key, item in value.items()
        )
    if is_typeddict(annotation):
        if annotation not in records:
            records[annotation] = get_type_hints(annotation)
        fields = records[annotation]
        return (
            type(value) is dict
            and value.keys() == fields.keys()
            and all(
                _matches_snapshot_type(value[key], field, records) for key, field in fields.items()
            )
        )
    return False


def _require_snapshot(valid: bool) -> None:
    if not valid:
        # The rejected value itself may contain private execution data.
        raise ValueError("Invalid run result snapshot.")


def _validate_run_envelope(candidate: _PreparedRunEnvelope, *, outcome: _InvocationOutcome) -> None:
    """Validate the prepared v1 candidate at the boundary, not persisted input."""
    _require_snapshot(_matches_snapshot_type(candidate, _PreparedRunEnvelope, {}))
    _validate_invocation_metadata(outcome, candidate["generated_at"])
    invocation = candidate["invocation"]
    _require_snapshot(
        candidate["recon_version"] == __version__
        and candidate["invocation_id"] == outcome.run_id
        and invocation["started_at"] == outcome.started_at
        and invocation["finished_at"] == outcome.finished_at
        and invocation["elapsed_ns"] == outcome.elapsed_ns
        and invocation["stage"] == outcome.stage.value
        and invocation["status"] == outcome.status.value
        and invocation["stop_cause"]
        == (outcome.stop_cause.value if outcome.stop_cause is not None else None)
        and invocation["timeout_seconds"] == outcome.timeout_seconds
        and invocation["exit_category"] == outcome.service_result.exit_category.value
        and invocation["exit_code"] == exit_code_for(outcome.service_result.exit_category)
        and candidate["artifact_refs"]
        == [{"artifact_type": _RUN_RESULTS_TYPE, "path": _RUN_RESULTS_FILENAME}]
        and candidate["execution"] == _project_invocation_execution(outcome.execution_facts)
    )
    _validate_structural_scope(candidate, outcome)


def _validate_structural_scope(candidate: _ScopeProjection, outcome: _InvocationOutcome) -> None:
    _require_snapshot(candidate["project_name"] == _canonical_name(outcome.project_name))
    # Shape checks are not proof of diagnostic provenance. Compare only against
    # the already finalized owner-attested views, never infer safety from codes.
    public_diagnostics = [record.to_dict() for record in outcome.service_result.diagnostics]
    _require_snapshot(candidate["diagnostics"] == public_diagnostics)
    _validate_snapshot_diagnostics(candidate["diagnostics"])
    _validate_snapshot_scope(candidate, outcome)


def _validate_snapshot_diagnostics(records: list[DiagnosticDict]) -> None:
    for record in records:
        _require_snapshot(
            record["severity"] in _DIAGNOSTIC_SEVERITIES
            and bool(record["code"])
            and bool(record["message"].strip())
            and (record["line"] is None or record["line"] > 0)
            and (record["column"] is None or record["column"] > 0)
        )


def _validate_snapshot_scope(
    candidate: _ScopeProjection,
    outcome: _InvocationOutcome,
) -> None:
    scope = candidate["scope"]
    facts = outcome.scope_facts
    plan = outcome.plan
    _require_snapshot(
        scope["kind"] == ("whole_compiled" if plan is not None else "unknown")
        and scope["planned_contract_count"] == facts.planned_contract_count
        and scope["planned_check_count"] == facts.planned_check_count
        and scope["complete"] is facts.complete
    )
    contracts = candidate["contract_results"]
    if contracts is None:
        _require_snapshot(facts.complete is not True)
        empty = plan is None and outcome.run_result is None and facts.planned_check_count == 0
        _require_snapshot(
            scope["finalized_check_count"] == (0 if empty else None)
            and scope["executed_check_count"] == (0 if empty else None)
            and candidate["reconciliation_status"] == (RunStatus.NO_CHECKS.value if empty else None)
            and candidate["summary"]
            == ({status.value: 0 for status in CheckStatus} if empty else None)
        )
        return

    result = outcome.run_result
    if plan is None or result is None or facts.complete is not True:
        raise ValueError("Invalid run result snapshot.")
    _require_snapshot(
        result.run_id == outcome.run_id
        and result.project_name == plan.project_name
        and _matches_plan(plan, result)
        and len(contracts) == len(plan.contracts) == len(result.contract_results)
    )
    check_count = sum(len(contract["check_results"]) for contract in contracts)
    counts: Counter[str] = Counter()
    executed = 0
    check_ref = 0
    resource_facts = {fact.check_id: fact for fact in outcome.resource_facts}
    attempted_ids = set(outcome.attempted_check_ids)
    unobserved_attempt = None if outcome.execution_facts.attempted_check_count is None else False
    check_refs = {
        check.check_id: index
        for index, check in enumerate(
            (check for contract in plan.contracts for check in contract.checks), start=1
        )
    }
    for ordinal, (contract, planned, actual) in enumerate(
        zip(contracts, plan.contracts, result.contract_results, strict=True), start=1
    ):
        contract_id = _canonical_contract_id(candidate["project_name"], planned)
        contract_name = planned.contract_name if contract_id is not None else None
        _require_snapshot(
            contract["contract_ref"] == ordinal
            and contract["contract_id"] == contract_id
            and contract["contract_name"] == contract_name
            and contract["status"] == actual.status.value
            and len(contract["check_results"]) == len(planned.checks) == len(actual.check_results)
            and contract["diagnostics"]
            == _project_diagnostics(actual.diagnostics, outcome.diagnostic_views)
        )
        _validate_snapshot_diagnostics(contract["diagnostics"])
        for check, planned_check, actual_check in zip(
            contract["check_results"], planned.checks, actual.check_results, strict=True
        ):
            check_ref += 1
            expected = _project_check(
                candidate["project_name"],
                contract_name,
                planned_check,
                actual_check,
                check_refs,
                outcome.diagnostic_views,
                _project_check_execution(
                    planned_check,
                    resource_facts.get(planned_check.check_id),
                    attempted=(
                        True if planned_check.check_id in attempted_ids else unobserved_attempt
                    ),
                ),
            )
            _require_snapshot(
                check == expected
                and check["check_ref"] == check_ref
                and check["severity"] in {"error", "warn", "info"}
                and check["executed"] is actual_check.executed
            )
            counts[check["status"]] += 1
            executed += int(check["executed"])
            _validate_snapshot_diagnostics(check["diagnostics"])
            _validate_check_execution(check["execution"])
    _require_snapshot(
        check_ref == check_count == facts.planned_check_count == facts.finalized_check_count
        and scope["finalized_check_count"] == check_count
        and scope["executed_check_count"] == executed == facts.executed_check_count
        and candidate["summary"] == {status.value: counts[status.value] for status in CheckStatus}
        and candidate["reconciliation_status"] == result.status.value
    )


_CHECK_REASONS = frozenset(reason.value for reason in CheckReason)
_ADMISSIONS = frozenset(admission.value for admission in _NativeAdmission)
_CLEANUP_STATUSES = frozenset(status.value for status in _CleanupStatus)
_ESTIMATES = frozenset(estimate.value for estimate in _EstimateAvailability)
_DIAGNOSTIC_SEVERITIES = frozenset(severity.value for severity in DiagnosticSeverity)


def _validate_check_execution(execution: _CheckExecutionProjection) -> None:
    capabilities = execution["required_capabilities"]
    _require_snapshot(
        (capabilities is None or all(name in _KNOWN_CAPABILITIES for name in capabilities))
        and (capabilities is None) == (execution["unknown_required_capability_count"] is None)
        and (
            execution["preliminary_reason"] is None
            or execution["preliminary_reason"] in _CHECK_REASONS
        )
        and (execution["admission"] is None or execution["admission"] in _ADMISSIONS)
        and (
            execution["cleanup_status"] is None or execution["cleanup_status"] in _CLEANUP_STATUSES
        )
        and (
            execution["placement"] is None
            or execution["admission"] == _NativeAdmission.VERIFIED.value
        )
    )
    controls = execution["native_controls"]
    if controls is None:
        return
    for policy in (controls["source_policy"], controls["target_policy"]):
        if policy is not None:
            _validate_snapshot_policy(policy)
    for control, unit in (
        (controls["memory"], "bytes"),
        (controls["threads"], "threads"),
        (controls["spill"], "bytes"),
    ):
        if control is not None:
            lower, upper = control["reported_lower"], control["reported_upper"]
            _require_snapshot(
                control["unit"] == unit
                and (lower is None or upper is None or lower <= upper)
                and any(
                    value is not None
                    for value in (
                        control["requested"],
                        control["adjusted"],
                        control["assignment"],
                        lower,
                        upper,
                    )
                )
            )
    _require_snapshot(
        (controls["estimate"] is None or controls["estimate"] in _ESTIMATES)
        and (
            controls["advisory_codes"] is None
            or all(code in _KNOWN_NATIVE_ADVISORIES for code in controls["advisory_codes"])
        )
    )


def _validate_snapshot_policy(policy: list[_PolicySettingProjection]) -> None:
    seen: set[str] = set()
    for record in policy:
        setting = record["setting"]
        mode = record["mode"]
        value = record["requested_value"]
        _require_snapshot(
            setting not in seen
            and mode in _SETTING_MODES.get(setting, ())
            and record["scope"] in _SETTING_SCOPES
        )
        seen.add(setting)
        if mode == _SettingMode.PERCENT.value:
            _require_snapshot(
                value is not None and 0 < value <= 100 and record["unit"] == "percent"
            )
        elif mode == _SettingMode.FIXED.value:
            _require_snapshot(
                value is not None and value > 0 and record["unit"] == _FIXED_UNITS[setting]
            )
        else:
            _require_snapshot(value is None and record["unit"] is None)


_SETTING_SCOPES = frozenset(scope.value for scope in _SettingScope)
