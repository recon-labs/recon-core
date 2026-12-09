"""Bounded DuckDB key evidence rendering and typed transport.

The session owns statement authority and execution. This module accepts
only its internal plans and verified logical type tokens.
"""

import math
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, TypeVar, cast

from recon_core.adapters._key_runtime import (
    _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE,
    _key_count_sql,
)
from recon_core.adapters._project_binding import _BindingScope
from recon_core.adapters.duckdb.renderer import DuckDbSqlRenderer
from recon_core.adapters.duckdb.renderer_sql import column_type_expression, sql_string_literal
from recon_core.config._evidence_policy import _EvidenceClass, _EvidencePolicy
from recon_core.evidence._budget import _candidate_limit, _CheckEvidenceBudget, _logical_row_bytes
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._models import (
    _EvidenceValue,
    _InvalidFailureEvidenceError,
    _KeyCandidate,
    _KeyEvidenceBatch,
    _KeyEvidenceRequest,
)

# Finite domains proven in the pinned feasibility matrix. Arbitrary-width
# integers and unproven types never enter the evidence value transport.
_INTEGER_BITS = {
    "TINYINT": (8, True),
    "SMALLINT": (16, True),
    "INTEGER": (32, True),
    "BIGINT": (64, True),
    "HUGEINT": (128, True),
    "UTINYINT": (8, False),
    "USMALLINT": (16, False),
    "UINTEGER": (32, False),
    "UBIGINT": (64, False),
}
_FIXED = (*_INTEGER_BITS, "FLOAT", "DOUBLE", "BOOLEAN", "VARCHAR")
_DECIMAL_PATTERN = r"DECIMAL\(([0-9]{1,2}),\s*([0-9]{1,2})\)"
# fetchmany accepts a signed native int on older drivers; leave one
# representable row for the malformed-result sentinel.
_MAX_FETCH_ROWS = min(sys.maxsize, (1 << 31) - 1)


def _invalid() -> _InvalidFailureEvidenceError:
    return _InvalidFailureEvidenceError("Invalid bounded native evidence.")


def _logical_type(token: object) -> str | None:
    if token is None:
        return None
    if type(token) is not str or len(token) > 16:
        raise _invalid()
    if token in _FIXED:
        return token
    match = re.fullmatch(_DECIMAL_PATTERN, token)
    if match:
        precision, scale = map(int, match.groups())
        if 1 <= precision <= 38 and 0 <= scale <= precision:
            return f"DECIMAL({precision},{scale})"
    raise _invalid()


def _bounded_type(expression: str) -> str:
    names = ", ".join(sql_string_literal(name) for name in _FIXED)
    pattern = sql_string_literal(r"DECIMAL\([0-9]{1,2}, *[0-9]{1,2}\)")
    return (
        f"case when {expression} in ({names}) "
        f"or regexp_full_match({expression}, {pattern}) then {expression} end"
    )


def _names(prefix: str, count: int) -> tuple[str, ...]:
    return tuple(f"{prefix}{index}" for index in range(count))


def _description_matches(description: object, columns: tuple[str, ...]) -> None:
    if (
        not isinstance(description, list | tuple)
        or len(description) != len(columns)
        or any(
            not isinstance(col, list | tuple)
            or len(col) < 2
            or type(col[0]) is not str
            or col[0] != name
            for col, name in zip(description, columns, strict=True)
        )
    ):
        raise _invalid()


def _read_rows(
    connection: Any,
    query: str,
    columns: tuple[str, ...],
    count: int,
    expected_types: tuple[str, ...],
    *,
    exact: bool = True,
) -> tuple[tuple[object, ...], ...]:
    if type(count) is not int or not 0 < count < _MAX_FETCH_ROWS:
        raise _invalid()
    cursor = connection.execute(query)
    description = cursor.description
    _description_matches(description, columns)
    # Older DB-API descriptions use broad categories; the caller must
    # independently prove the precise projected logical types before fetch.
    described = tuple(str(col[1]).upper().replace(" ", "") for col in description)
    if len(expected_types) != len(columns) or any(
        not _describe_agrees(actual, expected)
        for actual, expected in zip(described, expected_types, strict=True)
    ):
        raise _invalid()
    rows = cursor.fetchmany(count + 1)
    if (
        not isinstance(rows, list | tuple)
        or not 1 <= len(rows) <= count
        or (exact and len(rows) != count)
        or any(not isinstance(row, list | tuple) or len(row) != len(columns) for row in rows)
    ):
        raise _invalid()
    return tuple(tuple(row) for row in rows)


def _read_metadata(connection: Any, query: str, count: int) -> tuple[str | None, ...]:
    rows = _read_rows(connection, query, _names("m", count), 1, ("VARCHAR",) * count)
    return tuple(_logical_type(value) for value in rows[0])



def _read_projection_description(
    connection: Any, query: str, columns: tuple[str, ...], expected: tuple[str, ...]
) -> tuple[str | None, ...]:
    """Bind a generated, finite-type projection without executing its data."""
    cursor = connection.execute(query)
    metadata_columns = ("column_name", "column_type", "null", "key", "default", "extra")
    _description_matches(cursor.description, metadata_columns)
    rows = cursor.fetchmany(len(columns) + 1)
    if not isinstance(rows, list | tuple) or len(rows) != len(columns):
        raise _invalid()
    resolved = []
    for row, column, kind in zip(rows, columns, expected, strict=True):
        if (
            not isinstance(row, list | tuple)
            or len(row) != len(metadata_columns)
            or type(row[0]) is not str
            or row[0] != column
            or type(row[2]) is not str
            or row[2] not in ("YES", "NO")
            or any(value is not None for value in row[3:])
        ):
            raise _invalid()
        actual = _logical_type(row[1])
        if actual != kind:
            raise _invalid()
        resolved.append(actual)
    return tuple(resolved)


def _projection_description_width(columns: tuple[str, ...]) -> int:
    # The generated projection has fixed aliases, finite types, and no
    # key/default/extra attributes. Charge an extra malformed-row sentinel.
    return max(_logical_row_bytes((len(name), 16, 3, 0, 0, 0)) for name in columns)

def _payload_width(kind: str | None, value_bytes: int) -> int:
    if kind is None:
        return 0
    if kind in _INTEGER_BITS:
        return 40
    if kind.startswith("DECIMAL("):
        return 41
    if kind in ("FLOAT", "DOUBLE"):
        return 32
    if kind == "BOOLEAN":
        return 5
    if kind == "VARCHAR":
        return value_bytes
    raise _invalid()


def _value_type_matches(value: object, kind: str, value_bytes: int) -> bool:
    if kind in _INTEGER_BITS:
        bits, signed = _INTEGER_BITS[kind]
        return type(value) is int and (
            -(1 << (bits - 1)) <= value < (1 << (bits - 1)) if signed else 0 <= value < (1 << bits)
        )
    if kind.startswith("DECIMAL("):
        match = re.fullmatch(_DECIMAL_PATTERN, kind)
        assert match is not None
        precision, scale = map(int, match.groups())
        return (
            type(value) is Decimal
            and value.is_finite()
            and value.as_tuple().exponent == -scale
            and len(value.as_tuple().digits) <= precision
        )
    if kind in ("FLOAT", "DOUBLE"):
        return type(value) is float and math.isfinite(value)
    if kind == "BOOLEAN":
        return type(value) is bool
    if kind == "VARCHAR":
        if type(value) is not str or len(value) > value_bytes:
            return False
        try:
            return len(value.encode("utf-8")) <= value_bytes
        except UnicodeEncodeError:
            return False
    return False


def _project_key(
    column: str, kind: str | None, *, permitted: bool, value_bytes: int
) -> tuple[str, str, str]:
    """Return value expression, closed state expression, expected logical type."""
    if not permitted:
        return "null::BIGINT", "4::INTEGER", "BIGINT"
    if kind is None:
        return (
            "null::BIGINT",
            f"case when {column} is null then 0 else 3 end::INTEGER",
            "BIGINT",
        )
    conditions = ""
    if kind == "VARCHAR":
        conditions = f"when octet_length(encode({column})) > {value_bytes} then 2 "
    elif kind in ("FLOAT", "DOUBLE"):
        conditions = f"when not isfinite({column}) then 3 "
    state = f"case when {column} is null then 0 {conditions}else 1 end::INTEGER"
    # The CASE preserves the verified native type; no stringification or
    # narrowing conversion of authored key values.
    value = f"case when ({state}) = 1 then {column} end"
    return value, state, kind


@dataclass(frozen=True, slots=True)
class _KeyEvidencePlan:
    count_sql: str = field(repr=False)
    failure_sql: str = field(repr=False)
    metadata_sql: str | None = field(repr=False)
    keys: tuple[str, ...] = field(repr=False)
    duplicate: bool
    null_check: bool
    permit_keys: bool
    permit_counts: bool

    @property
    def key_metadata_width(self) -> int:
        return _logical_row_bytes((16,) * len(self.keys))

    def candidate_width(self, kinds: tuple[str | None, ...], value_bytes: int) -> int:
        widths = [width for kind in kinds for width in (_payload_width(kind, value_bytes), 40)]
        if self.duplicate and self.permit_counts:
            widths.append(40)
        return _logical_row_bytes(tuple(widths))

    def candidate_sql(
        self, kinds: tuple[str | None, ...], value_bytes: int, limit: int
    ) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
        if len(kinds) != len(self.keys) or not 0 < limit < _MAX_FETCH_ROWS:
            raise _invalid()
        aliases = _names("p", len(kinds))
        expressions: list[str] = []
        names: list[str] = []
        types: list[str] = []
        for index, (alias, kind) in enumerate(zip(aliases, kinds, strict=True)):
            value, state, logical = _project_key(
                alias, kind, permitted=self.permit_keys, value_bytes=value_bytes
            )
            expressions.extend((value, state))
            names.extend((f"k{index}", f"s{index}"))
            types.extend((logical, "INTEGER"))
        if self.duplicate:
            aliases += ("n",)
            if self.permit_counts:
                expressions.append("n")
                names.append("occurrence_count")
                types.append("BIGINT")
        projection = ", ".join(
            f"{expr} as {name}" for expr, name in zip(expressions, names, strict=True)
        )
        sql = (
            f"select {projection} from ({self.failure_sql}) "
            f"as failures({', '.join(aliases)}) limit {limit}"
        )
        return sql, tuple(names), tuple(types)


def _render_key_plan(
    scope: _BindingScope, request: _KeyEvidenceRequest, policy: _EvidencePolicy
) -> _KeyEvidencePlan:
    if (
        type(request) is not _KeyEvidenceRequest
        or request.check_id != scope.check_id
        or type(request.total) is not int
        or request.total < 1
        or type(request.keys) is not tuple
        or not request.keys
        or any(type(key) is not str or not key for key in request.keys)
        or scope.operation not in _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE
    ):
        raise _invalid()
    operation: dict[str, object] = {
        **_EXPECTED_KEY_OPERATION_BY_CHECK_TYPE[scope.operation],
        "identity": {"kind": "grain", "keys": list(request.keys)},
    }
    source = scope.source
    target = scope.target
    failure_sql = (
        DuckDbSqlRenderer()
        .render_operation(operation, source_relation=source, target_relation=target)
        .sql.strip()
    )
    permit_keys = policy.permits(_EvidenceClass.KEYS)
    duplicate = operation["type"] == "duplicate_key"
    permit_counts = duplicate and policy.permits(_EvidenceClass.COUNTS)
    metadata = None
    if permit_keys:
        relation = (
            target
            if operation.get("side") == "target"
            or operation.get("direction") == "target_minus_source"
            else source
        )
        expressions = (
            f"{_bounded_type(column_type_expression(relation, key, metadata_only=True))} as m{i}"
            for i, key in enumerate(request.keys)
        )
        metadata = "select " + ", ".join(expressions)
    return _KeyEvidencePlan(
        _key_count_sql(failure_sql),
        failure_sql,
        metadata,
        request.keys,
        duplicate,
        operation["type"] == "null_key",
        permit_keys,
        permit_counts,
    )


def _projection_metadata_sql(query: str, columns: tuple[str, ...]) -> str:
    expressions = (
        f"{_bounded_type(f'typeof((select {column} from evidence_shape))')} as m{i}"
        for i, column in enumerate(columns)
    )
    return (
        f"with evidence_projection as ({query}), "
        "evidence_shape as (select * from evidence_projection where false) select "
        + ", ".join(expressions)
    )


def _describe_agrees(actual: str, expected: str) -> bool:
    if actual == expected:
        return True
    if actual == "NUMBER":
        return (
            expected in _INTEGER_BITS
            or expected in ("FLOAT", "DOUBLE")
            or expected.startswith("DECIMAL(")
        )
    return (actual, expected) in (("STRING", "VARCHAR"), ("BOOL", "BOOLEAN"))


def _decode_key(
    value: object, state: object, kind: str | None, *, permitted: bool, value_bytes: int
) -> _EvidenceValue:
    if type(state) is not int:
        raise _invalid()
    if not permitted:
        if value is None and state == 4:
            return _OmittedValue.POLICY
        raise _invalid()
    if state == 0 and value is None:
        return None
    if state == 2 and value is None and kind == "VARCHAR":
        return _OmittedValue.WIDTH
    if state == 3 and value is None and kind in (None, "FLOAT", "DOUBLE"):
        return _OmittedValue.UNSUPPORTED
    if state == 1 and kind is not None and _value_type_matches(value, kind, value_bytes):
        return cast(_EvidenceValue, value)
    raise _invalid()


def _read_key_candidates(
    connection: Any,
    query: str,
    *,
    kinds: tuple[str | None, ...],
    permit_keys: bool,
    duplicate: bool,
    permit_counts: bool,
    value_bytes: int,
    expected_rows: int,
) -> tuple[_KeyCandidate, ...]:
    names = tuple(name for i in range(len(kinds)) for name in (f"k{i}", f"s{i}"))
    types = tuple(
        token
        for kind in kinds
        for token in (kind if permit_keys and kind is not None else "BIGINT", "INTEGER")
    )
    if duplicate and permit_counts:
        names += ("occurrence_count",)
        types += ("BIGINT",)
    rows = _read_rows(connection, query, names, expected_rows, types)
    result = []
    for row in rows:
        keys = tuple(
            _decode_key(
                row[2 * i],
                row[2 * i + 1],
                kind,
                permitted=permit_keys,
                value_bytes=value_bytes,
            )
            for i, kind in enumerate(kinds)
        )
        count: int | _OmittedValue | None = None
        if duplicate:
            if permit_counts:
                value = row[-1]
                if type(value) is not int or not 2 <= value < (1 << 63):
                    raise _invalid()
                count = value
            else:
                count = _OmittedValue.POLICY
        result.append(_KeyCandidate(keys, count))
    return tuple(result)


_T = TypeVar("_T")


def _reserved_read(
    budget: _CheckEvidenceBudget, *, maximum: int, consumed: int, read: Callable[[], _T]
) -> _T | None:
    reservation = budget.reserve_transport(maximum)
    try:
        result = read()
    except _InvalidFailureEvidenceError:
        # The result cannot establish actual bounded consumption. Discard
        # it and charge the complete reservation; no further acquisition.
        budget.settle_transport(reservation, None)
        return None
    except BaseException:
        budget.settle_transport(reservation, None)
        raise
    budget.settle_transport(reservation, consumed)
    return result


def _acquire_key_candidates(
    plan: _KeyEvidencePlan,
    total: int,
    policy: _EvidencePolicy,
    budget: _CheckEvidenceBudget,
    reader: Callable[[str], Any],
) -> _KeyEvidenceBatch | None:
    """Reserve each exact native shape before executing its verified statement."""
    rows, available, encoded = budget.remaining
    if rows == 0 or encoded == 0 or not (plan.permit_keys or plan.permit_counts):
        return None
    kinds: tuple[str | None, ...] = (None,) * len(plan.keys)
    if plan.metadata_sql is not None:
        metadata_width = plan.key_metadata_width
        if available < 2 * metadata_width:
            return None
        metadata_sql = plan.metadata_sql
        proof = _reserved_read(
            budget,
            maximum=2 * metadata_width,
            consumed=metadata_width,
            read=lambda: _read_metadata(reader(metadata_sql), metadata_sql, len(plan.keys)),
        )
        if proof is None:
            return None
        kinds = proof

    rows, available, encoded = budget.remaining
    width = plan.candidate_width(kinds, policy.limits.value_bytes)
    column_count = 2 * len(kinds) + int(plan.duplicate and plan.permit_counts)
    metadata_width = _logical_row_bytes((16,) * column_count)
    # Two metadata rows reserve one real row and a malformed-result sentinel.
    # Candidate capacity independently reserves its own sentinel.
    cap = min(
        total,
        _MAX_FETCH_ROWS - 1,
        _candidate_limit(rows, available, width, 2 * metadata_width, 1),
    )
    if cap == 0 or encoded == 0:
        return None
    query, columns, expected = plan.candidate_sql(kinds, policy.limits.value_bytes, cap)
    metadata_sql = _projection_metadata_sql(query, columns)

    def read_projection() -> tuple[str | None, ...]:
        actual = _read_metadata(reader(metadata_sql), metadata_sql, len(columns))
        if actual != expected:
            raise _invalid()
        return actual

    if (
        _reserved_read(
            budget, maximum=2 * metadata_width, consumed=metadata_width, read=read_projection
        )
        is None
    ):
        return None

    def read_candidates() -> tuple[_KeyCandidate, ...]:
        candidates = _read_key_candidates(
            reader(query),
            query,
            kinds=kinds,
            permit_keys=plan.permit_keys,
            duplicate=plan.duplicate,
            permit_counts=plan.permit_counts,
            value_bytes=policy.limits.value_bytes,
            expected_rows=cap,
        )
        if plan.permit_keys and any(
            any(value is None for value in candidate.keys) != plan.null_check
            for candidate in candidates
        ):
            raise _invalid()
        return candidates

    candidates = _reserved_read(
        budget, maximum=(cap + 1) * width, consumed=cap * width, read=read_candidates
    )
    if candidates is None:
        return None
    return _KeyEvidenceBatch(candidates, cap)
