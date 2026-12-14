"""Private typed evidence facts shared across execution owners."""

import math
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from recon_core._numeric_policy import _numeric_difference_matches
from recon_core.evidence._encoding import _OmittedValue

_EvidenceValue = str | int | Decimal | float | bool | None | _OmittedValue


class _InvalidFailureEvidenceError(ValueError):
    """Untrustworthy private evidence; do not interpolate native values."""


def _may_be_null(value: _EvidenceValue) -> bool:
    """Width and unsupported omissions prove a non-null value."""
    return value is None or (
        type(value) is _OmittedValue and value in (_OmittedValue.POLICY, _OmittedValue.UNKNOWN)
    )


def _validate_key_failure_identity(keys: tuple[_EvidenceValue, ...], *, null_check: bool) -> None:
    """Reject observable contradictions without guessing omitted identities."""
    valid = (
        any(_may_be_null(value) for value in keys)
        if null_check
        else all(value is not None for value in keys)
    )
    if not valid:
        raise _InvalidFailureEvidenceError("Invalid key failure-unit identity.")


class _DistinctFailureIdentities:
    """Reject repeated fully known identities, not database collation equivalents."""

    def __init__(self) -> None:
        self._seen: set[tuple[tuple[type[object], _EvidenceValue], ...]] = set()

    def observe(self, keys: tuple[_EvidenceValue, ...]) -> None:
        # Omitted or unencodable components cannot establish equality. Callers
        # validate key shape and authorization before observing an identity.
        if any(
            type(value) is _OmittedValue
            or (type(value) is Decimal and not value.is_finite())
            or (type(value) is float and not math.isfinite(value))
            for value in keys
        ):
            return
        # Preserve typed identities, including numeric domains. Keep only
        # references to existing bounded values, not another encoded payload.
        identity = tuple((type(value), value) for value in keys)
        if identity in self._seen:
            raise _InvalidFailureEvidenceError("Repeated distinct failure-unit identity.")
        self._seen.add(identity)


class _EvidenceCoverage(StrEnum):
    COMPLETE = "complete"
    TRUNCATED = "truncated"
    UNKNOWN = "unknown"


class _GroupCategory(StrEnum):
    SOURCE_ONLY = "source_only"
    TARGET_ONLY = "target_only"
    NULL_MISMATCH = "null_mismatch"
    VALID = "valid"
    OUTSIDE_TOLERANCE = "outside_tolerance"


def _may_describe_null_mismatch(
    source: _EvidenceValue, target: _EvidenceValue, difference: _EvidenceValue
) -> bool:
    return _may_be_null(difference) and (
        (_may_be_null(source) and target is not None)
        or (_may_be_null(target) and source is not None)
    )


def _may_describe_nonzero_difference(
    source: _EvidenceValue, target: _EvidenceValue, difference: _EvidenceValue
) -> bool:
    return source is not None and target is not None and difference is not None and difference != 0


def _validate_visible_nonzero_difference(
    source: _EvidenceValue, target: _EvidenceValue, difference: _EvidenceValue
) -> None:
    """Validate only visible, already bounded numeric facts, never omitted operands."""
    domains = {
        type(value)
        for value in (source, target, difference)
        if type(value) in (int, Decimal, float)
    }
    if len(domains) > 1:
        raise _InvalidFailureEvidenceError("Contradictory numeric failure-unit domains.")
    if (
        isinstance(source, int | Decimal | float)
        and isinstance(target, int | Decimal | float)
        and (
            source == target
            or (
                isinstance(difference, int | Decimal | float)
                and not _numeric_difference_matches(source, target, difference)
            )
        )
    ):
        raise _InvalidFailureEvidenceError("Contradictory numeric failure-unit operands.")


def _validate_summary_failure_operands(
    source: _EvidenceValue,
    target: _EvidenceValue,
    difference: _EvidenceValue,
    *,
    counts: bool,
) -> None:
    if not counts and _may_describe_null_mismatch(source, target, difference):
        return
    if not _may_describe_nonzero_difference(source, target, difference):
        raise _InvalidFailureEvidenceError("Invalid summary failure-unit operands.")
    # A visible count and signed difference cannot imply a negative hidden count.
    if (
        counts
        and type(difference) is int
        and (
            (type(source) is int and difference > source)
            or (type(target) is int and difference < -target)
        )
    ):
        raise _InvalidFailureEvidenceError("Contradictory row-count failure-unit operands.")
    _validate_visible_nonzero_difference(source, target, difference)


def _validate_group_category_operands(
    category: _GroupCategory,
    source: _EvidenceValue,
    target: _EvidenceValue,
    difference: _EvidenceValue,
) -> None:
    """Reject observable contradictions without reconstructing omitted values.

    Callers own type/domain validation, actual side presence and comparison.
    A native nonzero VALID candidate may still be within tolerance.
    """
    if category is _GroupCategory.SOURCE_ONLY:
        valid = _may_be_null(target) and _may_be_null(difference)
    elif category is _GroupCategory.TARGET_ONLY:
        valid = _may_be_null(source) and _may_be_null(difference)
    elif category is _GroupCategory.NULL_MISMATCH:
        valid = _may_describe_null_mismatch(source, target, difference)
    elif category in (_GroupCategory.VALID, _GroupCategory.OUTSIDE_TOLERANCE):
        valid = _may_describe_nonzero_difference(source, target, difference)
    else:
        valid = False
    if not valid:
        raise _InvalidFailureEvidenceError("Invalid grouped failure-unit operands.")


@dataclass(frozen=True, slots=True, repr=False)
class _SummaryUnit:
    source: _EvidenceValue
    target: _EvidenceValue
    difference: _EvidenceValue


@dataclass(frozen=True, slots=True, repr=False)
class _KeyCandidate:
    keys: tuple[_EvidenceValue, ...]
    occurrences: int | _OmittedValue | None = None


@dataclass(frozen=True, slots=True, repr=False)
class _KeyUnit:
    keys: tuple[_EvidenceValue, ...]
    occurrences: _EvidenceValue = None


@dataclass(frozen=True, slots=True, repr=False)
class _GroupedCandidate:
    keys: tuple[_EvidenceValue, ...]
    category: _GroupCategory
    source_present: bool
    target_present: bool
    source: int | Decimal | float | None
    target: int | Decimal | float | None
    difference: int | Decimal | float | None


@dataclass(frozen=True, slots=True, repr=False)
class _GroupUnit:
    keys: tuple[_EvidenceValue, ...]
    category: _GroupCategory
    source: _EvidenceValue
    target: _EvidenceValue
    difference: _EvidenceValue


@dataclass(frozen=True, slots=True)
class _FailureDetail:
    total_units: int | _OmittedValue = field(repr=False)
    units: tuple[_SummaryUnit | _KeyUnit | _GroupUnit, ...] = field(repr=False)
    coverage: _EvidenceCoverage


@dataclass(frozen=True, slots=True, repr=False)
class _KeyEvidenceRequest:
    check_id: str
    keys: tuple[str, ...]
    total: int


@dataclass(frozen=True, slots=True, repr=False)
class _KeyEvidenceBatch:
    candidates: tuple[_KeyCandidate, ...]
    cap: int
