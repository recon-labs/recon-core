"""Canonical evidence field and complete-record byte accounting."""

import csv
import io
import json
import math
import sys
from decimal import Decimal

import pytest

from recon_core.config._evidence_policy import _EvidenceLimits
from recon_core.evidence._budget import _EvidenceBudget
from recon_core.evidence._encoding import (
    _encode_csv_row,
    _encode_field,
    _EvidenceEncodingError,
    _OmittedValue,
)


@pytest.mark.parametrize(
    "value,encoded",
    [
        (None, "null:"),
        ("", 'text:""'),
        (False, "bool:false"),
        (True, "bool:true"),
        (-1, "int:-1"),
        (2**127 - 1, "int:170141183460469231731687303715884105727"),
        (Decimal("123456789012345678901234567.123"), "decimal:123456789012345678901234567.123"),
        (Decimal("-0.000"), "decimal:-0.000"),
        (Decimal("0.00100"), "decimal:0.00100"),
        (-0.0, "float:-0.0"),
        (0.30000000000000004, "float:0.30000000000000004"),
        (_OmittedValue.POLICY, "omitted:policy"),
        (_OmittedValue.WIDTH, "omitted:width"),
        (_OmittedValue.UNSUPPORTED, "omitted:unsupported"),
        (_OmittedValue.UNKNOWN, "omitted:unknown"),
    ],
)
def test_canonical_field_encoding(value: object, encoded: str) -> None:
    assert _encode_field(value, value_bytes=4096) == encoded


@pytest.mark.parametrize(
    "value",
    [
        "=1+1",
        "+cmd",
        "-10",
        "@SUM(1)",
        "\t=1+1",
        "\r\n=1+1",
        'quotes " and comma,',
        "é𝄞",
        "\x00\x1f\x7f",
        "null:",
        "omitted:policy",
    ],
)
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_tagged_text_round_trips_without_formula_leading_cells(value: str) -> None:
    field = _encode_field(value, value_bytes=4096)
    assert field.startswith("text:")
    assert json.loads(field[5:]) == value
    row = _encode_csv_row((field,), available_bytes=65536)
    assert row is not None
    assert next(csv.reader(io.StringIO(row.decode("utf-8")))) == [field]


def test_width_uses_raw_utf8_and_exact_numeric_representation() -> None:
    assert _encode_field("é", value_bytes=2) == 'text:"\\u00e9"'
    assert _encode_field("é", value_bytes=1) == "omitted:width"
    assert _encode_field("𝄞", value_bytes=3) == "omitted:width"
    assert _encode_field(-10, value_bytes=3) == "int:-10"
    assert _encode_field(-10, value_bytes=2) == "omitted:width"
    assert _encode_field(Decimal("-0.01"), value_bytes=5) == "decimal:-0.01"
    assert _encode_field(Decimal("-0.01"), value_bytes=4) == "omitted:width"
    assert _encode_field(True, value_bytes=3) == "omitted:width"
    assert _encode_field(-0.0, value_bytes=4) == "float:-0.0"


def test_arbitrary_integer_encoding_never_changes_global_digit_limit() -> None:
    before = sys.get_int_max_str_digits()
    value = 10**5000 + 123
    assert _encode_field(value, value_bytes=4096) == "omitted:width"
    encoded = _encode_field(value, value_bytes=5001)
    assert encoded == "int:1" + "0" * 4997 + "123"
    assert sys.get_int_max_str_digits() == before


@pytest.mark.parametrize(
    "value",
    [Decimal("1E+100000000"), Decimal("1E-100000000"), Decimal("-0E-100000000")],
)
def test_large_decimal_expansion_is_refused_before_formatting(value: Decimal) -> None:
    assert _encode_field(value, value_bytes=4096) == "omitted:width"


@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), Decimal("NaN"), Decimal("Infinity"), b"bytes", [1], "\ud800"],
)
def test_unsupported_values_are_not_stringified(value: object) -> None:
    assert _encode_field(value, value_bytes=4096) == "omitted:unsupported"


@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_unsupported_object_does_not_invoke_value_repr() -> None:
    class Untrusted:
        def __str__(self) -> str:
            raise AssertionError("Unexpected conversion")

        def __repr__(self) -> str:
            raise AssertionError("Unexpected conversion")

    assert _encode_field(Untrusted(), value_bytes=4096) == "omitted:unsupported"


def test_finite_float_round_trip_preserves_signed_zero() -> None:
    for value in (-0.0, 0.0, 5e-324, sys.float_info.max, -1.23456789):
        field = _encode_field(value, value_bytes=32)
        decoded = float(field.removeprefix("float:"))
        assert decoded == value
        assert math.copysign(1, decoded) == math.copysign(1, value)


@pytest.mark.parametrize("fields", [("",), ("", ""), ("header",), ("a,b", 'a"b'), ("x", "y")])
def test_csv_exact_atomic_byte_boundary(fields: tuple[str, ...]) -> None:
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerow(fields)
    expected = stream.getvalue().encode("utf-8")
    assert _encode_csv_row(fields, available_bytes=len(expected)) == expected
    assert _encode_csv_row(fields, available_bytes=len(expected) - 1) is None


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_header_and_escaped_row_bytes_are_charged_once() -> None:
    header = _encode_csv_row(("key_1", "difference"), available_bytes=100)
    assert header is not None
    fields = (_encode_field("\x00" * 4096, value_bytes=4096), "int:1")
    record = _encode_csv_row(fields, available_bytes=30000)
    assert record is not None
    assert len(record) > 6 * 4096
    cap = len(header) + len(record)
    budget = _EvidenceBudget(_EvidenceLimits(2, 3, cap, cap, 4096))
    check = budget.begin_check()
    assert _encode_csv_row(fields, available_bytes=check.remaining[2] - len(header)) == record
    assert _encode_csv_row(fields, available_bytes=cap - len(header) - len(record)) is None
    check.finish(rows=1, encoded_bytes=cap)
    following = budget.begin_check()
    assert following.remaining[2] == 0
    following.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize(
    "fields", [(), ("raw\nline",), ("raw\rline",), ("raw\tfield",), ("é",), ("=1+1",), (" @cmd",)]
)
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_csv_row_accepts_only_preencoded_canonical_fields(fields: tuple[str, ...]) -> None:
    with pytest.raises(_EvidenceEncodingError, match="Invalid evidence"):
        _encode_csv_row(fields, available_bytes=100)


@pytest.mark.parametrize("invalid", [0, -1, True, 2**63])
def test_invalid_width_is_safe(invalid: int) -> None:
    with pytest.raises(_EvidenceEncodingError, match="Invalid evidence"):
        _encode_field("PRIVATE_CANARY", value_bytes=invalid)
