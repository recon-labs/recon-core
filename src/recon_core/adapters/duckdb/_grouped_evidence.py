"""Bounded grouped evidence from a single materialized classification."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, cast

from recon_core.adapters._aggregate_runtime import (
    _SUMMARY_COLUMNS,
    _AggregateQueryResult,
    _GroupedEvidenceResult,
    _NumericDomain,
    _NumericValue,
)
from recon_core.adapters._project_binding import _BindingScope
from recon_core.adapters.duckdb._aggregate_runtime import (
    _aggregate_ctes,
    _grouped_classification,
    _grouped_summary_projection,
    _scalar_result,
)
from recon_core.adapters.duckdb._evidence_runtime import (
    _MAX_FETCH_ROWS,
    _bounded_type,
    _decode_key,
    _invalid,
    _payload_width,
    _project_key,
    _projection_description_width,
    _projection_metadata_sql,
    _read_metadata,
    _read_projection_description,
    _read_rows,
    _reserved_read,
    _value_type_matches,
)
from recon_core.adapters.duckdb.renderer_operations import required_string, required_string_tuple
from recon_core.adapters.duckdb.renderer_sql import column_type_expression
from recon_core.config._evidence_policy import _EvidenceClass, _EvidencePolicy
from recon_core.evidence._budget import _candidate_limit, _CheckEvidenceBudget, _logical_row_bytes
from recon_core.evidence._models import (
    _GroupCategory,
    _GroupedCandidate,
    _InvalidFailureEvidenceError,
)

_PARTITIONS = (
    ("category = 'source_only'", "", _GroupCategory.SOURCE_ONLY),
    ("category = 'target_only'", "", _GroupCategory.TARGET_ONLY),
    ("category = 'null_mismatch'", "", _GroupCategory.NULL_MISMATCH),
    ("category = 'valid' and d < 0", " order by d asc", _GroupCategory.VALID),
    ("category = 'valid' and d > 0", " order by d desc", _GroupCategory.VALID),
)
_SIGNED_COUNT_COLUMNS = ("negative_candidate_count", "positive_candidate_count")


def _numeric_kind_matches(kind: str | None, domain: _NumericDomain) -> bool:
    if domain is _NumericDomain.EXACT_INTEGER:
        return kind == "HUGEINT"
    if domain is _NumericDomain.EXACT_DECIMAL:
        return kind is not None and kind.startswith("DECIMAL(")
    return kind == "DOUBLE" and domain is _NumericDomain.NATIVE_FLOAT


@dataclass(frozen=True, slots=True, repr=False)
class _GroupedProjection:
    query: str
    columns: tuple[str, ...]
    types: tuple[str, ...]
    kinds: tuple[str | None, ...]
    numeric_kind: str
    permit_keys: bool
    cap: int
    value_bytes: int


def _render_projection(
    scope: _BindingScope,
    column: str,
    keys: tuple[str, ...],
    domain: _NumericDomain,
    kinds: tuple[str | None, ...],
    numeric_kind: str,
    policy: _EvidencePolicy,
    cap: int,
) -> _GroupedProjection:
    if cap <= 0 or 5 * (cap + 1) + 2 > _MAX_FETCH_ROWS:
        raise _invalid()
    classified = _grouped_classification(
        _aggregate_ctes(scope.source, scope.target, column, keys),
        keys,
        floating=domain is _NumericDomain.NATIVE_FLOAT,
        bound_grouped=True,
        details=True,
    )
    permit_keys = policy.permits(_EvidenceClass.KEYS)
    names = ["tag", *_SUMMARY_COLUMNS, "sp", "tp", "a", "b", "d"]
    types = ["INTEGER", *("BIGINT",) * 7, numeric_kind, numeric_kind]
    types.extend(("BOOLEAN", "BOOLEAN", numeric_kind, numeric_kind, numeric_kind))
    summary_fields = ["0::INTEGER", *_SUMMARY_COLUMNS]
    summary_fields.extend(f"null::{kind}" for kind in types[10:])
    candidate_fields = ["null::" + kind for kind in types[1:10]]
    candidate_fields.extend(("sp is true", "tp is true", "a", "b", "d"))
    for i, kind in enumerate(kinds):
        value, state, logical = _project_key(
            f"group_key_{i}", kind, permitted=permit_keys, value_bytes=policy.limits.value_bytes
        )
        names.extend((f"k{i}", f"s{i}"))
        types.extend((logical, "INTEGER"))
        summary_fields.extend((f"null::{logical}", "null::INTEGER"))
        candidate_fields.extend((value, state))
    # The primary summary alone cannot establish the cardinality of each
    # mixed-sign partition. Count them in the same materialized classification.
    names.extend(_SIGNED_COUNT_COLUMNS)
    types.extend(("BIGINT",) * len(_SIGNED_COUNT_COLUMNS))
    summary_fields.extend(_SIGNED_COUNT_COLUMNS)
    candidate_fields.extend(("null::BIGINT",) * len(_SIGNED_COUNT_COLUMNS))
    signed_counts = ", ".join(
        f"count(*) filter (where {predicate}) as {name}"
        for (predicate, _, _), name in zip(_PARTITIONS[3:], _SIGNED_COUNT_COLUMNS, strict=True)
    )
    summary = ", ".join(
        f"{value} as {name}" for value, name in zip(summary_fields, names, strict=True)
    )
    branches = [f"select {summary} from grouped_summary"]
    for tag, (predicate, order, _) in enumerate(_PARTITIONS, 1):
        values = ", ".join([f"{tag}::INTEGER", *candidate_fields])
        branches.append(
            f"(select {values} from classified where {predicate}{order} limit {cap + 1})"
        )
    query = (
        f"{classified}, grouped_summary as (select\n"
        f"{_grouped_summary_projection()}, {signed_counts}"
        "\nfrom classified)\n" + "\nunion all\n".join(branches)
    )
    return _GroupedProjection(
        query,
        tuple(names),
        tuple(types),
        kinds,
        numeric_kind,
        permit_keys,
        cap,
        policy.limits.value_bytes,
    )


def _number(value: object, kind: str) -> _NumericValue:
    if value is None:
        return None
    if not _value_type_matches(value, kind, 0):
        raise _invalid()
    # Native exact logical type and finite value have already been verified.
    return cast(_NumericValue, value)


def _decode_projection(
    connection: Any, projection: _GroupedProjection, domain: _NumericDomain
) -> _GroupedEvidenceResult:
    rows = _read_rows(
        connection,
        projection.query,
        projection.columns,
        1 + 5 * (projection.cap + 1),
        projection.types,
        exact=False,
    )
    # A malformed tag can make summary uniqueness unprovable.
    if any(type(row[0]) is not int or not 0 <= row[0] <= 5 for row in rows):
        raise _invalid()
    summaries = tuple(row for row in rows if row[0] == 0)
    if len(summaries) != 1:
        raise _invalid()
    row = summaries[0]
    if any(value is not None for value in row[10 : -len(_SIGNED_COUNT_COLUMNS)]):
        raise _invalid()
    kind = projection.numeric_kind
    counts = tuple(_number(value, "BIGINT") for value in row[1:8])
    if any(type(value) is not int or value < 0 for value in counts):
        raise _invalid()
    summary = _AggregateQueryResult(
        _SUMMARY_COLUMNS,
        (_NumericDomain.EXACT_INTEGER,) * 7 + (domain,) * 2,
        (*counts, _number(row[8], kind), _number(row[9], kind)),
    )
    try:
        signed = tuple(_number(value, "BIGINT") for value in row[-len(_SIGNED_COUNT_COLUMNS) :])
        if any(type(value) is not int or value < 0 for value in signed):
            raise _invalid()
        negative, positive = cast(tuple[int, int], signed)
        _, source_only, target_only, _, null_mismatch, valid, _ = cast(tuple[int, ...], counts)
        if negative + positive > valid:
            raise _invalid()
        candidates = _decode_candidates(
            rows, projection, (source_only, target_only, null_mismatch, negative, positive)
        )
    except _InvalidFailureEvidenceError:
        # The exact tagged envelope and single summary are independently
        # established. Do not replace that comparison with a detail error
        # or rerun native aggregation. Discard all detail and charge the
        # uncertain reservation in the owner.
        return _GroupedEvidenceResult(domain, summary, (), 0, True)
    return _GroupedEvidenceResult(domain, summary, candidates, projection.cap, True)


def _decode_candidates(
    rows: tuple[tuple[object, ...], ...],
    projection: _GroupedProjection,
    partition_totals: tuple[int, ...],
) -> tuple[_GroupedCandidate, ...]:
    candidates: list[_GroupedCandidate] = []
    partition_counts = [0] * 5
    kind = projection.numeric_kind
    for row in rows:
        tag = row[0]
        assert type(tag) is int
        if tag == 0:
            continue
        if any(value is not None for value in (*row[1:10], *row[-len(_SIGNED_COUNT_COLUMNS) :])):
            raise _invalid()
        sp, tp = row[10:12]
        if type(sp) is not bool or type(tp) is not bool:
            raise _invalid()
        a, b, d = (_number(value, kind) for value in row[12:15])
        partition_counts[tag - 1] += 1
        if partition_counts[tag - 1] > projection.cap + 1:
            raise _invalid()
        if (
            (tag == 1 and not (sp and not tp and b is None and d is None))
            or (tag == 2 and not (tp and not sp and a is None and d is None))
            or (tag == 3 and not (sp and tp and (a is None) != (b is None) and d is None))
            or (
                tag in (4, 5)
                and not (
                    sp
                    and tp
                    and a is not None
                    and b is not None
                    and d is not None
                    and (d < 0 if tag == 4 else d > 0)
                )
            )
        ):
            raise _invalid()
        keys = tuple(
            _decode_key(
                row[15 + 2 * i],
                row[16 + 2 * i],
                key_kind,
                permitted=projection.permit_keys,
                value_bytes=projection.value_bytes,
            )
            for i, key_kind in enumerate(projection.kinds)
        )
        candidates.append(_GroupedCandidate(keys, _PARTITIONS[tag - 1][2], sp, tp, a, b, d))
    if partition_counts != [min(total, projection.cap + 1) for total in partition_totals]:
        raise _invalid()
    return tuple(candidates)


def _acquire_grouped(
    scope: _BindingScope,
    operations: tuple[Mapping[str, Any], ...],
    domain: _NumericDomain,
    policy: _EvidencePolicy,
    budget: _CheckEvidenceBudget,
    reader: Callable[[str], Any],
) -> _GroupedEvidenceResult | None:
    """Return None only before the fused comparison executes."""
    rows, available, encoded = budget.remaining
    if (
        not rows
        or not encoded
        or not any(
            policy.permits(cls)
            for cls in (_EvidenceClass.KEYS, _EvidenceClass.AGGREGATES, _EvidenceClass.DIFFERENCES)
        )
    ):
        return None
    keys = required_string_tuple(operations[0], "group_by")
    column = required_string(operations[0], "column")
    permit_keys = policy.permits(_EvidenceClass.KEYS)
    # All metadata tokens have finite width and the metadata queries are
    # separately reserved before they are executed.
    key_count = len(keys) if permit_keys else 0
    width = _logical_row_bytes((16,) * (3 + key_count))
    if available < 2 * width:
        return None
    numeric_query = _scalar_result(_aggregate_ctes(scope.source, scope.target, column, ()))
    metadata_sql = _projection_metadata_sql(
        numeric_query, ("source_aggregate_value", "target_aggregate_value", "aggregate_diff")
    )
    if permit_keys:
        # Metadata projection is independent of data and positional.
        metadata_sql = (
            metadata_sql
            + ", "
            + ", ".join(
                f"{_bounded_type(column_type_expression(scope.source, key, metadata_only=True))} "
                f"as m{i + 3}"
                for i, key in enumerate(keys)
            )
        )
    proof = _reserved_read(
        budget,
        maximum=2 * width,
        consumed=width,
        read=lambda: _read_metadata(reader(metadata_sql), metadata_sql, 3 + key_count),
    )
    if proof is None:
        return None
    numeric_kind = proof[0]
    if numeric_kind is None or not _numeric_kind_matches(numeric_kind, domain):
        return None
    if proof[:3] != (numeric_kind,) * 3:
        return None
    kinds = proof[3:] if permit_keys else (None,) * len(keys)
    # The union has a single shape; unused positions remain charged.
    numeric_width = _payload_width(numeric_kind, policy.limits.value_bytes)
    widths = [40, *([40] * 7), numeric_width, numeric_width, 5, 5, *([numeric_width] * 3)]
    for kind in kinds:
        widths.extend((_payload_width(kind, policy.limits.value_bytes), 40))
    widths.extend([40] * len(_SIGNED_COUNT_COLUMNS))
    row_width = _logical_row_bytes(tuple(widths))
    # Fixed generated alias names are known once the projection is rendered.
    shape = _render_projection(scope, column, keys, domain, kinds, numeric_kind, policy, 1)
    metadata_width = _projection_description_width(shape.columns)
    metadata_maximum = (len(shape.columns) + 1) * metadata_width
    rows, available, encoded = budget.remaining
    cap = min(
        (_MAX_FETCH_ROWS - 2) // 5 - 1,
        _candidate_limit(rows, available, row_width, 2 * row_width + metadata_maximum, 5),
    )
    if cap == 0 or not encoded:
        return None
    projection = _render_projection(scope, column, keys, domain, kinds, numeric_kind, policy, cap)
    shape_sql = f"DESCRIBE {projection.query}"

    def prove_shape() -> tuple[str | None, ...]:
        actual = _read_projection_description(
            reader(shape_sql), shape_sql, projection.columns, projection.types
        )
        if actual != projection.types:
            raise _invalid()
        return actual

    if (
        _reserved_read(
            budget,
            maximum=metadata_maximum,
            consumed=len(shape.columns) * metadata_width,
            read=prove_shape,
        )
        is None
    ):
        return None
    maximum = (2 + 5 * (cap + 1)) * row_width
    reservation = budget.reserve_transport(maximum)
    try:
        result = _decode_projection(reader(projection.query), projection, domain)
    except BaseException:
        budget.settle_transport(reservation, None)
        raise
    consumed = (1 + len(result.candidates)) * row_width if result.cap else None
    budget.settle_transport(reservation, consumed)
    return result
