"""Actual owned key-evidence transport and malformed-candidate proof."""

import importlib
import os
from collections import Counter
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from recon_core.adapters._project_binding import _BindingLease, _BoundSessionError
from recon_core.adapters.duckdb import DuckDbSqlRenderer
from recon_core.adapters.duckdb import _bound_execution as binding
from recon_core.adapters.duckdb._bound_execution import _OwnedDuckDbSession
from recon_core.adapters.duckdb._evidence_runtime import _read_key_candidates
from recon_core.adapters.duckdb.runtime_scan_guard import _local_file_identity
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.evidence._budget import _EvidenceBudget
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._models import _InvalidFailureEvidenceError, _KeyEvidenceRequest
from recon_core.profiles import ConnectionConfig


@pytest.fixture
def duckdb() -> Any:
    if os.environ.get("RECON_REQUIRE_DUCKDB_TESTS") == "1":
        try:
            return importlib.import_module("duckdb")
        except ImportError:
            pytest.fail("Required evidence tests need .[dev,duckdb].", pytrace=False)
    return pytest.importorskip("duckdb")


@pytest.fixture
def database(tmp_path: Path, duckdb: Any) -> Path:
    path = tmp_path / "fixture.db"
    with duckdb.connect(str(path)) as conn:
        for table in ("s", "t"):
            conn.execute(
                f'CREATE TABLE {table} ("row_count" BIGINT, "key_1" VARCHAR, '
                '"occurrences" DECIMAL(30,3), "key_2" BOOLEAN)'
            )
        conn.execute(
            """INSERT INTO s VALUES
            (1,'dup',123456789012345678901234567.123,true),
            (1,'dup',123456789012345678901234567.123,true),
            (2,NULL,1.000,false),(2,NULL,1.000,false),
            (3,'=1+1',3.000,true),(4,repeat('é',3000),4.000,true),
            (5,'shared',5.000,false),(6,'',NULL,true)"""
        )
        conn.execute(
            """INSERT INTO t VALUES
            (5,'shared',5.000,false),(8,'target only',8.000,true),
            (8,'target only',8.000,true),(9,NULL,9.000,false)"""
        )
    return path


_KEYS = ("row_count", "key_1", "occurrences", "key_2")
_OPERATIONS = {
    "null_source_keys": {"type": "null_key", "side": "source"},
    "null_target_keys": {"type": "null_key", "side": "target"},
    "duplicate_source_keys": {"type": "duplicate_key", "side": "source"},
    "duplicate_target_keys": {"type": "duplicate_key", "side": "target"},
    "missing_keys": {"type": "key_diff", "direction": "source_minus_target"},
    "extra_keys": {"type": "key_diff", "direction": "target_minus_source"},
}


def _session(database: Path, kind: str) -> tuple[_OwnedDuckDbSession, _BindingLease]:
    identity = _local_file_identity(
        ConnectionConfig(name="warehouse", type="duckdb", config={"database": database.name}),
        database.parent,
    )
    assert identity is not None
    session = _OwnedDuckDbSession(identity)
    session.open()
    try:
        lease = session.bind(
            check_id="check.fixture", operation=kind, source="main.s", target="main.t"
        )
        assert lease is not None
    except BaseException:
        session.close()
        raise
    return session, lease


def _count(
    session: _OwnedDuckDbSession, lease: _BindingLease, keys: tuple[str, ...] = _KEYS
) -> int:
    operation = {
        **_OPERATIONS[lease.scope.operation],
        "identity": {"kind": "grain", "keys": list(keys)},
    }
    sql = (
        DuckDbSqlRenderer()
        .render_operation(
            operation, source_relation=lease.scope.source, target_relation=lease.scope.target
        )
        .sql.strip()
    )
    query = f"select count(*) as failure_count\nfrom (\n{sql}\n) as recon_key_safety_failures"
    count = session._read_bound_query(lease, lease.scope, query, evidence_proof=True).rows[0][0]
    assert type(count) is int
    return count


@pytest.mark.parametrize(
    "kind,total",
    [
        ("null_source_keys", 3),
        ("null_target_keys", 1),
        ("duplicate_source_keys", 1),
        ("duplicate_target_keys", 1),
        ("missing_keys", 3),
        ("extra_keys", 1),
    ],
)
@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_pinned_native_key_evidence_conformance(database: Path, kind: str, total: int) -> None:
    session, lease = _session(database, kind)
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    try:
        assert _count(session, lease) == total
        before = session.resource_facts
        result = session._read_bound_key_evidence(
            lease, lease.scope, _KeyEvidenceRequest("check.fixture", _KEYS, total), policy, budget
        )
        assert result is not None
        assert len(result.candidates) == total
        assert result.cap >= total
        assert session.resource_facts.execute_attempts > before.execute_attempts
        assert session.resource_facts.fetch_attempts > before.fetch_attempts
        assert budget.remaining[1] < policy.limits.bytes_per_check
        if kind.startswith("duplicate"):
            assert result.candidates[0].occurrences == 2
            assert type(result.candidates[0].keys[0]) is int
        if kind == "duplicate_source_keys":
            assert result.candidates[0].keys == (
                1,
                "dup",
                Decimal("123456789012345678901234567.123"),
                True,
            )
        if kind == "missing_keys":
            assert sum(c.keys[1] is _OmittedValue.WIDTH for c in result.candidates) == 1
        if kind.startswith("null"):
            assert all(None in c.keys for c in result.candidates)
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)
    assert session.released


@pytest.mark.parametrize("classes", (("keys",), ("counts",), ("aggregates",)))
@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_key_evidence_policy_suppresses_values_before_transport(
    database: Path, classes: tuple[str, ...]
) -> None:
    session, lease = _session(database, "duplicate_source_keys")
    policy = _parse_evidence_policy({"failure-details": "optional", "data-classes": list(classes)})
    budget = _EvidenceBudget(policy.limits).begin_check()
    try:
        total = _count(session, lease)
        before = session.resource_facts
        result = session._read_bound_key_evidence(
            lease, lease.scope, _KeyEvidenceRequest("check.fixture", _KEYS, total), policy, budget
        )
        if classes == ("aggregates",):
            assert result is None
            assert session.resource_facts == before
        else:
            assert result is not None
            candidate = result.candidates[0]
            if classes == ("counts",):
                assert candidate.keys == (_OmittedValue.POLICY,) * 4
                assert candidate.occurrences == 2
            else:
                assert candidate.keys[1] == "dup"
                assert candidate.occurrences is _OmittedValue.POLICY
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_native_key_candidate_row_cap_and_tiny_budget(database: Path) -> None:
    for row_cap, byte_cap, expected in ((1, 1048576, 1), (100, 1, 0)):
        session, lease = _session(database, "missing_keys")
        policy = _parse_evidence_policy(
            {
                "failure-details": "optional",
                "limits": {"rows-per-check": row_cap, "bytes-per-check": byte_cap},
            }
        )
        budget = _EvidenceBudget(policy.limits).begin_check()
        try:
            total = _count(session, lease)
            before = session.resource_facts
            result = session._read_bound_key_evidence(
                lease,
                lease.scope,
                _KeyEvidenceRequest("check.fixture", _KEYS, total),
                policy,
                budget,
            )
            if expected:
                assert result is not None
                assert len(result.candidates) == expected
            else:
                assert result is None
                assert session.resource_facts == before
        finally:
            assert session.close() == ()
            budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("mismatch", ("foreign", "keys", "count", "before_count", "replay"))
@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_key_evidence_requires_exact_existing_count_and_lease(
    database: Path, mismatch: str
) -> None:
    session, lease = _session(database, "duplicate_source_keys")
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    request = _KeyEvidenceRequest("check.fixture", _KEYS, 1)
    try:
        if mismatch != "before_count":
            assert _count(session, lease) == 1
        if mismatch == "foreign":
            lease = _BindingLease(lease.scope)
        elif mismatch == "keys":
            request = replace(request, keys=("row_count",))
        elif mismatch == "count":
            request = replace(request, total=2)
        elif mismatch == "replay":
            assert (
                session._read_bound_key_evidence(lease, lease.scope, request, policy, budget)
                is not None
            )
        before = session.resource_facts.execute_attempts
        with pytest.raises(_BoundSessionError):
            session._read_bound_key_evidence(lease, lease.scope, request, policy, budget)
        assert session.resource_facts.execute_attempts == before
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_disabled_native_key_evidence_does_not_execute(database: Path) -> None:
    session, lease = _session(database, "missing_keys")
    policy = _parse_evidence_policy()
    budget = _EvidenceBudget(policy.limits).begin_check()
    try:
        total = _count(session, lease)
        before = session.resource_facts
        assert (
            session._read_bound_key_evidence(
                lease,
                lease.scope,
                _KeyEvidenceRequest("check.fixture", _KEYS, total),
                policy,
                budget,
            )
            is None
        )
        assert session.resource_facts == before
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize(
    "rows",
    [
        [(1, 1), (2, 1)],
        [(1, 9)],
        [("private-canary", 1)],
        [(None, 1)],
        [(1, 2)],
        [(True, 1)],
        [(None, True)],
        [(2**100, 1)],
        [(1,)],
        [],
    ],
)
@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_native_candidate_rows_and_width_are_bounded(rows: list[tuple]) -> None:
    class Cursor:
        description = (("k0", "BIGINT"), ("s0", "INTEGER"))

        def execute(self, statement: str) -> Any:
            assert statement == "approved"
            return self

        def fetchmany(self, count: int) -> list[tuple]:
            assert count == 2
            return rows

        def fetchall(self) -> Any:
            raise AssertionError("Unbounded fetch")

    with pytest.raises(_InvalidFailureEvidenceError):
        _read_key_candidates(
            Cursor(),
            "approved",
            kinds=("BIGINT",),
            permit_keys=True,
            duplicate=False,
            permit_counts=False,
            value_bytes=4096,
            expected_rows=1,
        )


@pytest.mark.parametrize(
    "description",
    [
        (("k0", "VARCHAR"), ("s0", "INTEGER")),
        (("k0", "BIGINT"), ("s0", "VARCHAR")),
        (("k0", "BLOB"), ("s0", "INTEGER")),
        (("k0", None), ("s0", "INTEGER")),
        (("wrong", "BIGINT"), ("s0", "INTEGER")),
    ],
)
@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_native_type_description_is_rejected_before_fetch(description: tuple) -> None:
    class Cursor:
        def __init__(self) -> None:
            self.description = description
            self.fetches = 0

        def execute(self, statement: str) -> Any:
            assert statement == "approved"
            return self

        def fetchmany(self, count: int) -> list[tuple]:
            self.fetches += 1
            return [("private-canary", 1)]

    cursor = Cursor()
    with pytest.raises(_InvalidFailureEvidenceError):
        _read_key_candidates(
            cursor,
            "approved",
            kinds=("BIGINT",),
            permit_keys=True,
            duplicate=False,
            permit_counts=False,
            value_bytes=4096,
            expected_rows=1,
        )
    assert cursor.fetches == 0


@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_unsupported_key_types_and_nonfinite_values_are_omitted_before_fetch(
    tmp_path: Path, duckdb: Any
) -> None:
    path = tmp_path / "typed.db"
    with duckdb.connect(str(path)) as conn:
        for table in ("s", "t"):
            conn.execute(
                f"CREATE TABLE {table} AS SELECT NULL::INTEGER AS absent, "
                "repeat('é', 3000) AS wide, DATE '2026-01-01' AS date_key, "
                "[1,2,3] AS list_key, 'NaN'::DOUBLE AS float_key, "
                "18446744073709551615::UBIGINT AS unsigned_key, "
                "0.123::DECIMAL(38,38) AS exact_key"
            )
    keys = ("absent", "wide", "date_key", "list_key", "float_key", "unsigned_key", "exact_key")
    session, lease = _session(path, "null_source_keys")
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    try:
        assert _count(session, lease, keys) == 1
        result = session._read_bound_key_evidence(
            lease, lease.scope, _KeyEvidenceRequest("check.fixture", keys, 1), policy, budget
        )
        assert result is not None
        assert result.candidates[0].keys == (
            None,
            _OmittedValue.WIDTH,
            _OmittedValue.UNSUPPORTED,
            _OmittedValue.UNSUPPORTED,
            _OmittedValue.UNSUPPORTED,
            18446744073709551615,
            Decimal("0.123" + "0" * 35),
        )
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("binding_lost", (False, True))
@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_evidence_respects_owned_admission_and_controls(
    database: Path, monkeypatch: pytest.MonkeyPatch, binding_lost: bool
) -> None:
    """Refuse an invalidated identity before any new evidence statement."""
    session, lease = _session(database, "missing_keys")
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    before = database.read_bytes()
    try:
        total = _count(session, lease)
        facts = session.resource_facts
        if binding_lost:
            # Simulate the filesystem identity observation after replacement;
            # do not rename an open native file on platforms that prohibit it.
            monkeypatch.setattr(binding, "_current_file_identity", lambda path: None)
            with pytest.raises(_BoundSessionError):
                session._read_bound_key_evidence(
                    lease,
                    lease.scope,
                    _KeyEvidenceRequest("check.fixture", _KEYS, total),
                    policy,
                    budget,
                )
            assert session.resource_facts == facts
            assert budget.remaining[1] == policy.limits.bytes_per_check
        else:
            result = session._read_bound_key_evidence(
                lease,
                lease.scope,
                _KeyEvidenceRequest("check.fixture", _KEYS, total),
                policy,
                budget,
            )
            assert result is not None and len(result.candidates) == total
            assert session.resource_facts.execute_attempts > facts.execute_attempts
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)
    assert session.released and database.read_bytes() == before


@pytest.mark.parametrize("kind", tuple(_OPERATIONS))
@pytest.mark.parametrize("size,cap", ((16, 100), (2048, 5)))
@pytest.mark.regression_capture("owned-bounded-key-evidence")
def test_pinned_native_evidence_conformance(
    tmp_path: Path, duckdb: Any, kind: str, size: int, cap: int
) -> None:
    """Independent Python multiset oracle for each real native failure relation."""
    path = tmp_path / "oracle.db"
    keys = ("row_count", "key_1")

    def key(i: int) -> tuple[int, str | None]:
        label = None if i % 7 == 0 else "é" * 32 if i % 3 == 0 else f"k{i}"
        return i, label

    def rows(start: int, divisor: int) -> list[tuple[int, str | None]]:
        return [
            key(i)
            for i in range(start, start + size)
            for _ in range(2 if i % divisor == 0 else 1)
        ]

    source, target = rows(0, 5), rows(size // 2, 11)
    with duckdb.connect(str(path)) as conn:
        for table, data in (("s", source), ("t", target)):
            conn.execute(f'CREATE TABLE {table} ("row_count" BIGINT, "key_1" VARCHAR)')
            conn.executemany(f"INSERT INTO {table} VALUES (?, ?)", data)
    side = source if "source" in kind else target
    if kind.startswith("null"):
        expected = [(k, None) for k in side if None in k]
    elif kind.startswith("duplicate"):
        counts = Counter(k for k in side if None not in k)
        expected = [(k, n) for k, n in counts.items() if n > 1]
    else:
        left, right = (source, target) if kind == "missing_keys" else (target, source)
        expected = [(k, None) for k in set(left) - set(right) if None not in k]

    def projected(k: tuple[int, str | None]) -> tuple[int, object]:
        label = k[1]
        return k[0], (
            _OmittedValue.WIDTH if label is not None and len(label.encode("utf-8")) > 32 else label
        )

    truth = Counter((projected(k), n) for k, n in expected)
    assert truth
    session, lease = _session(path, kind)
    policy = _parse_evidence_policy(
        {"failure-details": "optional", "limits": {"rows-per-check": cap, "value-bytes": 32}}
    )
    budget = _EvidenceBudget(policy.limits).begin_check()
    before = path.read_bytes()
    try:
        assert _count(session, lease, keys) == len(expected)
        batch = session._read_bound_key_evidence(
            lease,
            lease.scope,
            _KeyEvidenceRequest("check.fixture", keys, len(expected)),
            policy,
            budget,
        )
        assert batch is not None
        actual = Counter((candidate.keys, candidate.occurrences) for candidate in batch.candidates)
        assert not actual - truth
        assert len(batch.candidates) == min(cap, len(expected))
        if len(expected) <= cap:
            assert actual == truth
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)
    assert session.released and path.read_bytes() == before
