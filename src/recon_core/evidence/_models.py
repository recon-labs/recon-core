"""Private typed evidence facts shared across execution owners."""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from recon_core.evidence._encoding import _OmittedValue

_EvidenceValue = str | int | Decimal | float | bool | None | _OmittedValue


class _InvalidFailureEvidenceError(ValueError):
    """Untrustworthy private evidence; do not interpolate native values."""


def _validate_key_failure_identity(
    keys: tuple[_EvidenceValue, ...], *, null_check: bool
) -> None:
    """Reject observable contradictions without guessing omitted identities."""
    has_null = any(value is None for value in keys)
    null_unknown = any(
        type(value) is _OmittedValue and value is not _OmittedValue.WIDTH for value in keys
    )
    if (null_check and not (has_null or null_unknown)) or (not null_check and has_null):
        raise _InvalidFailureEvidenceError("Invalid key failure-unit identity.")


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


@dataclass(frozen=True, slots=True, repr=False)
class _KeyEvidenceRequest:
    check_id: str
    keys: tuple[str, ...]
    total: int


@dataclass(frozen=True, slots=True, repr=False)
class _KeyEvidenceBatch:
    candidates: tuple[_KeyCandidate, ...]
    cap: int
