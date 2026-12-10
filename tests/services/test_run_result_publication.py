"""Public run-result publication and lifecycle handoff."""

import json
from dataclasses import replace
from pathlib import Path
from threading import Event

import pytest

import recon_core.services._run_publication as run_publication_module
from recon_core.artifacts import CompiledCheckLoader
from recon_core.services import RunService
from recon_core.services.results import ExitCategory, ServiceResult, exit_code_for
from tests.services._run_service_fixtures import (
    _CapturingPassEngine,
    _duckdb_module,
    _write_duckdb_row_count_tables,
    write_compiled_checks,
    write_compiled_contract,
    write_duckdb_row_count_run_inputs,
    write_project,
)


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_public_run_publishes_current_missing_compiled_failure(tmp_path: Path) -> None:
    write_project(tmp_path)
    target = tmp_path / "target"
    target.mkdir()
    final = target / "run_results.json"
    final.write_text('{"stale": true}', encoding="utf-8")

    result = RunService(start_path=tmp_path).execute()

    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    snapshot = json.loads(final.read_text(encoding="utf-8"))
    assert snapshot["artifact_version"] == 1
    assert snapshot["publication"]["status"] == "written"
    assert snapshot["invocation"]["exit_code"] == 3
    assert snapshot["invocation"]["stage"] == "compiled_checks"
    assert snapshot["scope"]["planned_check_count"] is None
    assert snapshot["contract_results"] is None
    assert snapshot["diagnostics"] == result.to_dict()["diagnostics"]
    assert result.message is not None
    assert snapshot["invocation_id"] in result.message
    assert "run_results.json" in result.message
    assert not (tmp_path / "reports").exists()
    assert not (tmp_path / "state").exists()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_public_run_preflight_failure_blocks_compiled_loading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_project(tmp_path)
    final = tmp_path / "target" / "run_results.json"
    final.mkdir(parents=True)
    sentinel = final / "keep"
    sentinel.write_text("keep", encoding="utf-8")
    called = False

    def record_load(*args: object, **kwargs: object) -> None:
        nonlocal called
        called = True
        raise AssertionError("Compiled loading must not occur after failed preflight")

    monkeypatch.setattr(CompiledCheckLoader, "load", record_load)
    result = RunService(start_path=tmp_path).execute()

    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert not called
    assert sentinel.read_text(encoding="utf-8") == "keep"
    assert result.message is not None
    assert "not written" in result.message.lower()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_public_run_preset_stop_does_not_invalidate_unknown_destination(
    tmp_path: Path,
) -> None:
    write_project(tmp_path)
    target = tmp_path / "target"
    target.mkdir()
    final = target / "run_results.json"
    final.write_text("previous", encoding="utf-8")
    cancelled = Event()
    cancelled.set()

    result = RunService(start_path=tmp_path).execute(cancel_event=cancelled)

    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert final.read_text(encoding="utf-8") == "previous"
    assert result.message is not None
    assert "not written" in result.message.lower()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize(
    ("target_rows", "status", "category", "exit_code"),
    [
        (((10,),), "pass", ExitCategory.SUCCESS, 0),
        (((10,), (20,)), "fail", ExitCategory.CHECK_FAILURE, 1),
    ],
)
def test_public_native_run_publishes_matching_outcome(
    tmp_path: Path,
    target_rows: tuple[tuple[int], ...],
    status: str,
    category: ExitCategory,
    exit_code: int,
) -> None:
    database = tmp_path / "warehouse.duckdb"
    _write_duckdb_row_count_tables(
        _duckdb_module(), database, source_rows=((1,),), target_rows=target_rows
    )
    write_duckdb_row_count_run_inputs(tmp_path, database)
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}

    result = RunService(start_path=tmp_path).execute()

    assert result.exit_category is category
    final = tmp_path / "target" / "run_results.json"
    snapshot = json.loads(final.read_text(encoding="utf-8"))
    assert snapshot["artifact_version"] == 1
    assert snapshot["publication"]["status"] == "written"
    assert snapshot["invocation"]["exit_code"] == exit_code
    assert snapshot["invocation"]["exit_category"] == category.value
    assert snapshot["reconciliation_status"] == status
    assert snapshot["summary"][status] == 1
    assert snapshot["scope"]["planned_check_count"] == 1
    assert snapshot["scope"]["finalized_check_count"] == 1
    assert snapshot["scope"]["executed_check_count"] == 1
    assert snapshot["scope"]["complete"] is True
    assert snapshot["diagnostics"] == result.to_dict()["diagnostics"]
    assert result.message is not None
    assert snapshot["invocation_id"] in result.message
    assert "run_results.json written" in result.message
    after = {
        path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file() and path != final
    }
    assert after == before


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize(
    ("primary", "expected"),
    [
        (ExitCategory.SUCCESS, ExitCategory.RUNTIME_ERROR),
        (ExitCategory.CHECK_FAILURE, ExitCategory.RUNTIME_ERROR),
        (ExitCategory.VALIDATION_ERROR, ExitCategory.VALIDATION_ERROR),
        (ExitCategory.RUNTIME_ERROR, ExitCategory.RUNTIME_ERROR),
        (ExitCategory.CONFIGURATION_ERROR, ExitCategory.CONFIGURATION_ERROR),
    ],
)
@pytest.mark.parametrize("fault", ("prepare", "write"))
def test_required_publication_failure_preserves_primary_exit_precedence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    primary: ExitCategory,
    expected: ExitCategory,
    fault: str,
) -> None:
    write_project(tmp_path)
    write_compiled_checks(tmp_path)
    write_compiled_contract(tmp_path)
    outcome = RunService(start_path=tmp_path, engine=_CapturingPassEngine())._execute_invocation(
        publication_required=True
    )
    outcome = replace(
        outcome,
        service_result=ServiceResult(primary, "Primary outcome retained."),
    )

    def fail_publication(*args: object, **kwargs: object) -> None:
        raise OSError("private writer path and payload")

    monkeypatch.setattr(
        run_publication_module,
        "_prepare_run_envelope" if fault == "prepare" else "_publish_result",
        fail_publication,
    )
    result = run_publication_module._finalize_run_publication(
        outcome, generated_at=outcome.finished_at
    )

    assert result.exit_category is expected
    assert (
        exit_code_for(result.exit_category)
        == {
            ExitCategory.VALIDATION_ERROR: 2,
            ExitCategory.RUNTIME_ERROR: 3,
            ExitCategory.CONFIGURATION_ERROR: 4,
        }[expected]
    )
    assert [diagnostic.code for diagnostic in result.diagnostics] == [
        "RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED"
    ]
    assert result.message is not None
    assert f"primary: {primary.value}" in result.message
    assert f"command: {expected.value}" in result.message
    assert (
        "pass=1, fail=0, warn=0, error=0, skipped=0, blocked=0, not_executable=0"
        in result.message
    )
    assert "Run result not written" in result.message
    assert "private writer" not in repr(result.to_dict())
    assert not (tmp_path / "target" / "run_results.json").exists()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_publication_cleanup_uncertainty_is_reported_without_private_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_project(tmp_path)
    write_compiled_checks(tmp_path)
    write_compiled_contract(tmp_path)
    outcome = RunService(start_path=tmp_path, engine=_CapturingPassEngine())._execute_invocation(
        publication_required=True
    )

    def fail_cleanup(*args: object, **kwargs: object) -> None:
        raise run_publication_module._ResultPublicationError(cleanup_uncertain=True)

    monkeypatch.setattr(run_publication_module, "_publish_result", fail_cleanup)
    result = run_publication_module._finalize_run_publication(
        outcome, generated_at=outcome.finished_at
    )

    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert [diagnostic.code for diagnostic in result.diagnostics] == [
        "RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED",
        "RC_RUNTIME_RUN_RESULT_CLEANUP_UNCERTAIN",
    ]
    assert all(diagnostic.message and diagnostic.hint for diagnostic in result.diagnostics)
    assert "Run result not written" in (result.message or "")
    assert "private" not in repr(result.to_dict())
    assert not (tmp_path / "target" / "run_results.json").exists()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("matches", (True, False))
def test_terminal_only_retains_structural_counts_without_writes(tmp_path: Path, matches: bool) -> None:
    database = tmp_path / "warehouse.duckdb"
    _write_duckdb_row_count_tables(
        _duckdb_module(),
        database,
        source_rows=((1,),),
        target_rows=((2,),) if matches else ((2,), (3,)),
    )
    write_duckdb_row_count_run_inputs(tmp_path, database)
    service = RunService(start_path=tmp_path)
    local = service.execute()
    target = tmp_path / "target" / "run_results.json"
    snapshot = json.loads(target.read_text(encoding="utf-8"))
    config = tmp_path / "recon_project.yml"
    config.write_text(
        config.read_text(encoding="utf-8") + "evidence: {mode: terminal_only}\n",
        encoding="utf-8",
    )
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    terminal = service.execute()
    assert terminal.exit_category == local.exit_category
    assert terminal.message is not None
    assert "Run result not written" in terminal.message
    assert "planned: 1; finalized: 1; executed: 1" in terminal.message
    for status, count in snapshot["summary"].items():
        assert f"{status}={count}" in terminal.message
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before
    assert not (tmp_path / "reports").exists()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("terminal_only", (False, True))
def test_structural_projection_failure_does_not_publish_unverified_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, terminal_only: bool
) -> None:
    write_project(tmp_path)
    write_compiled_checks(tmp_path)
    write_compiled_contract(tmp_path)
    if terminal_only:
        config = tmp_path / "recon_project.yml"
        config.write_text(
            config.read_text(encoding="utf-8") + "evidence: {mode: terminal_only}\n",
            encoding="utf-8",
        )
    outcome = RunService(start_path=tmp_path, engine=_CapturingPassEngine())._execute_invocation(
        publication_required=True
    )
    assert outcome.scope_facts.complete is True
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}

    def fail_projection(*args: object, **kwargs: object) -> None:
        raise ValueError("private-projection-canary")

    def unexpected_write(*args: object, **kwargs: object) -> None:
        pytest.fail("Unverified scope must not reach publication")

    monkeypatch.setattr(run_publication_module, "_prepare_structural_scope", fail_projection)
    monkeypatch.setattr(run_publication_module, "_publish_result", unexpected_write)
    result = run_publication_module._finalize_run_publication(
        outcome, generated_at=outcome.finished_at
    )
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert result.message is not None
    assert "reconciliation: unknown" in result.message
    assert "planned: unknown; finalized: unknown; executed: unknown" in result.message
    assert "pass=unknown, fail=unknown" in result.message
    assert "Run result not written" in result.message
    assert [record.code for record in result.diagnostics] == [
        "RC_RUNTIME_RUN_INTERNAL_ERROR"
        if terminal_only
        else "RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED"
    ]
    assert "private-projection-canary" not in repr(result.to_dict())
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before
