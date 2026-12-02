"""Private typed failure facts, separate from public check outcomes."""

from decimal import Decimal
from typing import Protocol

from recon_core.artifacts import LoadedCompiledCheck
from recon_core.check_engine.models import CheckResult
from recon_core.config._evidence_policy import (
    _EvidenceClass,
    _EvidencePolicy,
    _EvidenceRequirement,
)
from recon_core.evidence._budget import _CheckEvidenceBudget
from recon_core.evidence._encoding import _encode_field, _OmittedValue
from recon_core.evidence._models import (
    _EvidenceCoverage,
    _EvidenceValue,
    _FailureDetail,
    _InvalidFailureEvidenceError,
    _SummaryUnit,
)


class _EvidenceCapture:
    """Pending check-local facts; invocation retention requires confirmed release."""

    def __init__(
        self,
        check: LoadedCompiledCheck,
        policy: _EvidencePolicy,
        *,
        budget: _CheckEvidenceBudget | None = None,
    ) -> None:
        if budget is not None and budget.limits != policy.limits:
            raise _InvalidFailureEvidenceError("Evidence policy and budget do not match.")
        self._budget = budget
        self._check = check
        self._policy = policy
        self._detail: _FailureDetail | None = None
        self._closed = False

    @property
    def policy(self) -> _EvidencePolicy:
        return self._policy

    def acquisition_budget(
        self, check: LoadedCompiledCheck, *classes: _EvidenceClass
    ) -> _CheckEvidenceBudget | None:
        if (
            self.enabled_for(check)
            and self._budget is not None
            and any(self.policy.permits(kind) for kind in classes)
            and all(self._budget.remaining)
        ):
            return self._budget
        return None

    @property
    def detail(self) -> _FailureDetail | None:
        return self._detail

    def enabled_for(self, check: LoadedCompiledCheck) -> bool:
        if check is not self._check:
            raise _InvalidFailureEvidenceError("Evidence check ownership does not match.")
        return not self._closed and self.policy.failure_details is not _EvidenceRequirement.DISABLED

    def record(self, check: LoadedCompiledCheck, detail: _FailureDetail) -> None:
        if not self.enabled_for(check) or self._detail is not None:
            raise _InvalidFailureEvidenceError("Evidence capture is not available.")
        self._detail = detail

    def close(self, check: LoadedCompiledCheck) -> _FailureDetail | None:
        """Consume pending values once; a closed capture cannot accept new facts."""
        if self._closed or check is not self._check:
            raise _InvalidFailureEvidenceError("Evidence capture ownership does not match.")
        detail = self._detail
        self._detail = None
        self._budget = None
        self._closed = True
        return detail


class _EvidenceOwner(Protocol):
    """Private invocation collaborator; no public execution or writer API."""

    def begin(self, check: LoadedCompiledCheck) -> _EvidenceCapture: ...

    def finish(
        self, check: LoadedCompiledCheck, capture: _EvidenceCapture, result: CheckResult | None
    ) -> None: ...


def _authorized_value(
    value: _EvidenceValue, policy: _EvidencePolicy, kind: _EvidenceClass
) -> _EvidenceValue:
    if not policy.permits(kind):
        return _OmittedValue.POLICY
    encoded = _encode_field(value, value_bytes=policy.limits.value_bytes)
    if encoded.startswith("omitted:"):
        return _OmittedValue(encoded.removeprefix("omitted:"))
    return value


def _authorized_total(total: int | _OmittedValue, policy: _EvidencePolicy) -> int | _OmittedValue:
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
