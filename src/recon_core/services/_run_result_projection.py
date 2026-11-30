"""Private allowlisted run-result projection; never serialize execution models."""

from collections import Counter
from datetime import UTC, datetime
from typing import Final, Literal, Never, TypedDict
from uuid import UUID

from recon_core._run_control import _StopCause
from recon_core._version import __version__
from recon_core.check_engine.models import CheckResult, CheckStatus, RunResult, RunStatus
from recon_core.compiler.ids import (
    build_check_id,
    build_contract_id,
    build_plan_id,
    is_valid_stable_id_part,
)
from recon_core.compiler.models import AdapterCapability, CompiledCheckType
from recon_core.diagnostics.models import Diagnostic, DiagnosticDict
from recon_core.services._run_lifecycle import (
    _CheckResourceFacts,
    _CompiledRunPlan,
    _dedupe_diagnostics,
    _ExecutionFacts,
    _InvocationOutcome,
    _InvocationStatus,
    _NativeAdmission,
    _PlannedCheck,
    _PlannedContract,
    _RunStage,
)
from recon_core.services.results import ExitCategory, exit_code_for

_RUN_RESULTS_TYPE: Final = "run_results"
_RUN_RESULTS_VERSION: Final = 1
_RUN_RESULTS_FILENAME: Final = "run_results.json"

_KNOWN_CHECK_TYPES = frozenset(kind.value for kind in CompiledCheckType)
_KNOWN_CAPABILITIES = frozenset(capability.value for capability in AdapterCapability)


class _PublicScope(TypedDict):
    kind: Literal["whole_compiled", "unknown"]
    planned_contract_count: int | None
    planned_check_count: int | None
    finalized_check_count: int | None
    executed_check_count: int | None
    complete: bool | None
    selection: None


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


class _ProjectedCheck(TypedDict):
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
    artifact_refs: list[Never]
    sink_refs: list[Never]


class _ProjectedContract(TypedDict):
    contract_ref: int
    contract_id: str | None
    contract_name: str | None
    status: str
    check_results: list[_ProjectedCheck]
    diagnostics: list[DiagnosticDict]


class _ScopeProjection(TypedDict):
    project_name: str | None
    scope: _PublicScope
    reconciliation_status: str | None
    summary: dict[str, int] | None
    contract_results: list[_ProjectedContract] | None
    diagnostics: list[DiagnosticDict]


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


class _PreparedRunEnvelope(_ScopeProjection):
    """Private snapshot envelope; per-check evidence remains to be completed."""

    artifact_type: Literal["run_results"]
    artifact_version: Literal[1]
    recon_version: str
    generated_at: str
    invocation_id: str
    invocation: _InvocationProjection
    execution: _InvocationExecutionProjection
    publication: _PublicationProjection
    artifact_refs: list[_RunArtifactReference]
    sink_refs: list[Never]


def _prepare_run_envelope(
    outcome: _InvocationOutcome, *, generated_at: str
) -> _PreparedRunEnvelope:
    """Prepare candidate fields, not proof that a snapshot has been committed."""
    _validate_invocation_metadata(outcome, generated_at)
    reference: _RunArtifactReference = {
        "artifact_type": _RUN_RESULTS_TYPE,
        "path": _RUN_RESULTS_FILENAME,
    }
    return {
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
        **_project_run_scope(outcome),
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
    attempt_coverage_known = outcome.execution_facts.attempted_check_count is not None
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
                                True if check.check_id in attempted_ids
                                else False if attempt_coverage_known else None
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
    # A result cannot introduce new prerequisite edges. Use only observed blockers
    # that refer to an existing prerequisite in the validated invocation plan.
    prerequisite_ids = set(check.prerequisites)
    blocked_by_refs = [
        check_refs[blocker]
        for blocker in result.blocked_by
        if blocker in prerequisite_ids and blocker in check_refs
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
        "blocked_by_refs": blocked_by_refs,
        "missing_prerequisite_count": len(check.prerequisites) - len(prerequisite_refs),
        "diagnostics": _project_diagnostics(result.diagnostics, diagnostic_views),
        "execution": execution,
        "artifact_refs": [],
        "sink_refs": [],
    }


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
    }
