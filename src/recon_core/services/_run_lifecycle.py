"""Private run invocation state and finalized outcome; no output serialization."""

from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path

from recon_core._run_control import _RunControl, _StopCause
from recon_core.adapters._project_binding import _NativeResourceFacts
from recon_core.artifacts import LoadedCompiledChecksArtifact
from recon_core.artifacts._evidence_publication import _EvidenceRootPlan
from recon_core.artifacts._paths import _ObservedArtifactRoot
from recon_core.artifacts.run_result_writer import _ResultDestination
from recon_core.check_engine.models import (
    CheckReason,
    CheckResult,
    CheckStatus,
    RunResult,
    RunStatus,
    _ComparisonFacts,
    aggregate_check_status,
    aggregate_contract_status,
)
from recon_core.config._evidence_policy import _EvidencePolicy
from recon_core.config._local_resource_policy import _ResourceSettingFact
from recon_core.diagnostics import Diagnostic
from recon_core.diagnostics._run_projection import _project_run_diagnostic
from recon_core.evidence._retention import _SealedEvidence
from recon_core.services._evidence_handoff import _EvidenceHandoff
from recon_core.services.results import ExitCategory, ServiceResult


class _RunStage(StrEnum):
    PROJECT_CONFIGURATION = "project_configuration"
    RESULT_PUBLICATION_PREFLIGHT = "result_publication_preflight"
    COMPILED_CHECKS = "compiled_checks"
    COMPILED_CONTRACTS = "compiled_contracts"
    RUNTIME_SETUP = "runtime_setup"
    CHECK_EXECUTION = "check_execution"
    RESULT_PROJECTION = "result_projection"


class _InvocationStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"


class _PlanScope(StrEnum):
    WHOLE_COMPILED = "whole_compiled"


@dataclass(frozen=True, slots=True)
class _PlannedCheck:
    check_id: str
    plan_id: str
    name: str
    check_type: str
    prerequisites: tuple[str, ...]
    required_capabilities: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class _PlannedContract:
    contract_id: str
    contract_name: str
    project_version: str | None
    checks: tuple[_PlannedCheck, ...]


@dataclass(frozen=True, slots=True)
class _CompiledRunPlan:
    """Identity and order of validated loaded artifacts, not another execution graph."""

    project_name: str
    contracts: tuple[_PlannedContract, ...]
    scope: _PlanScope = _PlanScope.WHOLE_COMPILED

    @classmethod
    def from_artifacts(
        cls, project_name: str, artifacts: tuple[LoadedCompiledChecksArtifact, ...]
    ) -> "_CompiledRunPlan":
        return cls(
            project_name=project_name,
            contracts=tuple(
                _PlannedContract(
                    contract_id=artifact.contract_id,
                    contract_name=artifact.contract_name,
                    project_version=artifact.project_version,
                    checks=tuple(
                        _PlannedCheck(
                            check_id=check.id,
                            plan_id=check.plan.id,
                            name=check.name,
                            check_type=check.check_type,
                            prerequisites=check.prerequisites,
                            required_capabilities=check.plan.required_capabilities,
                        )
                        for check in artifact.checks
                    ),
                )
                for artifact in artifacts
            ),
        )


@dataclass(frozen=True, slots=True)
class _RunScopeFacts:
    """Counts of retained result records, not proof of native execution attempts."""

    planned_contract_count: int | None
    planned_check_count: int | None
    finalized_check_count: int
    executed_check_count: int
    complete: bool | None

    @classmethod
    def from_result(
        cls,
        plan: _CompiledRunPlan | None,
        *,
        known_empty: bool,
        run_id: str,
        result: RunResult | None,
    ) -> "_RunScopeFacts":
        contracts = result.contract_results if result is not None else ()
        finalized = sum(len(contract.check_results) for contract in contracts)
        executed = sum(
            check.executed is True for contract in contracts for check in contract.check_results
        )
        if plan is None:
            return cls(
                None,
                0 if known_empty else None,
                finalized,
                executed,
                False if result is not None else None,
            )

        complete = (
            result is not None
            and result.run_id == run_id
            and result.project_name == plan.project_name
            and _matches_plan(plan, result)
        )
        return cls(
            len(plan.contracts),
            sum(len(contract.checks) for contract in plan.contracts),
            finalized,
            executed,
            complete,
        )


def _matches_plan(plan: _CompiledRunPlan, result: RunResult) -> bool:
    if len(plan.contracts) != len(result.contract_results) or not isinstance(
        result.status, RunStatus
    ):
        return False
    seen_check_ids: set[str] = set()
    seen_contract_names: set[str] = set()
    for planned, actual in zip(plan.contracts, result.contract_results, strict=True):
        if (
            planned.contract_name != actual.contract_name
            or planned.contract_name in seen_contract_names
            or not isinstance(actual.status, RunStatus)
            or len(planned.checks) != len(actual.check_results)
        ):
            return False
        seen_contract_names.add(planned.contract_name)
        for expected, check in zip(planned.checks, actual.check_results, strict=True):
            if (
                expected.check_id != check.check_id
                or expected.check_type != check.check_type
                or planned.contract_name != check.contract_name
                or expected.check_id in seen_check_ids
                or not isinstance(check.status, CheckStatus)
                or type(check.executed) is not bool
                or not isinstance(check.severity, str)
                or check.severity not in {"error", "warn", "info"}
                or (
                    check.reason_code is not None and not isinstance(check.reason_code, CheckReason)
                )
            ):
                return False
            seen_check_ids.add(expected.check_id)
        if actual.status is not aggregate_check_status(actual.check_results):
            return False
    return result.status is aggregate_contract_status(result.contract_results)


class _NativeAdmission(StrEnum):
    NOT_REACHED = "not_reached"
    REFUSED = "refused"
    UNVERIFIED = "unverified"
    VERIFIED = "verified"


class _CleanupStatus(StrEnum):
    NOT_STARTED = "not_started"
    COMPLETED = "completed"
    FAILED = "failed"
    UNCONFIRMED = "unconfirmed"


@dataclass(frozen=True, slots=True)
class _CheckResourceFacts:
    check_id: str
    preliminary_allowed: bool | None
    preliminary_reason: CheckReason | None
    source_policy: tuple[_ResourceSettingFact, ...] | None
    target_policy: tuple[_ResourceSettingFact, ...] | None
    admission: _NativeAdmission = _NativeAdmission.NOT_REACHED
    capability_admitted: bool | None = None
    native: _NativeResourceFacts | None = None
    adapter_type: str | None = None
    cleanup_status: _CleanupStatus | None = None
    confirmed_comparison: tuple[CheckResult, _ComparisonFacts] | None = field(
        default=None, repr=False, compare=False
    )


@dataclass(frozen=True, slots=True)
class _ExecutionFacts:
    """Observed native check work, not a measure of physical resource use."""

    attempted_check_count: int | None
    native_execute_attempts: int | None
    native_fetch_attempts: int | None
    peak_active_native_checks: int | None
    actual_scanned_rows: int | None = field(default=None, init=False)
    actual_cpu_ns: int | None = field(default=None, init=False)
    actual_disk_bytes: int | None = field(default=None, init=False)
    actual_transport_bytes: int | None = field(default=None, init=False)
    actual_cost: int | None = field(default=None, init=False)


@dataclass(slots=True)
class _ExecutionLedger:
    """Invocation-local observation at the owned native check boundary."""

    attempted_check_ids: list[str] = field(default_factory=list, repr=False)
    active: int = 0
    peak: int = 0
    known: bool = True

    def begin(self, check_id: str) -> None:
        self.attempted_check_ids.append(check_id)
        self.active += 1
        self.peak = max(self.peak, self.active)

    def end(self) -> None:
        self.active -= 1

    def snapshot(self, facts: tuple[_CheckResourceFacts, ...]) -> _ExecutionFacts:
        if not self.known:
            return _ExecutionFacts(None, None, None, None)
        attempted_ids = set(self.attempted_check_ids)
        attempted_count = len(attempted_ids)
        native_by_check = {fact.check_id: fact.native for fact in facts}
        # Each attempted check must have exactly one corresponding native record.
        # A missing record or repeated attempt cannot be treated as observed zero.
        if len(native_by_check) != len(facts) or attempted_count != len(self.attempted_check_ids):
            return _ExecutionFacts(attempted_count, None, None, self.peak)
        native_records: list[_NativeResourceFacts] = []
        for check_id in self.attempted_check_ids:
            native = native_by_check.get(check_id)
            if native is None:
                return _ExecutionFacts(attempted_count, None, None, self.peak)
            native_records.append(native)
        return _ExecutionFacts(
            attempted_count,
            _sum_observed_counts(tuple(native.execute_attempts for native in native_records)),
            _sum_observed_counts(tuple(native.fetch_attempts for native in native_records)),
            self.peak,
        )


def _sum_observed_counts(counts: tuple[int, ...]) -> int | None:
    if any(type(count) is not int or count < 0 for count in counts):
        return None
    return sum(counts)


@dataclass(frozen=True, slots=True)
class _InvocationOutcome:
    run_id: str
    project_name: str | None
    started_at: str
    finished_at: str
    elapsed_ns: int
    stage: _RunStage
    status: _InvocationStatus
    service_result: ServiceResult
    plan: _CompiledRunPlan | None = field(repr=False)
    run_result: RunResult | None = field(repr=False)
    resource_facts: tuple[_CheckResourceFacts, ...] = field(repr=False)
    scope_facts: _RunScopeFacts
    execution_facts: _ExecutionFacts
    diagnostic_views: dict[int, Diagnostic] = field(repr=False)
    attempted_check_ids: tuple[str, ...] = field(default=(), repr=False)
    stop_cause: _StopCause | None = None
    timeout_seconds: int | None = None
    result_destination: _ResultDestination | None = field(default=None, repr=False)
    evidence: _SealedEvidence | None = field(default=None, repr=False)
    evidence_policy: _EvidencePolicy | None = field(default=None, repr=False)
    configured_report_root: Path | None = field(default=None, repr=False)
    evidence_roots: _EvidenceRootPlan | None = field(default=None, repr=False)
    project_root_observation: _ObservedArtifactRoot | None = field(default=None, repr=False)


@dataclass(slots=True)
class _RunInvocation:
    run_id: str
    started_at: str
    started_ns: int
    project_name: str | None = None
    stage: _RunStage = _RunStage.PROJECT_CONFIGURATION
    plan: _CompiledRunPlan | None = field(default=None, repr=False)
    resource_facts: dict[str, _CheckResourceFacts] = field(default_factory=dict, repr=False)
    known_empty_scope: bool = False
    scope_facts: _RunScopeFacts | None = None
    control: _RunControl | None = field(default=None, repr=False)
    timeout_seconds: int | None = None
    execution_ledger: _ExecutionLedger = field(default_factory=_ExecutionLedger, repr=False)
    publication_required: bool = False
    result_destination: _ResultDestination | None = field(default=None, repr=False)
    evidence_policy: _EvidencePolicy | None = field(default=None, repr=False)
    configured_report_root: Path | None = field(default=None, repr=False)
    evidence_roots: _EvidenceRootPlan | None = field(default=None, repr=False)
    project_root_observation: _ObservedArtifactRoot | None = field(default=None, repr=False)
    evidence_owner: _EvidenceHandoff | None = field(default=None, repr=False)

    def observe_stop(self) -> _StopCause | None:
        return self.control.observe() if self.control is not None else None

    def inspect_scope(self, result: RunResult | None) -> _RunScopeFacts:
        self.scope_facts = _RunScopeFacts.from_result(
            self.plan, known_empty=self.known_empty_scope, run_id=self.run_id, result=result
        )
        return self.scope_facts

    def finish(
        self,
        *,
        finished_at: str,
        finished_ns: int,
        service_result: ServiceResult,
        run_result: RunResult | None,
        stop_cause: _StopCause | None = None,
    ) -> _InvocationOutcome:
        if run_result is not None:
            assert self.project_name is not None
            run_result = replace(
                run_result,
                started_at=self.started_at,
                finished_at=finished_at,
            )
        # A trustworthy reconciliation mismatch is a completed invocation,
        # not an invocation failure. Command mapping remains with RunService.
        status = (
            _InvocationStatus.COMPLETED
            if run_result is not None
            and service_result.exit_category in {ExitCategory.SUCCESS, ExitCategory.CHECK_FAILURE}
            else _InvocationStatus.FAILED
        )
        resource_facts = tuple(self.resource_facts.values())
        scope_facts = self.scope_facts or self.inspect_scope(run_result)
        # Project each originating event once in service order. Nested records
        # share the same safe view, including its invocation-local ordinal.
        events = service_result.diagnostics
        if scope_facts.complete is True and run_result is not None:
            events = _dedupe_diagnostics(events + _collect_run_diagnostics(run_result))
        diagnostic_views = {
            id(record): _project_run_diagnostic(record, ordinal=ordinal)
            for ordinal, record in enumerate(events, start=1)
        }
        service_result = replace(
            service_result,
            diagnostics=tuple(
                diagnostic_views[id(record)] for record in service_result.diagnostics
            ),
        )
        evidence = (
            self.evidence_owner.seal(run_result, complete=scope_facts.complete is True)
            if self.evidence_owner is not None
            else None
        )
        return _InvocationOutcome(
            run_id=self.run_id,
            project_name=self.project_name,
            started_at=self.started_at,
            finished_at=finished_at,
            elapsed_ns=finished_ns - self.started_ns,
            stage=self.stage,
            status=status,
            service_result=service_result,
            plan=self.plan,
            run_result=run_result,
            resource_facts=resource_facts,
            execution_facts=self.execution_ledger.snapshot(resource_facts),
            scope_facts=scope_facts,
            diagnostic_views=diagnostic_views,
            attempted_check_ids=tuple(self.execution_ledger.attempted_check_ids),
            stop_cause=stop_cause,
            timeout_seconds=self.timeout_seconds,
            result_destination=self.result_destination,
            evidence=evidence,
            evidence_policy=self.evidence_policy,
            configured_report_root=self.configured_report_root,
            evidence_roots=self.evidence_roots,
            project_root_observation=self.project_root_observation,
        )


def _dedupe_diagnostics(diagnostics: tuple[Diagnostic, ...]) -> tuple[Diagnostic, ...]:
    # Repeated references may occur at multiple result levels. Equal records
    # from distinct events must not be collapsed, even when unverified.
    return tuple({id(diagnostic): diagnostic for diagnostic in diagnostics}.values())


def _collect_run_diagnostics(run_result: RunResult) -> tuple[Diagnostic, ...]:
    diagnostics = list(run_result.diagnostics)
    for contract in run_result.contract_results:
        diagnostics.extend(contract.diagnostics)
        for check in contract.check_results:
            diagnostics.extend(check.diagnostics)
    return _dedupe_diagnostics(tuple(diagnostics))
