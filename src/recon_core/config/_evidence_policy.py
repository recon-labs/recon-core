"""Private evidence policy. Public configuration wiring belongs to publication."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final, TypeVar

_MAX_INTEGER: Final = (1 << 63) - 1
_ABSENT: Final = object()


class _InvalidEvidencePolicyError(ValueError):
    """Safe policy error; never interpolate untrusted input."""


def _positive_limit(value: object) -> int:
    if type(value) is not int or not 0 < value <= _MAX_INTEGER:
        raise _InvalidEvidencePolicyError(
            "Evidence limits must be positive integers within the supported range."
        )
    return value


class _EvidenceMode(StrEnum):
    LOCAL_ARTIFACTS = "local_artifacts"
    TERMINAL_ONLY = "terminal_only"


class _EvidenceRequirement(StrEnum):
    DISABLED = "disabled"
    OPTIONAL = "optional"
    REQUIRED = "required"


class _EvidenceClass(StrEnum):
    KEYS = "keys"
    COUNTS = "counts"
    AGGREGATES = "aggregates"
    DIFFERENCES = "differences"


_ALL_CLASSES: Final = tuple(_EvidenceClass)


@dataclass(frozen=True, slots=True)
class _EvidenceLimits:
    rows_per_check: int = 100
    rows_per_run: int = 1000
    bytes_per_check: int = 1 << 20
    bytes_per_run: int = 8 << 20
    value_bytes: int = 4096

    def __post_init__(self) -> None:
        for value in (
            self.rows_per_check,
            self.rows_per_run,
            self.bytes_per_check,
            self.bytes_per_run,
            self.value_bytes,
        ):
            _positive_limit(value)


@dataclass(frozen=True, slots=True)
class _EvidencePolicy:
    mode: _EvidenceMode = _EvidenceMode.LOCAL_ARTIFACTS
    report: _EvidenceRequirement = _EvidenceRequirement.DISABLED
    failure_details: _EvidenceRequirement = _EvidenceRequirement.DISABLED
    data_classes: tuple[_EvidenceClass, ...] = _ALL_CLASSES
    limits: _EvidenceLimits = _EvidenceLimits()

    def __post_init__(self) -> None:
        if (
            type(self.mode) is not _EvidenceMode
            or type(self.report) is not _EvidenceRequirement
            or type(self.failure_details) is not _EvidenceRequirement
            or type(self.limits) is not _EvidenceLimits
            or type(self.data_classes) is not tuple
            or any(type(item) is not _EvidenceClass for item in self.data_classes)
            or self.data_classes
            != tuple(item for item in _ALL_CLASSES if item in self.data_classes)
        ):
            raise _InvalidEvidencePolicyError("Evidence policy is not canonical.")
        if self.mode is _EvidenceMode.TERMINAL_ONLY and (
            self.report is not _EvidenceRequirement.DISABLED
            or self.failure_details is not _EvidenceRequirement.DISABLED
        ):
            raise _InvalidEvidencePolicyError(
                "Terminal-only mode requires disabled evidence writers."
            )
        if self.failure_details is not _EvidenceRequirement.DISABLED and not self.data_classes:
            raise _InvalidEvidencePolicyError(
                "Enabled failure details require authorized data classes."
            )

    def permits(self, data_class: _EvidenceClass) -> bool:
        return (
            type(data_class) is _EvidenceClass
            and self.mode is _EvidenceMode.LOCAL_ARTIFACTS
            and self.failure_details is not _EvidenceRequirement.DISABLED
            and data_class in self.data_classes
        )


def _mapping(value: object, allowed: frozenset[str]) -> dict[str, object]:
    if not isinstance(value, dict):
        raise _InvalidEvidencePolicyError("Evidence settings must be a mapping.")
    result: dict[str, object] = {}
    for key, item in value.items():
        if type(key) is not str or key not in allowed:
            raise _InvalidEvidencePolicyError("Unknown or invalid evidence setting.")
        result[key] = item
    return result


_EnumT = TypeVar("_EnumT", bound=StrEnum)


def _enum_value(value: object, kind: type[_EnumT]) -> _EnumT:
    if type(value) is not str:
        raise _InvalidEvidencePolicyError("Invalid evidence setting value.")
    try:
        return kind(value)
    except ValueError:
        raise _InvalidEvidencePolicyError("Invalid evidence setting value.") from None


def _parse_evidence_policy(value: object = _ABSENT) -> _EvidencePolicy:
    if value is _ABSENT:
        return _EvidencePolicy()
    settings = _mapping(
        value,
        frozenset({"mode", "report", "failure-details", "data-classes", "limits"}),
    )
    raw_classes = settings.get("data-classes", [item.value for item in _ALL_CLASSES])
    if type(raw_classes) is not list:
        raise _InvalidEvidencePolicyError("Evidence data classes must be a list.")
    selected = tuple(_enum_value(item, _EvidenceClass) for item in raw_classes)
    if len(set(selected)) != len(selected):
        raise _InvalidEvidencePolicyError("Duplicate evidence data class.")
    raw_limits = _mapping(
        settings.get("limits", {}),
        frozenset(
            {"rows-per-check", "rows-per-run", "bytes-per-check", "bytes-per-run", "value-bytes"}
        ),
    )
    defaults = _EvidenceLimits()

    def limit(key: str, default: int) -> int:
        return _positive_limit(raw_limits.get(key, default))

    return _EvidencePolicy(
        mode=_enum_value(settings.get("mode", "local_artifacts"), _EvidenceMode),
        report=_enum_value(settings.get("report", "disabled"), _EvidenceRequirement),
        failure_details=_enum_value(
            settings.get("failure-details", "disabled"), _EvidenceRequirement
        ),
        data_classes=tuple(item for item in _ALL_CLASSES if item in selected),
        limits=_EvidenceLimits(
            rows_per_check=limit("rows-per-check", defaults.rows_per_check),
            rows_per_run=limit("rows-per-run", defaults.rows_per_run),
            bytes_per_check=limit("bytes-per-check", defaults.bytes_per_check),
            bytes_per_run=limit("bytes-per-run", defaults.bytes_per_run),
            value_bytes=limit("value-bytes", defaults.value_bytes),
        ),
    )
