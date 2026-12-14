"""Pure, bounded CSV preflight and streaming of confirmed retained records."""

import re
from collections.abc import Iterator

from recon_core.config._evidence_policy import _EvidenceClass, _EvidencePolicy, _EvidenceRequirement
from recon_core.evidence._encoding import _encode_csv_row, _EvidenceEncodingError
from recon_core.evidence._models import (
    _DistinctFailureIdentities,
    _EvidenceCoverage,
    _FailureDetail,
    _GroupUnit,
    _KeyUnit,
)
from recon_core.evidence._retention import (
    _csv_layout,
    _encode_unit_row,
    _field,
    _invalid,
    _RetainedCheckEvidence,
    _RetentionReason,
    _SealedEvidence,
    _validate_detail,
)


def _validate_sealed(sealed: _SealedEvidence) -> None:
    if (
        type(sealed) is not _SealedEvidence
        or type(sealed.invocation_id) is not str
        or re.fullmatch(r"run-[0-9a-f]{32}", sealed.invocation_id) is None
        or type(sealed.policy) is not _EvidencePolicy
        or type(sealed.records) is not tuple
        or (sealed.records and sealed.policy.failure_details is _EvidenceRequirement.DISABLED)
    ):
        raise _invalid()


def _validate_record(sealed: _SealedEvidence, record: _RetainedCheckEvidence) -> None:
    if (
        type(record) is not _RetainedCheckEvidence
        or type(record.invocation_id) is not str
        or record.invocation_id != sealed.invocation_id
        or type(record.detail) is not _FailureDetail
    ):
        raise _invalid()
    _validate_detail(
        invocation_id=sealed.invocation_id,
        check_ref=record.check_ref,
        check_type=record.check_type,
        detail=record.detail,
        policy=sealed.policy,
        rows=len(record.detail.units) if type(record.detail.units) is tuple else 0,
        available_bytes=record.encoded_bytes,
    )
    if not record.detail.units:
        if (
            record.encoded_bytes != 0
            or record.key_count is not None
            or type(record.reason) is not _RetentionReason
            or record.detail.coverage is not _EvidenceCoverage.UNKNOWN
        ):
            raise _invalid()
        _field(record.detail.total_units, sealed.policy, _EvidenceClass.COUNTS)
        return
    if (
        type(record.key_count) is not int
        or record.encoded_bytes <= 0
        or not 0 <= record.key_count <= record.encoded_bytes
        or (record.reason is not None and record.reason is not _RetentionReason.BUDGET_LIMITED)
        or (
            record.reason is _RetentionReason.BUDGET_LIMITED
            and record.detail.coverage is _EvidenceCoverage.COMPLETE
        )
    ):
        raise _invalid()
    # Reject malformed arity before allocating generated column names. The
    # retained arity is authoritative; the row can only confirm its shape.
    first = record.detail.units[0]
    if (type(first) is _KeyUnit or type(first) is _GroupUnit) and (
        type(first.keys) is not tuple or len(first.keys) != record.key_count
    ):
        raise _invalid()


def _record_chunks(sealed: _SealedEvidence, record: _RetainedCheckEvidence) -> Iterator[bytes]:
    _validate_record(sealed, record)
    if not record.detail.units or record.key_count is None:
        raise _invalid()
    try:
        columns, prefix = _csv_layout(
            sealed.invocation_id,
            record.check_ref,
            record.check_type,
            record.key_count,
            record.detail,
            sealed.policy,
        )
        remaining = record.encoded_bytes
        header = _encode_csv_row(columns, available_bytes=remaining)
        if header is None:
            raise _invalid()
        remaining -= len(header)
        yield header
        identities = _DistinctFailureIdentities()
        for unit in record.detail.units:
            row = _encode_unit_row(
                columns,
                prefix,
                unit,
                record.key_count,
                sealed.policy,
                available_bytes=remaining,
                identities=identities,
            )
            if row is None:
                raise _invalid()
            remaining -= len(row)
            yield row
        if remaining != 0:
            raise _invalid()
    except _EvidenceEncodingError:
        raise _invalid() from None


def _prepare_failure_csv_batch(sealed: _SealedEvidence) -> tuple[_RetainedCheckEvidence, ...]:
    """Validate the whole eligible batch before the first output stage.

    Re-encode bounded records without caching a second payload. Unavailable
    records have no stream. A malformed late record invalidates the batch.
    """
    _validate_sealed(sealed)
    previous = rows = encoded = 0
    eligible = []
    for record in sealed.records:
        _validate_record(sealed, record)
        if record.check_ref <= previous:
            raise _invalid()
        previous = record.check_ref
        rows += len(record.detail.units)
        encoded += record.encoded_bytes
        if rows > sealed.policy.limits.rows_per_run or encoded > sealed.policy.limits.bytes_per_run:
            raise _invalid()
        if record.detail.units:
            for _ in _record_chunks(sealed, record):
                pass
            eligible.append(record)
    return tuple(eligible)


def _failure_csv_chunks(sealed: _SealedEvidence, record: _RetainedCheckEvidence) -> Iterator[bytes]:
    """Stream one preflighted record; the writer must exhaust and count it.

    The caller must preflight the batch before creating any file, then discard
    an owned stage on stream failure or actual byte-count disagreement.
    """
    _validate_sealed(sealed)
    if not any(candidate is record for candidate in sealed.records):
        raise _invalid()
    yield from _record_chunks(sealed, record)
