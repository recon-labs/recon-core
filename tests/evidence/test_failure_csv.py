"""Independent CSV oracle for retained failure evidence."""

import csv
import io
import json
import math
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from recon_core.config._evidence_policy import _EvidencePolicy, _parse_evidence_policy
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._failure_csv import _failure_csv_chunks, _prepare_failure_csv_batch
from recon_core.evidence._models import (
    _EvidenceCoverage,
    _FailureDetail,
    _GroupCategory,
    _GroupUnit,
    _InvalidFailureEvidenceError,
    _KeyUnit,
    _SummaryUnit,
)
from recon_core.evidence._retention import (
    _retain_check_detail,
    _RetainedCheckEvidence,
    _SealedEvidence,
)

_RUN = "run-" + "a" * 32
_OTHER = "run-" + "b" * 32
_POLICY = _parse_evidence_policy({"failure-details": "required"})
_HEADER = ["invocation_id", "check_ref", "encoding_version", "check_type", "total_failure_units"]


def _retain(
    kind: str,
    arity: int,
    units: tuple[_SummaryUnit | _KeyUnit | _GroupUnit, ...],
    *,
    policy: _EvidencePolicy = _POLICY,
    ordinal: int = 1,
    invocation_id: str = _RUN,
    total: int | _OmittedValue = 1,
    coverage: _EvidenceCoverage = _EvidenceCoverage.COMPLETE,
    byte_limit: int | None = None,
    row_limit: int | None = None,
) -> _RetainedCheckEvidence:
    return _retain_check_detail(
        invocation_id=invocation_id,
        check_ref=ordinal,
        check_type=kind,
        key_count=arity,
        detail=_FailureDetail(total, units, coverage),
        policy=policy,
        rows=row_limit if row_limit is not None else policy.limits.rows_per_check,
        available_bytes=byte_limit if byte_limit is not None else policy.limits.bytes_per_check,
    )


def _csv_bytes(rows: list[list[str]]) -> bytes:
    output = io.StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerows(rows)
    return output.getvalue().encode("utf-8")


@pytest.mark.parametrize(
    ("kind", "arity", "unit", "columns", "fields"),
    [
        (
            "row_count_diff",
            0,
            _SummaryUnit(4, 3, 1),
            ["source", "target", "difference"],
            ["int:4", "int:3", "int:1"],
        ),
        (
            "sum_diff",
            0,
            _SummaryUnit(Decimal("-0.00"), Decimal("1.20"), Decimal("-1.20")),
            ["source", "target", "difference"],
            ["decimal:-0.00", "decimal:1.20", "decimal:-1.20"],
        ),
        (
            "sum_diff",
            0,
            _SummaryUnit(-0.0, 1.0, -1.0),
            ["source", "target", "difference"],
            ["float:-0.0", "float:1.0", "float:-1.0"],
        ),
        (
            "sum_diff",
            0,
            _SummaryUnit(None, 4, None),
            ["source", "target", "difference"],
            ["null:", "int:4", "null:"],
        ),
        ("null_source_keys", 2, _KeyUnit((None, "")), ["key_1", "key_2"], ["null:", 'text:""']),
        ("null_target_keys", 2, _KeyUnit((None, True)), ["key_1", "key_2"], ["null:", "bool:true"]),
        (
            "duplicate_source_keys",
            2,
            _KeyUnit((-5, False), 3),
            ["key_1", "key_2", "occurrences"],
            ["int:-5", "bool:false", "int:3"],
        ),
        (
            "duplicate_target_keys",
            2,
            _KeyUnit(("=1+1", "@cmd"), 2),
            ["key_1", "key_2", "occurrences"],
            ['text:"=1+1"', 'text:"@cmd"', "int:2"],
        ),
        (
            "missing_keys",
            2,
            _KeyUnit(("+cmd", "-cmd")),
            ["key_1", "key_2"],
            ['text:"+cmd"', 'text:"-cmd"'],
        ),
        (
            "extra_keys",
            2,
            _KeyUnit(('é,"\n', _OmittedValue.WIDTH)),
            ["key_1", "key_2"],
            ['text:"\\u00e9,\\"\\n"', "omitted:width"],
        ),
        (
            "grouped_aggregate_diff",
            2,
            _GroupUnit((Decimal("1.20"), -0.0), _GroupCategory.OUTSIDE_TOLERANCE, 5, 4, 1),
            ["key_1", "key_2", "category", "source", "target", "difference"],
            ["decimal:1.20", "float:-0.0", "outside_tolerance", "int:5", "int:4", "int:1"],
        ),
    ],
)
@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_failure_detail_encoding_and_policy(
    tmp_path: Path,
    kind: str,
    arity: int,
    unit: _SummaryUnit | _KeyUnit | _GroupUnit,
    columns: list[str],
    fields: list[str],
) -> None:
    record = _retain(kind, arity, (unit,))
    assert record.key_count == arity
    assert record.invocation_id == _RUN
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    expected = [_HEADER + columns, [_RUN, "1", "1", kind, "int:1"] + fields]
    path = tmp_path / "check-1.csv"
    with path.open("wb") as stream:
        for chunk in _failure_csv_chunks(sealed, record):
            assert chunk.endswith(b"\n")
            assert stream.write(chunk) == len(chunk)
    actual = path.read_bytes()
    assert actual == _csv_bytes(expected)
    assert len(actual) == path.stat().st_size == record.encoded_bytes
    rows = list(csv.reader(io.StringIO(actual.decode("utf-8"))))
    assert rows == expected
    for field in rows[1][5:]:
        assert not field.startswith(("=", "+", "-", "@"))
        if field.startswith("text:"):
            assert isinstance(json.loads(field[5:]), str)
        if field == "float:-0.0":
            assert math.copysign(1, float(field[6:])) == -1


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_csv_retention_agreement_and_limits() -> None:
    unit = _KeyUnit(('=é,"\n', _OmittedValue.UNKNOWN))
    kind = "missing_keys"
    full = _retain(kind, 2, (unit,))
    exact = full.encoded_bytes
    assert exact > 0
    for limit in (exact - 1, 0):
        empty = _retain(kind, 2, (unit,), byte_limit=limit)
        assert not empty.detail.units and empty.encoded_bytes == 0
        sealed = _SealedEvidence(_RUN, _POLICY, (empty,))
        assert _prepare_failure_csv_batch(sealed) == ()
        with pytest.raises(_InvalidFailureEvidenceError):
            tuple(_failure_csv_chunks(sealed, empty))
    for limit in (exact, exact + 1):
        record = _retain(kind, 2, (unit,), byte_limit=limit)
        assert record.encoded_bytes == exact
        sealed = _SealedEvidence(_RUN, _POLICY, (record,))
        assert len(b"".join(_failure_csv_chunks(sealed, record))) == exact
    truncated = _retain(kind, 2, (unit, unit), total=2, row_limit=1)
    assert truncated.detail.coverage is _EvidenceCoverage.TRUNCATED
    assert len(truncated.detail.units) == 1

    second = _retain(kind, 2, (unit,), ordinal=2)
    for invalid in (
        replace(second, key_count=1),
        replace(second, encoded_bytes=second.encoded_bytes + 1),
        replace(second, encoded_bytes=second.encoded_bytes - 1),
        replace(second, invocation_id=_OTHER),
        replace(second, check_ref=1),
        replace(second, detail=replace(second.detail, units=(_KeyUnit((1,)),))),
    ):
        with pytest.raises(_InvalidFailureEvidenceError):
            _prepare_failure_csv_batch(_SealedEvidence(_RUN, _POLICY, (full, invalid)))
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(_SealedEvidence(_RUN, _POLICY, (second, full)))
    sealed = _SealedEvidence(_RUN, _POLICY, (full,))
    with pytest.raises(_InvalidFailureEvidenceError):
        tuple(_failure_csv_chunks(sealed, replace(full)))
    assert len(b"".join(_failure_csv_chunks(sealed, full))) == exact


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_csv_cumulative_budget_and_omission_policy() -> None:
    policy = _parse_evidence_policy(
        {
            "failure-details": "required",
            "data-classes": ["keys"],
            "limits": {"rows-per-check": 1, "rows-per-run": 2, "value-bytes": 8},
        }
    )
    unit = _KeyUnit(("é", _OmittedValue.UNSUPPORTED, _OmittedValue.WIDTH))
    records = tuple(
        _retain("extra_keys", 3, (unit,), policy=policy, ordinal=i, total=_OmittedValue.POLICY)
        for i in (1, 2)
    )
    total_bytes = sum(r.encoded_bytes for r in records)
    sealed = _SealedEvidence(_RUN, policy, records)
    assert _prepare_failure_csv_batch(sealed) == records
    assert sum(len(b"".join(_failure_csv_chunks(sealed, r))) for r in records) == total_bytes
    for limits in (
        replace(policy.limits, rows_per_run=1),
        replace(policy.limits, bytes_per_run=total_bytes - 1),
        replace(policy.limits, bytes_per_check=records[0].encoded_bytes - 1),
    ):
        with pytest.raises(_InvalidFailureEvidenceError):
            _prepare_failure_csv_batch(replace(sealed, policy=replace(policy, limits=limits)))
    for value in (float("nan"), float("inf"), Decimal("NaN"), "too-wide-for-policy"):
        invalid = replace(
            records[1], detail=replace(records[1].detail, units=(_KeyUnit((value, None, "")),))
        )
        with pytest.raises(_InvalidFailureEvidenceError):
            _prepare_failure_csv_batch(replace(sealed, records=(records[0], invalid)))
    all_omitted = replace(
        records[1],
        detail=replace(records[1].detail, units=(_KeyUnit((_OmittedValue.POLICY,) * 3),)),
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(records[0], all_omitted)))


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_csv_rejects_malformed_detail_before_layout(monkeypatch: pytest.MonkeyPatch) -> None:
    import recon_core.evidence._failure_csv as formatter

    record = _retain("missing_keys", 1, (_KeyUnit(("key",)),))
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    malformed = replace(record, detail=None)  # type: ignore[arg-type]
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(malformed,)))

    def unexpected_layout(*args: object, **kwargs: object) -> None:
        pytest.fail("Malformed arity must not reach column allocation")

    monkeypatch.setattr(formatter, "_csv_layout", unexpected_layout)
    malformed = replace(
        record,
        key_count=record.encoded_bytes + 1,
        detail=replace(record.detail, units=(_SummaryUnit(1, 2, -1),)),
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(malformed,)))


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("kind", "arity", "units", "total", "coverage"),
    [
        (
            "row_count_diff",
            0,
            (_SummaryUnit(8, 7, 1), _SummaryUnit(8, 7, 1)),
            2,
            _EvidenceCoverage.COMPLETE,
        ),
        (
            "sum_diff",
            0,
            (_SummaryUnit(8, 7, 1),),
            2,
            _EvidenceCoverage.TRUNCATED,
        ),
        (
            "missing_keys",
            1,
            (_KeyUnit((8,)),),
            1,
            _EvidenceCoverage.TRUNCATED,
        ),
    ],
)
@pytest.mark.parametrize("boundary", ("retention", "preflight"))
def test_csv_rejects_contradictory_failure_units(
    boundary: str,
    kind: str,
    arity: int,
    units: tuple[_SummaryUnit | _KeyUnit, ...],
    total: int,
    coverage: _EvidenceCoverage,
) -> None:
    if boundary == "retention":
        with pytest.raises(_InvalidFailureEvidenceError):
            _retain(kind, arity, units, total=total, coverage=coverage)
        return

    # The forged record has exactly the right serialized byte count,
    # so a byte-count check alone cannot prove the failure-unit semantics.
    valid = _retain(kind, arity, units[:1])
    sealed = _SealedEvidence(_RUN, _POLICY, (valid,))
    header, row = tuple(_failure_csv_chunks(sealed, valid))
    invalid = replace(
        valid,
        detail=_FailureDetail(total, units, coverage),
        encoded_bytes=len(header) + len(row) * len(units),
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(invalid,)))
    assert _prepare_failure_csv_batch(sealed) == (valid,)


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("kind", "valid", "invalid", "invalid_fields"),
    [
        (
            "null_source_keys",
            _KeyUnit((None, 2)),
            _KeyUnit((1, 2)),
            ["int:1", "int:2"],
        ),
        (
            "null_target_keys",
            _KeyUnit((None, _OmittedValue.WIDTH)),
            _KeyUnit((1, _OmittedValue.WIDTH)),
            ["int:1", "omitted:width"],
        ),
        (
            "null_source_keys",
            _KeyUnit((None, 2)),
            _KeyUnit((_OmittedValue.UNSUPPORTED, 2)),
            ["omitted:unsupported", "int:2"],
        ),
        (
            "null_target_keys",
            _KeyUnit((1, None)),
            _KeyUnit((1, _OmittedValue.UNSUPPORTED)),
            ["int:1", "omitted:unsupported"],
        ),
        (
            "duplicate_source_keys",
            _KeyUnit((1, 2), 3),
            _KeyUnit((None, 2), 3),
            ["null:", "int:2", "int:3"],
        ),
        (
            "duplicate_target_keys",
            _KeyUnit((1, 2), 3),
            _KeyUnit((1, None), 3),
            ["int:1", "null:", "int:3"],
        ),
        (
            "missing_keys",
            _KeyUnit((1, 2)),
            _KeyUnit((None, 2)),
            ["null:", "int:2"],
        ),
        (
            "extra_keys",
            _KeyUnit((1, 2)),
            _KeyUnit((1, None)),
            ["int:1", "null:"],
        ),
    ],
)
@pytest.mark.parametrize("boundary", ("retention", "preflight"))
def test_csv_rejects_contradictory_key_identity(
    kind: str,
    valid: _KeyUnit,
    invalid: _KeyUnit,
    invalid_fields: list[str],
    boundary: str,
) -> None:
    record = _retain(kind, 2, (valid,))
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    if boundary == "retention":
        with pytest.raises(_InvalidFailureEvidenceError):
            _retain(kind, 2, (invalid,))
        return

    # Independent CSV oracle: the invalid row has the exact byte count,
    # valid arity, authorized data classes and an applicable check type.
    columns = _HEADER + ["key_1", "key_2"]
    if kind.startswith("duplicate"):
        columns.append("occurrences")
    payload = _csv_bytes([columns, [_RUN, "1", "1", kind, "int:1", *invalid_fields]])
    malformed = replace(
        record,
        detail=replace(record.detail, units=(invalid,)),
        encoded_bytes=len(payload),
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(malformed,)))


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("kind", "unit"),
    [
        ("null_source_keys", _KeyUnit((_OmittedValue.UNKNOWN, 2))),
        ("null_target_keys", _KeyUnit((None, _OmittedValue.WIDTH))),
        ("missing_keys", _KeyUnit((_OmittedValue.UNKNOWN, 2))),
        ("null_source_keys", _KeyUnit((None, _OmittedValue.UNSUPPORTED))),
        ("null_target_keys", _KeyUnit((_OmittedValue.UNKNOWN, 1))),
        ("missing_keys", _KeyUnit((_OmittedValue.UNSUPPORTED, 2))),
        ("extra_keys", _KeyUnit((1, _OmittedValue.UNSUPPORTED))),
        ("extra_keys", _KeyUnit((1, _OmittedValue.WIDTH))),
    ],
)
def test_csv_preserves_valid_key_identity_omissions(kind: str, unit: _KeyUnit) -> None:
    record = _retain(kind, 2, (unit,))
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert record.detail.units == (unit,)
    assert _prepare_failure_csv_batch(sealed) == (record,)
    assert len(b"".join(_failure_csv_chunks(sealed, record))) == record.encoded_bytes


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("category", "source", "target", "difference", "fields"),
    [
        (_GroupCategory.SOURCE_ONLY, 5, 4, None, ["int:5", "int:4", "null:"]),
        (_GroupCategory.SOURCE_ONLY, 5, None, 1, ["int:5", "null:", "int:1"]),
        (_GroupCategory.TARGET_ONLY, 5, 4, None, ["int:5", "int:4", "null:"]),
        (_GroupCategory.TARGET_ONLY, None, 4, -4, ["null:", "int:4", "int:-4"]),
        (_GroupCategory.NULL_MISMATCH, None, None, None, ["null:", "null:", "null:"]),
        (_GroupCategory.NULL_MISMATCH, 5, 4, None, ["int:5", "int:4", "null:"]),
        (_GroupCategory.NULL_MISMATCH, None, 4, -4, ["null:", "int:4", "int:-4"]),
        (_GroupCategory.OUTSIDE_TOLERANCE, None, 4, 1, ["null:", "int:4", "int:1"]),
        (_GroupCategory.OUTSIDE_TOLERANCE, 5, None, 1, ["int:5", "null:", "int:1"]),
        (_GroupCategory.OUTSIDE_TOLERANCE, 5, 4, None, ["int:5", "int:4", "null:"]),
        (_GroupCategory.OUTSIDE_TOLERANCE, 5, 5, 0, ["int:5", "int:5", "int:0"]),
        (
            _GroupCategory.SOURCE_ONLY,
            5,
            _OmittedValue.UNSUPPORTED,
            None,
            ["int:5", "omitted:unsupported", "null:"],
        ),
        (
            _GroupCategory.TARGET_ONLY,
            _OmittedValue.UNSUPPORTED,
            4,
            None,
            ["omitted:unsupported", "int:4", "null:"],
        ),
        (
            _GroupCategory.NULL_MISMATCH,
            _OmittedValue.UNSUPPORTED,
            4,
            None,
            ["omitted:unsupported", "int:4", "null:"],
        ),
        (
            _GroupCategory.NULL_MISMATCH,
            None,
            4,
            _OmittedValue.UNSUPPORTED,
            ["null:", "int:4", "omitted:unsupported"],
        ),
        (
            _GroupCategory.SOURCE_ONLY,
            5,
            _OmittedValue.WIDTH,
            None,
            ["int:5", "omitted:width", "null:"],
        ),
        (
            _GroupCategory.TARGET_ONLY,
            None,
            4,
            _OmittedValue.WIDTH,
            ["null:", "int:4", "omitted:width"],
        ),
        (
            _GroupCategory.NULL_MISMATCH,
            _OmittedValue.WIDTH,
            4,
            None,
            ["omitted:width", "int:4", "null:"],
        ),
    ],
)
@pytest.mark.parametrize("boundary", ("retention", "preflight"))
def test_csv_rejects_contradictory_group_category(
    category: _GroupCategory,
    source: int | _OmittedValue | None,
    target: int | _OmittedValue | None,
    difference: int | _OmittedValue | None,
    fields: list[str],
    boundary: str,
) -> None:
    kind = "grouped_aggregate_diff"
    valid = _GroupUnit(("g",), _GroupCategory.OUTSIDE_TOLERANCE, 5, 4, 1)
    record = _retain(kind, 1, (valid,))
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    invalid = _GroupUnit(("g",), category, source, target, difference)
    if boundary == "retention":
        with pytest.raises(_InvalidFailureEvidenceError):
            _retain(kind, 1, (invalid,))
        return

    # Independent exact CSV byte oracle, not the validator under test.
    columns = _HEADER + ["key_1", "category", "source", "target", "difference"]
    row = [_RUN, "1", "1", kind, "int:1", 'text:"g"', category.value, *fields]
    malformed = replace(
        record,
        detail=replace(record.detail, units=(invalid,)),
        encoded_bytes=len(_csv_bytes([columns, row])),
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(malformed,)))


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("category", "source", "target", "difference"),
    [
        (_GroupCategory.SOURCE_ONLY, None, None, None),
        (_GroupCategory.TARGET_ONLY, None, 4, None),
        (_GroupCategory.NULL_MISMATCH, None, 4, None),
        (_GroupCategory.NULL_MISMATCH, _OmittedValue.WIDTH, None, None),
        (_GroupCategory.NULL_MISMATCH, _OmittedValue.UNKNOWN, 4, None),
        (_GroupCategory.NULL_MISMATCH, _OmittedValue.UNSUPPORTED, None, None),
        (_GroupCategory.OUTSIDE_TOLERANCE, 5, 4, 1),
        (_GroupCategory.OUTSIDE_TOLERANCE, _OmittedValue.WIDTH, 4, 1),
    ],
)
def test_csv_preserves_valid_group_category_omissions(
    category: _GroupCategory,
    source: int | _OmittedValue | None,
    target: int | None,
    difference: int | None,
) -> None:
    kind = "grouped_aggregate_diff"
    unit = _GroupUnit(("g",), category, source, target, difference)
    record = _retain(kind, 1, (unit,))
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    assert len(b"".join(_failure_csv_chunks(sealed, record))) == record.encoded_bytes

    # The category survives even when policy permits only group keys.
    policy = _parse_evidence_policy({"failure-details": "required", "data-classes": ["keys"]})
    omitted = _GroupUnit(
        ("g",), category, _OmittedValue.POLICY, _OmittedValue.POLICY, _OmittedValue.POLICY
    )
    restricted = _retain(kind, 1, (omitted,), policy=policy, total=_OmittedValue.POLICY)
    sealed = _SealedEvidence(_RUN, policy, (restricted,))
    assert _prepare_failure_csv_batch(sealed) == (restricted,)
    assert len(b"".join(_failure_csv_chunks(sealed, restricted))) == restricted.encoded_bytes


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("kind", "source", "target", "difference", "fields"),
    [
        (
            "row_count_diff",
            2,
            _OmittedValue.UNKNOWN,
            3,
            ["int:2", "omitted:unknown", "int:3"],
        ),
        (
            "row_count_diff",
            _OmittedValue.UNKNOWN,
            2,
            -3,
            ["omitted:unknown", "int:2", "int:-3"],
        ),
        ("row_count_diff", 4, 4, 0, ["int:4", "int:4", "int:0"]),
        ("row_count_diff", 4, 3, 2, ["int:4", "int:3", "int:2"]),
        ("row_count_diff", 4, 4, _OmittedValue.UNKNOWN, ["int:4", "int:4", "omitted:unknown"]),
        ("sum_diff", None, None, None, ["null:", "null:", "null:"]),
        ("sum_diff", 5, 4, None, ["int:5", "int:4", "null:"]),
        ("sum_diff", None, 4, 1, ["null:", "int:4", "int:1"]),
        ("sum_diff", 5, 5, 0, ["int:5", "int:5", "int:0"]),
        ("sum_diff", 5, 5, _OmittedValue.UNKNOWN, ["int:5", "int:5", "omitted:unknown"]),
        (
            "sum_diff",
            _OmittedValue.UNSUPPORTED,
            4,
            None,
            ["omitted:unsupported", "int:4", "null:"],
        ),
        (
            "sum_diff",
            None,
            4,
            _OmittedValue.UNSUPPORTED,
            ["null:", "int:4", "omitted:unsupported"],
        ),
        ("sum_diff", 5, 4, 2, ["int:5", "int:4", "int:2"]),
        (
            "sum_diff",
            Decimal("0.1"),
            Decimal("0.2"),
            Decimal("0.2"),
            ["decimal:0.1", "decimal:0.2", "decimal:0.2"],
        ),
        ("sum_diff", 0.3, 0.1, 0.2, ["float:0.3", "float:0.1", "float:0.2"]),
        (
            "sum_diff",
            5,
            Decimal("4"),
            _OmittedValue.UNKNOWN,
            ["int:5", "decimal:4", "omitted:unknown"],
        ),
        (
            "sum_diff",
            5,
            _OmittedValue.UNKNOWN,
            1.0,
            ["int:5", "omitted:unknown", "float:1.0"],
        ),
        (
            "grouped_aggregate_diff",
            _OmittedValue.UNKNOWN,
            Decimal("4"),
            1,
            ["omitted:unknown", "decimal:4", "int:1"],
        ),
        (
            "grouped_aggregate_diff",
            5.0,
            4,
            _OmittedValue.UNKNOWN,
            ["float:5.0", "int:4", "omitted:unknown"],
        ),
        ("grouped_aggregate_diff", 5, 4, 2, ["int:5", "int:4", "int:2"]),
        (
            "grouped_aggregate_diff",
            5,
            5,
            _OmittedValue.UNKNOWN,
            ["int:5", "int:5", "omitted:unknown"],
        ),
    ],
)
@pytest.mark.parametrize("boundary", ("retention", "preflight"))
def test_csv_rejects_contradictory_numeric_failure_facts(
    kind: str,
    source: int | Decimal | float | _OmittedValue | None,
    target: int | Decimal | float | _OmittedValue | None,
    difference: int | Decimal | float | _OmittedValue | None,
    fields: list[str],
    boundary: str,
) -> None:
    grouped = kind == "grouped_aggregate_diff"
    if grouped:
        valid: _SummaryUnit | _GroupUnit = _GroupUnit(
            ("g",), _GroupCategory.OUTSIDE_TOLERANCE, 5, 4, 1
        )
        invalid: _SummaryUnit | _GroupUnit = _GroupUnit(
            ("g",), _GroupCategory.OUTSIDE_TOLERANCE, source, target, difference
        )
    else:
        valid = _SummaryUnit(5, 4, 1)
        invalid = _SummaryUnit(source, target, difference)
    arity = int(grouped)
    record = _retain(kind, arity, (valid,))
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    if boundary == "retention":
        with pytest.raises(_InvalidFailureEvidenceError):
            _retain(kind, arity, (invalid,))
        return

    columns = (
        _HEADER
        + (["key_1", "category"] if grouped else [])
        + [
            "source",
            "target",
            "difference",
        ]
    )
    row = [_RUN, "1", "1", kind, "int:1"]
    if grouped:
        row += ['text:"g"', "outside_tolerance"]
    malformed = replace(
        record,
        detail=replace(record.detail, units=(invalid,)),
        encoded_bytes=len(_csv_bytes([columns, row + fields])),
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(malformed,)))


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("kind", "unit"),
    [
        ("row_count_diff", _SummaryUnit(2, _OmittedValue.UNKNOWN, 2)),
        ("row_count_diff", _SummaryUnit(_OmittedValue.UNKNOWN, 2, -2)),
        ("row_count_diff", _SummaryUnit(4, 3, _OmittedValue.UNKNOWN)),
        ("row_count_diff", _SummaryUnit(_OmittedValue.UNKNOWN, 3, -2)),
        ("sum_diff", _SummaryUnit(None, 4, None)),
        ("sum_diff", _SummaryUnit(_OmittedValue.UNSUPPORTED, None, None)),
        ("sum_diff", _SummaryUnit(_OmittedValue.WIDTH, None, None)),
        ("sum_diff", _SummaryUnit(4, None, None)),
        ("sum_diff", _SummaryUnit(Decimal("-0.00"), Decimal("1.20"), Decimal("-1.20"))),
        ("sum_diff", _SummaryUnit(-0.0, 1.0, -1.0)),
        ("sum_diff", _SummaryUnit(0.3, 0.1, 0.3 - 0.1)),
        ("sum_diff", _SummaryUnit(Decimal("5"), Decimal("4"), _OmittedValue.UNKNOWN)),
        ("sum_diff", _SummaryUnit(5, _OmittedValue.UNKNOWN, 1)),
        (
            "grouped_aggregate_diff",
            _GroupUnit(("g",), _GroupCategory.OUTSIDE_TOLERANCE, _OmittedValue.UNKNOWN, 4.0, 1.0),
        ),
        ("sum_diff", _SummaryUnit(5, 4, _OmittedValue.UNKNOWN)),
        (
            "grouped_aggregate_diff",
            _GroupUnit(("g",), _GroupCategory.OUTSIDE_TOLERANCE, 5, 4, _OmittedValue.UNKNOWN),
        ),
    ],
)
def test_csv_preserves_valid_numeric_failure_facts(
    kind: str, unit: _SummaryUnit | _GroupUnit
) -> None:
    record = _retain(kind, int(type(unit) is _GroupUnit), (unit,))
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    assert len(b"".join(_failure_csv_chunks(sealed, record))) == record.encoded_bytes


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("kind", "columns", "first", "second", "different", "first_fields", "second_fields"),
    [
        (
            "missing_keys",
            ["key_1"],
            _KeyUnit(("a",)),
            _KeyUnit(("a",)),
            _KeyUnit(("b",)),
            ['text:"a"'],
            ['text:"a"'],
        ),
        (
            "extra_keys",
            ["key_1"],
            _KeyUnit(("a",)),
            _KeyUnit(("a",)),
            _KeyUnit(("b",)),
            ['text:"a"'],
            ['text:"a"'],
        ),
        (
            "duplicate_source_keys",
            ["key_1", "occurrences"],
            _KeyUnit(("a",), 2),
            _KeyUnit(("a",), 3),
            _KeyUnit(("b",), 3),
            ['text:"a"', "int:2"],
            ['text:"a"', "int:3"],
        ),
        (
            "duplicate_target_keys",
            ["key_1", "occurrences"],
            _KeyUnit(("a",), 2),
            _KeyUnit(("a",), 3),
            _KeyUnit(("b",), 3),
            ['text:"a"', "int:2"],
            ['text:"a"', "int:3"],
        ),
        (
            "grouped_aggregate_diff",
            ["key_1", "category", "source", "target", "difference"],
            _GroupUnit(("a",), _GroupCategory.SOURCE_ONLY, 3, None, None),
            _GroupUnit(("a",), _GroupCategory.TARGET_ONLY, None, 4, None),
            _GroupUnit(("b",), _GroupCategory.TARGET_ONLY, None, 4, None),
            ['text:"a"', "source_only", "int:3", "null:", "null:"],
            ['text:"a"', "target_only", "null:", "int:4", "null:"],
        ),
    ],
)
@pytest.mark.parametrize("boundary", ("retention", "preflight"))
def test_csv_rejects_repeated_visible_distinct_unit_identity(
    kind: str,
    columns: list[str],
    first: _KeyUnit | _GroupUnit,
    second: _KeyUnit | _GroupUnit,
    different: _KeyUnit | _GroupUnit,
    first_fields: list[str],
    second_fields: list[str],
    boundary: str,
) -> None:
    record = _retain(kind, 1, (first, different), total=2)
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    if boundary == "retention":
        with pytest.raises(_InvalidFailureEvidenceError):
            _retain(kind, 1, (first, second), total=2)
        return

    row = [_RUN, "1", "1", kind, "int:2"]
    malformed = replace(
        record,
        detail=replace(record.detail, units=(first, second)),
        encoded_bytes=len(_csv_bytes([_HEADER + columns, row + first_fields, row + second_fields])),
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(malformed,)))


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("kind", "units"),
    [
        ("null_source_keys", (_KeyUnit((None,)), _KeyUnit((None,)))),
        ("null_target_keys", (_KeyUnit((None,)), _KeyUnit((None,)))),
        (
            "missing_keys",
            (_KeyUnit(("a", _OmittedValue.WIDTH)), _KeyUnit(("a", _OmittedValue.WIDTH))),
        ),
        (
            "duplicate_target_keys",
            (_KeyUnit((_OmittedValue.POLICY,), 2), _KeyUnit((_OmittedValue.POLICY,), 2)),
        ),
        (
            "grouped_aggregate_diff",
            (
                _GroupUnit((_OmittedValue.UNKNOWN,), _GroupCategory.SOURCE_ONLY, 3, None, None),
                _GroupUnit((_OmittedValue.UNKNOWN,), _GroupCategory.SOURCE_ONLY, 3, None, None),
            ),
        ),
    ],
)
def test_csv_preserves_repeated_rows_and_unproven_distinct_identities(
    kind: str, units: tuple[_KeyUnit | _GroupUnit, ...]
) -> None:
    policy = (
        _parse_evidence_policy({"failure-details": "required", "data-classes": ["counts"]})
        if kind == "duplicate_target_keys"
        else _POLICY
    )
    record = _retain(kind, len(units[0].keys), units, total=2, policy=policy)
    sealed = _SealedEvidence(_RUN, policy, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    assert len(b"".join(_failure_csv_chunks(sealed, record))) == record.encoded_bytes


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
@pytest.mark.parametrize(
    ("kind", "arity", "valid", "invalid", "total", "columns", "fields"),
    [
        (
            "missing_keys",
            2,
            _KeyUnit((1, 2)),
            _KeyUnit((_OmittedValue.POLICY, 2)),
            1,
            ["key_1", "key_2"],
            ["omitted:policy", "int:2"],
        ),
        (
            "duplicate_source_keys",
            1,
            _KeyUnit((1,), 2),
            _KeyUnit((1,), _OmittedValue.POLICY),
            1,
            ["key_1", "occurrences"],
            ["int:1", "omitted:policy"],
        ),
        (
            "row_count_diff",
            0,
            _SummaryUnit(5, 4, 1),
            _SummaryUnit(_OmittedValue.POLICY, 4, 1),
            1,
            ["source", "target", "difference"],
            ["omitted:policy", "int:4", "int:1"],
        ),
        (
            "sum_diff",
            0,
            _SummaryUnit(5, 4, 1),
            _SummaryUnit(5, _OmittedValue.POLICY, 1),
            1,
            ["source", "target", "difference"],
            ["int:5", "omitted:policy", "int:1"],
        ),
        (
            "grouped_aggregate_diff",
            1,
            _GroupUnit(("g",), _GroupCategory.OUTSIDE_TOLERANCE, 5, 4, 1),
            _GroupUnit(("g",), _GroupCategory.OUTSIDE_TOLERANCE, 5, 4, _OmittedValue.POLICY),
            1,
            ["key_1", "category", "source", "target", "difference"],
            ['text:"g"', "outside_tolerance", "int:5", "int:4", "omitted:policy"],
        ),
        (
            "missing_keys",
            1,
            _KeyUnit((1,)),
            _KeyUnit((1,)),
            _OmittedValue.POLICY,
            ["key_1"],
            ["int:1"],
        ),
    ],
)
@pytest.mark.parametrize("boundary", ("retention", "preflight"))
def test_csv_rejects_policy_omission_for_authorized_class(
    kind: str,
    arity: int,
    valid: _SummaryUnit | _KeyUnit | _GroupUnit,
    invalid: _SummaryUnit | _KeyUnit | _GroupUnit,
    total: int | _OmittedValue,
    columns: list[str],
    fields: list[str],
    boundary: str,
) -> None:
    record = _retain(kind, arity, (valid,))
    sealed = _SealedEvidence(_RUN, _POLICY, (record,))
    assert _prepare_failure_csv_batch(sealed) == (record,)
    if boundary == "retention":
        with pytest.raises(_InvalidFailureEvidenceError):
            _retain(kind, arity, (invalid,), total=total)
        return
    total_field = "omitted:policy" if total is _OmittedValue.POLICY else "int:1"
    malformed = replace(
        record,
        detail=replace(record.detail, total_units=total, units=(invalid,)),
        encoded_bytes=len(
            _csv_bytes([_HEADER + columns, [_RUN, "1", "1", kind, total_field, *fields]])
        ),
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _prepare_failure_csv_batch(replace(sealed, records=(malformed,)))
