"""Private typed failure facts, separate from public check outcomes."""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from recon_core.artifacts import LoadedCompiledCheck
from recon_core.config._evidence_policy import (
    _EvidenceClass,
    _EvidencePolicy,
    _EvidenceRequirement,
)
from recon_core.evidence._encoding import _encode_field, _OmittedValue

_EvidenceValue = str | int | Decimal | float | bool | None | _OmittedValue


class _InvalidFailureEvidenceError(ValueError):
    """Untrustworthy private evidence; do not interpolate native values."""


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


class _EvidenceCapture:
    """Pending check-local facts; invocation retention requires confirmed release."""

    def __init__(self, check: LoadedCompiledCheck, policy: _EvidencePolicy) -> None:
        self._check = check
        self._policy = policy
        self._detail: _FailureDetail | None = None

    @property
    def policy(self) -> _EvidencePolicy:
        return self._policy

    @property
    def detail(self) -> _FailureDetail | None:
        return self._detail

    def enabled_for(self, check: LoadedCompiledCheck) -> bool:
        if check is not self._check:
            raise _InvalidFailureEvidenceError("Evidence check ownership does not match.")
        return self.policy.failure_details is not _EvidenceRequirement.DISABLED

    def record(self, check: LoadedCompiledCheck, detail: _FailureDetail) -> None:
        if not self.enabled_for(check) or self._detail is not None:
            raise _InvalidFailureEvidenceError("Evidence capture is not available.")
        self._detail = detail


def _authorized_value(
    value: _EvidenceValue, policy: _EvidencePolicy, kind: _EvidenceClass
) -> _EvidenceValue:
    if not policy.permits(kind):
        return _OmittedValue.POLICY
    encoded = _encode_field(value, value_bytes=policy.limits.value_bytes)
    if encoded.startswith("omitted:"):
        return _OmittedValue(encoded.removeprefix("omitted:"))
    return value


def _authorized_total(
    total: int | _OmittedValue, policy: _EvidencePolicy
) -> int | _OmittedValue:
    value = _authorized_value(total, policy, _EvidenceClass.COUNTS)
    if type(value) is int or type(value) is _OmittedValue:
        return value
    raise _InvalidFailureEvidenceError("Invalid evidence failure-unit total.")


def _validate_key_values(keys: object, *, arity: int) -> None:
    if (
        type(keys) is not tuple
        or type(arity) is not int
        or arity < 1
        or len(keys) != arity
        or any(
            type(value) not in (str, int, Decimal, float, bool, type(None), _OmittedValue)
            for value in keys
        )
    ):
        raise _InvalidFailureEvidenceError("Invalid evidence identity shape.")


def _has_value(values: tuple[_EvidenceValue, ...]) -> bool:
    return any(type(value) is not _OmittedValue for value in values)


def _summary_failure_detail(
    row: tuple[int | Decimal | float | None, ...],
    policy: _EvidencePolicy,
    operand_class: _EvidenceClass,
) -> _FailureDetail:
    source, target, difference = row
    unit = _SummaryUnit(
        _authorized_value(source, policy, operand_class),
        _authorized_value(target, policy, operand_class),
        _authorized_value(difference, policy, _EvidenceClass.DIFFERENCES),
    )
    useful = _has_value((unit.source, unit.target, unit.difference))
    return _FailureDetail(
        _authorized_total(1, policy),
        (unit,) if useful else (),
        _EvidenceCoverage.COMPLETE if useful else _EvidenceCoverage.UNKNOWN,
    )
