"""Execution helpers for relation-backed grain-key safety checks."""

from collections.abc import Callable, Mapping
from contextlib import suppress
from typing import Final

from recon_core.adapters import (
    ADAPTER_OPERATION_RENDER_FAILED,
    ADAPTER_QUERY_ENDPOINT_UNSUPPORTED,
    ADAPTER_RENDERED_SQL_EMPTY,
    BaseAdapter,
    ConnectionConfig,
    QueryResult,
    Relation,
    SqlRenderer,
)
from recon_core.adapters._key_runtime import _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE, _key_count_sql
from recon_core.artifacts import LoadedCompiledCheck, LoadedCompiledContractArtifact
from recon_core.check_engine._bound_protocol import _BoundRunner, _KeyEvidenceReader
from recon_core.check_engine._evidence import (
    _authorized_total,
    _authorized_value,
    _EvidenceCapture,
    _has_value,
    _validate_key_values,
)
from recon_core.check_engine.dispatch import (
    UNSUPPORTED_CHECK_TYPE,
    UNSUPPORTED_EXECUTION_PLACEMENT,
    UNSUPPORTED_MATERIALIZATION_POLICY,
    UNSUPPORTED_TYPED_OPERATION,
)
from recon_core.check_engine.execution_support import (
    ADAPTER_CONNECTION_CONTEXT_UNSUPPORTED,
    _runtime_check_diagnostic,
    adapter_exception_diagnostic,
    error_result,
    exception_hint,
    has_materialization_policy,
    has_reserved_value,
    missing_sql_renderer_result,
    not_executable_result,
    relation_from_name,
    safe_string_attribute,
    same_connection_context,
    strict_int,
)
from recon_core.check_engine.models import CheckReason, CheckResult, CheckStatus
from recon_core.check_engine.result_metadata import _attest_comparison, identity_label
from recon_core.check_engine.scan_budget import ScanBudgetDecision
from recon_core.config._evidence_policy import _EvidenceClass, _EvidencePolicy
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import _with_run_projection
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._models import (
    _EvidenceCoverage,
    _FailureDetail,
    _InvalidFailureEvidenceError,
    _KeyCandidate,
    _KeyEvidenceBatch,
    _KeyEvidenceRequest,
    _KeyUnit,
)

KEY_SAFETY_RESULT_INVALID: Final = "RC_RUNTIME_KEY_SAFETY_RESULT_INVALID"
NULL_GRAIN_KEYS: Final = "RC_RUNTIME_NULL_GRAIN_KEYS"
DUPLICATE_GRAIN_KEYS: Final = "RC_RUNTIME_DUPLICATE_GRAIN_KEYS"
MISSING_KEYS: Final = "RC_RUNTIME_MISSING_KEYS"
EXTRA_KEYS: Final = "RC_RUNTIME_EXTRA_KEYS"

_FAILURE_DIAGNOSTIC_BY_CHECK_TYPE: Final[dict[str, tuple[str, str]]] = {
    "null_source_keys": (NULL_GRAIN_KEYS, "Null grain-key check failed."),
    "null_target_keys": (NULL_GRAIN_KEYS, "Null grain-key check failed."),
    "duplicate_source_keys": (DUPLICATE_GRAIN_KEYS, "Duplicate grain-key check failed."),
    "duplicate_target_keys": (DUPLICATE_GRAIN_KEYS, "Duplicate grain-key check failed."),
    "missing_keys": (MISSING_KEYS, "Missing key-coverage check failed."),
    "extra_keys": (EXTRA_KEYS, "Extra key-coverage check failed."),
}


def execute_key_safety_check(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    *,
    scan_budget_decision: ScanBudgetDecision,
    renderer: SqlRenderer | None = None,
    connections_by_name: Mapping[str, ConnectionConfig] | None = None,
) -> CheckResult:
    """Execute one loaded grain-key safety check through a bounded count query."""
    return _execute_key_safety_check(
        check,
        contract,
        adapter,
        scan_budget_decision=scan_budget_decision,
        renderer=renderer,
        connections_by_name=connections_by_name,
    )


def _execute_key_safety_check(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    *,
    scan_budget_decision: ScanBudgetDecision,
    renderer: SqlRenderer | None = None,
    connections_by_name: Mapping[str, ConnectionConfig] | None = None,
    bound_runner: _BoundRunner | None = None,
    evidence: _EvidenceCapture | None = None,
) -> CheckResult:
    """Execute one loaded grain-key safety check through a bounded count query."""
    if check.check_type not in _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE:
        return not_executable_result(
            check,
            contract,
            reason=CheckReason.UNSUPPORTED_CHECK_TYPE,
            diagnostic_code=UNSUPPORTED_CHECK_TYPE,
            message="Only grain-key safety checks are executable in this runtime boundary.",
            hint="Run a later execution phase after its gate and implementation are complete.",
        )

    metadata_blocker = _reserved_metadata_blocker(check)
    if metadata_blocker is not None:
        return not_executable_result(
            check,
            contract,
            reason=metadata_blocker.reason,
            diagnostic_code=metadata_blocker.diagnostic_code,
            message=metadata_blocker.message,
            hint="Remove unsupported runtime placement or materialization metadata.",
        )

    if not is_supported_key_safety_plan_shape(check.check_type, check.plan.operations):
        return _unsupported_plan_shape_not_executable_result(check, contract)

    if not key_safety_identity_matches_contract(check, contract):
        return _identity_mismatch_not_executable_result(check, contract)

    if contract.source.query is not None or contract.target.query is not None:
        return _query_endpoint_not_executable_result(check, contract)

    context_blocker = _context_blocker(
        check,
        contract,
        adapter,
        connections_by_name=connections_by_name,
    )
    if context_blocker is not None:
        return context_blocker

    source_relation, target_relation, relation_error = _key_safety_relation_endpoints(
        check,
        contract,
    )
    if relation_error is not None:
        return relation_error
    assert source_relation is not None
    assert target_relation is not None

    if not scan_budget_decision.allowed:
        return _scan_budget_not_executable_result(check, contract, scan_budget_decision)

    renderer_blocker = _renderer_blocker(check, contract, adapter, renderer)
    if renderer_blocker is not None:
        return renderer_blocker
    assert renderer is not None

    if bound_runner is not None:
        return bound_runner.run(
            check,
            contract,
            adapter,
            lambda source, target, reader: _evaluate_key_safety(
                check,
                contract,
                adapter,
                scan_budget_decision=scan_budget_decision,
                renderer=renderer,
                source_relation=source,
                target_relation=target,
                read=reader.execute,
                bound=True,
                evidence=evidence,
                evidence_reader=(
                    reader
                    if evidence is not None
                    and evidence.enabled_for(check)
                    and isinstance(reader, _KeyEvidenceReader)
                    else None
                ),
            ),
        )
    return _evaluate_key_safety(
        check,
        contract,
        adapter,
        scan_budget_decision=scan_budget_decision,
        renderer=renderer,
        source_relation=source_relation,
        target_relation=target_relation,
        read=adapter.execute,
    )


def _evaluate_key_safety(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    *,
    scan_budget_decision: ScanBudgetDecision,
    renderer: SqlRenderer,
    source_relation: Relation,
    target_relation: Relation,
    read: Callable[[str], QueryResult],
    bound: bool = False,
    evidence: _EvidenceCapture | None = None,
    evidence_reader: _KeyEvidenceReader | None = None,
) -> CheckResult:
    operation = check.plan.operations[0]
    rendered_query = _render_key_safety_count_query(
        check,
        contract,
        operation=operation,
        renderer=renderer,
        source_relation=source_relation,
        target_relation=target_relation,
    )
    if isinstance(rendered_query, CheckResult):
        return rendered_query

    budget = None
    if bound and evidence is not None and evidence_reader is not None:
        classes: tuple[_EvidenceClass, ...] = (_EvidenceClass.KEYS,)
        if operation["type"] == "duplicate_key":
            classes += (_EvidenceClass.COUNTS,)
        budget = evidence.acquisition_budget(check, *classes)
    try:
        if budget is not None and evidence_reader is not None:
            query_result = evidence_reader._read_key_count(rendered_query)
        else:
            query_result = read(rendered_query)
    except Exception as exc:
        if bound:
            raise
        diagnostic = adapter_exception_diagnostic(
            exc,
            connection=adapter.connection,
            contract=contract,
        )
        return error_result(
            check,
            contract,
            message="Key-safety execution failed before a trustworthy result was produced.",
            diagnostics=(diagnostic,),
        )

    parsed_result = _parse_key_safety_count_result(query_result)
    if isinstance(parsed_result, Diagnostic):
        return error_result(
            check,
            contract,
            message="Key-safety execution returned an invalid result shape.",
            diagnostics=(parsed_result,),
        )

    status = CheckStatus.PASS if parsed_result == 0 else CheckStatus.FAIL
    message = (
        "Key-safety check passed." if status is CheckStatus.PASS else "Key-safety check failed."
    )
    diagnostics = check.diagnostics + contract.diagnostics
    if status is CheckStatus.FAIL:
        diagnostics = diagnostics + (_failure_diagnostic(check),)
        if bound and evidence is not None and evidence.enabled_for(check):
            detail = _key_failure_detail(check, evidence.policy, total=parsed_result)
            if budget is not None and evidence_reader is not None:
                identity = operation["identity"]
                assert isinstance(identity, Mapping)
                keys = identity["keys"]
                assert isinstance(keys, list)
                batch = evidence_reader._read_key_evidence(
                    _KeyEvidenceRequest(check.id, tuple(keys), parsed_result),
                    evidence.policy,
                    budget,
                )
                if type(batch) is _KeyEvidenceBatch:
                    # The original count is still authoritative; native errors
                    # and stopped leases are deliberately not caught here.
                    with suppress(_InvalidFailureEvidenceError):
                        detail = _key_failure_detail(
                            check,
                            evidence.policy,
                            total=parsed_result,
                            candidates=batch.candidates,
                            cap=batch.cap,
                        )
            evidence.record(check, detail)
    diagnostics = diagnostics + scan_budget_decision.diagnostics

    result = CheckResult(
        check_id=check.id,
        name=check.name,
        check_type=check.check_type,
        contract_name=check.contract_name,
        status=status,
        executed=True,
        identity=identity_label(check),
        message=message,
        failure_count=parsed_result,
        diagnostics=diagnostics,
    )
    return _attest_comparison(result) if bound and parsed_result >= 0 else result


def is_supported_key_safety_plan_shape(
    check_type: str,
    operations: tuple[dict[str, object], ...],
) -> bool:
    """Return whether operations match a supported grain-key safety plan shape."""
    expected_operation = _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE.get(check_type)
    if expected_operation is None or len(operations) != 1:
        return False
    return _operation_matches_key_safety_shape(operations[0], expected_operation)


def is_key_safety_check_type(check_type: str) -> bool:
    """Return whether a check type belongs to the grain-key safety family."""
    return check_type in _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE


def key_safety_query_endpoint_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult:
    """Return the key-safety query-endpoint blocker without requiring an adapter."""
    return _query_endpoint_not_executable_result(check, contract)


def key_safety_relation_endpoint_error_result_if_needed(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult | None:
    """Return malformed relation-endpoint errors without requiring an adapter."""
    _, _, relation_error = _key_safety_relation_endpoints(check, contract)
    return relation_error


def key_safety_identity_matches_contract(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> bool:
    """Return whether one key-safety operation uses the compiled grain identity."""
    if not is_key_safety_check_type(check.check_type) or len(check.plan.operations) != 1:
        return False
    return _operation_identity_matches_contract(check.plan.operations[0], contract)


def key_safety_identity_mismatch_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult:
    """Return the key-safety identity mismatch blocker without requiring an adapter."""
    return _identity_mismatch_not_executable_result(check, contract)


def key_safety_unsupported_plan_shape_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult:
    """Return the key-safety typed-plan shape blocker without requiring an adapter."""
    return _unsupported_plan_shape_not_executable_result(check, contract)


def key_safety_connection_context_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult:
    """Return the key-safety connection-context blocker without requiring an adapter."""
    return _connection_context_not_executable_result(check, contract)


def key_safety_scan_budget_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    decision: ScanBudgetDecision,
) -> CheckResult:
    """Return the key-safety scan-budget blocker without requiring an adapter."""
    return _scan_budget_not_executable_result(check, contract, decision)


class _ReservedMetadataBlocker:
    def __init__(
        self,
        *,
        reason: CheckReason,
        diagnostic_code: str,
        message: str,
    ) -> None:
        self.reason = reason
        self.diagnostic_code = diagnostic_code
        self.message = message


def _reserved_metadata_blocker(check: LoadedCompiledCheck) -> _ReservedMetadataBlocker | None:
    for operation in check.plan.operations:
        if any(
            has_reserved_value(operation.get(key))
            for key in ("execution_placement", "comparison_location")
        ):
            return _ReservedMetadataBlocker(
                reason=CheckReason.UNSUPPORTED_EXECUTION_PLACEMENT,
                diagnostic_code=UNSUPPORTED_EXECUTION_PLACEMENT,
                message="Key-safety execution placement metadata is not supported.",
            )
        materialization_policy = operation.get("materialization_policy")
        if has_materialization_policy(materialization_policy):
            return _ReservedMetadataBlocker(
                reason=CheckReason.UNSUPPORTED_MATERIALIZATION_POLICY,
                diagnostic_code=UNSUPPORTED_MATERIALIZATION_POLICY,
                message="Key-safety execution materialization policy is not supported.",
            )
    return None


def _operation_matches_key_safety_shape(
    operation: Mapping[str, object],
    expected_operation: Mapping[str, str],
) -> bool:
    for key, expected_value in expected_operation.items():
        if operation.get(key) != expected_value:
            return False
    identity = operation.get("identity")
    if not _has_identity_keys(identity):
        return False
    if any(
        has_reserved_value(operation.get(key))
        for key in ("execution_placement", "comparison_location")
    ):
        return False
    if has_materialization_policy(operation.get("materialization_policy")):
        return False

    allowed_fields = set(expected_operation) | {
        "identity",
        "execution_placement",
        "comparison_location",
        "materialization_policy",
    }
    return set(operation).issubset(allowed_fields)


def _has_identity_keys(identity: object) -> bool:
    if not isinstance(identity, Mapping):
        return False
    if identity.get("kind") != "grain":
        return False
    keys = identity.get("keys")
    if not isinstance(keys, list) or not keys:
        return False
    return all(isinstance(key, str) and key for key in keys)


def _operation_identity_matches_contract(
    operation: Mapping[str, object],
    contract: LoadedCompiledContractArtifact,
) -> bool:
    identity = operation.get("identity")
    if not isinstance(identity, Mapping) or identity.get("kind") != "grain":
        return False
    keys = identity.get("keys")
    if not isinstance(keys, list) or not keys:
        return False
    return all(isinstance(key, str) and key for key in keys) and tuple(keys) == contract.grain_keys


def _identity_mismatch_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult:
    return not_executable_result(
        check,
        contract,
        reason=CheckReason.UNSUPPORTED_TYPED_OPERATION,
        diagnostic_code=UNSUPPORTED_TYPED_OPERATION,
        message=(
            "Key-safety typed operation identity must match the compiled contract grain identity."
        ),
        hint="Recompile the contract so key-safety checks use the contract grain keys.",
    )


def _unsupported_plan_shape_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult:
    return not_executable_result(
        check,
        contract,
        reason=CheckReason.UNSUPPORTED_TYPED_OPERATION,
        diagnostic_code=UNSUPPORTED_TYPED_OPERATION,
        message="Key-safety execution requires one supported key-safety typed operation.",
        hint="Compile a key-safety check plan with the supported typed operation shape.",
    )


def _query_endpoint_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult:
    return not_executable_result(
        check,
        contract,
        reason=CheckReason.UNSUPPORTED_EXECUTION_PLACEMENT,
        diagnostic_code=ADAPTER_QUERY_ENDPOINT_UNSUPPORTED,
        message="Key-safety execution supports relation endpoints only.",
        hint="Use relation endpoints for key-safety execution.",
    )


def _key_safety_relation_endpoints(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> tuple[Relation | None, Relation | None, CheckResult | None]:
    source_relation, source_diagnostic = relation_from_name(
        contract.source.relation,
        side="source",
        contract_name=contract.contract_name,
    )
    target_relation, target_diagnostic = relation_from_name(
        contract.target.relation,
        side="target",
        contract_name=contract.contract_name,
    )
    relation_diagnostics = tuple(
        diagnostic
        for diagnostic in (source_diagnostic, target_diagnostic)
        if diagnostic is not None
    )
    if relation_diagnostics:
        return (
            None,
            None,
            error_result(
                check,
                contract,
                message="Key-safety execution could not resolve relation endpoints.",
                diagnostics=relation_diagnostics,
            ),
        )
    return source_relation, target_relation, None


def _context_blocker(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    *,
    connections_by_name: Mapping[str, ConnectionConfig] | None = None,
) -> CheckResult | None:
    if contract.source.connection == contract.target.connection:
        if adapter.connection.name != contract.source.connection:
            return _connection_context_not_executable_result(check, contract)
        return None

    if connections_by_name is None:
        return _connection_context_not_executable_result(check, contract)

    source_connection = connections_by_name.get(contract.source.connection)
    target_connection = connections_by_name.get(contract.target.connection)
    if source_connection is None or target_connection is None:
        return _connection_context_not_executable_result(check, contract)
    if not same_connection_context(source_connection, target_connection):
        return _connection_context_not_executable_result(check, contract)
    if not same_connection_context(adapter.connection, source_connection):
        return _connection_context_not_executable_result(check, contract)
    return None


def _connection_context_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
) -> CheckResult:
    return not_executable_result(
        check,
        contract,
        reason=CheckReason.UNSUPPORTED_EXECUTION_PLACEMENT,
        diagnostic_code=ADAPTER_CONNECTION_CONTEXT_UNSUPPORTED,
        message="Key-safety execution requires one adapter connection context.",
        hint="Run this check only when source and target resolve to the same adapter context.",
    )


def _scan_budget_not_executable_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    decision: ScanBudgetDecision,
) -> CheckResult:
    reason = decision.reason or CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED
    return CheckResult(
        check_id=check.id,
        name=check.name,
        check_type=check.check_type,
        contract_name=check.contract_name,
        status=CheckStatus.NOT_EXECUTABLE,
        executed=False,
        reason_code=reason,
        identity=identity_label(check),
        message=decision.message,
        diagnostics=check.diagnostics + contract.diagnostics + decision.diagnostics,
    )


def _renderer_blocker(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    renderer: SqlRenderer | None,
) -> CheckResult | None:
    adapter_type = safe_string_attribute(adapter, "adapter_type")
    if renderer is None:
        if adapter_type == "duckdb":
            return missing_sql_renderer_result(
                check,
                contract,
                execution_label="Key-safety",
            )
        return not_executable_result(
            check,
            contract,
            reason=CheckReason.UNSUPPORTED_EXECUTION_PLACEMENT,
            diagnostic_code=UNSUPPORTED_EXECUTION_PLACEMENT,
            message="Key-safety execution currently supports DuckDB adapter execution only.",
            hint="Use a DuckDB adapter and DuckDB SQL renderer for this execution phase.",
        )

    renderer_adapter_type = safe_string_attribute(renderer, "adapter_type")
    if adapter_type == "duckdb" and renderer_adapter_type == "duckdb":
        return None
    return not_executable_result(
        check,
        contract,
        reason=CheckReason.UNSUPPORTED_EXECUTION_PLACEMENT,
        diagnostic_code=UNSUPPORTED_EXECUTION_PLACEMENT,
        message="Key-safety execution currently supports DuckDB adapter execution only.",
        hint="Use a DuckDB adapter and DuckDB SQL renderer for this execution phase.",
    )


def _render_key_safety_count_query(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    *,
    operation: Mapping[str, object],
    renderer: SqlRenderer,
    source_relation: Relation,
    target_relation: Relation,
) -> str | CheckResult:
    try:
        rendered_step = renderer.render_operation(
            operation,
            source_relation=source_relation,
            target_relation=target_relation,
        )
    except Exception as exc:
        return error_result(
            check,
            contract,
            message="Key-safety execution could not render a SQL query.",
            diagnostics=(
                _runtime_check_diagnostic(
                    Diagnostic(
                        code=ADAPTER_OPERATION_RENDER_FAILED,
                        severity=DiagnosticSeverity.ERROR,
                        message="Adapter SQL rendering failed for key-safety execution.",
                        resource_type="compiled_check",
                        resource_name=f"{check.contract_name}.{check.name}",
                        hint=exception_hint("Renderer", exc),
                    ),
                    public_hint="Inspect the selected SQL renderer and compiled plan locally.",
                ),
            ),
        )

    expected_operation_type = operation.get("type")
    if rendered_step.operation_type != expected_operation_type:
        return error_result(
            check,
            contract,
            message="Key-safety execution did not receive a key-safety SQL step.",
            diagnostics=(
                _runtime_check_diagnostic(
                    Diagnostic(
                        code=ADAPTER_OPERATION_RENDER_FAILED,
                        severity=DiagnosticSeverity.ERROR,
                        message="Adapter SQL rendering returned an invalid key-safety plan.",
                        resource_type="compiled_check",
                        resource_name=f"{check.contract_name}.{check.name}",
                        hint="The rendered key-safety step must match the typed operation.",
                    ),
                ),
            ),
        )
    rendered_sql = rendered_step.sql.strip()
    if rendered_sql == "":
        return error_result(
            check,
            contract,
            message="Key-safety execution did not receive a SQL query.",
            diagnostics=(
                _runtime_check_diagnostic(
                    Diagnostic(
                        code=ADAPTER_RENDERED_SQL_EMPTY,
                        severity=DiagnosticSeverity.ERROR,
                        message=(
                            "Adapter SQL rendering returned empty SQL for key-safety execution."
                        ),
                        resource_type="compiled_check",
                        resource_name=f"{check.contract_name}.{check.name}",
                        hint="The rendered key-safety step must include SQL.",
                    ),
                ),
            ),
        )

    return _key_count_sql(rendered_sql)


def _key_failure_detail(
    check: LoadedCompiledCheck,
    policy: _EvidencePolicy,
    *,
    total: int,
    candidates: tuple[_KeyCandidate, ...] | None = None,
    cap: int = 0,
) -> _FailureDetail:
    """Project exact failure units, never infer identities from a count alone.

    Candidates belong to the same verified failure relation as the count.
    Native plan/lease and candidate completeness proof belong to acquisition.
    """
    if (
        type(total) is not int
        or total < 1
        or not is_supported_key_safety_plan_shape(check.check_type, check.plan.operations)
    ):
        raise _InvalidFailureEvidenceError("Invalid key failure-unit facts.")
    authorized_total = _authorized_total(total, policy)
    if candidates is None:
        return _FailureDetail(authorized_total, (), _EvidenceCoverage.UNKNOWN)

    if (
        type(cap) is not int
        or not 0 < cap <= min(policy.limits.rows_per_check, policy.limits.rows_per_run)
        or type(candidates) is not tuple
        or len(candidates) != min(total, cap)
    ):
        raise _InvalidFailureEvidenceError("Invalid key failure-unit envelope.")

    operation = check.plan.operations[0]
    identity = operation["identity"]
    assert isinstance(identity, Mapping)
    keys = identity["keys"]
    assert isinstance(keys, list)
    is_null = operation["type"] == "null_key"
    duplicate = operation["type"] == "duplicate_key"
    units: list[_KeyUnit] = []
    for candidate in candidates:
        if type(candidate) is not _KeyCandidate:
            raise _InvalidFailureEvidenceError("Invalid key failure-unit record.")
        _validate_key_values(candidate.keys, arity=len(keys))
        has_null = any(value is None for value in candidate.keys)
        null_unknown = any(
            type(value) is _OmittedValue and value is not _OmittedValue.WIDTH
            for value in candidate.keys
        )
        if (is_null and not (has_null or null_unknown)) or (not is_null and has_null):
            raise _InvalidFailureEvidenceError("Invalid key failure-unit identity.")
        if duplicate:
            count = candidate.occurrences
            if not (
                (type(count) is int and count >= 2)
                or (count is _OmittedValue.POLICY and not policy.permits(_EvidenceClass.COUNTS))
            ):
                raise _InvalidFailureEvidenceError("Invalid duplicate occurrence count.")
            occurrences = _authorized_value(count, policy, _EvidenceClass.COUNTS)
        else:
            if candidate.occurrences is not None:
                raise _InvalidFailureEvidenceError("Unexpected key occurrence count.")
            occurrences = None
        projected = tuple(
            _authorized_value(value, policy, _EvidenceClass.KEYS) for value in candidate.keys
        )
        if _has_value(projected) or (duplicate and type(occurrences) is int):
            units.append(_KeyUnit(projected, occurrences))

    coverage = (
        _EvidenceCoverage.UNKNOWN
        if len(units) != len(candidates)
        else _EvidenceCoverage.TRUNCATED
        if total > cap
        else _EvidenceCoverage.COMPLETE
    )
    return _FailureDetail(authorized_total, tuple(units), coverage)


def _parse_key_safety_count_result(result: QueryResult) -> int | Diagnostic:
    if result.columns != ("failure_count",):
        return _invalid_result_diagnostic("Key-safety query returned unexpected columns.")
    if len(result.rows) != 1:
        return _invalid_result_diagnostic("Key-safety query must return exactly one row.")

    row = result.rows[0]
    if len(row) != 1:
        return _invalid_result_diagnostic("Key-safety query returned an unexpected row shape.")

    failure_count = strict_int(row[0])
    if failure_count is None:
        return _invalid_result_diagnostic("Key-safety query returned a non-integer count.")
    if failure_count < 0:
        return _invalid_result_diagnostic("Key-safety query returned a negative count.")
    return failure_count


def _invalid_result_diagnostic(message: str) -> Diagnostic:
    diagnostic = Diagnostic(
        code=KEY_SAFETY_RESULT_INVALID,
        severity=DiagnosticSeverity.ERROR,
        message=message,
        resource_type="runtime_result",
        hint="The adapter result was rejected before producing evidence.",
    )
    return _with_run_projection(diagnostic, diagnostic)


def _failure_diagnostic(check: LoadedCompiledCheck) -> Diagnostic:
    code, message = _FAILURE_DIAGNOSTIC_BY_CHECK_TYPE[check.check_type]
    diagnostic = Diagnostic(
        code=code,
        severity=DiagnosticSeverity.ERROR,
        message=message,
        resource_type="compiled_check",
        resource_name=f"{check.contract_name}.{check.name}",
        hint="Raw key values and failure details are not emitted by this execution phase.",
    )
    return _runtime_check_diagnostic(diagnostic)
