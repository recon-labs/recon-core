"""Private evaluator integration through the actual owned session reader."""

import importlib
import os
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from recon_core.adapters._key_runtime import _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE, _key_count_sql
from recon_core.adapters._project_binding import _BoundSessionError
from recon_core.adapters.duckdb import DuckDbAdapter, DuckDbSqlRenderer
from recon_core.adapters.duckdb._aggregate_runtime import _DuckDbAggregateRuntimeRenderer
from recon_core.adapters.duckdb._bound_execution import _OwnedDuckDbSession
from recon_core.adapters.duckdb.runtime_scan_guard import _local_file_identity
from recon_core.artifacts import (
    LoadedCheckPlan,
    LoadedCompiledCheck,
    LoadedCompiledContractArtifact,
    LoadedCompiledEndpoint,
)
from recon_core.check_engine._evidence import _EvidenceCapture
from recon_core.check_engine.aggregate import _execute_aggregate_check
from recon_core.check_engine.execution import _execute_row_count_check
from recon_core.check_engine.key_safety import _execute_key_safety_check
from recon_core.check_engine.models import CheckStatus
from recon_core.check_engine.scan_budget import (
    ScanBudgetContext,
    ScanExecutionEnvironment,
    classify_scan_budget,
)
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.evidence._budget import _EvidenceBudget
from recon_core.evidence._models import _EvidenceCoverage, _KeyEvidenceRequest
from recon_core.profiles import ConnectionConfig
from recon_core.services._bound_runner import _SessionReader


@pytest.fixture
def duckdb() -> Any:
    if os.environ.get("RECON_REQUIRE_DUCKDB_TESTS") == "1":
        return importlib.import_module("duckdb")
    return pytest.importorskip("duckdb")


@pytest.fixture
def database(tmp_path: Path, duckdb: Any) -> Path:
    path = tmp_path / "fixture.db"
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE s (k INTEGER, label VARCHAR, v BIGINT)")
        conn.execute("CREATE TABLE t (k INTEGER, label VARCHAR, v BIGINT)")
        conn.execute(
            "INSERT INTO s VALUES (1,'private-canary',7),(1,'private-canary',3),"
            "(2,NULL,1),(3,'source',4)"
        )
        conn.execute("INSERT INTO t VALUES (4,'target',1),(4,'target',2),(5,NULL,2)")
    return path


def _check(kind: str) -> LoadedCompiledCheck:
    if kind == "row_count_diff":
        operations = (
            {"type": "row_count", "side": "source"},
            {"type": "row_count", "side": "target"},
            {"type": "compare_counts"},
        )
    elif kind in _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE:
        operations = (
            {
                **_EXPECTED_KEY_OPERATION_BY_CHECK_TYPE[kind],
                "identity": {"kind": "grain", "keys": ["k", "label"]},
            },
        )
    else:
        grouped = kind == "grouped_aggregate_diff"
        operation = "grouped_aggregate" if grouped else "aggregate"
        operations = (
            {
                "type": operation,
                "side": "source",
                "aggregate": "sum",
                "column": "v",
                **({"group_by": ["k", "label"]} if grouped else {}),
            },
            {
                "type": operation,
                "side": "target",
                "aggregate": "sum",
                "column": "v",
                **({"group_by": ["k", "label"]} if grouped else {}),
            },
            {"type": "compare_grouped_aggregates" if grouped else "compare_aggregates"},
        )
    return LoadedCompiledCheck(
        id="check.fixture.contract.test",
        name="test",
        check_type=kind,
        contract_name="contract",
        plan=LoadedCheckPlan(id="plan.fixture.contract.test", operations=operations),
    )


def _contract() -> LoadedCompiledContractArtifact:
    return LoadedCompiledContractArtifact(
        path=Path("contract.yml"),
        project_name="fixture",
        project_version=None,
        contract_id="contract.fixture.contract",
        contract_name="contract",
        source_file="contracts/contract.yml",
        source=LoadedCompiledEndpoint(connection="warehouse", relation="main.s"),
        target=LoadedCompiledEndpoint(connection="warehouse", relation="main.t"),
        grain_keys=("k", "label"),
    )


class _Runner:
    """Test harness using the real reader and one actual owned transaction."""

    def __init__(self, database: Path, connection: ConnectionConfig) -> None:
        self.database = database
        self.connection = connection
        self.queries: list[str] = []
        self.count_proof = None

    def run(self, check: Any, contract: Any, adapter: Any, evaluate: Any) -> Any:
        identity = _local_file_identity(self.connection, self.database.parent)
        assert identity is not None
        session = _OwnedDuckDbSession(identity)
        session.open()
        try:
            lease = session.bind(
                check_id=check.id, operation=check.check_type, source="main.s", target="main.t"
            )
            assert lease is not None
            reader = session._verified_reader

            def trace(*args: Any, **kwargs: Any) -> Any:
                self.queries.append(args[2])
                return reader(*args, **kwargs)

            session._verified_reader = trace
            result = evaluate(
                lease.scope.source, lease.scope.target, _SessionReader(session, lease)
            )
            self.count_proof = session._key_count_proof
            return result
        finally:
            assert session.close() == ()
            assert session.released


def _execute(
    check: LoadedCompiledCheck, adapter: DuckDbAdapter, runner: _Runner, capture: Any
) -> Any:
    kwargs = {"bound_runner": runner, "evidence": capture}
    decision = classify_scan_budget(
        ScanBudgetContext(ScanExecutionEnvironment.LOCAL_DEV, relation_backed=True, bounded=True)
    )
    if check.check_type == "row_count_diff":
        return _execute_row_count_check(
            check, _contract(), adapter, renderer=DuckDbSqlRenderer(), **kwargs
        )
    if check.check_type in _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE:
        return _execute_key_safety_check(
            check,
            _contract(),
            adapter,
            renderer=DuckDbSqlRenderer(),
            scan_budget_decision=decision,
            **kwargs,
        )
    return _execute_aggregate_check(
        check,
        _contract(),
        adapter,
        renderer=_DuckDbAggregateRuntimeRenderer(),
        tolerance=Decimal(0),
        decision=decision,
        connections_by_name={"warehouse": adapter.connection},
        **kwargs,
    )


@pytest.mark.parametrize(
    "kind",
    (
        "row_count_diff",
        *_EXPECTED_KEY_OPERATION_BY_CHECK_TYPE,
        "sum_diff",
        "grouped_aggregate_diff",
    ),
)
@pytest.mark.regression_capture("owned-evidence-evaluator-integration")
def test_all_nine_evaluators_preserve_primary_and_private_capture(
    database: Path, kind: str
) -> None:
    connection = ConnectionConfig(
        name="warehouse", type="duckdb", config={"database": database.name}
    )
    adapter = DuckDbAdapter(connection=connection)
    check = _check(kind)
    baseline_runner = _Runner(database, connection)
    baseline = _execute(check, adapter, baseline_runner, None)
    assert baseline.status is CheckStatus.FAIL
    assert baseline_runner.count_proof is None
    for enabled in (False, True):
        policy = _parse_evidence_policy({"failure-details": "optional"} if enabled else {})
        budget = _EvidenceBudget(policy.limits).begin_check()
        capture = _EvidenceCapture(check, policy, budget=budget)
        runner = _Runner(database, connection)
        try:
            actual = _execute(check, adapter, runner, capture)
            assert actual == baseline
            assert runner.count_proof is None
            assert "private-canary" not in repr(actual)
            if not enabled:
                assert capture.detail is None
                assert runner.queries == baseline_runner.queries
            else:
                assert capture.detail is not None
                assert capture.detail.units
                assert capture.detail.coverage is _EvidenceCoverage.COMPLETE
                assert "private-canary" not in repr(capture.detail)
                if kind == "row_count_diff" or kind == "sum_diff":
                    assert runner.queries == baseline_runner.queries
                else:
                    assert budget.remaining[1] < policy.limits.bytes_per_check
        finally:
            budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("kind", ("duplicate_source_keys", "grouped_aggregate_diff"))
@pytest.mark.regression_capture("owned-evidence-evaluator-integration")
def test_evaluator_tiny_transport_budget_preserves_primary(database: Path, kind: str) -> None:
    connection = ConnectionConfig(
        name="warehouse", type="duckdb", config={"database": database.name}
    )
    adapter = DuckDbAdapter(connection=connection)
    check = _check(kind)
    baseline_runner = _Runner(database, connection)
    baseline = _execute(check, adapter, baseline_runner, None)
    policy = _parse_evidence_policy(
        {"failure-details": "optional", "limits": {"bytes-per-check": 1}}
    )
    budget = _EvidenceBudget(policy.limits).begin_check()
    capture = _EvidenceCapture(check, policy, budget=budget)
    runner = _Runner(database, connection)
    try:
        assert _execute(check, adapter, runner, capture) == baseline
        assert runner.queries == baseline_runner.queries
        assert capture.detail is not None
        assert capture.detail.units == ()
        assert capture.detail.coverage is _EvidenceCoverage.UNKNOWN
    finally:
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("kind", ("duplicate_source_keys", "grouped_aggregate_diff"))
@pytest.mark.regression_capture("owned-evidence-evaluator-integration")
def test_native_evidence_refuses_mismatched_policy_budget(database: Path, kind: str) -> None:
    connection = ConnectionConfig(
        name="warehouse", type="duckdb", config={"database": database.name}
    )
    identity = _local_file_identity(connection, database.parent)
    assert identity is not None
    session = _OwnedDuckDbSession(identity)
    session.open()
    policy = _parse_evidence_policy(
        {"failure-details": "optional", "limits": {"bytes-per-check": 1}}
    )
    budget = _EvidenceBudget(_parse_evidence_policy().limits).begin_check()
    try:
        lease = session.bind(check_id="fixture", operation=kind, source="main.s", target="main.t")
        assert lease is not None
        reader = _SessionReader(session, lease)
        operations = _check(kind).plan.operations
        if kind == "duplicate_source_keys":
            query = (
                DuckDbSqlRenderer()
                .render_operation(
                    operations[0],
                    source_relation=lease.scope.source,
                    target_relation=lease.scope.target,
                )
                .sql.strip()
            )
            query = _key_count_sql(query)
            assert reader._read_key_count(query).rows == ((1,),)
        before = session.resource_facts.execute_attempts
        with pytest.raises(_BoundSessionError):
            if kind == "duplicate_source_keys":
                reader._read_key_evidence(
                    _KeyEvidenceRequest("fixture", ("k", "label"), 1), policy, budget
                )
            else:
                plan = _DuckDbAggregateRuntimeRenderer().render_bound_grouped_plan(
                    operations,
                    source_relation=lease.scope.source,
                    target_relation=lease.scope.target,
                )
                reader._read_grouped_evidence(operations, plan, policy, budget)
        assert session.resource_facts.execute_attempts == before
    finally:
        assert session.close() == ()
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.parametrize("kind", ("duplicate_source_keys", "grouped_aggregate_diff"))
@pytest.mark.regression_capture("owned-evidence-evaluator-integration")
def test_passing_evaluators_do_not_retain_failure_units(
    database: Path, duckdb: Any, kind: str
) -> None:
    with duckdb.connect(str(database)) as conn:
        conn.execute("DELETE FROM s")
        conn.execute("DELETE FROM t")
    connection = ConnectionConfig(
        name="warehouse", type="duckdb", config={"database": database.name}
    )
    adapter = DuckDbAdapter(connection=connection)
    check = _check(kind)
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    capture = _EvidenceCapture(check, policy, budget=budget)
    runner = _Runner(database, connection)
    baseline_runner = _Runner(database, connection)
    baseline = _execute(check, adapter, baseline_runner, None)
    try:
        actual = _execute(check, adapter, runner, capture)
        assert actual == baseline
        assert actual.status is CheckStatus.PASS
        assert capture.detail is None
        assert runner.count_proof is None
        if kind == "duplicate_source_keys":
            assert runner.queries == baseline_runner.queries
            assert budget.remaining[1] == policy.limits.bytes_per_check
        else:
            assert budget.remaining[1] < policy.limits.bytes_per_check
    finally:
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("owned-evidence-evaluator-integration")
def test_grouped_invalid_native_number_has_no_private_evidence(tmp_path: Path, duckdb: Any) -> None:
    path = tmp_path / "invalid.db"
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE s AS SELECT 1 AS k, 'canary' AS label, 'NaN'::DOUBLE AS v")
        conn.execute("CREATE TABLE t AS SELECT 1 AS k, 'canary' AS label, 2::DOUBLE AS v")
    connection = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    adapter = DuckDbAdapter(connection=connection)
    check = _check("grouped_aggregate_diff")
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    capture = _EvidenceCapture(check, policy, budget=budget)
    baseline = _execute(check, adapter, _Runner(path, connection), None)
    try:
        actual = _execute(check, adapter, _Runner(path, connection), capture)
        assert actual == baseline
        assert actual.status is CheckStatus.ERROR
        assert capture.detail is None
    finally:
        budget.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("owned-evidence-evaluator-integration")
def test_arbitrary_width_grouped_summary_preserves_native_compatibility(
    tmp_path: Path, duckdb: Any
) -> None:
    version = tuple(int(part) for part in duckdb.__version__.split(".")[:2])
    if version < (1, 4):
        with duckdb.connect() as conn:
            if version < (1, 3):
                with pytest.raises(duckdb.Error):
                    conn.execute("select 1::VARINT")
            else:
                assert conn.execute("select typeof(1::VARINT)").fetchone() == ("VARINT",)
        return
    path = tmp_path / "wide-number.db"
    digits = "1" + "0" * 5000 + "1"
    with duckdb.connect(str(path)) as conn:
        conn.execute(f"CREATE TABLE s AS SELECT 1 AS k, 'canary' AS label, '{digits}'::BIGNUM AS v")
        conn.execute("CREATE TABLE t AS SELECT 1 AS k, 'canary' AS label, 0::BIGNUM AS v")
    connection = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    adapter = DuckDbAdapter(connection=connection)
    check = _check("grouped_aggregate_diff")
    policy = _parse_evidence_policy({"failure-details": "optional"})
    budget = _EvidenceBudget(policy.limits).begin_check()
    capture = _EvidenceCapture(check, policy, budget=budget)
    runner = _Runner(path, connection)
    baseline = _execute(check, adapter, _Runner(path, connection), None)
    try:
        assert baseline.status is CheckStatus.FAIL
        assert _execute(check, adapter, runner, capture) == baseline
        assert capture.detail is not None
        assert capture.detail.units == ()
        assert capture.detail.coverage is _EvidenceCoverage.UNKNOWN
        final = [query for query in runner.queries if query.startswith("with source_aggregate")]
        assert len(final) == 1
        assert "union all" not in final[0]
    finally:
        budget.finish(rows=0, encoded_bytes=0)
