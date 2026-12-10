"""Private project-run orchestration of one owned native session per check."""

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any

from recon_core._run_control import _RunControl, _RunStoppedError
from recon_core.adapters._aggregate_runtime import (
    _AggregateQueryResult,
    _AggregateRuntimePlan,
    _GroupedEvidenceResult,
)
from recon_core.adapters._project_binding import (
    _BindingLease,
    _BoundSessionError,
    _exceeds_authored_footprint,
    _InvalidAggregateResultError,
    _local_file_identity,
    _LocalFileIdentity,
    _new_owned_session,
    _normalize_owned_resource_policy,
    _OwnedSession,
)
from recon_core.adapters.base import BaseAdapter
from recon_core.adapters.lifecycle import ADAPTER_CLOSE_FAILED, ADAPTER_QUERY_FAILED
from recon_core.adapters.models import QueryResult
from recon_core.artifacts import LoadedCompiledCheck, LoadedCompiledContractArtifact
from recon_core.check_engine._bound_protocol import _BoundEvaluation
from recon_core.check_engine.execution_support import (
    adapter_matches_connection,
    error_result,
    not_executable_result,
)
from recon_core.check_engine.models import CheckReason, CheckResult, CheckStatus, _ComparisonFacts
from recon_core.check_engine.result_metadata import _replace_comparison_diagnostics
from recon_core.check_engine.scan_budget import BOUNDED_LOCAL_SCAN_REQUIRED, SCAN_BUDGET_EXCEEDED
from recon_core.config._evidence_policy import _EvidencePolicy
from recon_core.config._local_resource_policy import _LocalResourcePolicy
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import (
    _is_untrusted_run_diagnostic,
    _with_run_projection,
    _with_untrusted_run_projection,
)
from recon_core.evidence._budget import _CheckEvidenceBudget
from recon_core.evidence._models import _KeyEvidenceBatch, _KeyEvidenceRequest
from recon_core.profiles import ConnectionConfig
from recon_core.services._evidence_handoff import _EvidenceHandoff
from recon_core.services._run_lifecycle import (
    _CheckResourceFacts,
    _CleanupStatus,
    _ExecutionLedger,
    _NativeAdmission,
)


class _SessionReader:
    def __init__(self, session: _OwnedSession, lease: _BindingLease) -> None:
        self._session = session
        self._lease = lease

    def execute(self, query: str) -> QueryResult:
        return self._session._read_bound_query(self._lease, self._lease.scope, query)

    def _read_key_count(self, query: str) -> QueryResult:
        return self._session._read_bound_query(
            self._lease, self._lease.scope, query, evidence_proof=True
        )

    def _read_key_evidence(
        self, request: _KeyEvidenceRequest, policy: _EvidencePolicy, budget: _CheckEvidenceBudget
    ) -> _KeyEvidenceBatch | None:
        return self._session._read_bound_key_evidence(
            self._lease, self._lease.scope, request, policy, budget
        )

    def _read_grouped_evidence(
        self,
        operations: tuple[Mapping[str, Any], ...],
        plan: _AggregateRuntimePlan,
        policy: _EvidencePolicy,
        budget: _CheckEvidenceBudget,
    ) -> _GroupedEvidenceResult:
        return self._session._read_bound_grouped_evidence(
            self._lease, self._lease.scope, operations, policy, budget, expected_plan=plan
        )

    def _execute_aggregate_query(
        self, query: str, *, expected_columns: tuple[str, ...]
    ) -> _AggregateQueryResult:
        return self._session._read_bound_aggregate(
            self._lease, self._lease.scope, query, expected_columns=expected_columns
        )


def _scope_refusal(
    check: LoadedCompiledCheck, contract: LoadedCompiledContractArtifact, *, over_cap: bool = False
) -> CheckResult:
    return not_executable_result(
        check,
        contract,
        reason=(
            CheckReason.SCAN_BUDGET_EXCEEDED
            if over_cap
            else CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED
        ),
        diagnostic_code=SCAN_BUDGET_EXCEEDED if over_cap else BOUNDED_LOCAL_SCAN_REQUIRED,
        message=(
            "Check exceeds the configured database footprint limit."
            if over_cap
            else "Check requires a verified local base-table execution scope."
        ),
        hint=(
            "Reduce the database footprint or adjust max-database-mib."
            if over_cap
            else "Verify the local database and supported base-table relations."
        ),
    )


def _safe_error(
    check: LoadedCompiledCheck, contract: LoadedCompiledContractArtifact, code: str, message: str
) -> CheckResult:
    diagnostic = Diagnostic(code=code, severity=DiagnosticSeverity.ERROR, message=message)
    return error_result(
        check,
        contract,
        message=message,
        diagnostics=(_with_run_projection(diagnostic, diagnostic),),
    )


class _ProjectBoundRunner:
    """Run-local cleanup latch; no adapter connection is borrowed or reused."""

    def __init__(
        self,
        project_root: Path,
        connections: Mapping[str, ConnectionConfig],
        identities: Mapping[str, _LocalFileIdentity],
        resource_policies: Mapping[str, _LocalResourcePolicy],
        resource_facts: dict[str, _CheckResourceFacts],
        *,
        control: _RunControl | None = None,
        execution_ledger: _ExecutionLedger | None = None,
        evidence_owner: _EvidenceHandoff | None = None,
        report_facts_enabled: bool = False,
    ) -> None:
        self._root = project_root
        self._connections = deepcopy(dict(connections))
        self._identities = dict(identities)
        self._resource_policies = dict(resource_policies)
        self._resource_facts = resource_facts
        self._control = control
        self._evidence_owner = evidence_owner
        self._report_facts_enabled = report_facts_enabled
        self._execution_ledger = (
            execution_ledger if execution_ledger is not None else _ExecutionLedger()
        )
        self._unreleased: list[tuple[_LocalFileIdentity, _OwnedSession]] = []
        self._session_count = 0

    def run(
        self,
        check: LoadedCompiledCheck,
        contract: LoadedCompiledContractArtifact,
        adapter: BaseAdapter,
        evaluate: _BoundEvaluation,
    ) -> CheckResult:
        facts = self._resource_facts.get(check.id)
        if facts is None:
            facts = _CheckResourceFacts(check.id, None, None, None, None)
        self._resource_facts[check.id] = replace(
            facts, admission=_NativeAdmission.UNVERIFIED, capability_admitted=True
        )
        result = self._run_bound_check(check, contract, adapter, evaluate)
        facts = self._resource_facts[check.id]
        if (
            result.status is CheckStatus.NOT_EXECUTABLE
            and facts.admission is not _NativeAdmission.VERIFIED
        ):
            self._resource_facts[check.id] = replace(facts, admission=_NativeAdmission.REFUSED)
        if (
            self._evidence_owner is not None
            and facts.admission is _NativeAdmission.VERIFIED
            and facts.cleanup_status is _CleanupStatus.COMPLETED
            and result.status is CheckStatus.FAIL
            and result.executed is True
            and (self._control is None or self._control.observe() is None)
        ):
            self._evidence_owner.confirm(check, result)
        comparison = result._comparison_facts
        if (
            self._report_facts_enabled
            and facts.admission is _NativeAdmission.VERIFIED
            and facts.cleanup_status is _CleanupStatus.COMPLETED
            and type(result) is CheckResult
            and result.check_id == check.id
            and result.check_type == check.check_type
            and result.contract_name == check.contract_name
            and result.executed is True
            and result.status in (CheckStatus.PASS, CheckStatus.FAIL)
            and type(comparison) is _ComparisonFacts
        ):
            self._resource_facts[check.id] = replace(
                facts, confirmed_comparison=(result, comparison)
            )
        return result

    def _run_bound_check(
        self,
        check: LoadedCompiledCheck,
        contract: LoadedCompiledContractArtifact,
        adapter: BaseAdapter,
        evaluate: _BoundEvaluation,
    ) -> CheckResult:
        source = self._connections.get(contract.source.connection)
        target = self._connections.get(contract.target.connection)
        if (
            source is None
            or target is None
            or source.type != "duckdb"
            or source.type != target.type
            or source.config != target.config
            or not adapter_matches_connection(adapter, source)
        ):
            return not_executable_result(
                check,
                contract,
                reason=CheckReason.UNSUPPORTED_EXECUTION_PLACEMENT,
                diagnostic_code="RC_ADAPTER_CONNECTION_CONTEXT_UNSUPPORTED",
                message="Check requires one verified adapter connection context.",
                hint="Use matching supported connection configurations.",
            )
        self._resource_facts[check.id] = replace(
            self._resource_facts[check.id], adapter_type="duckdb"
        )
        identity = self._identities.get(check.id)
        if identity is None:
            return _scope_refusal(check, contract)
        if any(
            failed.path == identity.path
            or (failed.device, failed.inode) == (identity.device, identity.inode)
            for failed, _ in self._unreleased
        ):
            return _safe_error(
                check,
                contract,
                "RC_RUNTIME_EXECUTION_CONTEXT_UNAVAILABLE",
                "Execution context unavailable because prior cleanup could not be confirmed.",
            )
        if _local_file_identity(source, self._root) != identity:
            return _safe_error(
                check,
                contract,
                "RC_RUNTIME_BINDING_PROOF_FAILED",
                "Execution binding could not be verified.",
            )
        if contract.source.relation is None or contract.target.relation is None:
            return _scope_refusal(check, contract)
        source_policy = self._resource_policies.get(
            contract.source.connection, _LocalResourcePolicy()
        )
        target_policy = self._resource_policies.get(
            contract.target.connection, _LocalResourcePolicy()
        )
        if source_policy != target_policy:
            try:
                source_policy = _normalize_owned_resource_policy(
                    source.type, self._root, source_policy
                )
                target_policy = _normalize_owned_resource_policy(
                    target.type, self._root, target_policy
                )
            except _BoundSessionError as exc:
                return not_executable_result(
                    check,
                    contract,
                    reason=CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED,
                    diagnostic_code=exc.diagnostic.code,
                    message=exc.diagnostic.message,
                    hint="Inspect the selected resource settings locally.",
                    originating_diagnostic=exc.diagnostic,
                )
        if source_policy != target_policy:
            return not_executable_result(
                check,
                contract,
                reason=CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED,
                diagnostic_code="RC_RUNTIME_RESOURCE_CONTROL_UNAVAILABLE",
                message="Connection aliases require matching execution policies.",
                hint="Align the selected connection execution settings.",
            )
        if _exceeds_authored_footprint(identity, source_policy):
            return _scope_refusal(check, contract, over_cap=True)
        if self._control is not None and (cause := self._control.observe()) is not None:
            diagnostic = cause.diagnostic()
            return not_executable_result(
                check,
                contract,
                reason=CheckReason(cause.value),
                diagnostic_code=diagnostic.code,
                message=diagnostic.message,
                hint=diagnostic.hint or "Start a new invocation when ready.",
                originating_diagnostic=diagnostic,
            )
        self._session_count += 1
        session_number = self._session_count
        session = _new_owned_session(
            source.type, identity, project_root=self._root, resource_policy=source_policy
        )
        binding_verified = False
        attempted = False
        try:
            if self._control is not None:
                session._set_run_control(self._control)
                self._control.checkpoint()
            self._execution_ledger.begin(check.id)
            attempted = True
            session.open()
            if self._control is not None:
                self._control.checkpoint()
            lease = session.bind(
                check_id=check.id,
                operation=check.check_type,
                source=contract.source.relation,
                target=contract.target.relation,
            )
            if self._control is not None:
                self._control.checkpoint()
            if lease is None:
                result = _scope_refusal(check, contract)
            else:
                binding_verified = True
                result = evaluate(
                    lease.scope.source, lease.scope.target, _SessionReader(session, lease)
                )
        except _RunStoppedError as exc:
            diagnostic = exc.cause.diagnostic()
            result = error_result(
                check, contract, message=diagnostic.message, diagnostics=(diagnostic,)
            )
        except _BoundSessionError as exc:
            if exc.diagnostic.code == "RC_RUNTIME_RESOURCE_CONTROL_UNAVAILABLE":
                result = not_executable_result(
                    check,
                    contract,
                    reason=CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED,
                    diagnostic_code=exc.diagnostic.code,
                    message=exc.diagnostic.message,
                    hint="Inspect the selected resource settings locally.",
                    originating_diagnostic=exc.diagnostic,
                )
            else:
                result = error_result(
                    check, contract, message=exc.diagnostic.message, diagnostics=(exc.diagnostic,)
                )
        except _InvalidAggregateResultError:
            result = _safe_error(
                check,
                contract,
                "RC_RUNTIME_AGGREGATE_RESULT_INVALID",
                "Aggregate runtime returned invalid numeric evidence.",
            )
        except Exception:
            result = _safe_error(
                check,
                contract,
                ADAPTER_QUERY_FAILED,
                "Native execution failed before a trustworthy result was produced.",
            )
        finally:
            try:
                cleanup, cleanup_status = self._close_owned_session(session, identity)
                self._resource_facts[check.id] = replace(
                    self._resource_facts[check.id],
                    admission=(
                        _NativeAdmission.VERIFIED
                        if binding_verified
                        else _NativeAdmission.UNVERIFIED
                    ),
                    cleanup_status=cleanup_status,
                )
                self._resource_facts[check.id] = replace(
                    self._resource_facts[check.id], native=session.resource_facts
                )
            finally:
                if attempted:
                    self._execution_ledger.end()

        if self._control is not None and not result.executed:
            cause = self._control.observe()
            if cause is not None:
                diagnostic = cause.diagnostic()
                if not any(d._run_public == diagnostic._run_public for d in result.diagnostics):
                    result = replace(result, diagnostics=result.diagnostics + (diagnostic,))

        # Attribute only owner-proven events. Repeated references must retain
        # identity; an arbitrary reported diagnostic must not gain provenance.
        attributed: dict[int, tuple[Diagnostic, Diagnostic]] = {}

        def attribute(diagnostic: Diagnostic) -> Diagnostic:
            if _is_untrusted_run_diagnostic(diagnostic):
                return diagnostic
            if id(diagnostic) in attributed:
                return attributed[id(diagnostic)][1]
            public = diagnostic._run_public
            if public is None:
                result_diagnostic = _with_untrusted_run_projection(diagnostic)
            else:
                hint = f"Native session #{session_number}: inspect locally."
                if public.hint:
                    hint = f"{hint} {public.hint}"
                result_diagnostic = _with_run_projection(
                    replace(diagnostic, hint=hint), replace(public, hint=hint)
                )
            attributed[id(diagnostic)] = (diagnostic, result_diagnostic)
            return result_diagnostic

        if result.status is CheckStatus.ERROR:
            result = replace(
                result,
                diagnostics=tuple(
                    attribute(diagnostic)
                    if diagnostic.code
                    in {
                        ADAPTER_QUERY_FAILED,
                        "RC_ADAPTER_CONNECTION_FAILED",
                        "RC_RUNTIME_BINDING_PROOF_FAILED",
                    }
                    else diagnostic
                    for diagnostic in result.diagnostics
                ),
            )
        if session.advisories:
            result = _replace_comparison_diagnostics(
                result, result.diagnostics + tuple(attribute(d) for d in session.advisories)
            )
        if not cleanup:
            return result
        cleanup = tuple(attribute(diagnostic) for diagnostic in cleanup)
        primary = result.diagnostics
        if result.status is CheckStatus.FAIL:
            diagnostic = Diagnostic(
                code="RC_RUNTIME_CHECK_FAILURE_BEFORE_CLEANUP",
                severity=DiagnosticSeverity.ERROR,
                message="Check evaluated to a failing outcome before cleanup failed.",
            )
            primary += (attribute(_with_run_projection(diagnostic, diagnostic)),)
        return CheckResult(
            check_id=check.id,
            name=check.name,
            check_type=check.check_type,
            contract_name=check.contract_name,
            status=CheckStatus.ERROR,
            identity=result.identity,
            message="Check failed during read-only execution cleanup.",
            diagnostics=primary + cleanup,
        )

    def _close_owned_session(
        self, session: _OwnedSession, identity: _LocalFileIdentity
    ) -> tuple[tuple[Diagnostic, ...], _CleanupStatus]:
        cleanup: tuple[Diagnostic, ...] = ()
        cleanup_raised = False
        try:
            cleanup = session.close()
            released = session.released
        except Exception:
            # A close/release exception is not proof that native resources were released.
            released = False
            cleanup_raised = True
        cleanup_status = (
            _CleanupStatus.UNCONFIRMED
            if cleanup_raised or (not released and not cleanup)
            else _CleanupStatus.FAILED
            if cleanup
            else _CleanupStatus.COMPLETED
        )
        if not released:
            self._unreleased.append((identity, session))
            if cleanup_raised or not cleanup:
                diagnostic = Diagnostic(
                    code=ADAPTER_CLOSE_FAILED,
                    severity=DiagnosticSeverity.ERROR,
                    message="Native execution cleanup could not be confirmed.",
                )
                cleanup += (_with_run_projection(diagnostic, diagnostic),)
        return cleanup, cleanup_status
