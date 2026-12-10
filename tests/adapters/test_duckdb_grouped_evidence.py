"""Same-evaluation grouped evidence on the owned native reader."""

import importlib
import os
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from recon_core.adapters._aggregate_runtime import _NumericDomain
from recon_core.adapters._project_binding import _BindingLease, _BindingScope, _BoundSessionError
from recon_core.adapters.duckdb._aggregate_runtime import _DuckDbAggregateRuntimeRenderer
from recon_core.adapters.duckdb._bound_execution import _ControlledReadCursor, _OwnedDuckDbSession
from recon_core.adapters.duckdb._evidence_runtime import _read_projection_description
from recon_core.adapters.duckdb._grouped_evidence import _decode_projection, _render_projection
from recon_core.adapters.duckdb.runtime_scan_guard import _local_file_identity
from recon_core.adapters.models import Relation
from recon_core.check_engine.aggregate import _grouped_comparison, _grouped_failure_detail
from recon_core.check_engine.models import CheckStatus
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.evidence._budget import (
    _CheckEvidenceBudget,
    _EvidenceBudget,
    _TransportReservation,
)
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._models import (
    _EvidenceCoverage,
    _GroupCategory,
    _InvalidFailureEvidenceError,
)
from recon_core.profiles import ConnectionConfig


@pytest.fixture
def duckdb() -> Any:
    if os.environ.get("RECON_REQUIRE_DUCKDB_TESTS") == "1":
        try:
            return importlib.import_module("duckdb")
        except ImportError:
            pytest.fail("Required grouped evidence tests need .[dev,duckdb].", pytrace=False)
    return pytest.importorskip("duckdb")


def _operations(keys: tuple[str, ...]) -> tuple[dict[str, object], ...]:
    operations = tuple(
        {
            "type": "grouped_aggregate",
            "side": side,
            "aggregate": "sum",
            "column": "v",
            "group_by": list(keys),
        }
        for side in ("source", "target")
    )
    return (*operations, {"type": "compare_grouped_aggregates"})


def _session(path: Path) -> tuple[_OwnedDuckDbSession, _BindingLease]:
    identity = _local_file_identity(
        ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name}),
        path.parent,
    )
    assert identity is not None
    session = _OwnedDuckDbSession(identity)
    session.open()
    try:
        lease = session.bind(
            check_id="fixture", operation="grouped_aggregate_diff", source="main.s", target="main.t"
        )
        assert lease is not None
    except BaseException:
        session.close()
        raise
    return session, lease


@pytest.mark.parametrize(
    "kind,domain",
    [
        ("BIGINT", _NumericDomain.EXACT_INTEGER),
        ("DECIMAL(38,3)", _NumericDomain.EXACT_DECIMAL),
        ("DOUBLE", _NumericDomain.NATIVE_FLOAT),
    ],
)
@pytest.mark.parametrize("cap", (1, 3, 20))
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_grouped_single_evaluation_and_tolerance(
    tmp_path: Path, duckdb: Any, kind: str, domain: _NumericDomain, cap: int
) -> None:
    path = tmp_path / "grouped.db"
    with duckdb.connect(str(path)) as conn:
        for table in ("s", "t"):
            conn.execute(f'CREATE TABLE {table} (category INT, "d" VARCHAR, v {kind})')
        conn.execute(
            """INSERT INTO s VALUES
            (1,'source only',NULL),(3,'null mismatch',NULL),
            (4,'negative',1),(5,'equal tolerance',2),
            (6,'positive',10),(7,'both null',NULL),
            (8,NULL,7),(9,repeat('é',3000),9),(10,'zero',3)"""
        )
        conn.execute(
            """INSERT INTO t VALUES
            (2,'target only',2),(3,'null mismatch',5),
            (4,'negative',10),(5,'equal tolerance',7),
            (6,'positive',2),(7,'both null',NULL),
            (8,NULL,7),(9,repeat('é',3000),1),(10,'zero',3)"""
        )
    keys = ("category", "d")
    operations = _operations(keys)
    policy = _parse_evidence_policy(
        {"failure-details": "optional", "limits": {"rows-per-check": cap}}
    )
    budget = _EvidenceBudget(policy.limits).begin_check()
    session, lease = _session(path)
    try:
        result = session._read_bound_grouped_evidence(
            lease, lease.scope, operations, policy, budget
        )
        assert result.domain is domain
        assert result.summary.row[:7] == (10, 1, 1, 1, 1, 6, 0)
        assert result.summary.row[7:] == (-9, 8)
        assert result.cap == cap
        assert len(result.candidates) <= 5 * (cap + 1)
        assert result.fused is True
        assert budget.remaining[1] < policy.limits.bytes_per_check
        detail = _grouped_failure_detail(
            result.summary.row,
            domain,
            Decimal(5),
            policy,
            result.candidates,
            key_count=len(keys),
            cap=result.cap,
        )
        assert _grouped_comparison(result.summary.row, domain, Decimal(5)) is CheckStatus.FAIL
        assert len(detail.units) == min(cap, 6)
        if cap == 20:
            assert detail.total_units == 6
            assert {unit.keys[0] for unit in detail.units} == {1, 2, 3, 4, 6, 9}
            assert any(unit.keys[1] is _OmittedValue.WIDTH for unit in detail.units)
            assert {unit.category for unit in detail.units} == {
                _GroupCategory.SOURCE_ONLY,
                _GroupCategory.TARGET_ONLY,
                _GroupCategory.NULL_MISMATCH,
                _GroupCategory.OUTSIDE_TOLERANCE,
            }
        assert session.resource_facts.execute_attempts > 0
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("mode", ("disabled", "tiny", "withheld"))
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_grouped_disabled_or_unavailable_preserves_primary(
    tmp_path: Path, duckdb: Any, mode: str
) -> None:
    path = tmp_path / "grouped.db"
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE s AS SELECT 'private-canary' AS k, 7::BIGINT AS v")
        conn.execute("CREATE TABLE t AS SELECT 'private-canary' AS k, 2::BIGINT AS v")
    operations = _operations(("k",))
    raw: dict[str, object] = {}
    if mode != "disabled":
        raw["failure-details"] = "optional"
        if mode == "tiny":
            raw["limits"] = {"bytes-per-check": 1}
        else:
            raw["data-classes"] = ["differences"]
    policy = _parse_evidence_policy(raw)
    budget = _EvidenceBudget(policy.limits).begin_check()
    session, lease = _session(path)
    try:
        result = session._read_bound_grouped_evidence(
            lease, lease.scope, operations, policy, budget
        )
        assert result.summary.row == (1, 0, 0, 0, 0, 1, 0, 5, 5)
        if mode == "withheld":
            assert result.fused
            assert len(result.candidates) == 1
            assert result.candidates[0].keys == (_OmittedValue.POLICY,)
            detail = _grouped_failure_detail(
                result.summary.row,
                result.domain,
                Decimal(0),
                policy,
                result.candidates,
                key_count=1,
                cap=result.cap,
            )
            assert detail.units[0].source is _OmittedValue.POLICY
            assert detail.units[0].target is _OmittedValue.POLICY
            assert detail.units[0].difference == 5
        else:
            assert not result.fused
            assert result.candidates == ()
            assert result.cap == 0
            assert budget.remaining[1] == policy.limits.bytes_per_check
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_grouped_native_float_boundary(tmp_path: Path, duckdb: Any) -> None:
    path = tmp_path / "grouped.db"
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE s AS SELECT 1 AS k, 0.3::DOUBLE AS v")
        conn.execute("CREATE TABLE t AS SELECT 1 AS k, 0.1::DOUBLE AS v")
    session, lease = _session(path)
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    try:
        result = session._read_bound_grouped_evidence(
            lease, lease.scope, _operations(("k",)), policy, budget
        )
        diff = 0.3 - 0.1
        assert result.summary.row[7:] == (diff, diff)
        assert result.candidates[0].difference == diff
        assert (
            _grouped_comparison(result.summary.row, result.domain, Decimal("0.19999999999999998"))
            is CheckStatus.PASS
        )
        detail = _grouped_failure_detail(
            result.summary.row,
            result.domain,
            Decimal("0.19999999999999997"),
            policy,
            result.candidates,
            key_count=1,
            cap=result.cap,
        )
        assert detail.total_units == 1
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("mismatch", ("foreign", "replay", "already_read"))
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_grouped_evidence_refuses_unproven_or_replayed_execution(
    tmp_path: Path, duckdb: Any, mismatch: str
) -> None:
    path = tmp_path / "grouped.db"
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE s AS SELECT 1 AS k, 7 AS v")
        conn.execute("CREATE TABLE t AS SELECT 1 AS k, 2 AS v")
    operations = _operations(("k",))
    session, lease = _session(path)
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    try:
        if mismatch == "foreign":
            lease = _BindingLease(lease.scope)
        elif mismatch == "replay":
            session._read_bound_grouped_evidence(lease, lease.scope, operations, policy, budget)
        else:
            plan = _DuckDbAggregateRuntimeRenderer().render_bound_grouped_plan(
                operations, source_relation=lease.scope.source, target_relation=lease.scope.target
            )
            session._read_bound_aggregate(
                lease, lease.scope, plan.type_guards[0].sql, expected_columns=("type_check",)
            )
        before = session.resource_facts.execute_attempts
        with pytest.raises(_BoundSessionError):
            session._read_bound_grouped_evidence(lease, lease.scope, operations, policy, budget)
        assert session.resource_facts.execute_attempts == before
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("malformed", ("candidate", "missing_summary", "duplicate_summary", "tag"))
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_grouped_malformed_transport_distinguishes_summary_and_detail(malformed: str) -> None:
    scope = _BindingScope(
        "fixture",
        "grouped_aggregate_diff",
        Relation("s", "main", "db"),
        Relation("t", "main", "db"),
    )
    policy = _parse_evidence_policy({"failure-details": "optional"})
    projection = _render_projection(
        scope,
        "v",
        ("k",),
        _NumericDomain.EXACT_INTEGER,
        ("INTEGER",),
        "HUGEINT",
        policy,
        1,
    )
    summary = (0, 1, 0, 0, 0, 0, 1, 0, 5, 5, *([None] * 7), 0, 1)
    candidate = (5, *([None] * 9), True, True, 7, 2, 5, 1, 9, None, None)
    rows = {
        "candidate": (summary, candidate),
        "missing_summary": (candidate,),
        "duplicate_summary": (summary, summary),
        "tag": (summary, (99, *candidate[1:])),
    }[malformed]

    class Cursor:
        description = tuple(zip(projection.columns, projection.types, strict=True))

        def execute(self, query: str) -> Any:
            assert query == projection.query
            return self

        def fetchmany(self, size: int) -> tuple:
            assert size == 12
            return rows

    if malformed == "candidate":
        result = _decode_projection(Cursor(), projection, _NumericDomain.EXACT_INTEGER)
        assert result.summary.row == summary[1:10]
        assert result.fused
        assert result.cap == 0
        assert result.candidates == ()
    else:
        with pytest.raises(_InvalidFailureEvidenceError):
            _decode_projection(Cursor(), projection, _NumericDomain.EXACT_INTEGER)


@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_grouped_actual_statement_and_partition_caps(
    tmp_path: Path, duckdb: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "grouped.db"
    with duckdb.connect(str(path)) as conn:
        conn.execute(
            "CREATE TABLE s AS SELECT i::INTEGER AS k, i::BIGINT AS v FROM range(1, 31) r(i)"
        )
        conn.execute(
            "CREATE TABLE t AS SELECT i::INTEGER AS k, (31-i)::BIGINT AS v FROM range(1, 31) r(i)"
        )
    session, lease = _session(path)
    operations = _operations(("k",))
    policy = _parse_evidence_policy(
        {"failure-details": "optional", "limits": {"rows-per-check": 2}}
    )
    budget = _EvidenceBudget(policy.limits).begin_check()
    observed = []
    reader = session._verified_reader

    def trace(*args: Any, **kwargs: Any) -> Any:
        observed.append(args[2])
        return reader(*args, **kwargs)

    monkeypatch.setattr(session, "_verified_reader", trace)
    try:
        result = session._read_bound_grouped_evidence(
            lease, lease.scope, operations, policy, budget
        )
        assert result.fused
        assert result.summary.row == (30, 0, 0, 0, 0, 30, 0, -29, 29)
        assert len(result.candidates) == 6
        assert sorted(candidate.difference for candidate in result.candidates) == [
            -29,
            -27,
            -25,
            25,
            27,
            29,
        ]
        final = [query for query in observed if query.startswith("with source_aggregate")]
        assert len(final) == 1
        assert "classified as materialized" in final[0]
        assert final[0].count("limit 3") == 5
        assert final[0].count("sum(") == 2
        assert "union all" in final[0]
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("size,cap", ((16, 100), (2048, 5)))
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_pinned_grouped_evidence_against_independent_truth(
    tmp_path: Path, duckdb: Any, size: int, cap: int
) -> None:
    """Compute expected group failures independently of production SQL and evaluator."""
    path = tmp_path / "oracle.db"
    keys = ("category", "d")
    source: dict[tuple[int, str | None], int | None] = {}
    target: dict[tuple[int, str | None], int | None] = {}
    for i in range(size):
        label = None if i % 7 == 0 else "é" * 32 if i % 3 == 0 else f"k{i}"
        key = (i, label)
        category = i % 8
        if category != 1:
            source[key] = None if category in (2, 3) else 10
        if category != 0:
            target[key] = {3: None, 4: 1, 5: 20, 6: 5}.get(category, 10)
    with duckdb.connect(str(path)) as conn:
        for table, values in (("s", source), ("t", target)):
            conn.execute(f"CREATE TABLE {table} (category INTEGER, d VARCHAR, v BIGINT)")
            conn.executemany(
                f"INSERT INTO {table} VALUES (?, ?, ?)",
                [(i, label, v) for (i, label), v in values.items()],
            )

    failures = {}
    source_only = target_only = both_null = mismatch = 0
    differences = []
    for key in source.keys() | target.keys():
        a, b = source.get(key), target.get(key)
        diff = None
        if key not in target:
            category = _GroupCategory.SOURCE_ONLY
            source_only += 1
        elif key not in source:
            category = _GroupCategory.TARGET_ONLY
            target_only += 1
        elif a is None and b is None:
            both_null += 1
            continue
        elif a is None or b is None:
            category = _GroupCategory.NULL_MISMATCH
            mismatch += 1
        else:
            diff = a - b
            differences.append(diff)
            if abs(diff) <= 5:
                continue
            category = _GroupCategory.OUTSIDE_TOLERANCE
        i, label = key
        projected = (
            _OmittedValue.WIDTH if label is not None and len(label.encode("utf-8")) > 32 else label
        )
        failures[i] = ((i, projected), category, a, b, diff)

    session, lease = _session(path)
    policy = _parse_evidence_policy(
        {"failure-details": "optional", "limits": {"rows-per-check": cap, "value-bytes": 32}}
    )
    budget = _EvidenceBudget(policy.limits).begin_check()
    try:
        result = session._read_bound_grouped_evidence(
            lease, lease.scope, _operations(keys), policy, budget
        )
        assert result.fused and result.domain is _NumericDomain.EXACT_INTEGER
        assert result.summary.row == (
            size,
            source_only,
            target_only,
            both_null,
            mismatch,
            len(differences),
            0,
            min(differences),
            max(differences),
        )
        assert len(result.candidates) <= 5 * (cap + 1)
        detail = _grouped_failure_detail(
            result.summary.row,
            result.domain,
            Decimal(5),
            policy,
            result.candidates,
            key_count=len(keys),
            cap=result.cap,
        )
        assert len(detail.units) == min(cap, len(failures))
        assert len({unit.keys[0] for unit in detail.units}) == len(detail.units)
        for unit in detail.units:
            assert (
                unit.keys,
                unit.category,
                unit.source,
                unit.target,
                unit.difference,
            ) == failures[unit.keys[0]]
        if len(failures) <= cap:
            assert detail.total_units == len(failures)
            assert detail.coverage is _EvidenceCoverage.COMPLETE
        else:
            assert detail.total_units is _OmittedValue.UNKNOWN
            assert detail.coverage is _EvidenceCoverage.TRUNCATED
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("cap", (1, 100))
@pytest.mark.parametrize("removed_difference", (-8, 8))
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_grouped_transport_rejects_missing_signed_candidate(
    tmp_path: Path, duckdb: Any, monkeypatch: pytest.MonkeyPatch, removed_difference: int, cap: int
) -> None:
    """Dropping a non-extreme real signed candidate must not imply complete coverage."""
    path = tmp_path / "signed.db"
    with duckdb.connect(str(path)) as conn:
        conn.execute(
            "CREATE TABLE s AS SELECT k, v FROM (VALUES (1,-10),(2,-8),(3,-2),"
            "(4,0),(5,8),(6,10)) r(k,v)"
        )
        conn.execute("CREATE TABLE t AS SELECT k, 0::INTEGER AS v FROM s")
    policy = _parse_evidence_policy(
        {"failure-details": "optional", "limits": {"rows-per-check": cap}}
    )
    budget = _EvidenceBudget(policy.limits).begin_check()
    session, lease = _session(path)
    reader = session._verified_reader
    fetch = _ControlledReadCursor.fetchmany
    settle = _CheckEvidenceBudget.settle_transport
    active = False
    removed = 0
    reservations: list[tuple[int, int | None]] = []

    def trace(*args: Any, **kwargs: Any) -> Any:
        nonlocal active
        query = args[2]
        active = query.startswith("with source_aggregate") and "classified as materialized" in query
        return reader(*args, **kwargs)

    def read(cursor: _ControlledReadCursor, size: int) -> Any:
        nonlocal removed
        rows = fetch(cursor, size)
        if active:
            assert len(rows) == 1 + min(3, cap + 1) + min(2, cap + 1)
            filtered = [
                row for row in rows if row[0] not in (4, 5) or row[14] != removed_difference
            ]
            removed += len(rows) - len(filtered)
            return filtered
        return rows

    def record(
        allocation: _CheckEvidenceBudget, ticket: _TransportReservation, consumed: int | None
    ) -> None:
        reservations.append((ticket.maximum, consumed))
        settle(allocation, ticket, consumed)

    monkeypatch.setattr(session, "_verified_reader", trace)
    monkeypatch.setattr(_ControlledReadCursor, "fetchmany", read)
    monkeypatch.setattr(_CheckEvidenceBudget, "settle_transport", record)
    try:
        result = session._read_bound_grouped_evidence(
            lease, lease.scope, _operations(("k",)), policy, budget
        )
        assert removed == 1
        assert result.fused and result.summary.row == (6, 0, 0, 0, 0, 6, 0, -10, 10)
        assert (
            _grouped_comparison(result.summary.row, result.domain, Decimal(0)) is CheckStatus.FAIL
        )
        assert result.cap == 0 and result.candidates == ()
        assert reservations[-1][1] is None
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_projection_metadata_does_not_execute_materialized_data(duckdb: Any) -> None:
    query = (
        "with classified as materialized ("
        "select cast(error('synthetic metadata must not execute') as bigint) as v"
        ") select v, v::decimal(38,3) as d from classified"
    )
    columns = ("v", "d")
    sql = f"DESCRIBE {query}"
    with duckdb.connect(":memory:", config={"threads": "1", "memory_limit": "64MiB"}) as conn:
        assert _read_projection_description(conn, sql, columns, ("BIGINT", "DECIMAL(38,3)")) == (
            "BIGINT",
            "DECIMAL(38,3)",
        )
        with pytest.raises(duckdb.Error):
            conn.execute(query)


@pytest.mark.parametrize(
    "fault",
    (
        "missing",
        "extra",
        "reordered",
        "wrong_type",
        "oversize_type",
        "bad_nullability",
        "unexpected_attribute",
        "wrong_description",
    ),
)
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_projection_description_rejects_malformed_metadata(fault: str) -> None:
    class Cursor:
        description = tuple(
            (name, "VARCHAR")
            for name in ("column_name", "column_type", "null", "key", "default", "extra")
        )
        fetched = False

        def execute(self, query: str) -> "Cursor":
            assert query == "DESCRIBE SELECT 1 AS k, 2 AS v"
            return self

        def fetchmany(self, size: int) -> list[tuple[object, ...]]:
            assert size == 3
            self.fetched = True
            first = ("k", "INTEGER", "YES", None, None, None)
            second = ("v", "INTEGER", "YES", None, None, None)
            return {
                "missing": [first],
                "extra": [first, second, second],
                "reordered": [second, first],
                "wrong_type": [("k", "BIGINT", *first[2:]), second],
                "oversize_type": [("k", "X" * 17, *first[2:]), second],
                "bad_nullability": [(*first[:2], "unknown", *first[3:]), second],
                "unexpected_attribute": [(*first[:4], "unexpected", None), second],
                "wrong_description": [first, second],
            }[fault]

    cursor = Cursor()
    if fault == "wrong_description":
        cursor.description = (("column_name", "INTEGER"), *cursor.description[1:])
    with pytest.raises(_InvalidFailureEvidenceError):
        _read_projection_description(
            cursor, "DESCRIBE SELECT 1 AS k, 2 AS v", ("k", "v"), ("INTEGER", "INTEGER")
        )
    assert cursor.fetched is (fault != "wrong_description")


@pytest.mark.parametrize("shortfall", (0, 1))
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_grouped_description_reservation_preserves_exact_transport_boundary(
    tmp_path: Path, duckdb: Any, monkeypatch: pytest.MonkeyPatch, shortfall: int
) -> None:
    path = tmp_path / "metadata-budget.duckdb"
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE s AS SELECT 1::INTEGER AS k, 7::BIGINT AS v")
        conn.execute("CREATE TABLE t AS SELECT 1::INTEGER AS k, 2::BIGINT AS v")
    # Independent byte oracle for the known one-key, 19-field fused shape.
    initial = 9 + 4 * (9 + 16)
    description_row = 9 + 6 * 9 + len("null_mismatch_group_count") + 16 + 3
    candidate_row = 9 + 19 * 9 + 17 * 40 + 2 * 5
    maximum = initial + 20 * description_row + 12 * candidate_row
    policy = _parse_evidence_policy(
        {
            "failure-details": "optional",
            "limits": {
                "rows-per-check": 1,
                "bytes-per-check": maximum - shortfall,
                "bytes-per-run": maximum - shortfall,
            },
        }
    )
    budget = _EvidenceBudget(policy.limits).begin_check()
    reservations: list[tuple[int, int | None]] = []
    settle = _CheckEvidenceBudget.settle_transport

    def record(
        allocation: _CheckEvidenceBudget, ticket: _TransportReservation, consumed: int | None
    ) -> None:
        reservations.append((ticket.maximum, consumed))
        settle(allocation, ticket, consumed)

    monkeypatch.setattr(_CheckEvidenceBudget, "settle_transport", record)
    session, lease = _session(path)
    try:
        result = session._read_bound_grouped_evidence(
            lease, lease.scope, _operations(("k",)), policy, budget
        )
        assert result.summary.row == (1, 0, 0, 0, 0, 1, 0, 5, 5)
        expected = [(2 * initial, initial)]
        if shortfall:
            assert not result.fused and result.candidates == ()
        else:
            assert result.fused and result.cap == 1 and len(result.candidates) == 1
            expected.extend(
                [
                    (20 * description_row, 19 * description_row),
                    (12 * candidate_row, 2 * candidate_row),
                ]
            )
        assert reservations == expected
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)
