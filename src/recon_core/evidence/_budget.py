"""Invocation-local evidence accounting, not native memory enforcement."""

from dataclasses import dataclass

from recon_core.config._evidence_policy import _EvidenceLimits


class _EvidenceBudgetError(ValueError):
    """Invalid private accounting operation."""


def _nonnegative(value: object) -> int:
    if type(value) is not int or value < 0:
        raise _EvidenceBudgetError("Invalid evidence budget amount.")
    return value


def _logical_row_bytes(payload_widths: tuple[int, ...]) -> int:
    return 9 + sum(9 + _nonnegative(width) for width in payload_widths)


def _candidate_limit(
    row_allowance: int,
    available_bytes: int,
    width: int,
    overhead: int,
    partitions: int,
) -> int:
    for amount in (row_allowance, available_bytes, width, overhead, partitions):
        _nonnegative(amount)
    if width == 0 or partitions not in (1, 5):
        raise _EvidenceBudgetError("Invalid evidence candidate shape.")
    # Exact integer arithmetic; no native LIMIT is issued here.
    available_candidates = max(0, available_bytes - overhead) // (partitions * width)
    return max(0, min(row_allowance, available_candidates - 1))


@dataclass(frozen=True, slots=True, eq=False)
class _TransportReservation:
    maximum: int


class _EvidenceBudget:
    """One private owner for the existing serial invocation."""

    def __init__(self, limits: _EvidenceLimits) -> None:
        if type(limits) is not _EvidenceLimits:
            raise _EvidenceBudgetError("Invalid evidence limits.")
        self._limits = limits
        self._rows = 0
        self._transport = 0
        self._encoded = 0
        self._active: _CheckEvidenceBudget | None = None

    def begin_check(self) -> "_CheckEvidenceBudget":
        if self._active is not None:
            raise _EvidenceBudgetError("An evidence check allocation is already active.")
        self._active = _CheckEvidenceBudget(self)
        return self._active


class _CheckEvidenceBudget:
    """A single active check; settle native reservations before retention."""

    def __init__(self, owner: _EvidenceBudget) -> None:
        self._owner = owner
        self._transport = 0
        self._reservation: _TransportReservation | None = None
        self._uncertain = False

    @property
    def limits(self) -> _EvidenceLimits:
        return self._owner._limits

    def _verify_active(self) -> None:
        if self._owner._active is not self:
            raise _EvidenceBudgetError("Evidence check allocation is not active.")

    @property
    def remaining(self) -> tuple[int, int, int]:
        self._verify_active()
        owner = self._owner
        limits = owner._limits
        pending = 0 if self._reservation is None else self._reservation.maximum
        return (
            min(limits.rows_per_check, limits.rows_per_run - owner._rows),
            min(limits.bytes_per_check - self._transport, limits.bytes_per_run - owner._transport)
            - pending,
            min(limits.bytes_per_check, limits.bytes_per_run - owner._encoded),
        )

    def reserve_transport(self, maximum: int) -> _TransportReservation:
        self._verify_active()
        if self._uncertain or self._reservation is not None:
            raise _EvidenceBudgetError("Evidence transport reservation is unavailable.")
        remaining_rows, remaining_transport, remaining_encoded = self.remaining
        if remaining_rows == 0 or remaining_encoded == 0:
            raise _EvidenceBudgetError("Evidence retention allowance is exhausted.")
        if not 0 < _nonnegative(maximum) <= remaining_transport:
            raise _EvidenceBudgetError("Evidence transport exceeds remaining allowance.")
        self._reservation = _TransportReservation(maximum)
        return self._reservation

    def settle_transport(self, ticket: _TransportReservation, consumed: int | None) -> None:
        self._verify_active()
        reservation = self._reservation
        if reservation is None or ticket is not reservation:
            raise _EvidenceBudgetError("Invalid evidence transport reservation.")
        malformed = consumed is not None and (
            type(consumed) is not int or not 0 <= consumed <= reservation.maximum
        )
        if consumed is None or malformed:
            self._uncertain = True
            charge = reservation.maximum
        else:
            charge = consumed
        self._transport += charge
        self._owner._transport += charge
        self._reservation = None
        if malformed:
            raise _EvidenceBudgetError("Evidence transport consumption could not be verified.")

    def finish(self, *, rows: int, encoded_bytes: int) -> None:
        """Commit complete retained rows once; caller must prove trusted release."""
        self._verify_active()
        if self._reservation is not None:
            self.settle_transport(self._reservation, None)
        remaining_rows, _, remaining_bytes = self.remaining
        if (
            _nonnegative(rows) > remaining_rows
            or _nonnegative(encoded_bytes) > remaining_bytes
            or (rows == 0) != (encoded_bytes == 0)
            or (self._uncertain and rows != 0)
        ):
            raise _EvidenceBudgetError("Evidence retention exceeds or lacks verified allowance.")
        self._owner._rows += rows
        self._owner._encoded += encoded_bytes
        self._owner._active = None
