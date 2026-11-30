"""Public run-result publication and lifecycle handoff."""

import json
from pathlib import Path
from threading import Event

import pytest

from recon_core.artifacts import CompiledCheckLoader
from recon_core.services import RunService
from recon_core.services.results import ExitCategory
from tests.services._run_service_fixtures import write_project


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
