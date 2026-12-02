"""Pure canonical field and CSV row encoding shared by evidence owners."""

import csv
import io
import json
import math
from decimal import Decimal
from enum import StrEnum

from recon_core.config._evidence_policy import _MAX_INTEGER


class _EvidenceEncodingError(ValueError):
    """Invalid private encoding request; do not echo a value or field."""


class _OmittedValue(StrEnum):
    POLICY = "policy"
    WIDTH = "width"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


def _validate_limit(limit: object, *, minimum: int) -> None:
    if type(limit) is not int or not minimum <= limit <= _MAX_INTEGER:
        raise _EvidenceEncodingError("Invalid evidence encoding allowance.")


def _integer_payload(value: int, limit: int) -> str | None:
    # log10(2) > 0.3, so this is a lower bound on the number of digits.
    # Refuse definitely oversized integers before allocating decimal text.
    lower_digits = max(1, (value.bit_length() - 1) * 3 // 10 + 1)
    if lower_digits + int(value < 0) > limit:
        return None
    # Decimal's exact integer conversion avoids changing the process-wide
    # integer/string digit limit or rounding under the ambient context.
    payload = format(Decimal(value), "f")
    return payload if len(payload) <= limit else None


def _decimal_payload(value: Decimal, limit: int) -> str | None:
    # The fixed-point expansion can be much wider than the stored coefficient.
    sign, digits, exponent = value.as_tuple()
    if type(exponent) is not int:
        return None
    if exponent >= 0:
        width = 1 if value.is_zero() else len(digits) + exponent
    else:
        width = max(len(digits) + 1, 2 - exponent)
    if width + sign > limit:
        return None
    payload = format(value, "f")
    return payload if len(payload) <= limit else None


def _encode_field(value: object, *, value_bytes: int) -> str:
    """Encode an already policy-authorized scalar or an explicit omission.

    Width is the canonical raw scalar payload, not the escaped CSV cell.
    Authorization and failure-unit meaning remain the caller's responsibility.
    """
    _validate_limit(value_bytes, minimum=1)
    if value is None:
        return "null:"
    if type(value) is _OmittedValue:
        return "omitted:" + value.value
    if type(value) is str:
        if len(value) > value_bytes:
            return "omitted:width"
        try:
            raw_width = len(value.encode("utf-8"))
        except UnicodeEncodeError:
            return "omitted:unsupported"
        if raw_width > value_bytes:
            return "omitted:width"
        return "text:" + json.dumps(value, ensure_ascii=True, separators=(",", ":"))
    payload: str | None
    if type(value) is bool:
        tag, payload = "bool:", "true" if value else "false"
    elif type(value) is int:
        tag, payload = "int:", _integer_payload(value, value_bytes)
    elif type(value) is Decimal and value.is_finite():
        tag, payload = "decimal:", _decimal_payload(value, value_bytes)
    elif type(value) is float and math.isfinite(value):
        tag, payload = "float:", repr(value)
    else:
        return "omitted:unsupported"
    if payload is None or len(payload) > value_bytes:
        return "omitted:width"
    return tag + payload


def _encode_csv_row(fields: tuple[str, ...], *, available_bytes: int) -> bytes | None:
    """Encode one complete row, or none if its exact encoded size cannot fit.

    Only generated metadata and tagged ASCII fields may reach this seam.
    Record/header semantics remain with their owner. No filesystem access.
    """
    _validate_limit(available_bytes, minimum=0)
    if type(fields) is not tuple or not fields:
        raise _EvidenceEncodingError("Invalid evidence CSV record.")
    size = len(fields)  # delimiters and one LF
    for field in fields:
        if (
            type(field) is not str
            or not field.isascii()
            or any(ord(char) < 32 or ord(char) == 127 for char in field)
            or field.lstrip().startswith(("=", "+", "-", "@"))
        ):
            raise _EvidenceEncodingError("Invalid evidence CSV field.")
        quotes = field.count('"')
        quoted = bool(quotes or "," in field or (len(fields) == 1 and field == ""))
        size += len(field) + quotes + (2 if quoted else 0)
    if size > available_bytes:
        return None
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerow(fields)
    encoded = stream.getvalue().encode("utf-8")
    if len(encoded) != size:
        raise _EvidenceEncodingError("Invalid evidence CSV size proof.")
    return encoded
