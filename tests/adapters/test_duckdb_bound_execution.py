"""Native and unit proof of the private local DuckDB binding boundary."""

import importlib
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from recon_core.adapters.duckdb import _bound_execution as binding
from recon_core.adapters.duckdb import runtime_scan_guard as guard
from recon_core.adapters.duckdb.renderer_sql import render_relation
from recon_core.adapters.models import Relation
from recon_core.profiles import ConnectionConfig


@pytest.fixture
def duckdb() -> Any:
    if os.environ.get("RECON_REQUIRE_DUCKDB_TESTS") == "1":
        try:
            return importlib.import_module("duckdb")
        except ImportError:
            pytest.fail("Required binding tests need .[dev,duckdb].", pytrace=False)
    return pytest.importorskip("duckdb")


@pytest.mark.regression_capture("key-safety-duckdb-identifier-case-metadata")
@pytest.mark.parametrize(
    ("identifier", "expected"),
    [("MiXeD", "mixed"), ("Ä", "Ä"), ("ä", "ä"), ("Straße", "straße")],
)
def test_binding_identifier_key_is_ascii_only(identifier: str, expected: str) -> None:
    assert guard._duckdb_identifier_key(identifier) == expected


@pytest.mark.regression_capture("key-safety-duckdb-identifier-case-metadata")
@pytest.mark.parametrize("identifier", ["Ä", "ä"])
def test_qualified_relation_binding_preserves_distinct_unicode_tables(
    tmp_path: Path, duckdb: Any, identifier: str
) -> None:
    database = tmp_path / "local.data"
    connection = duckdb.connect(str(database))
    try:
        connection.execute('CREATE TABLE "Ä" AS SELECT 1 AS id')
        connection.execute('CREATE TABLE "ä" AS SELECT 2 AS id')
        assert connection.execute('SELECT id FROM "Ä"').fetchall() == [(1,)]
        assert connection.execute('SELECT id FROM "ä"').fetchall() == [(2,)]
    finally:
        connection.close()

    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": "local.data"})
    status = guard.bounded_local_duckdb_scan_status(
        config,
        source_relation=identifier,
        target_relation=identifier,
        project_root=tmp_path,
    )
    assert status.local_dev
    assert status.bounded, "Distinct identifiers must not be collapsed by Unicode folding."

    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    other = "ä" if identifier == "Ä" else "Ä"
    expected = 1 if identifier == "Ä" else 2
    try:
        session.open()
        lease = session.bind(
            check_id="check-1", operation="row_count_diff", source=identifier, target=other
        )
        assert lease is not None
        assert lease.scope.source.identifier == identifier
        assert lease.scope.target.identifier == other
        for relation, value in ((lease.scope.source, expected), (lease.scope.target, 3 - expected)):
            query = f"select id from {render_relation(relation)}"
            assert session._read_bound_query(lease, lease.scope, query).rows == ((value,),)
    finally:
        assert session.close() == ()


@pytest.mark.parametrize("kind", ["missing", "directory", "wal", "tmp", "symlink_escape"])
def test_file_scope_admission(tmp_path: Path, kind: str) -> None:
    project = tmp_path / "project"
    project.mkdir()
    path = project / "local.data"
    if kind == "directory":
        path.mkdir()
    elif kind in {"wal", "tmp"}:
        path.touch()
        path.with_name(f"{path.name}.{kind}").touch()
    elif kind == "symlink_escape":
        outside = tmp_path / "outside.data"
        outside.touch()
        try:
            path.symlink_to(outside)
        except (OSError, NotImplementedError):
            pytest.skip("Symlinks are unavailable on this platform.")
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    assert guard._local_file_identity(config, project) is None
    if kind == "missing":
        assert not path.exists()


def test_file_identity_detects_size_and_replacement(tmp_path: Path) -> None:
    path = tmp_path / "local.data"
    path.write_bytes(b"a")
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    assert guard._current_file_identity(path) == identity
    path.write_bytes(b"ab")
    assert guard._current_file_identity(path) != identity
    replacement = tmp_path / "replacement"
    replacement.write_bytes(b"a")
    replacement.replace(path)
    assert guard._current_file_identity(path) != identity


@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_qualified_relation_binding_and_owned_cleanup(tmp_path: Path, duckdb: Any) -> None:
    path = tmp_path / "local.data"
    writer = duckdb.connect(str(path))
    try:
        writer.execute('CREATE TABLE "MiXeD" AS SELECT 1 AS id')
        writer.execute("CREATE SCHEMA other")
        writer.execute('CREATE TABLE other."MiXeD" AS SELECT 2 AS id')
        writer.execute('CREATE VIEW "v" AS SELECT * FROM "MiXeD"')
    finally:
        writer.close()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        assert session.resolve_relation("mixed") is None
        assert session.resolve_relation("v") is None
        assert session.resolve_relation("absent") is None
        main = session.resolve_relation("MAIN.mixed")
        other = session.resolve_relation("other.mixed")
        assert main is not None and main.catalog is not None
        assert main == Relation(identifier="MiXeD", schema="main", catalog=main.catalog)
        assert other == Relation(identifier="MiXeD", schema="other", catalog=main.catalog)
        assert session.resolve_relation(f"{main.catalog}.main.mixed") == main
        assert session.resolve_relation("wrong.main.mixed") is None
        assert session.resolve_relation("absent.mixed") is None
        lease = session.bind(
            check_id="check-1",
            operation="row_count_diff",
            source="MAIN.mixed",
            target=f"{main.catalog}.other.mixed",
        )
        assert lease is not None
        assert lease.scope.source == main and lease.scope.target == other
        for relation, value in ((lease.scope.source, 1), (lease.scope.target, 2)):
            query = f"select id from {render_relation(relation)}"
            assert session._read_bound_query(lease, lease.scope, query).rows == ((value,),)
        with pytest.raises(Exception, match="(?i)(configuration|read.only)"):
            duckdb.connect(str(path))
    finally:
        assert session.close() == ()
    assert session.released
    with pytest.raises(binding._BoundSessionError):
        session.resolve_relation("main.mixed")
    writer = duckdb.connect(str(path))
    try:
        assert writer.execute("SELECT count(*) FROM main.mixed").fetchall() == [(1,)]
        assert writer.execute("SELECT id FROM other.mixed").fetchall() == [(2,)]
    finally:
        writer.close()


def test_owned_session_refuses_new_sidecar(tmp_path: Path, duckdb: Any) -> None:
    path = tmp_path / "local.data"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 1 AS id")
    finally:
        writer.close()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        assert session.resolve_relation("src") is not None
        path.with_name(f"{path.name}.tmp").touch()
        with pytest.raises(binding._BoundSessionError, match="binding could not be verified"):
            session.resolve_relation("src")
        path.with_name(f"{path.name}.tmp").unlink()
        with pytest.raises(binding._BoundSessionError):
            session.resolve_relation("src")
    finally:
        assert session.close() == ()
    assert session.released


@pytest.mark.parametrize(
    ("failure", "expected_queries", "released", "cleanup_count"),
    [
        ("begin", ["BEGIN TRANSACTION"], True, 0),
        ("rollback", ["BEGIN TRANSACTION", "ROLLBACK"], True, 1),
        ("close", ["BEGIN TRANSACTION", "ROLLBACK"], False, 1),
        ("both", ["BEGIN TRANSACTION", "ROLLBACK"], False, 2),
    ],
)
def test_owned_session_cleanup_failures(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
    expected_queries: list[str],
    released: bool,
    cleanup_count: int,
) -> None:
    path = tmp_path / "local.data"
    path.touch()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    queries: list[str] = []
    closes: list[bool] = []

    class Connection:
        def execute(self, query: str) -> None:
            queries.append(query)
            if query == "BEGIN TRANSACTION" and failure == "begin":
                raise RuntimeError("sensitive-native-error")
            if query == "ROLLBACK" and failure in {"rollback", "both"}:
                raise RuntimeError("sensitive-native-error")

        def close(self) -> None:
            closes.append(True)
            if failure in {"close", "both"}:
                raise RuntimeError("sensitive-native-error")

    def connect(database: str, *, read_only: bool) -> Connection:
        assert database == str(path)
        assert read_only
        return Connection()

    monkeypatch.setattr(binding, "import_module", lambda name: SimpleNamespace(connect=connect))
    session = binding._OwnedDuckDbSession(identity)
    try:
        if failure == "begin":
            with pytest.raises(binding._BoundSessionError) as error:
                session.open()
            assert error.value.diagnostic.code == "RC_ADAPTER_CONNECTION_FAILED"
            assert "sensitive-native-error" not in str(error.value)
        else:
            session.open()
    finally:
        diagnostics = session.close()
    assert queries == expected_queries
    assert closes == [True]
    assert session.released is released
    assert len(diagnostics) == cleanup_count
    assert all(diagnostic.code == "RC_ADAPTER_CLOSE_FAILED" for diagnostic in diagnostics)
    assert all("sensitive-native-error" not in str(diagnostic) for diagnostic in diagnostics)
    assert session.close() == diagnostics
    assert closes == [True]


@pytest.mark.parametrize(
    "mismatch", ["check", "operation", "source", "target", "session", "ended", "sidecar", "rebind"]
)
@pytest.mark.regression_capture("duckdb-owned-project-binding")
@pytest.mark.regression_capture("duckdb-worker-control-protocol")
@pytest.mark.regression_capture("duckdb-worker-bound-session-scope")
def test_lease_invalidation(tmp_path: Path, duckdb: Any, mismatch: str) -> None:
    path = tmp_path / "local.data"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 1 AS id")
        writer.execute("CREATE TABLE dst AS SELECT 2 AS id")
    finally:
        writer.close()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    other = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        lease = session.bind(
            check_id="check-1", operation="row_count_diff", source="src", target="dst"
        )
        assert lease is not None
        scope = lease.scope
        assert scope.source.schema == "main"
        assert scope.target.schema == "main"
        assert scope.source.catalog == scope.target.catalog
        session.verify_lease(lease, scope)
        if mismatch == "session":
            other.open()
            other_lease = other.bind(
                check_id="check-1", operation="row_count_diff", source="src", target="dst"
            )
            assert other_lease is not None and other_lease.scope == scope
            with pytest.raises(binding._BoundSessionError):
                session.verify_lease(other_lease, scope)
        elif mismatch == "ended":
            assert session.close() == ()
            with pytest.raises(binding._BoundSessionError):
                session.verify_lease(lease, scope)
        elif mismatch == "sidecar":
            path.with_name(f"{path.name}.wal").touch()
            try:
                with pytest.raises(binding._BoundSessionError):
                    session.verify_lease(lease, scope)
            finally:
                path.with_name(f"{path.name}.wal").unlink()
        elif mismatch == "rebind":
            with pytest.raises(binding._BoundSessionError):
                session.bind(
                    check_id="check-2", operation="row_count_diff", source="src", target="dst"
                )
        else:
            changed = binding._BindingScope(
                check_id="check-2" if mismatch == "check" else scope.check_id,
                operation="sum_diff" if mismatch == "operation" else scope.operation,
                source=scope.target if mismatch == "source" else scope.source,
                target=scope.source if mismatch == "target" else scope.target,
            )
            with pytest.raises(binding._BoundSessionError) as error:
                session.verify_lease(lease, changed)
            assert error.value.diagnostic.code == "RC_RUNTIME_BINDING_PROOF_FAILED"
        with pytest.raises(binding._BoundSessionError):
            session.verify_lease(lease, scope)
    finally:
        assert other.close() == ()
        assert session.close() == ()


@pytest.mark.regression_capture("duckdb-worker-control-protocol")
@pytest.mark.regression_capture("duckdb-worker-bound-session-scope")
def test_scope_refusal_cannot_be_rebound(tmp_path: Path, duckdb: Any) -> None:
    path = tmp_path / "local.data"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 1 AS id")
        writer.execute("CREATE VIEW dst AS SELECT * FROM src")
    finally:
        writer.close()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        lease = session.bind(
            check_id="check-1", operation="row_count_diff", source="src", target="dst"
        )
        assert lease is None
        with pytest.raises(binding._BoundSessionError):
            session.bind(check_id="check-1", operation="row_count_diff", source="src", target="src")
    finally:
        assert session.close() == ()


@pytest.mark.regression_capture("duckdb-worker-bound-session-scope")
def test_bound_query_reads_canonical_relation(tmp_path: Path, duckdb: Any) -> None:
    path = tmp_path / "local.data"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 17 AS id")
        writer.execute("CREATE TABLE dst AS SELECT 23 AS id")
    finally:
        writer.close()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        lease = session.bind(
            check_id="check-1", operation="row_count_diff", source="src", target="dst"
        )
        assert lease is not None
        query = f"select count(*) as n from {render_relation(lease.scope.source)}"
        result = session._read_bound_query(lease, lease.scope, query)
        assert result.columns == ("n",)
        assert result.rows == ((1,),)
        path.with_name(f"{path.name}.tmp").touch()
        with pytest.raises(binding._BoundSessionError) as error:
            session._read_bound_query(lease, lease.scope, query)
        assert error.value.diagnostic.code == "RC_RUNTIME_BINDING_PROOF_FAILED"
    finally:
        assert session.close() == ()


@pytest.mark.regression_capture("duckdb-owned-project-binding")
@pytest.mark.regression_capture("duckdb-worker-control-protocol")
def test_aggregate_describe_cannot_bypass_invalidated_binding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "local.data"
    path.touch()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    executed: list[str] = []

    class Cursor:
        description = (("n", "NUMBER"),)

        def fetchmany(self, size: int) -> list[tuple[int]]:
            path.with_name(f"{path.name}.wal").touch()
            return [(1,)]

    class Connection:
        def execute(self, query: str) -> Cursor:
            executed.append(query)
            return Cursor()

        def close(self) -> None:
            pass

    monkeypatch.setattr(
        binding,
        "import_module",
        lambda name: SimpleNamespace(connect=lambda *a, **kw: Connection()),
    )
    monkeypatch.setattr(binding, "_local_duckdb_catalog_names", lambda *a: frozenset({"local"}))
    monkeypatch.setattr(
        binding,
        "_resolve_local_base_table",
        lambda connection, relation, **kw: Relation(
            identifier=relation.identifier, schema="main", catalog="local"
        ),
    )
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        lease = session.bind(check_id="check-1", operation="sum_diff", source="src", target="dst")
        assert lease is not None
        query = 'select sum(id) as n from "local"."main"."src"'
        with pytest.raises(binding._BoundSessionError) as error:
            session._read_bound_aggregate(lease, lease.scope, query, expected_columns=("n",))
        assert error.value.diagnostic.code == "RC_RUNTIME_BINDING_PROOF_FAILED"
        assert executed == ["BEGIN TRANSACTION", query]
    finally:
        assert session.close() == ()
    assert executed[-1] == "ROLLBACK"


@pytest.mark.parametrize("rows", [None, [("invalid",)], [(1, None, "path")], [(1, "local", 123)]])
@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_malformed_catalog_evidence_is_not_scope_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rows: Any
) -> None:
    path = tmp_path / "local.data"
    path.touch()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None

    class Connection:
        def execute(self, query: str) -> Any:
            return SimpleNamespace(fetchall=lambda: rows)

        def close(self) -> None:
            pass

    monkeypatch.setattr(
        binding,
        "import_module",
        lambda name: SimpleNamespace(connect=lambda *a, **kw: Connection()),
    )
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        with pytest.raises(binding._BoundSessionError) as error:
            session.bind(check_id="check-1", operation="sum_diff", source="src", target="dst")
        assert error.value.diagnostic.code == "RC_RUNTIME_BINDING_PROOF_FAILED"
    finally:
        assert session.close() == ()


@pytest.mark.parametrize("mode", ["relative", "absolute", "inside_symlink"])
def test_local_file_identity_preserves_canonical_path(tmp_path: Path, mode: str) -> None:
    path = tmp_path / "local.data"
    path.touch()
    authored = path.name if mode == "relative" else str(path)
    if mode == "inside_symlink":
        link = tmp_path / "link.data"
        try:
            link.symlink_to(path)
        except (OSError, NotImplementedError):
            pytest.skip("Symlinks are unavailable on this platform.")
        authored = str(link)
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": authored})
    assert guard._local_file_identity(config, tmp_path) == guard._current_file_identity(path)
    assert guard._current_file_identity(path) is not None


@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_mismatched_table_metadata_is_invalid_evidence() -> None:
    class Cursor:
        def fetchmany(self, size: int) -> list[tuple[str, ...]]:
            assert size == 2
            return [("local", "main", "unrelated", "BASE TABLE")]

    class Connection:
        def execute(self, query: str, parameters: list[str]) -> Cursor:
            return Cursor()

    relation = guard._duckdb_relation_name("src")
    assert relation is not None
    with pytest.raises(guard._BindingMetadataError):
        guard._resolve_local_base_table(
            Connection(), relation, local_catalog_names=frozenset({"local"})
        )


@pytest.mark.parametrize("drift", ["mtime", "replacement"])
@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_file_drift_invalidates_active_lease(tmp_path: Path, duckdb: Any, drift: str) -> None:
    path = tmp_path / "local.data"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 1 AS id")
    finally:
        writer.close()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        lease = session.bind(
            check_id="check-1", operation="row_count_diff", source="src", target="src"
        )
        assert lease is not None
        if drift == "mtime":
            os.utime(path, ns=(identity.modified_ns, identity.modified_ns + 2000000000))
        else:
            replacement = tmp_path / "replacement"
            replacement.write_bytes(path.read_bytes())
            try:
                replacement.replace(path)
            except PermissionError:
                pytest.skip("Platform does not allow replacing an open database file.")
        with pytest.raises(binding._BoundSessionError) as error:
            session.verify_lease(lease, lease.scope)
        assert error.value.diagnostic.code == "RC_RUNTIME_BINDING_PROOF_FAILED"
    finally:
        assert session.close() == ()


@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_quoted_relation_and_temp_shadow_keep_exact_binding(tmp_path: Path, duckdb: Any) -> None:
    path = tmp_path / "local.data"
    writer = duckdb.connect(str(path))
    try:
        writer.execute('CREATE TABLE "quoted""table" AS SELECT 17 AS id')
    finally:
        writer.close()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        lease = session.bind(
            check_id="check-1",
            operation="row_count_diff",
            source='quoted"table',
            target='quoted"table',
        )
        assert lease is not None
        # Deliberate test-only intrusion into the otherwise unshared connection.
        session._connection.execute('CREATE TEMP TABLE "quoted""table" AS SELECT 99 AS id')
        query = f"select id from {render_relation(lease.scope.source)}"
        assert session._read_bound_query(lease, lease.scope, query).rows == ((17,),)
        assert session.resolve_relation('temp.main.quoted"table') is None
    finally:
        assert session.close() == ()


@pytest.mark.parametrize("operation", ["row_count_diff", "sum_diff"])
@pytest.mark.regression_capture("duckdb-owned-project-binding")
@pytest.mark.regression_capture("duckdb-worker-bound-session-scope")
def test_lease_rejects_wrong_transport_family(tmp_path: Path, duckdb: Any, operation: str) -> None:
    path = tmp_path / "local.data"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 1 AS id")
    finally:
        writer.close()
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    identity = guard._local_file_identity(config, tmp_path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    try:
        session.open()
        lease = session.bind(check_id="check-1", operation=operation, source="src", target="src")
        assert lease is not None
        query = f"select count(*) as n from {render_relation(lease.scope.source)}"
        with pytest.raises(binding._BoundSessionError) as error:
            if operation == "row_count_diff":
                session._read_bound_aggregate(lease, lease.scope, query, expected_columns=("n",))
            else:
                session._read_bound_query(lease, lease.scope, query)
        assert error.value.diagnostic.code == "RC_RUNTIME_BINDING_PROOF_FAILED"
        with pytest.raises(binding._BoundSessionError):
            session.verify_lease(lease, lease.scope)
    finally:
        assert session.close() == ()


@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_local_file_identity_refuses_stat_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "local.data"
    path.touch()
    original_stat = Path.stat

    def inaccessible(candidate: Path, *args: Any, **kwargs: Any) -> Any:
        if candidate == path:
            raise PermissionError("private-stat-error")
        return original_stat(candidate, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", inaccessible)
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    assert guard._local_file_identity(config, tmp_path) is None


@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_memory_and_nonlocal_catalog_are_not_local_binding(tmp_path: Path) -> None:
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": ":memory:"})
    assert guard._local_file_identity(config, tmp_path) is None
    relation = guard._duckdb_relation_name("attached.main.src")
    assert relation is not None

    class Cursor:
        def fetchmany(self, size: int) -> list[tuple[str, ...]]:
            assert size == 2
            return [("attached", "main", "src", "BASE TABLE")]

    class Connection:
        def execute(self, query: str, parameters: list[str]) -> Cursor:
            return Cursor()

    assert (
        guard._resolve_local_base_table(
            Connection(), relation, local_catalog_names=frozenset({"local"})
        )
        is None
    )


@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_nonregular_file_scope_is_refused(tmp_path: Path) -> None:
    if not hasattr(os, "mkfifo"):
        pytest.skip("Named pipes are unavailable on this platform.")
    path = tmp_path / "named-pipe"
    os.mkfifo(path)
    config = ConnectionConfig(name="warehouse", type="duckdb", config={"database": path.name})
    assert guard._local_file_identity(config, tmp_path) is None


@pytest.mark.regression_capture("duckdb-owned-project-binding")
def test_actual_attached_catalog_is_not_local_base_table(tmp_path: Path, duckdb: Any) -> None:
    local = tmp_path / "local.duckdb"
    external = tmp_path / "external.duckdb"
    writer = duckdb.connect(str(external))
    try:
        writer.execute("CREATE TABLE src AS SELECT 99 AS id")
    finally:
        writer.close()
    # Test-only native catalog fixture, not a supported project-run attachment.
    connection = duckdb.connect(str(local))
    try:
        connection.execute("CREATE TABLE src AS SELECT 17 AS id")
        escaped = str(external).replace("'", "''")
        connection.execute(f"ATTACH '{escaped}' AS attached")
        assert connection.execute("SELECT id FROM attached.main.src").fetchall() == [(99,)]
        catalogs = guard._local_duckdb_catalog_names(connection, local)
        assert catalogs == frozenset({"local"})
        attached = guard._duckdb_relation_name("attached.main.src")
        ambiguous = guard._duckdb_relation_name("src")
        explicit = guard._duckdb_relation_name("local.main.src")
        assert attached is not None and ambiguous is not None and explicit is not None
        assert (
            guard._resolve_local_base_table(connection, attached, local_catalog_names=catalogs)
            is None
        )
        assert (
            guard._resolve_local_base_table(connection, ambiguous, local_catalog_names=catalogs)
            is None
        )
        relation = guard._resolve_local_base_table(
            connection, explicit, local_catalog_names=catalogs
        )
        assert relation is not None
        assert connection.execute(f"SELECT id FROM {render_relation(relation)}").fetchall() == [
            (17,)
        ]
    finally:
        connection.close()


@pytest.mark.regression_capture("duckdb-bound-count-result-transport")
@pytest.mark.parametrize("rows", [[], [(1,), (2,)], [(1, 2)], [("PRIVATE_SENTINEL",)]])
def test_bound_count_reader_rejects_invalid_rows(rows: list[tuple[object, ...]]) -> None:
    class Cursor:
        description = (("failure_count", "BIGINT"),)

        def fetchmany(self, size: int) -> list[tuple[object, ...]]:
            assert size == 2
            return rows

        def fetchall(self) -> None:
            pytest.fail("Bound count transport must not fetch all rows.")

    result = binding._read_bound_count_result(
        SimpleNamespace(execute=lambda query: Cursor()), "SELECT synthetic", max_columns=1
    )
    assert result.rows == ()
    assert "PRIVATE_SENTINEL" not in repr(result)


@pytest.mark.regression_capture("duckdb-bound-count-result-transport")
def test_bound_count_reader_rejects_extra_columns_before_fetch() -> None:
    def unexpected_fetch(size: int) -> None:
        pytest.fail("Unexpected column shape must not fetch data.")

    cursor = SimpleNamespace(
        description=(("a", "BIGINT"), ("b", "BIGINT")),
        fetchmany=unexpected_fetch,
    )
    result = binding._read_bound_count_result(
        SimpleNamespace(execute=lambda query: cursor), "SELECT synthetic", max_columns=1
    )
    assert result.rows == ()
    assert result.columns == ()


def test_bound_count_reader_preserves_exact_count_and_diff() -> None:
    columns = ("source_row_count", "target_row_count", "row_count_diff")
    cursor = SimpleNamespace(
        description=tuple((name, "BIGINT") for name in columns),
        fetchmany=lambda size: [(2**62, 2**62 + 1, -1)],
    )
    result = binding._read_bound_count_result(
        SimpleNamespace(execute=lambda query: cursor), "SELECT synthetic", max_columns=3
    )
    assert result.columns == columns
    assert result.rows == ((2**62, 2**62 + 1, -1),)
    assert result.row_count == 1


@pytest.mark.regression_capture("duckdb-controlled-owned-session")
def test_owned_controls_precede_transaction_and_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from recon_core.adapters.duckdb._native_resource_controls import _NativeControlRequest

    path = tmp_path / "fixture.db"
    path.touch()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    identity = guard._current_file_identity(path.resolve())
    assert identity is not None
    request = _NativeControlRequest(128 << 20, 1, 32 << 20, scratch.resolve())
    calls: list[str] = []
    settings = {
        "memory_limit": "128.0 MiB",
        "threads": 1,
        "max_temp_directory_size": "32.0 MiB",
        "temp_directory": str(scratch.resolve()),
    }

    class Connection:
        def __init__(self, kind: str) -> None:
            self.kind = kind

        def execute(self, query: str) -> Any:
            calls.append(query)
            if query == "SELECT current_database()":
                return SimpleNamespace(fetchmany=lambda size: [("fixture",)])
            if query == "pragma database_list":
                return SimpleNamespace(fetchall=lambda: [(1, "fixture", str(identity.path))])
            if query.startswith("SELECT database_name, path, readonly"):
                return SimpleNamespace(
                    fetchmany=lambda size: [("fixture", str(identity.path), True)]
                )
            if query.startswith("SELECT current_setting"):
                return SimpleNamespace(fetchmany=lambda size: [(settings[query.split("'")[1]],)])
            return self

        def close(self) -> None:
            calls.append(f"close {self.kind}")

    def connect(
        database: str, *, read_only: bool = False, config: dict[str, str] | None = None
    ) -> Connection:
        if database == str(identity.path):
            assert read_only
            assert config is None
            calls.append("connect guard")
            return Connection("guard")
        assert database == ":memory:"
        assert not read_only
        assert config == {
            "memory_limit": str(128 << 20) + " bytes",
            "threads": "1",
            "temp_directory": str(scratch.resolve()),
        }
        calls.append("connect actor")
        return Connection("actor")

    monkeypatch.setattr(binding, "import_module", lambda name: SimpleNamespace(connect=connect))
    session = binding._OwnedDuckDbSession(identity, native_controls=request)
    session.open()
    assert calls[:4] == [
        "connect guard",
        "SELECT current_database()",
        "pragma database_list",
        "connect actor",
    ]
    assert calls[4] == f"SET max_temp_directory_size = '{32 << 20} bytes'"
    assert calls[-1] == "BEGIN TRANSACTION"
    attach = next(index for index, call in enumerate(calls) if call.startswith("ATTACH "))
    assert attach > calls.index("SELECT current_setting('temp_directory')")
    assert any(call.startswith("SELECT database_name, path, readonly") for call in calls)
    assert session.close() == ()
    assert calls[-3:] == ["ROLLBACK", "close actor", "close guard"]
    assert session.released
    readback = session._control_readback
    assert readback is not None
    assert readback.memory is not None and readback.memory.contains(128 << 20)
    assert readback.threads == 1
    assert readback.spill is not None and readback.spill.contains(32 << 20)
    assert not readback.enforcement_proven
    assert str(scratch) not in repr(readback)


@pytest.mark.regression_capture("duckdb-controlled-owned-session")
def test_unverified_required_setting_prevents_transaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from recon_core.adapters.duckdb._native_resource_controls import _NativeControlRequest

    path = tmp_path / "fixture.db"
    path.touch()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    identity = guard._current_file_identity(path.resolve())
    assert identity is not None
    request = _NativeControlRequest(128 << 20, 1, 32 << 20, scratch.resolve())
    calls: list[str] = []

    class Connection:
        def execute(self, query: str) -> Any:
            calls.append(query)
            if query == "SELECT current_database()":
                return SimpleNamespace(fetchmany=lambda size: [("fixture",)])
            if query == "pragma database_list":
                return SimpleNamespace(fetchall=lambda: [(1, "fixture", str(identity.path))])
            if query.startswith("SELECT current_setting"):
                return SimpleNamespace(fetchmany=lambda size: [("PRIVATE_SENTINEL",)])
            return self

        def close(self) -> None:
            calls.append("close")

    monkeypatch.setattr(
        binding,
        "import_module",
        lambda name: SimpleNamespace(connect=lambda *a, **kw: Connection()),
    )
    session = binding._OwnedDuckDbSession(identity, native_controls=request)
    try:
        with pytest.raises(binding._BoundSessionError) as caught:
            session.open()
        assert caught.value.diagnostic.code == "RC_RUNTIME_RESOURCE_CONTROL_UNAVAILABLE"
        assert "PRIVATE_SENTINEL" not in str(caught.value)
        assert "BEGIN TRANSACTION" not in calls
        assert not any(call.startswith("ATTACH ") for call in calls)
        with pytest.raises(binding._BoundSessionError):
            session.bind(check_id="c", operation="row_count_diff", source="s", target="t")
        assert not session.released
    finally:
        assert session.close() == ()
    assert session.released
    assert calls[-2:] == ["close", "close"]


@pytest.mark.parametrize("filename", ["local.duckdb", "memory.duckdb", "quoted'file.duckdb"])
@pytest.mark.regression_capture("duckdb-controlled-owned-session")
def test_guarded_native_actor_preserves_catalog_and_reader(
    tmp_path: Path, duckdb: Any, filename: str
) -> None:
    from recon_core.adapters._resource_scratch import _create_check_scratch
    from recon_core.adapters.duckdb._native_resource_controls import _NativeControlRequest

    path = tmp_path.resolve() / filename
    writer = duckdb.connect(str(path))
    try:
        writer.execute('CREATE TABLE "quoted""table" AS SELECT 17 AS id')
        writer.execute("CREATE TABLE dst AS SELECT 23 AS id")
    finally:
        writer.close()

    identity = guard._current_file_identity(path)
    assert identity is not None
    scratch = _create_check_scratch(tmp_path.resolve())
    observer = duckdb.connect(str(path), read_only=True)
    session = binding._OwnedDuckDbSession(
        identity,
        native_controls=_NativeControlRequest(128 << 20, 1, 32 << 20, scratch.path),
    )

    def settings(connection: Any) -> tuple[object, ...]:
        return connection.execute(
            "SELECT current_setting('memory_limit'), current_setting('threads'), "
            "current_setting('temp_directory'), current_setting('max_temp_directory_size')"
        ).fetchone()

    try:
        original_catalog = observer.execute("SELECT current_database()").fetchone()[0]
        before = settings(observer)
        session.open()
        lease = session.bind(
            check_id="check-1",
            operation="row_count_diff",
            source=f'{original_catalog}.main.quoted"table',
            target="dst",
        )
        assert lease is not None
        assert lease.scope.source.catalog == original_catalog
        assert lease.scope.target.catalog == original_catalog
        for relation, expected in ((lease.scope.source, 17), (lease.scope.target, 23)):
            query = f"SELECT id FROM {render_relation(relation)}"
            assert session._read_bound_query(lease, lease.scope, query).rows == ((expected,),)
        assert settings(observer) == before
        assert observer.execute("SELECT id FROM dst").fetchone() == (23,)
        actor_settings = settings(session._connection)
        assert actor_settings[1] == 1
        assert Path(actor_settings[2]) == scratch.path
        with pytest.raises(duckdb.Error, match="(?i)read.only"):
            session._connection.execute(
                f"UPDATE {render_relation(lease.scope.source)} SET id = 999"
            )
        assert observer.execute('SELECT id FROM "quoted""table"').fetchone() == (17,)
        with pytest.raises(duckdb.Error, match="(?i)(configuration|read.only)"):
            duckdb.connect(str(path))
    finally:
        diagnostics = session.close()
        observer.close()
        if session.released:
            scratch.cleanup(native_closed=True)
    assert diagnostics == ()
    assert session.released
    assert not scratch.path.exists()
    reopened = duckdb.connect(str(path))
    try:
        assert reopened.execute('SELECT id FROM "quoted""table"').fetchone() == (17,)
    finally:
        reopened.close()


@pytest.mark.regression_capture("duckdb-controlled-owned-session")
def test_guarded_native_actor_excludes_writer_without_observer(tmp_path: Path, duckdb: Any) -> None:
    from recon_core.adapters._resource_scratch import _create_check_scratch
    from recon_core.adapters.duckdb._native_resource_controls import _NativeControlRequest

    path = tmp_path.resolve() / "fixture.duckdb"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 42 AS id")
    finally:
        writer.close()

    identity = guard._current_file_identity(path)
    assert identity is not None
    scratch = _create_check_scratch(tmp_path.resolve())
    session = binding._OwnedDuckDbSession(
        identity,
        native_controls=_NativeControlRequest(128 << 20, 1, 32 << 20, scratch.path),
    )
    try:
        session.open()
        lease = session.bind(
            check_id="check-1", operation="row_count_diff", source="src", target="src"
        )
        assert lease is not None
        # The guard, not an unrelated observer, must exclude an ordinary writer.
        with pytest.raises(duckdb.Error, match="(?i)(configuration|read.only)"):
            duckdb.connect(str(path))
        query = f"SELECT id FROM {render_relation(lease.scope.source)}"
        assert session._read_bound_query(lease, lease.scope, query).rows == ((42,),)
    finally:
        diagnostics = session.close()
        if session.released:
            scratch.cleanup(native_closed=True)
    assert diagnostics == ()
    assert session.released
    writer = duckdb.connect(str(path))
    try:
        writer.execute("INSERT INTO src VALUES (43)")
        assert writer.execute("SELECT count(*) FROM src").fetchone() == (2,)
    finally:
        writer.close()


@pytest.mark.regression_capture("duckdb-controlled-owned-session")
def test_guarded_native_actor_does_not_close_guard_when_actor_close_unconfirmed(
    tmp_path: Path, duckdb: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from recon_core.adapters._resource_scratch import _create_check_scratch
    from recon_core.adapters.duckdb._native_resource_controls import _NativeControlRequest

    path = tmp_path.resolve() / "fixture.duckdb"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 42 AS id")
    finally:
        writer.close()

    identity = guard._current_file_identity(path)
    assert identity is not None
    scratch = _create_check_scratch(tmp_path.resolve())
    handles: list[tuple[str, Any]] = []
    close_calls: list[str] = []

    class Connection:
        def __init__(self, kind: str, native: Any) -> None:
            self.kind = kind
            self.native = native

        def __getattr__(self, name: str) -> Any:
            return getattr(self.native, name)

        def close(self) -> None:
            close_calls.append(self.kind)
            if self.kind == "actor":
                raise RuntimeError("PRIVATE_SENTINEL")
            self.native.close()

    def connect(database: str, *args: Any, **kwargs: Any) -> Connection:
        native = duckdb.connect(database, *args, **kwargs)
        kind = "actor" if database == ":memory:" else "guard"
        handles.append((kind, native))
        return Connection(kind, native)

    monkeypatch.setattr(binding, "import_module", lambda name: SimpleNamespace(connect=connect))
    session = binding._OwnedDuckDbSession(
        identity,
        native_controls=_NativeControlRequest(128 << 20, 1, 32 << 20, scratch.path),
    )
    try:
        session.open()
        assert [kind for kind, _ in handles] == ["guard", "actor"]
        diagnostics = session.close()
        assert not session.released
        assert close_calls == ["actor"]
        assert diagnostics
        assert all("PRIVATE_SENTINEL" not in str(item) for item in diagnostics)
        with pytest.raises(duckdb.Error, match="(?i)(configuration|read.only)"):
            duckdb.connect(str(path))
        assert scratch.path.is_dir()
        assert session.close() == diagnostics
        assert close_calls == ["actor"]
    finally:
        # Test-only recovery of deliberately failed handles, in ownership order.
        for _, handle in reversed(handles):
            handle.close()
        scratch.cleanup(native_closed=True)


@pytest.mark.parametrize("failure", ["none", "missing", "native-error"])
@pytest.mark.regression_capture("duckdb-worker-process-lifecycle")
def test_native_interrupt_request_is_not_release(tmp_path: Path, failure: str) -> None:
    path = tmp_path.resolve() / "fixture.db"
    path.touch()
    identity = guard._current_file_identity(path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    assert session.request_interrupt() is False
    calls: list[str] = []

    def interrupt() -> None:
        calls.append("interrupt actor")
        if failure == "native-error":
            raise RuntimeError("PRIVATE_SENTINEL")

    def unexpected() -> None:
        pytest.fail("Interrupt request must not close or interrupt the file guard.")

    actor = SimpleNamespace(close=unexpected)
    if failure != "missing":
        actor.interrupt = interrupt
    # Inject only the owned-handle boundary; actual native behavior is tested below.
    session._connection = actor
    session._guard = SimpleNamespace(interrupt=unexpected, close=unexpected)
    session._released = False
    session._transaction = True
    assert session.request_interrupt() is (failure == "none")
    assert calls == ([] if failure == "missing" else ["interrupt actor"])
    assert not session.released
    assert session._connection is actor
    assert session._guard is not None


@pytest.mark.regression_capture("duckdb-worker-process-lifecycle")
def test_native_interrupt_after_close_is_not_accepted(tmp_path: Path) -> None:
    path = tmp_path.resolve() / "fixture.db"
    path.touch()
    identity = guard._current_file_identity(path)
    assert identity is not None
    session = binding._OwnedDuckDbSession(identity)
    assert session.close() == ()
    assert session.released
    assert session.request_interrupt() is False


@pytest.mark.parametrize("mode", ["complete", "interrupt"])
@pytest.mark.regression_capture("duckdb-worker-process-lifecycle")
def test_actual_guarded_native_interrupt_during_spill(
    tmp_path: Path, duckdb: Any, mode: str
) -> None:
    """Use actual spill bytes, native interrupt and joined query, not elapsed time alone."""

    import subprocess
    import sys
    import textwrap

    code = textwrap.dedent(
        """
        import os
        import sys
        import threading
        import time
        from pathlib import Path

        import duckdb
        from recon_core.adapters._resource_scratch import _create_check_scratch
        from recon_core.adapters.duckdb import _bound_execution as binding
        from recon_core.adapters.duckdb import runtime_scan_guard as guard
        from recon_core.adapters.duckdb._native_resource_controls import _NativeControlRequest
        from recon_core.adapters.duckdb._aggregate_runtime import _DuckDbAggregateRuntimeRenderer

        base = Path(sys.argv[1]).resolve()
        mode = sys.argv[2]
        path = base / "interrupt.duckdb"
        writer = duckdb.connect(str(path), config={"threads": "2", "memory_limit": "768MiB"})
        try:
            # Narrow groups previously completed with real spill on all four pins.
            # Wide-key OOM is a different outcome, covered by native cap tests.
            writer.execute(
                "CREATE TABLE src AS SELECT i k, 5::bigint v FROM range(3000000) t(i)"
            )
            writer.execute("CREATE TABLE dst AS SELECT * FROM src")
        finally:
            writer.close()

        identity = guard._current_file_identity(path)
        assert identity is not None
        scratch = _create_check_scratch(base)
        session = binding._OwnedDuckDbSession(
            identity,
            native_controls=_NativeControlRequest(128 << 20, 1, 1 << 30, scratch.path),
        )
        observer = duckdb.connect(str(path), read_only=True)
        setting_sql = (
            "SELECT current_setting('memory_limit'), current_setting('threads'), "
            "current_setting('temp_directory'), current_setting('max_temp_directory_size')"
        )
        before = observer.execute(setting_sql).fetchone()
        native_interrupted = []
        native_errors = []
        outcomes = []
        thread = None
        try:
            session.open()
            lease = session.bind(
                check_id="spill", operation="grouped_aggregate_diff", source="src", target="dst"
            )
            assert lease is not None
            operations = tuple(
                {"type": "grouped_aggregate", "side": side, "aggregate": "sum",
                 "column": "v", "group_by": ["k"]}
                for side in ("source", "target")
            ) + ({"type": "compare_grouped_aggregates"},)
            plan = _DuckDbAggregateRuntimeRenderer().render_bound_grouped_plan(
                operations, source_relation=lease.scope.source, target_relation=lease.scope.target
            )
            for type_guard in plan.type_guards:
                assert session._read_bound_aggregate(
                    lease, lease.scope, type_guard.sql, expected_columns=("type_check",)
                ).row == (1,)
            proof = session._read_bound_aggregate(
                lease, lease.scope, plan.domain_guard.sql, expected_columns=("numeric_domain",)
            )
            query = plan.final_query(plan.domain_from_guard(proof)).sql
            assert not any(
                entry.is_file() and entry.stat().st_size > 0
                for entry in scratch.path.rglob("*")
            ), "Spill proof must start without prior spill bytes."
            active = threading.Event()

            class ObservedActor:
                def __init__(self, native):
                    self.native = native

                def __getattr__(self, name):
                    return getattr(self.native, name)

                def execute(self, statement, *args):
                    if statement == query:
                        active.set()
                    try:
                        return self.native.execute(statement, *args)
                    except duckdb.Error as error:
                        if statement == query:
                            message = str(error).replace(str(base), "<fixture>")[:300]
                            native_errors.append((type(error).__name__, message))
                            native_interrupted.append("interrupt" in str(error).lower())
                        raise
                    finally:
                        if statement == query:
                            active.clear()

            session._connection = ObservedActor(session._connection)

            def run():
                try:
                    result = session._read_bound_aggregate(
                        lease, lease.scope, query, expected_columns=plan.columns
                    )
                except binding._BoundSessionError as error:
                    outcomes.append(error.diagnostic.code)
                else:
                    outcomes.append(result.row)

            thread = threading.Thread(target=run, daemon=True)
            thread.start()
            deadline = time.monotonic() + 30
            seen = False
            while thread.is_alive() and time.monotonic() < deadline:
                if not active.is_set():
                    time.sleep(0.005)
                    continue
                for entry in scratch.path.rglob("*"):
                    try:
                        if entry.is_file() and entry.stat().st_size > 0:
                            seen = True
                            break
                    except FileNotFoundError:
                        continue
                if seen:
                    break
                time.sleep(0.005)
            assert seen and active.is_set(), "No active native spill observed."
            if mode == "interrupt":
                assert session.request_interrupt() is True
            assert not session.released
            assert scratch.path.is_dir()
            thread.join(15)
            assert not thread.is_alive(), "Native query did not stop."
            if mode == "interrupt":
                assert native_interrupted == [True], (
                    "Native interruption was not confirmed: "
                    f"errors={native_errors!r}, outcomes={outcomes!r}"
                )
                assert outcomes == ["RC_ADAPTER_QUERY_FAILED"], "Cancelled query returned a result."
            else:
                assert native_errors == []
                assert outcomes == [(3000000, 0, 0, 0, 0, 3000000, 0, 0, 0)]
            assert observer.execute(setting_sql).fetchone() == before
            assert observer.execute("SELECT 42").fetchone() == (42,)
            assert not session.released
        finally:
            if thread is not None and thread.is_alive():
                # Test-only recovery on RED/failure; no production worker or timeout.
                session._connection.interrupt()
                thread.join(15)
                if thread.is_alive():
                    os._exit(2)
            diagnostics = session.close()
            observer.close()
            if session.released:
                assert not any(item.is_file() for item in scratch.path.rglob("*"))
                scratch.cleanup(native_closed=True)
        assert diagnostics == ()
        assert session.released
        assert not scratch.path.exists()
        """
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path.resolve()), mode],
        # Keep native diagnostic bytes; locale decoding in a Windows pipe
        # reader can otherwise fail independently of the native assertion.
        capture_output=True,
        timeout=90,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "failure",
    [
        "none",
        "guard-open",
        "actor-open",
        "query-error",
        "rollback",
        "actor-close",
        "guard-close",
        "scratch",
    ],
)
@pytest.mark.regression_capture("duckdb-controlled-owned-session")
def test_guarded_session_owns_scratch_until_confirmed_close(
    tmp_path: Path, duckdb: Any, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    from recon_core.adapters._resource_scratch import _CheckScratch, _ScratchError

    base = tmp_path.resolve()
    path = base / "fixture.duckdb"
    writer = duckdb.connect(str(path))
    try:
        writer.execute("CREATE TABLE src AS SELECT 42 AS id")
    finally:
        writer.close()
    identity = guard._current_file_identity(path)
    assert identity is not None
    handles: list[tuple[str, Any]] = []
    closed: list[str] = []
    cleanup_calls: list[str] = []
    original_cleanup = _CheckScratch.cleanup

    class Connection:
        def __init__(self, kind: str, native: Any) -> None:
            self.kind = kind
            self.native = native

        def __getattr__(self, name: str) -> Any:
            return getattr(self.native, name)

        def execute(self, statement: str, *args: Any) -> Any:
            if failure == "rollback" and self.kind == "actor" and statement == "ROLLBACK":
                raise RuntimeError("PRIVATE_SENTINEL")
            return self.native.execute(statement, *args)

        def close(self) -> None:
            cleanup_calls.append(self.kind)
            if failure == f"{self.kind}-close":
                raise RuntimeError("PRIVATE_SENTINEL")
            self.native.close()
            closed.append(self.kind)

    def connect(database: str, *args: Any, **kwargs: Any) -> Connection:
        kind = "actor" if database == ":memory:" else "guard"
        assert len(tuple(base.glob("recon-scratch-*"))) == 1
        if failure == f"{kind}-open":
            raise RuntimeError("PRIVATE_SENTINEL")
        native = duckdb.connect(database, *args, **kwargs)
        handles.append((kind, native))
        return Connection(kind, native)

    def cleanup(scratch: _CheckScratch, *, native_closed: bool) -> None:
        assert native_closed is True
        assert closed == [kind for kind, _ in reversed(handles)]
        cleanup_calls.append("scratch")
        if failure == "scratch":
            raise _ScratchError()
        original_cleanup(scratch, native_closed=native_closed)

    monkeypatch.setattr(binding, "import_module", lambda name: SimpleNamespace(connect=connect))
    monkeypatch.setattr(_CheckScratch, "cleanup", cleanup)
    session = binding._OwnedDuckDbSession(identity, scratch_base=base)
    try:
        if failure in {"guard-open", "actor-open"}:
            with pytest.raises(binding._BoundSessionError) as caught:
                session.open()
            assert caught.value.diagnostic.code == "RC_ADAPTER_CONNECTION_FAILED"
            assert "PRIVATE_SENTINEL" not in str(caught.value)
        else:
            session.open()
            lease = session.bind(
                check_id="check-1", operation="row_count_diff", source="src", target="src"
            )
            assert lease is not None
            relation = render_relation(lease.scope.source)
            if failure == "query-error":
                with pytest.raises(binding._BoundSessionError) as caught:
                    session._read_bound_query(
                        lease, lease.scope, f"SELECT nonexistent FROM {relation}"
                    )
                assert caught.value.diagnostic.code == "RC_ADAPTER_QUERY_FAILED"
            else:
                query = f"SELECT id FROM {relation}"
                assert session._read_bound_query(lease, lease.scope, query).rows == ((42,),)
        owned = session._scratch
        assert owned is not None and owned.path.is_dir()
        assert not session.released
        diagnostics = session.close()
        if failure in {"actor-close", "guard-close", "scratch"}:
            assert not session.released
            assert owned.path.is_dir()
            assert len(diagnostics) == 1
            assert diagnostics[0].code == "RC_ADAPTER_CLOSE_FAILED"
            assert "PRIVATE_SENTINEL" not in str(diagnostics)
            expected = {
                "actor-close": ["actor"],
                "guard-close": ["actor", "guard"],
                "scratch": ["actor", "guard", "scratch"],
            }
            assert cleanup_calls == expected[failure]
        else:
            if failure == "rollback":
                assert len(diagnostics) == 1
                assert diagnostics[0].code == "RC_ADAPTER_CLOSE_FAILED"
                assert "PRIVATE_SENTINEL" not in str(diagnostics)
            else:
                assert diagnostics == ()
            assert session.released
            assert not owned.path.exists()
            assert cleanup_calls == [kind for kind, _ in reversed(handles)] + ["scratch"]
        assert session.close() == diagnostics
    finally:
        # Recover only synthetic handles/storage whose failure was injected.
        for kind, native in reversed(handles):
            if kind not in closed:
                native.close()
        scratch = session._scratch
        if scratch is not None and scratch.path.exists():
            original_cleanup(scratch, native_closed=True)


@pytest.mark.regression_capture("duckdb-controlled-owned-session")
def test_guarded_session_refuses_missing_scratch_before_connect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path.resolve() / "fixture.db"
    path.touch()
    identity = guard._current_file_identity(path)
    assert identity is not None

    def forbidden(name: str) -> None:
        pytest.fail("Native connection cannot open before private scratch is established.")

    monkeypatch.setattr(binding, "import_module", forbidden)
    session = binding._OwnedDuckDbSession(identity, scratch_base=tmp_path.resolve() / "missing")
    try:
        with pytest.raises(binding._BoundSessionError) as caught:
            session.open()
        assert caught.value.diagnostic.code == "RC_RUNTIME_RESOURCE_CONTROL_UNAVAILABLE"
        assert session.released
    finally:
        assert session.close() == ()


@pytest.mark.regression_capture("local-adaptive-resource-targets")
@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([(0,)], 0),
        ([(37,)], 37),
        ([], None),
        ([(1,), (2,)], None),
        ([(True,)], None),
        ([(1.5,)], None),
        ([("2",)], None),
        ([(-1,)], None),
        ([(1 << 63,)], None),
        ([(None,)], None),
        ([(1, 2)], None),
        ("malformed", None),
    ],
)
def test_optional_catalog_estimate_validates_native_shape(
    rows: object, expected: int | None
) -> None:
    relation = Relation(identifier="private-table", schema="private-schema", catalog="private-db")

    def execute(query: str, parameters: list[str]) -> Any:
        assert query == (
            "SELECT estimated_size FROM duckdb_tables() "
            "WHERE database_name = ? AND schema_name = ? AND table_name = ? LIMIT 2"
        )
        assert parameters == ["private-db", "private-schema", "private-table"]

        def fetchmany(limit: int) -> object:
            assert limit == 2
            return rows

        return SimpleNamespace(fetchmany=fetchmany)

    assert binding._catalog_estimated_rows(SimpleNamespace(execute=execute), relation) == expected


@pytest.mark.regression_capture("local-adaptive-resource-targets")
@pytest.mark.parametrize(
    ("operation", "expected", "roles"),
    [
        ("row_count_diff", 8, ("source", "target")),
        ("null_source_keys", 3, ("source",)),
        ("null_target_keys", 5, ("target",)),
        ("duplicate_source_keys", 3, ("source",)),
        ("duplicate_target_keys", 5, ("target",)),
        ("missing_keys", 8, ("source", "target")),
        ("extra_keys", 8, ("source", "target")),
        ("sum_diff", 8, ("source", "target")),
        ("grouped_aggregate_diff", 8, ("source", "target")),
    ],
)
def test_optional_estimates_follow_check_roles(
    monkeypatch: pytest.MonkeyPatch, operation: str, expected: int, roles: tuple[str, ...]
) -> None:
    seen: list[str] = []
    source = Relation(identifier="source", schema="qa", catalog="warehouse")
    target = Relation(identifier="target", schema="qa", catalog="warehouse")
    scope = binding._BindingScope("check", operation, source, target)

    def estimate(connection: Any, relation: Relation) -> int:
        seen.append(relation.identifier)
        return 3 if relation == source else 5

    monkeypatch.setattr(binding, "_catalog_estimated_rows", estimate)
    assert binding._estimated_input_rows(object(), scope) == expected
    assert tuple(seen) == roles


@pytest.mark.regression_capture("local-adaptive-resource-targets")
def test_optional_catalog_estimate_unknown_and_overflow() -> None:
    relation = Relation(identifier="private-table", schema="qa", catalog="warehouse")
    scope = binding._BindingScope("check", "row_count_diff", relation, relation)

    def unavailable(*args: Any) -> Any:
        raise RuntimeError("private native catalog failure")

    assert binding._estimated_input_rows(SimpleNamespace(execute=unavailable), scope) is None
    maximum = SimpleNamespace(fetchmany=lambda limit: [((1 << 63) - 1,)])
    connection = SimpleNamespace(execute=lambda *args: maximum)
    assert binding._estimated_input_rows(connection, scope) is None
