"""Admission and bounded comparison for the explicit aggregate execution family."""

import math
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from recon_core._numeric_policy import absolute_tolerance
from recon_core.adapters import BaseAdapter, ConnectionConfig, Relation, RenderedSql
from recon_core.adapters._aggregate_runtime import (
    _SCALAR_COLUMNS,
    _SUMMARY_COLUMNS,
    _AggregateQueryResult,
    _AggregateRuntimePlan,
    _GroupedEvidenceResult,
    _InvalidAggregateGuardError,
    _NumericDomain,
    _prove_aggregate_domain,
)
from recon_core.adapters.capabilities import (
    ADAPTER_CAPABILITY_UNSUPPORTED,
    AdapterCapabilities,
    validate_required_capabilities,
)
from recon_core.adapters.lifecycle import ADAPTER_QUERY_FAILED
from recon_core.adapters.rendering import (
    ADAPTER_QUERY_ENDPOINT_UNSUPPORTED,
    ADAPTER_RENDERER_METADATA_INVALID,
)
from recon_core.adapters.runtime_setup import ADAPTER_CAPABILITY_DECLARATION_FAILED
from recon_core.artifacts.compiled_check_loader import (
    COMPILED_CHECK_ARTIFACT_INVALID,
    LoadedCompiledCheck,
)
from recon_core.artifacts.compiled_contract_loader import (
    COMPILED_CONTRACT_ARTIFACT_INVALID,
    LoadedCompiledContractArtifact,
    _ToleranceReferenceState,
)
from recon_core.check_engine._bound_protocol import _BoundRunner, _GroupedEvidenceReader
from recon_core.check_engine._evidence import (
    _authorized_total,
    _authorized_value,
    _EvidenceCapture,
    _has_value,
    _summary_failure_detail,
    _validate_key_values,
)
from recon_core.check_engine.dispatch import UNSUPPORTED_TYPED_OPERATION
from recon_core.check_engine.execution_support import (
    ADAPTER_CONNECTION_CONTEXT_UNSUPPORTED,
    _runtime_check_diagnostic,
    adapter_matches_connection,
    error_result,
    has_materialization_policy,
    has_reserved_value,
    not_executable_result,
    relation_from_name,
    safe_string_attribute,
    same_connection_context,
)
from recon_core.check_engine.models import (
    CheckReason,
    CheckResult,
    CheckStatus,
    _ComparisonTolerance,
)
from recon_core.check_engine.result_metadata import (
    _attest_comparison,
    _replace_comparison_diagnostics,
    identity_label,
)
from recon_core.check_engine.scan_budget import ScanBudgetDecision, _aggregate_scan_budget_decision
from recon_core.compiled_artifact_schema import typed_operation_payload_fields
from recon_core.config._evidence_policy import _EvidenceClass, _EvidencePolicy
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import _with_run_projection
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._models import (
    _EvidenceCoverage,
    _FailureDetail,
    _GroupCategory,
    _GroupedCandidate,
    _GroupUnit,
    _InvalidFailureEvidenceError,
)

_TOLERANCE_POLICY_UNRESOLVED = "RC_RUNTIME_AGGREGATE_TOLERANCE_POLICY_UNRESOLVED"
_AGGREGATE_TYPES = frozenset({"sum_diff", "grouped_aggregate_diff"})


@dataclass(frozen=True, slots=True)
class _AggregateAdmission:
    tolerance: Decimal | None = None
    blocker: CheckResult | None = None
    tolerance_mode: _ComparisonTolerance | None = None


def is_aggregate_check_type(check_type: str) -> bool:
    return check_type in _AGGREGATE_TYPES


def _operation_fields_supported(operation: Mapping[str, object]) -> bool:
    operation_type = operation.get("type")
    if not isinstance(operation_type, str):
        return False
    payload_fields = typed_operation_payload_fields(operation_type)
    if payload_fields is None:
        return False
    if any(
        has_reserved_value(operation.get(key))
        for key in ("execution_placement", "comparison_location")
    ):
        return False
    if has_materialization_policy(operation.get("materialization_policy")):
        return False
    allowed_fields = payload_fields | {
        "type",
        "execution_placement",
        "comparison_location",
        "materialization_policy",
    }
    return set(operation).issubset(allowed_fields)


def is_supported_aggregate_plan_shape(check: LoadedCompiledCheck) -> bool:
    if not is_aggregate_check_type(check.check_type) or len(check.plan.operations) != 3:
        return False
    if not all(_operation_fields_supported(operation) for operation in check.plan.operations):
        return False
    source, target, comparison = check.plan.operations
    grouped = check.check_type == "grouped_aggregate_diff"
    operation_type = "grouped_aggregate" if grouped else "aggregate"
    comparison_type = "compare_grouped_aggregates" if grouped else "compare_aggregates"
    if comparison.get("type") != comparison_type:
        return False
    column = source.get("column")
    if not isinstance(column, str) or not column or column == "*":
        return False
    groups = source.get("group_by", [])
    if not isinstance(groups, list):
        return False
    if grouped != bool(groups) or any(
        not isinstance(key, str) or not key or key == "*" for key in groups
    ):
        return False
    for operation, side in ((source, "source"), (target, "target")):
        if (
            operation.get("type") != operation_type
            or operation.get("side") != side
            or operation.get("aggregate") != "sum"
            or operation.get("column") != column
            or operation.get("group_by", []) != groups
        ):
            return False
    payload = check.payload
    if not isinstance(payload, Mapping):
        return False
    if payload.get("identity") != {"kind": "none", "keys": []}:
        return False
    return payload.get("metric") == {"type": "sum", "column": column, "group_by": groups}


def _invalid_policy(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    *,
    code: str,
    message: str,
) -> _AggregateAdmission:
    diagnostic = Diagnostic(
        code=code,
        severity=DiagnosticSeverity.ERROR,
        message=message,
        resource_type="compiled_check",
        resource_name=f"{check.contract_name}.{check.name}",
        hint="Regenerate compiled artifacts with `recon compile`.",
    )
    return _AggregateAdmission(
        blocker=error_result(
            check, contract, message=message, diagnostics=(_runtime_check_diagnostic(diagnostic),)
        )
    )


def aggregate_admission(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    tolerance_state: _ToleranceReferenceState | None,
) -> _AggregateAdmission:
    """Validate the compiled aggregate plan and policy without querying an adapter."""
    if not is_supported_aggregate_plan_shape(check):
        return _AggregateAdmission(
            blocker=not_executable_result(
                check,
                contract,
                reason=CheckReason.UNSUPPORTED_TYPED_OPERATION,
                diagnostic_code=UNSUPPORTED_TYPED_OPERATION,
                message="Only matching explicit sum aggregate plans are supported.",
                hint="Regenerate the compiled aggregate plan with `recon compile`.",
            )
        )
    if contract.source.query is not None or contract.target.query is not None:
        return _AggregateAdmission(
            blocker=not_executable_result(
                check,
                contract,
                reason=CheckReason.UNSUPPORTED_EXECUTION_PLACEMENT,
                diagnostic_code=ADAPTER_QUERY_ENDPOINT_UNSUPPORTED,
                message="Aggregate execution requires relation-backed endpoints.",
                hint="Use compiled relation endpoints for the source and target.",
            )
        )
    for side, endpoint in (("source", contract.source), ("target", contract.target)):
        _, diagnostic = relation_from_name(
            endpoint.relation, side=side, contract_name=contract.contract_name
        )
        if diagnostic is not None:
            return _AggregateAdmission(
                blocker=error_result(
                    check, contract, message=diagnostic.message, diagnostics=(diagnostic,)
                )
            )

    assert check.payload is not None
    explicit = check.payload.get("tolerance")
    tolerance = absolute_tolerance(explicit) if explicit is not None else None
    if explicit is not None and tolerance is None:
        return _invalid_policy(
            check,
            contract,
            code=COMPILED_CHECK_ARTIFACT_INVALID,
            message="Compiled aggregate tolerance must be a finite non-negative absolute policy.",
        )
    if tolerance_state is _ToleranceReferenceState.INVALID:
        return _invalid_policy(
            check,
            contract,
            code=COMPILED_CONTRACT_ARTIFACT_INVALID,
            message="Compiled contract tolerance policy metadata is invalid.",
        )
    if tolerance_state not in {
        _ToleranceReferenceState.ABSENT,
        _ToleranceReferenceState.UNRESOLVED,
    } or (tolerance_state is _ToleranceReferenceState.UNRESOLVED and tolerance is None):
        return _AggregateAdmission(
            blocker=not_executable_result(
                check,
                contract,
                reason=CheckReason.NOT_IMPLEMENTED_IN_CURRENT_PHASE,
                diagnostic_code=_TOLERANCE_POLICY_UNRESOLVED,
                message="Applicable aggregate tolerance policy is unresolved or unverified.",
                hint="Provide a valid explicit metric tolerance and verified compiled metadata.",
            )
        )
    return _AggregateAdmission(
        tolerance=tolerance if tolerance is not None else Decimal(0),
        tolerance_mode=(
            _ComparisonTolerance.ABSOLUTE_EXPLICIT
            if tolerance is not None
            else _ComparisonTolerance.ABSOLUTE_DEFAULT
        ),
    )


class _InvalidAggregateResultError(ValueError):
    """The bounded evidence cannot establish a trustworthy outcome."""


def _validated_number(value: object, domain: _NumericDomain) -> int | Decimal | float:
    if domain is _NumericDomain.EXACT_INTEGER and type(value) is int:
        return value
    if domain is _NumericDomain.EXACT_DECIMAL and type(value) is Decimal and value.is_finite():
        return value
    if domain is _NumericDomain.NATIVE_FLOAT and type(value) is float and math.isfinite(value):
        return value
    raise _InvalidAggregateResultError


def _magnitude(value: int | Decimal | float) -> int | Decimal:
    if isinstance(value, float):
        # Interpret the computed native difference, not independently converted operands.
        return Decimal(str(abs(value)))
    if isinstance(value, Decimal):
        return value.copy_abs()
    return abs(value)


def _scalar_comparison(
    row: tuple[object, ...], domain: _NumericDomain, tolerance: Decimal
) -> CheckStatus:
    source, target, difference = (
        None if value is None else _validated_number(value, domain) for value in row
    )
    if source is None or target is None:
        if difference is not None:
            raise _InvalidAggregateResultError
        return CheckStatus.PASS if source is target else CheckStatus.FAIL
    if difference is None:
        raise _InvalidAggregateResultError
    if domain is _NumericDomain.NATIVE_FLOAT:
        assert isinstance(source, float) and isinstance(target, float)
        if source - target != difference:
            raise _InvalidAggregateResultError
    elif Fraction(source) - Fraction(target) != Fraction(difference):
        # Rational subtraction is exact even under a low ambient Decimal precision.
        raise _InvalidAggregateResultError
    return CheckStatus.PASS if _magnitude(difference) <= tolerance else CheckStatus.FAIL


def _grouped_comparison(
    row: tuple[object, ...], domain: _NumericDomain, tolerance: Decimal
) -> CheckStatus:
    counts: list[int] = []
    for value in row[:7]:
        if type(value) is not int or value < 0:
            raise _InvalidAggregateResultError
        counts.append(value)
    total, source_only, target_only, both_null, null_mismatch, valid, invalid = counts
    if total != source_only + target_only + both_null + null_mismatch + valid + invalid:
        raise _InvalidAggregateResultError

    minimum, maximum = row[7:]
    if valid == 0:
        if minimum is not None or maximum is not None:
            raise _InvalidAggregateResultError
        within_tolerance = True
    else:
        low = _validated_number(minimum, domain)
        high = _validated_number(maximum, domain)
        if low > high or (valid == 1 and low != high):
            raise _InvalidAggregateResultError
        within_tolerance = max(_magnitude(low), _magnitude(high)) <= tolerance

    if invalid:
        raise _InvalidAggregateResultError
    if source_only or target_only or null_mismatch or not within_tolerance:
        return CheckStatus.FAIL
    return CheckStatus.PASS


def _group_candidate_partition(
    candidate: _GroupedCandidate, domain: _NumericDomain, tolerance: Decimal
) -> tuple[int, bool]:
    """Validate existing native classifications and reuse scalar difference semantics."""
    if (
        type(candidate.category) is not _GroupCategory
        or type(candidate.source_present) is not bool
        or type(candidate.target_present) is not bool
    ):
        raise _InvalidFailureEvidenceError("Invalid grouped candidate presence.")
    source, target, diff = (
        None if value is None else _validated_number(value, domain)
        for value in (candidate.source, candidate.target, candidate.difference)
    )
    if candidate.category is _GroupCategory.SOURCE_ONLY:
        if (
            candidate.source_present
            and not candidate.target_present
            and target is None
            and diff is None
        ):
            return 0, True
    elif candidate.category is _GroupCategory.TARGET_ONLY:
        if (
            candidate.target_present
            and not candidate.source_present
            and source is None
            and diff is None
        ):
            return 1, True
    elif candidate.source_present and candidate.target_present:
        if candidate.category is _GroupCategory.NULL_MISMATCH:
            if (source is None) != (target is None) and diff is None:
                return 2, True
        elif (
            candidate.category is _GroupCategory.VALID
            and source is not None
            and target is not None
            and diff is not None
            and diff != 0
        ):
            failed = _scalar_comparison((source, target, diff), domain, tolerance)
            return (3 if diff < 0 else 4), failed is CheckStatus.FAIL
    raise _InvalidFailureEvidenceError("Invalid grouped candidate classification.")


def _grouped_failure_detail(
    summary: tuple[object, ...],
    domain: _NumericDomain,
    tolerance: Decimal,
    policy: _EvidencePolicy,
    candidates: tuple[_GroupedCandidate, ...],
    *,
    key_count: int,
    cap: int,
) -> _FailureDetail:
    """Select bounded failure units from the same evaluated classified relation.

    Only the verified native plan can prove that each partition is complete
    through its limit. This semantic check does not authorize a query.
    """
    if (
        type(summary) is not tuple
        or len(summary) != 9
        or type(domain) is not _NumericDomain
        or type(tolerance) is not Decimal
        or not tolerance.is_finite()
        or tolerance < 0
        or type(cap) is not int
        or not 0 < cap <= min(policy.limits.rows_per_check, policy.limits.rows_per_run)
        or type(candidates) is not tuple
        or len(candidates) > 5 * (cap + 1)
    ):
        raise _InvalidFailureEvidenceError("Invalid grouped evidence envelope.")

    try:
        if _grouped_comparison(summary, domain, tolerance) is not CheckStatus.FAIL:
            raise _InvalidFailureEvidenceError("Grouped comparison did not fail.")
        source_only, target_only, _, null_mismatch, valid = summary[1:6]
        assert type(source_only) is int and type(target_only) is int
        assert type(null_mismatch) is int and type(valid) is int
        low = None if valid == 0 else _validated_number(summary[7], domain)
        high = None if valid == 0 else _validated_number(summary[8], domain)
        partitions = [0] * 5
        minimum = maximum = None
        failures = 0
        units: list[_GroupUnit] = []
        for candidate in candidates:
            if type(candidate) is not _GroupedCandidate:
                raise _InvalidFailureEvidenceError("Invalid grouped candidate record.")
            _validate_key_values(candidate.keys, arity=key_count)
            partition, failed = _group_candidate_partition(candidate, domain, tolerance)
            partitions[partition] += 1
            if partitions[partition] > cap + 1:
                raise _InvalidFailureEvidenceError("Grouped partition exceeded its allowance.")
            if partition in (3, 4):
                diff = _validated_number(candidate.difference, domain)
                if low is None or high is None or not low <= diff <= high:
                    raise _InvalidFailureEvidenceError("Grouped candidate contradicts extrema.")
                minimum = diff if minimum is None else min(minimum, diff)
                maximum = diff if maximum is None else max(maximum, diff)
            if not failed:
                continue
            failures += 1
            if len(units) == cap:
                continue
            keys = tuple(
                _authorized_value(value, policy, _EvidenceClass.KEYS) for value in candidate.keys
            )
            source = _authorized_value(candidate.source, policy, _EvidenceClass.AGGREGATES)
            target = _authorized_value(candidate.target, policy, _EvidenceClass.AGGREGATES)
            difference = _authorized_value(candidate.difference, policy, _EvidenceClass.DIFFERENCES)
            if _has_value((*keys, source, target, difference)):
                category = (
                    _GroupCategory.OUTSIDE_TOLERANCE
                    if candidate.category is _GroupCategory.VALID
                    else candidate.category
                )
                units.append(_GroupUnit(keys, category, source, target, difference))

        if (
            partitions[:3]
            != [min(count, cap + 1) for count in (source_only, target_only, null_mismatch)]
            or sum(partitions[3:]) > valid
            or (low is not None and low < 0 and minimum != low)
            or (high is not None and high > 0 and maximum != high)
            or (low is not None and low > 0 and partitions[4] != min(valid, cap + 1))
            or (high is not None and high < 0 and partitions[3] != min(valid, cap + 1))
            or failures == 0
        ):
            raise _InvalidFailureEvidenceError("Grouped candidates contradict summary facts.")
    except _InvalidAggregateResultError:
        raise _InvalidFailureEvidenceError("Invalid grouped numeric evidence.") from None

    total = failures if failures <= cap else _OmittedValue.UNKNOWN
    coverage = (
        _EvidenceCoverage.UNKNOWN
        if len(units) < min(failures, cap)
        else _EvidenceCoverage.TRUNCATED
        if failures > cap
        else _EvidenceCoverage.COMPLETE
    )
    return _FailureDetail(_authorized_total(total, policy), tuple(units), coverage)


def _compare_aggregate_result(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    result: _AggregateQueryResult,
    *,
    domain: _NumericDomain,
    tolerance: Decimal,
    evidence: _EvidenceCapture | None = None,
    tolerance_mode: _ComparisonTolerance | None = None,
) -> CheckResult:
    """Classify bounded typed evidence without exposing its private values."""
    grouped = check.check_type == "grouped_aggregate_diff"
    columns = _SUMMARY_COLUMNS if grouped else _SCALAR_COLUMNS
    domains = (_NumericDomain.EXACT_INTEGER,) * 7 + (domain,) * 2 if grouped else (domain,) * 3
    try:
        if (
            not is_aggregate_check_type(check.check_type)
            or type(domain) is not _NumericDomain
            or type(tolerance) is not Decimal
            or not tolerance.is_finite()
            or tolerance < 0
            or type(result) is not _AggregateQueryResult
            or type(result.columns) is not tuple
            or any(type(column) is not str for column in result.columns)
            or result.columns != columns
            or type(result.domains) is not tuple
            or len(result.domains) != len(domains)
            or any(
                actual is not expected
                for actual, expected in zip(result.domains, domains, strict=True)
            )
            or type(result.row) is not tuple
            or len(result.row) != len(columns)
        ):
            raise _InvalidAggregateResultError
        compare = _grouped_comparison if grouped else _scalar_comparison
        status = compare(result.row, domain, tolerance)
    except _InvalidAggregateResultError:
        message = "Aggregate execution returned invalid or untrustworthy numeric evidence."
        diagnostic = Diagnostic(
            code="RC_RUNTIME_AGGREGATE_RESULT_INVALID",
            severity=DiagnosticSeverity.ERROR,
            message=message,
            resource_type="compiled_check",
            resource_name=f"{check.contract_name}.{check.name}",
        )
        return error_result(
            check, contract, message=message, diagnostics=(_runtime_check_diagnostic(diagnostic),)
        )

    if (
        not grouped
        and status is CheckStatus.FAIL
        and evidence is not None
        and evidence.enabled_for(check)
    ):
        evidence.record(
            check, _summary_failure_detail(result.row, evidence.policy, _EvidenceClass.AGGREGATES)
        )

    compared = CheckResult(
        check_id=check.id,
        name=check.name,
        check_type=check.check_type,
        contract_name=check.contract_name,
        status=status,
        executed=True,
        identity=identity_label(check),
        message=(
            "Aggregate check passed." if status is CheckStatus.PASS else "Aggregate check failed."
        ),
        diagnostics=check.diagnostics + contract.diagnostics,
    )
    if tolerance_mode is not None:
        # The successful comparison above already validated these branch facts.
        # No second comparison, query or numeric operation.
        numeric_evaluated = (
            result.row[5] != 0
            if grouped
            else result.row[0] is not None and result.row[1] is not None
        )
        return _attest_comparison(
            compared,
            tolerance_mode=tolerance_mode,
            numeric_tolerance_evaluated=numeric_evaluated,
        )
    return compared


def _aggregate_required_capabilities(check: LoadedCompiledCheck) -> tuple[str, ...]:
    kind = "grouped_aggregate" if check.check_type == "grouped_aggregate_diff" else "aggregate"
    return tuple(dict.fromkeys((*check.plan.required_capabilities, kind, "cte_support")))


def _aggregate_connection_blocker(
    check: LoadedCompiledCheck, contract: LoadedCompiledContractArtifact
) -> CheckResult:
    return not_executable_result(
        check,
        contract,
        reason=CheckReason.UNSUPPORTED_EXECUTION_PLACEMENT,
        diagnostic_code=ADAPTER_CONNECTION_CONTEXT_UNSUPPORTED,
        message="Aggregate execution requires one adapter connection context.",
        hint="Run this check only when source and target resolve to the same adapter context.",
    )


def _aggregate_scan_blocker(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    decision: ScanBudgetDecision,
) -> CheckResult | None:
    safe_decision = _aggregate_scan_budget_decision(decision)
    if safe_decision.allowed:
        return None
    return CheckResult(
        check_id=check.id,
        name=check.name,
        check_type=check.check_type,
        contract_name=check.contract_name,
        status=CheckStatus.NOT_EXECUTABLE,
        reason_code=safe_decision.reason or CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED,
        identity=identity_label(check),
        message=safe_decision.message,
        diagnostics=check.diagnostics + contract.diagnostics + safe_decision.diagnostics,
    )


def _aggregate_capability_diagnostics(
    check: LoadedCompiledCheck, capabilities: object, *, adapter_type: str
) -> tuple[Diagnostic, ...]:
    """Validate all declared requirements without echoing untrusted capability names."""
    try:
        if not isinstance(capabilities, AdapterCapabilities):
            raise _InvalidAggregateResultError
        declared = validate_required_capabilities(
            adapter_type=adapter_type,
            capabilities=capabilities,
            required_capabilities=_aggregate_required_capabilities(check),
        )
    except Exception:
        diagnostic = Diagnostic(
            code=ADAPTER_CAPABILITY_DECLARATION_FAILED,
            severity=DiagnosticSeverity.ERROR,
            message="Adapter declared invalid aggregate runtime capabilities.",
        )
        return (_with_run_projection(diagnostic, diagnostic),)
    safe: list[Diagnostic] = []
    for diagnostic in declared:
        # Only the fixed capabilities of this execution family are safe labels.
        capability = diagnostic.resource_name
        if capability in ("aggregate", "grouped_aggregate", "cte_support"):
            message = f"Adapter does not satisfy required aggregate capability `{capability}`."
        else:
            message = "Adapter does not satisfy an additional required aggregate capability."
            capability = None
        public = Diagnostic(
            code=ADAPTER_CAPABILITY_UNSUPPORTED,
            severity=DiagnosticSeverity.ERROR,
            message=message,
            resource_type="adapter_capability",
            resource_name=capability,
            hint="Use an adapter that supports the required capabilities.",
        )
        safe.append(_with_run_projection(public, public))
    return tuple(safe)


def _aggregate_capability_blocker(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    diagnostics: tuple[Diagnostic, ...],
) -> CheckResult:
    return CheckResult(
        check_id=check.id,
        name=check.name,
        check_type=check.check_type,
        contract_name=check.contract_name,
        status=CheckStatus.NOT_EXECUTABLE,
        reason_code=CheckReason.MISSING_ENGINE_CAPABILITY,
        identity=identity_label(check),
        message="Aggregate execution requires supported adapter capabilities.",
        diagnostics=check.diagnostics + contract.diagnostics + diagnostics,
    )


def _aggregate_runtime_error(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    code: str,
    message: str,
) -> CheckResult:
    diagnostic = Diagnostic(
        code=code,
        severity=DiagnosticSeverity.ERROR,
        message=message,
        resource_type="compiled_check",
        resource_name=f"{check.contract_name}.{check.name}",
    )
    return error_result(
        check, contract, message=message, diagnostics=(_runtime_check_diagnostic(diagnostic),)
    )


def _validated_runtime_plan(plan: object, check: LoadedCompiledCheck) -> _AggregateRuntimePlan:
    grouped = check.check_type == "grouped_aggregate_diff"
    operation = "compare_grouped_aggregates" if grouped else "compare_aggregates"
    kind = "grouped_aggregate" if grouped else "aggregate"
    capabilities = {kind, "cte_support"}
    names: tuple[str, ...] = (
        ("group-key-types", "aggregate-input-types") if grouped else ("aggregate-input-types",)
    )
    names += ("aggregate-native-domain", "aggregate-exact-result", "aggregate-floating-result")
    if (
        type(plan) is not _AggregateRuntimePlan
        or type(plan.columns) is not tuple
        or any(type(column) is not str for column in plan.columns)
        or plan.columns != (_SUMMARY_COLUMNS if grouped else _SCALAR_COLUMNS)
        or type(plan.type_guards) is not tuple
        or len(plan.type_guards) != len(names) - 3
        or type(plan.required_capabilities) is not tuple
        or len(plan.required_capabilities) != len(capabilities)
        or any(type(capability) is not str for capability in plan.required_capabilities)
        or set(plan.required_capabilities) != capabilities
    ):
        raise _InvalidAggregateResultError
    steps = (*plan.type_guards, plan.domain_guard, plan.exact_query, plan.floating_query)
    for step, name in zip(steps, names, strict=True):
        if (
            type(step) is not RenderedSql
            or type(step.sql) is not str
            or not step.sql.strip()
            or type(step.operation_type) is not str
            or step.operation_type != operation
            or type(step.step_name) is not str
            or step.step_name != name
            or type(step.required_capabilities) is not tuple
            or len(step.required_capabilities) != len(capabilities)
            or any(type(capability) is not str for capability in step.required_capabilities)
            or set(step.required_capabilities) != capabilities
        ):
            raise _InvalidAggregateResultError
    return plan


def _aggregate_runtime_collaborators(
    check: LoadedCompiledCheck,
    adapter: BaseAdapter,
    renderer: object,
    *,
    bound: bool,
) -> tuple[Callable[..., object], Callable[..., _AggregateQueryResult]] | None:
    """Resolve the private collaborators once, without inferring binding proof."""
    try:
        if renderer is None or (
            safe_string_attribute(renderer, "adapter_type")
            != safe_string_attribute(adapter, "adapter_type")
        ):
            return None
        render = getattr(renderer, "render_plan", None)
        if not callable(render):
            return None
        if bound and check.check_type == "grouped_aggregate_diff":
            render = getattr(renderer, "render_bound_grouped_plan", None)
        execute = getattr(adapter, "_execute_aggregate_query", None)
        if callable(render) and callable(execute):
            return render, execute
    except Exception:
        return None
    return None


def _missing_aggregate_collaborators(
    check: LoadedCompiledCheck, contract: LoadedCompiledContractArtifact
) -> CheckResult:
    return _aggregate_runtime_error(
        check,
        contract,
        ADAPTER_RENDERER_METADATA_INVALID,
        "Aggregate execution requires verified private runtime collaborators.",
    )


def _aggregate_collaborator_blocker(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    renderer: object,
    *,
    bound: bool = False,
) -> CheckResult | None:
    if _aggregate_runtime_collaborators(check, adapter, renderer, bound=bound) is None:
        return _missing_aggregate_collaborators(check, contract)
    return None


def _execute_aggregate_check(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    *,
    renderer: object,
    tolerance: Decimal,
    decision: ScanBudgetDecision,
    connections_by_name: Mapping[str, ConnectionConfig],
    bound_runner: _BoundRunner | None = None,
    evidence: _EvidenceCapture | None = None,
    tolerance_mode: _ComparisonTolerance | None = None,
) -> CheckResult:
    """Execute only the private bounded plan after admission and safety proof."""
    source_connection = connections_by_name.get(contract.source.connection)
    target_connection = connections_by_name.get(contract.target.connection)
    if (
        source_connection is None
        or target_connection is None
        or source_connection.name != contract.source.connection
        or not same_connection_context(source_connection, target_connection)
        or not adapter_matches_connection(adapter, source_connection)
    ):
        return _aggregate_connection_blocker(check, contract)
    scan_blocker = _aggregate_scan_blocker(check, contract, decision)
    if scan_blocker is not None:
        return scan_blocker

    collaborators = _aggregate_runtime_collaborators(
        check, adapter, renderer, bound=bound_runner is not None
    )
    if collaborators is None:
        return _missing_aggregate_collaborators(check, contract)
    render, execute = collaborators
    source, source_error = relation_from_name(
        contract.source.relation, side="source", contract_name=contract.contract_name
    )
    target, target_error = relation_from_name(
        contract.target.relation, side="target", contract_name=contract.contract_name
    )
    if source_error is not None or target_error is not None:
        return error_result(
            check,
            contract,
            message="Aggregate relation endpoint is invalid.",
            diagnostics=tuple(d for d in (source_error, target_error) if d is not None),
        )
    assert source is not None and target is not None
    if bound_runner is not None:
        capability_blocker = _runtime_aggregate_capability_blocker(
            check, contract, adapter, source_connection
        )
        if capability_blocker is not None:
            return capability_blocker
        return bound_runner.run(
            check,
            contract,
            adapter,
            lambda bound_source, bound_target, reader: _evaluate_aggregate(
                check,
                contract,
                adapter,
                source_connection=source_connection,
                source=bound_source,
                target=bound_target,
                render=render,
                execute=reader._execute_aggregate_query,
                tolerance=tolerance,
                decision=decision,
                bound=True,
                evidence=evidence,
                tolerance_mode=tolerance_mode,
                evidence_reader=(
                    reader
                    if evidence is not None
                    and evidence.enabled_for(check)
                    and isinstance(reader, _GroupedEvidenceReader)
                    else None
                ),
            ),
        )
    return _evaluate_aggregate(
        check,
        contract,
        adapter,
        source_connection=source_connection,
        source=source,
        target=target,
        render=render,
        execute=execute,
        tolerance=tolerance,
        decision=decision,
    )


def _runtime_aggregate_capability_blocker(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    source_connection: ConnectionConfig,
) -> CheckResult | None:
    try:
        capabilities: object = adapter.capabilities()
    except Exception:
        capabilities = None
    diagnostics = _aggregate_capability_diagnostics(
        check, capabilities, adapter_type=source_connection.type
    )
    if diagnostics:
        return _aggregate_capability_blocker(check, contract, diagnostics)
    return None


def _evaluate_aggregate(
    check: LoadedCompiledCheck,
    contract: LoadedCompiledContractArtifact,
    adapter: BaseAdapter,
    *,
    source_connection: ConnectionConfig,
    source: Relation,
    target: Relation,
    render: Callable[..., object],
    execute: Callable[..., _AggregateQueryResult],
    tolerance: Decimal,
    decision: ScanBudgetDecision,
    bound: bool = False,
    evidence: _EvidenceCapture | None = None,
    evidence_reader: _GroupedEvidenceReader | None = None,
    tolerance_mode: _ComparisonTolerance | None = None,
) -> CheckResult:
    try:
        plan = _validated_runtime_plan(
            render(check.plan.operations, source_relation=source, target_relation=target), check
        )
    except Exception:
        return _aggregate_runtime_error(
            check,
            contract,
            ADAPTER_RENDERER_METADATA_INVALID,
            "Aggregate runtime renderer returned an invalid private plan.",
        )
    if not bound:
        capability_blocker = _runtime_aggregate_capability_blocker(
            check, contract, adapter, source_connection
        )
        if capability_blocker is not None:
            return capability_blocker
    grouped = check.check_type == "grouped_aggregate_diff"
    acquired: _GroupedEvidenceResult | None = None
    budget = None
    if bound and grouped and evidence is not None and evidence_reader is not None:
        budget = evidence.acquisition_budget(
            check, _EvidenceClass.KEYS, _EvidenceClass.AGGREGATES, _EvidenceClass.DIFFERENCES
        )
    try:
        if budget is not None and evidence is not None and evidence_reader is not None:
            acquired = evidence_reader._read_grouped_evidence(
                check.plan.operations, plan, evidence.policy, budget
            )
            if type(acquired) is not _GroupedEvidenceResult:
                raise _InvalidAggregateGuardError
            domain, final = acquired.domain, acquired.summary
        else:
            domain = _prove_aggregate_domain(plan, execute)
            final = execute(plan.final_query(domain).sql, expected_columns=plan.columns)
    except _InvalidAggregateGuardError:
        return _aggregate_runtime_error(
            check,
            contract,
            "RC_RUNTIME_AGGREGATE_RESULT_INVALID",
            "Aggregate runtime returned invalid numeric preflight evidence.",
        )
    except Exception:
        if bound:
            raise
        return _aggregate_runtime_error(
            check,
            contract,
            ADAPTER_QUERY_FAILED,
            "Aggregate query failed before a trustworthy result was produced.",
        )
    result = _compare_aggregate_result(
        check,
        contract,
        final,
        domain=domain,
        tolerance=tolerance,
        evidence=evidence if bound else None,
        tolerance_mode=tolerance_mode if bound else None,
    )
    if (
        bound
        and grouped
        and result.status is CheckStatus.FAIL
        and evidence is not None
        and evidence.enabled_for(check)
    ):
        detail = _FailureDetail(
            _authorized_total(_OmittedValue.UNKNOWN, evidence.policy), (), _EvidenceCoverage.UNKNOWN
        )
        if acquired is not None and acquired.fused and acquired.cap:
            groups = check.plan.operations[0]["group_by"]
            assert isinstance(groups, list)
            # The verified summary remains authoritative.
            with suppress(_InvalidFailureEvidenceError):
                detail = _grouped_failure_detail(
                    final.row,
                    domain,
                    tolerance,
                    evidence.policy,
                    acquired.candidates,
                    key_count=len(groups),
                    cap=acquired.cap,
                )
        evidence.record(check, detail)
    return _replace_comparison_diagnostics(
        result, result.diagnostics + _aggregate_scan_budget_decision(decision).diagnostics
    )
