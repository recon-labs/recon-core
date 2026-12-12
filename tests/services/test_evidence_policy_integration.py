"""Project evidence policy at the public run boundary."""

import json
from dataclasses import FrozenInstanceError
from pathlib import Path
from threading import Event

import pytest

import recon_core.services.run as run_module
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.services import RunService
from recon_core.services._run_lifecycle import _InvocationOutcome
from recon_core.services.results import ExitCategory
from tests.services._run_service_fixtures import write_project


@pytest.mark.parametrize(
    ("settings", "mode", "report", "details"),
    [
        ("", "local_artifacts", "disabled", "disabled"),
        ("evidence: {report: optional}\n", "local_artifacts", "optional", "disabled"),
        ("evidence: {failure-details: required}\n", "local_artifacts", "disabled", "required"),
        (
            "evidence: {report: required, failure-details: optional}\n",
            "local_artifacts",
            "required",
            "optional",
        ),
        ("evidence: {mode: terminal_only}\n", "terminal_only", "disabled", "disabled"),
    ],
)
@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_public_evidence_policy_and_preflight(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    settings: str,
    mode: str,
    report: str,
    details: str,
) -> None:
    write_project(tmp_path)
    config = tmp_path / "recon_project.yml"
    config.write_text(config.read_text(encoding="utf-8") + settings, encoding="utf-8")
    target = tmp_path / "target"
    target.mkdir()
    old_result = target / "run_results.json"
    old_result.write_bytes(b"old-result")
    old_csv = target / "evidence" / "old.csv"
    old_csv.parent.mkdir()
    old_csv.write_bytes(b"old-detail")
    reports = tmp_path / "reports"
    reports.mkdir()
    old_report = reports / "old.html"
    old_report.write_bytes(b"old-report")
    captured: list[_InvocationOutcome] = []
    preflights: list[Path] = []
    original_preflight = run_module._prepare_local_evidence_destination
    original_finalize = run_module._finalize_run_publication

    def preflight(path: Path, report_path: Path | None):
        preflights.append(path)
        assert report_path == (reports if report != "disabled" else None)
        return original_preflight(path, report_path)

    def finalize(outcome: _InvocationOutcome, *, generated_at: str, artifact_version=1):
        captured.append(outcome)
        return original_finalize(
            outcome, generated_at=generated_at, artifact_version=artifact_version
        )

    monkeypatch.setattr(run_module, "_prepare_local_evidence_destination", preflight)
    monkeypatch.setattr(run_module, "_finalize_run_publication", finalize)

    result = RunService(start_path=tmp_path).execute()
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert len(captured) == 1
    outcome = captured[0]
    assert old_csv.read_bytes() == b"old-detail"
    assert old_report.read_bytes() == b"old-report"
    if mode == "terminal_only":
        assert preflights == []
        assert old_result.read_bytes() == b"old-result"
        assert outcome.result_destination is None
    else:
        assert preflights == [target]
        assert old_result.read_bytes() != b"old-result"
        assert outcome.result_destination is not None
    assert outcome.evidence is None  # No compiled plan, hence no capture owner.
    assert outcome.configured_report_root == (reports if report != "disabled" else None)
    policy = outcome.evidence_policy
    assert policy is not None
    with pytest.raises(FrozenInstanceError):
        policy.mode = "invalid"
    assert (policy.mode.value, policy.report.value, policy.failure_details.value) == (
        mode,
        report,
        details,
    )


@pytest.mark.parametrize("early_stop", [False, True])
@pytest.mark.parametrize("evidence_enabled", (False, True), ids=("original", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_untrusted_configuration_preserves_existing_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, early_stop: bool, evidence_enabled: bool
) -> None:
    write_project(tmp_path)
    config = tmp_path / "recon_project.yml"
    if evidence_enabled:
        settings = (
            "evidence: {report: required, failure-details: required}\n"
            if early_stop
            else "evidence: {report: required, permissions: PRIVATE_CANARY}\n"
        )
    else:
        settings = "" if early_stop else "evidence: {permissions: private}\n"
    config.write_text(config.read_text(encoding="utf-8") + settings, encoding="utf-8")
    target = tmp_path / "target"
    target.mkdir()
    result_path = target / "run_results.json"
    result_path.write_bytes(b"old-result")
    cancel = Event()
    if early_stop:
        cancel.set()
    captured: list[_InvocationOutcome] = []
    original_finalize = run_module._finalize_run_publication

    def finalize(outcome: _InvocationOutcome, *, generated_at: str, artifact_version=1):
        captured.append(outcome)
        return original_finalize(
            outcome, generated_at=generated_at, artifact_version=artifact_version
        )

    def unexpected_preflight(path: Path, report_path: Path | None):
        pytest.fail(f"Unexpected preflight: {path.name}")

    monkeypatch.setattr(run_module, "_prepare_local_evidence_destination", unexpected_preflight)
    monkeypatch.setattr(run_module, "_finalize_run_publication", finalize)
    previous_csv = target / "evidence" / "old.csv"
    previous_report = tmp_path / "reports" / "old.html"
    for path in (previous_csv, previous_report):
        path.parent.mkdir()
        path.write_bytes(b"old-evidence")
    result = RunService(start_path=tmp_path).execute(cancel_event=cancel)
    assert result_path.read_bytes() == b"old-result"
    assert previous_csv.read_bytes() == previous_report.read_bytes() == b"old-evidence"
    assert result.to_dict()["exit_code"] == (3 if early_stop else 4)
    assert len(result.diagnostics) == 1
    diagnostic = result.diagnostics[0]
    assert diagnostic.code == (
        "RC_RUNTIME_RUN_CANCELLED" if early_stop else "RC_CONFIG_INVALID_PROJECT_CONFIG"
    )
    assert diagnostic.message == (
        "Run cancellation was requested." if early_stop else "Unknown or invalid evidence setting."
    )
    assert diagnostic.hint == (
        "Start a new invocation when ready."
        if early_stop
        else "Use documented project evidence settings."
    )
    assert diagnostic.severity.value == "error"
    assert "Run result not written" in result.message
    assert "PRIVATE_CANARY" not in repr(result.to_dict())
    assert not list(tmp_path.rglob("*.tmp"))
    assert len(captured) == 1
    assert captured[0].result_destination is None
    assert captured[0].evidence_policy is None


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_public_invocation_does_not_use_private_policy_override(tmp_path: Path) -> None:
    write_project(tmp_path)
    config = tmp_path / "recon_project.yml"
    config.write_text(
        config.read_text(encoding="utf-8") + "evidence: {mode: terminal_only}\n",
        encoding="utf-8",
    )
    service = RunService(start_path=tmp_path)
    private_policy = _parse_evidence_policy({"failure-details": "required"})
    outcome = service._execute_invocation(publication_required=True, evidence_policy=private_policy)
    assert outcome.evidence_policy is not None
    assert outcome.evidence_policy.mode.value == "terminal_only"
    assert outcome.result_destination is None
    assert not (tmp_path / "target").exists()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("fault", ("none", "replaced", "unavailable", "disabled"))
def test_project_identity_is_retained_before_publication_preflight(tmp_path, monkeypatch, fault):
    from recon_core.artifacts._paths import _inspect_artifact_directory

    project = tmp_path.resolve() / "private-project"
    project.mkdir()
    write_project(project)
    config = project / "recon_project.yml"
    report = tmp_path.resolve() / "independent-reports"
    target = tmp_path.resolve() / "independent-target"
    requirement = "disabled" if fault == "disabled" else "optional"
    config.write_text(
        config.read_text(encoding="utf-8")
        .replace("target-path: target", f"target-path: {target.as_posix()}")
        .replace("report-path: reports", f"report-path: {report.as_posix()}")
        + f"evidence: {{report: {requirement}}}\n",
        encoding="utf-8",
    )
    initial = _inspect_artifact_directory(project)
    original = run_module._prepare_local_evidence_destination
    captured = []

    def preflight(path, report_path):
        if fault == "replaced":
            project.rename(project.with_name("moved-project"))
            project.mkdir()
        return original(path, report_path)

    def finalize(outcome, *, generated_at, artifact_version=1):
        captured.append(outcome)
        return original_finalize(
            outcome, generated_at=generated_at, artifact_version=artifact_version
        )

    original_finalize = run_module._finalize_run_publication
    monkeypatch.setattr(run_module, "_prepare_local_evidence_destination", preflight)
    monkeypatch.setattr(run_module, "_finalize_run_publication", finalize)
    if fault in ("unavailable", "disabled"):

        def observe(path):
            if fault == "disabled":
                pytest.fail("Disabled report inspected project identity")
            raise OSError("private-project-canary")

        monkeypatch.setattr(run_module, "_observe_artifact_root", observe, raising=False)
    result = RunService(start_path=project).execute()
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert len(captured) == 1
    outcome = captured[0]
    if fault in ("unavailable", "disabled"):
        assert outcome.project_root_observation is None
    else:
        observation = outcome.project_root_observation
        assert observation is not None
        assert observation.original == project
        assert observation.chain[-1][1] == initial
        assert not observation.missing
    snapshot = target / "run_results.json"
    assert snapshot.is_file()
    candidate = json.loads(snapshot.read_text(encoding="utf-8"))
    assert candidate["artifact_version"] == 2
    assert "private-project-canary" not in snapshot.read_text(encoding="utf-8")
    expected = {
        "none": "written",
        "replaced": "unavailable",
        "unavailable": "unavailable",
        "disabled": "disabled",
    }[fault]
    assert candidate["evidence"]["report_status"] == expected
    receipt = candidate["evidence"]["report_ref"]
    assert (receipt is not None) == (expected == "written")
    if expected != "written":
        assert not list(report.rglob("report.html"))
        assert not list(report.rglob("*.tmp"))
    if fault == "disabled":
        assert not report.exists()
    if receipt is not None:
        assert (report / receipt["path"]).is_file()
    assert candidate["invocation"]["exit_code"] == 3
    assert result.exit_category is outcome.service_result.exit_category
    assert "private-project-canary" not in repr(result)
