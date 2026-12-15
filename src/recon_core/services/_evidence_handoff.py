"""Invocation-owned check-local capture and confirmed-release retention."""

from collections.abc import Mapping
from dataclasses import dataclass

from recon_core._run_control import _RunControl
from recon_core.artifacts import LoadedCompiledCheck, LoadedCompiledChecksArtifact
from recon_core.check_engine._evidence import _EvidenceCapture
from recon_core.check_engine.models import CheckResult, CheckStatus, RunResult
from recon_core.config._evidence_policy import _EvidencePolicy
from recon_core.evidence._budget import _CheckEvidenceBudget, _EvidenceBudget, _EvidenceBudgetError
from recon_core.evidence._encoding import _EvidenceEncodingError
from recon_core.evidence._models import _InvalidFailureEvidenceError
from recon_core.evidence._retention import (
    _retain_check_detail,
    _RetainedCheckEvidence,
    _RetentionReason,
    _SealedEvidence,
    _unavailable_detail,
    _validate_key_detail_count,
)


@dataclass(slots=True, repr=False)
class _PendingEvidence:
    check: LoadedCompiledCheck
    ordinal: int
    capture: _EvidenceCapture
    budget: _CheckEvidenceBudget
    confirmed_result: CheckResult | None = None


def _key_count(check: LoadedCompiledCheck) -> int:
    operation = check.plan.operations[0]
    if check.check_type == "grouped_aggregate_diff":
        keys = operation.get("group_by")
    elif check.check_type in ("row_count_diff", "sum_diff"):
        return 0
    else:
        identity = operation.get("identity")
        keys = identity.get("keys") if isinstance(identity, Mapping) else None
    if type(keys) is not list or not keys:
        raise _InvalidFailureEvidenceError("Invalid evidence identity shape.")
    return len(keys)


class _EvidenceHandoff:
    """One serial invocation owner, never an independent execution scheduler."""

    def __init__(
        self,
        invocation_id: str,
        policy: _EvidencePolicy,
        artifacts: tuple[LoadedCompiledChecksArtifact, ...],
        *,
        control: _RunControl | None = None,
    ) -> None:
        self._invocation_id = invocation_id
        self._policy = policy
        self._control = control
        checks = tuple(check for artifact in artifacts for check in artifact.checks)
        self._checks = {check.id: (ordinal, check) for ordinal, check in enumerate(checks, 1)}
        if len(self._checks) != len(checks):
            raise _InvalidFailureEvidenceError("Duplicate evidence plan identity.")
        self._budget = _EvidenceBudget(policy.limits)
        self._active: _PendingEvidence | None = None
        self._seen: set[str] = set()
        self._records: dict[int, tuple[CheckResult, _RetainedCheckEvidence]] = {}
        self._sealed = False

    def _stopped(self) -> bool:
        return self._control is not None and self._control.observe() is not None

    def begin(self, check: LoadedCompiledCheck) -> _EvidenceCapture:
        entry = self._checks.get(check.id)
        if (
            self._sealed
            or self._active is not None
            or check.id in self._seen
            or entry is None
            or entry[1] is not check
        ):
            raise _InvalidFailureEvidenceError("Evidence check ownership does not match.")
        allocation = self._budget.begin_check()
        capture = _EvidenceCapture(check, self._policy, budget=allocation)
        self._active = _PendingEvidence(check, entry[0], capture, allocation)
        self._seen.add(check.id)
        return capture

    def confirm(self, check: LoadedCompiledCheck, result: CheckResult) -> None:
        """Called only by the actual bound runner after verified successful cleanup."""
        active = self._active
        if (
            self._sealed
            or active is None
            or active.check is not check
            or active.confirmed_result is not None
            or type(result) is not CheckResult
            or result.check_id != check.id
            or result.check_type != check.check_type
            or result.contract_name != check.contract_name
            or result.status is not CheckStatus.FAIL
            or result.executed is not True
        ):
            raise _InvalidFailureEvidenceError("Evidence result ownership does not match.")
        active.confirmed_result = result

    def finish(
        self, check: LoadedCompiledCheck, capture: _EvidenceCapture, result: CheckResult | None
    ) -> None:
        active = self._active
        if (
            self._sealed
            or active is None
            or active.check is not check
            or active.capture is not capture
        ):
            raise _InvalidFailureEvidenceError("Evidence allocation ownership does not match.")
        try:
            pending = capture.close(check)
            if result is None or active.confirmed_result is not result or self._stopped():
                active.budget.finish(rows=0, encoded_bytes=0)
                return
            detail = pending or _unavailable_detail(self._policy)
            rows, _, encoded = active.budget.remaining
            try:
                _validate_key_detail_count(check.check_type, detail, result.failure_count)
                record = _retain_check_detail(
                    invocation_id=self._invocation_id,
                    check_ref=active.ordinal,
                    check_type=check.check_type,
                    key_count=_key_count(check),
                    detail=detail,
                    policy=self._policy,
                    rows=rows,
                    available_bytes=encoded,
                )
                if self._stopped():
                    active.budget.finish(rows=0, encoded_bytes=0)
                    return
                active.budget.finish(
                    rows=len(record.detail.units), encoded_bytes=record.encoded_bytes
                )
            except (_InvalidFailureEvidenceError, _EvidenceEncodingError, _EvidenceBudgetError):
                # Retention never upgrades uncertain transport or malformed
                # evidence to a value. Primary comparison remains authoritative.
                active.budget.finish(rows=0, encoded_bytes=0)
                if self._stopped():
                    return
                record = _RetainedCheckEvidence(
                    active.ordinal,
                    check.check_type,
                    _unavailable_detail(self._policy),
                    0,
                    _RetentionReason.INVALID_DETAIL,
                    invocation_id=self._invocation_id,
                )
            self._records[active.ordinal] = (result, record)
        finally:
            self._active = None

    def seal(self, result: RunResult | None, *, complete: bool) -> _SealedEvidence:
        if self._sealed:
            raise _InvalidFailureEvidenceError("Evidence invocation is already sealed.")
        self._sealed = True
        if self._active is not None:
            self._active.capture.close(self._active.check)
            self._active.budget.finish(rows=0, encoded_bytes=0)
            self._active = None
            complete = False
        records: tuple[_RetainedCheckEvidence, ...] = ()
        if complete and result is not None and result.run_id == self._invocation_id:
            checks = tuple(
                check for contract in result.contract_results for check in contract.check_results
            )
            if len(checks) == len(self._checks) and all(
                0 < ordinal <= len(checks) and checks[ordinal - 1] is confirmed
                for ordinal, (confirmed, _) in self._records.items()
            ):
                records = tuple(
                    record
                    for _, record in sorted(
                        self._records.values(), key=lambda pair: pair[1].check_ref
                    )
                )
        self._records.clear()
        self._checks.clear()
        return _SealedEvidence(self._invocation_id, self._policy, records)
