"""Canonical retained failure-unit shape and exact CSV byte accounting.

Pure encoding only: no files, execution, public projection or writer lifecycle.
"""

import re
from dataclasses import dataclass, field, replace
from decimal import Decimal
from enum import StrEnum

from recon_core.config._evidence_policy import _MAX_INTEGER, _EvidenceClass, _EvidencePolicy
from recon_core.evidence._encoding import _encode_csv_row, _encode_field, _OmittedValue
from recon_core.evidence._models import (
    _DistinctFailureIdentities,
    _EvidenceCoverage,
    _EvidenceValue,
    _FailureDetail,
    _GroupCategory,
    _GroupUnit,
    _InvalidFailureEvidenceError,
    _KeyUnit,
    _SummaryUnit,
    _validate_group_category_operands,
    _validate_key_failure_identity,
    _validate_summary_failure_operands,
    _validate_visible_nonzero_difference,
)

_HEADER = ("invocation_id", "check_ref", "encoding_version", "check_type", "total_failure_units")
_KEY_TYPES = frozenset(
    {
        "null_source_keys",
        "null_target_keys",
        "duplicate_source_keys",
        "duplicate_target_keys",
        "missing_keys",
        "extra_keys",
    }
)
_SUMMARY_TYPES = frozenset({"row_count_diff", "sum_diff"})


class _RetentionReason(StrEnum):
    UNAVAILABLE = "unavailable"
    BUDGET_LIMITED = "budget_limited"
    INVALID_DETAIL = "invalid_detail"


@dataclass(frozen=True, slots=True)
class _RetainedCheckEvidence:
    check_ref: int
    check_type: str
    detail: _FailureDetail = field(repr=False)
    encoded_bytes: int
    reason: _RetentionReason | None = None
    key_count: int | None = None
    invocation_id: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class _SealedEvidence:
    invocation_id: str
    policy: _EvidencePolicy
    records: tuple[_RetainedCheckEvidence, ...] = field(repr=False)


def _invalid() -> _InvalidFailureEvidenceError:
    return _InvalidFailureEvidenceError("Invalid retained evidence shape or policy.")


def _validate_key_detail_count(
    check_type: str, detail: _FailureDetail, authoritative_count: int | None
) -> None:
    """Check key cardinality against the existing comparison, without exporting it."""
    if check_type not in _KEY_TYPES:
        return
    if (
        type(authoritative_count) is not int
        or authoritative_count < 1
        or type(detail) is not _FailureDetail
        or type(detail.units) is not tuple
        or type(detail.coverage) is not _EvidenceCoverage
    ):
        raise _invalid()
    rows = len(detail.units)
    if (
        (type(detail.total_units) is int and detail.total_units != authoritative_count)
        or rows > authoritative_count
        or (detail.coverage is _EvidenceCoverage.COMPLETE and rows != authoritative_count)
        or (detail.coverage is _EvidenceCoverage.TRUNCATED and rows >= authoritative_count)
    ):
        raise _invalid()


def _header(check_type: str, key_count: int) -> tuple[str, ...]:
    if type(key_count) is not int or key_count < 0:
        raise _invalid()
    if check_type in _SUMMARY_TYPES and key_count == 0:
        return _HEADER + ("source", "target", "difference")
    if check_type not in _KEY_TYPES | {"grouped_aggregate_diff"} or key_count == 0:
        raise _invalid()
    keys = tuple(f"key_{index}" for index in range(1, key_count + 1))
    if check_type.startswith("duplicate_"):
        return _HEADER + keys + ("occurrences",)
    if check_type == "grouped_aggregate_diff":
        return _HEADER + keys + ("category", "source", "target", "difference")
    return _HEADER + keys


def _field(value: _EvidenceValue, policy: _EvidencePolicy, kind: _EvidenceClass) -> str:
    if (value is _OmittedValue.POLICY) != (not policy.permits(kind)):
        raise _invalid()
    encoded = _encode_field(value, value_bytes=policy.limits.value_bytes)
    if encoded.startswith("omitted:") and type(value) is not _OmittedValue:
        # The semantic owner must already have discarded omitted values.
        raise _invalid()
    return encoded


def _numeric_field(
    value: _EvidenceValue,
    policy: _EvidencePolicy,
    kind: _EvidenceClass,
    *,
    integer: bool = False,
    minimum: int | None = None,
) -> str:
    if type(value) is not _OmittedValue:
        if integer:
            if type(value) is not int or (minimum is not None and value < minimum):
                raise _invalid()
        elif type(value) not in (int, Decimal, float, type(None)):
            raise _invalid()
    return _field(value, policy, kind)


def _unit_fields(
    check_type: str,
    unit: _SummaryUnit | _KeyUnit | _GroupUnit,
    key_count: int,
    policy: _EvidencePolicy,
) -> tuple[str, ...]:
    fields: tuple[str, ...]
    values: tuple[_EvidenceValue, ...]
    if check_type in _SUMMARY_TYPES and type(unit) is _SummaryUnit:
        operand_class = (
            _EvidenceClass.COUNTS if check_type == "row_count_diff" else _EvidenceClass.AGGREGATES
        )
        values = (unit.source, unit.target, unit.difference)
        counts = check_type == "row_count_diff"
        minimum = 0 if counts else None
        fields = (
            _numeric_field(unit.source, policy, operand_class, integer=counts, minimum=minimum),
            _numeric_field(unit.target, policy, operand_class, integer=counts, minimum=minimum),
            _numeric_field(unit.difference, policy, _EvidenceClass.DIFFERENCES, integer=counts),
        )
        _validate_summary_failure_operands(unit.source, unit.target, unit.difference, counts=counts)
    elif check_type in _KEY_TYPES and type(unit) is _KeyUnit:
        if type(unit.keys) is not tuple or len(unit.keys) != key_count:
            raise _invalid()
        _validate_key_failure_identity(unit.keys, null_check=check_type.startswith("null_"))
        fields = tuple(_field(value, policy, _EvidenceClass.KEYS) for value in unit.keys)
        values = unit.keys
        if check_type.startswith("duplicate_"):
            fields += (
                _numeric_field(
                    unit.occurrences, policy, _EvidenceClass.COUNTS, integer=True, minimum=2
                ),
            )
            values += (unit.occurrences,)
        elif unit.occurrences is not None:
            raise _invalid()
    elif check_type == "grouped_aggregate_diff" and type(unit) is _GroupUnit:
        if (
            type(unit.keys) is not tuple
            or len(unit.keys) != key_count
            or type(unit.category) is not _GroupCategory
            or unit.category is _GroupCategory.VALID
        ):
            raise _invalid()
        fields = tuple(_field(value, policy, _EvidenceClass.KEYS) for value in unit.keys)
        fields += (
            unit.category.value,
            _numeric_field(unit.source, policy, _EvidenceClass.AGGREGATES),
            _numeric_field(unit.target, policy, _EvidenceClass.AGGREGATES),
            _numeric_field(unit.difference, policy, _EvidenceClass.DIFFERENCES),
        )
        _validate_group_category_operands(unit.category, unit.source, unit.target, unit.difference)
        if unit.category is _GroupCategory.OUTSIDE_TOLERANCE:
            _validate_visible_nonzero_difference(unit.source, unit.target, unit.difference)
        values = (*unit.keys, unit.source, unit.target, unit.difference)
    else:
        raise _invalid()
    if all(type(value) is _OmittedValue for value in values):
        raise _invalid()
    return fields


def _unavailable_detail(policy: _EvidencePolicy) -> _FailureDetail:
    total = _OmittedValue.UNKNOWN if policy.permits(_EvidenceClass.COUNTS) else _OmittedValue.POLICY
    return _FailureDetail(total, (), _EvidenceCoverage.UNKNOWN)


def _validate_detail(
    *,
    invocation_id: str,
    check_ref: int,
    check_type: str,
    detail: _FailureDetail,
    policy: _EvidencePolicy,
    rows: int,
    available_bytes: int,
) -> None:
    if (
        type(invocation_id) is not str
        or re.fullmatch(r"run-[0-9a-f]{32}", invocation_id) is None
        or type(check_ref) is not int
        or not 1 <= check_ref <= _MAX_INTEGER
        or type(check_type) is not str
        or check_type not in _KEY_TYPES | _SUMMARY_TYPES | {"grouped_aggregate_diff"}
        or type(policy) is not _EvidencePolicy
        or type(rows) is not int
        or not 0 <= rows <= min(policy.limits.rows_per_check, policy.limits.rows_per_run)
        or type(available_bytes) is not int
        or not 0
        <= available_bytes
        <= min(policy.limits.bytes_per_check, policy.limits.bytes_per_run)
        or type(detail) is not _FailureDetail
        or type(detail.coverage) is not _EvidenceCoverage
        or type(detail.units) is not tuple
        or not (
            (type(detail.total_units) is int and detail.total_units >= 1)
            or type(detail.total_units) is _OmittedValue
        )
        or (type(detail.total_units) is int and len(detail.units) > detail.total_units)
        or (
            detail.coverage is _EvidenceCoverage.COMPLETE
            and (
                not detail.units
                or (type(detail.total_units) is int and len(detail.units) != detail.total_units)
            )
        )
    ):
        raise _invalid()
    # Coverage and unit cardinality are independent of the encoded byte count.
    # Scalar failures describe exactly one comparison, never multiple examples.
    if check_type in _SUMMARY_TYPES and (
        len(detail.units) > 1
        or (type(detail.total_units) is int and detail.total_units != 1)
        or (detail.units and detail.coverage is not _EvidenceCoverage.COMPLETE)
        or (not detail.units and detail.coverage is not _EvidenceCoverage.UNKNOWN)
    ):
        raise _invalid()
    if detail.coverage is _EvidenceCoverage.TRUNCATED and (
        not detail.units
        or (type(detail.total_units) is int and len(detail.units) >= detail.total_units)
    ):
        raise _invalid()


def _csv_layout(
    invocation_id: str,
    check_ref: int,
    check_type: str,
    key_count: int,
    detail: _FailureDetail,
    policy: _EvidencePolicy,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    columns = _header(check_type, key_count)
    total = _field(detail.total_units, policy, _EvidenceClass.COUNTS)
    return columns, (invocation_id, str(check_ref), "1", check_type, total)


def _encode_unit_row(
    columns: tuple[str, ...],
    prefix: tuple[str, ...],
    unit: _SummaryUnit | _KeyUnit | _GroupUnit,
    key_count: int,
    policy: _EvidencePolicy,
    *,
    available_bytes: int,
    identities: _DistinctFailureIdentities,
) -> bytes | None:
    fields = prefix + _unit_fields(prefix[3], unit, key_count, policy)
    if len(fields) != len(columns):
        raise _invalid()
    encoded = _encode_csv_row(fields, available_bytes=available_bytes)
    if (
        encoded is not None
        and isinstance(unit, _KeyUnit | _GroupUnit)
        and not prefix[3].startswith("null_")
    ):
        identities.observe(unit.keys)
    return encoded


def _retain_check_detail(
    *,
    invocation_id: str,
    check_ref: int,
    check_type: str,
    key_count: int,
    detail: _FailureDetail,
    policy: _EvidencePolicy,
    rows: int,
    available_bytes: int,
) -> _RetainedCheckEvidence:
    """Retain complete authorized units only; charge a header once if nonempty."""
    _validate_detail(
        invocation_id=invocation_id,
        check_ref=check_ref,
        check_type=check_type,
        detail=detail,
        policy=policy,
        rows=rows,
        available_bytes=available_bytes,
    )
    columns, prefix = _csv_layout(invocation_id, check_ref, check_type, key_count, detail, policy)
    header = _encode_csv_row(columns, available_bytes=available_bytes)
    used = 0 if header is None else len(header)
    kept = []
    # Check policy and field shape for every candidate that is retained. No
    # partial cell or row and no header-only charge. Never retain raw encoded
    # duplicates of the already bounded typed values.
    if header is not None:
        identities = _DistinctFailureIdentities()
        for unit in detail.units[:rows]:
            encoded = _encode_unit_row(
                columns,
                prefix,
                unit,
                key_count,
                policy,
                available_bytes=available_bytes - used,
                identities=identities,
            )
            if encoded is None:
                break
            kept.append(unit)
            used += len(encoded)
    limited = len(kept) < len(detail.units)
    coverage = detail.coverage
    if not kept:
        coverage = _EvidenceCoverage.UNKNOWN
        used = 0
    elif limited and coverage is _EvidenceCoverage.COMPLETE:
        coverage = _EvidenceCoverage.TRUNCATED
    reason = (
        _RetentionReason.BUDGET_LIMITED
        if limited
        else _RetentionReason.UNAVAILABLE
        if not kept
        else None
    )
    return _RetainedCheckEvidence(
        check_ref,
        check_type,
        replace(detail, units=tuple(kept), coverage=coverage),
        used,
        reason,
        key_count=key_count if kept else None,
        invocation_id=invocation_id,
    )
