"""Invocation-owned evidence retention and public publication conformance."""

import csv
import io
import json
import os
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from threading import Event, Thread
from time import sleep
from typing import Any

import pytest
import yaml
from click.testing import CliRunner

import recon_core.services._evidence_handoff as handoff_module
import recon_core.services.run as run_module
from recon_core.adapters import AdapterRegistry
from recon_core.adapters._local_resource_observation import _LocalObservation
from recon_core.adapters._resource_scratch import _CheckScratch, _ScratchError
from recon_core.adapters.duckdb import DuckDbAdapter
from recon_core.adapters.duckdb import _bound_execution as binding
from recon_core.artifacts import (
    CompiledCheckLoader,
    CompiledContractLoader,
    LoadedCompiledCheck,
)
from recon_core.check_engine import CheckEngine, CheckStatus
from recon_core.check_engine._evidence import _EvidenceCapture
from recon_core.check_engine.models import CheckResult, RunResult
from recon_core.cli.main import main
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.diagnostics import Diagnostic
from recon_core.evidence._budget import _CheckEvidenceBudget, _TransportReservation
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._html_report import _report_fragments, _ReportDetail
from recon_core.evidence._models import (
    _EvidenceCoverage,
    _FailureDetail,
    _GroupUnit,
    _InvalidFailureEvidenceError,
    _KeyUnit,
    _SummaryUnit,
)
from recon_core.evidence._retention import _retain_check_detail, _RetentionReason
from recon_core.services import RunService
from recon_core.services._evidence_handoff import _EvidenceHandoff
from recon_core.services._run_lifecycle import _InvocationOutcome
from recon_core.services._run_result_projection import (
    _prepare_report_view,
    _prepare_run_envelope,
    _prepare_structural_scope,
    _project_comparison_facts,
)
from recon_core.services.results import ExitCategory, ServiceResult
from tests.services._run_service_fixtures import (
    _aggregate_check_payload,
    _all_key_safety_checks,
    _compiled_check_payload,
    _duckdb_module,
    _key_safety_payload_for,
    _write_duckdb_key_safety_tables,
    _write_duckdb_row_count_tables,
    row_count_plan,
    write_compiled_checks,
    write_compiled_contract,
    write_duckdb_key_safety_run_inputs,
)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    database = tmp_path / "warehouse.duckdb"
    duckdb = _duckdb_module()
    columns = ("customer_id integer", "month varchar", "revenue bigint")
    _write_duckdb_key_safety_tables(
        duckdb,
        database,
        source_rows=(
            (1, "private-canary", 7),
            (1, "private-canary", 3),
            (None, "month", 1),
            (3, "source", 4),
        ),
        target_rows=((4, "target", 1), (4, "target", 2), (None, "month", 2)),
        source_column_definitions=columns,
        target_column_definitions=columns,
    )
    write_duckdb_key_safety_run_inputs(
        tmp_path,
        database,
        checks=[
            _compiled_check_payload(operations=row_count_plan()),
            *_all_key_safety_checks(keys=("customer_id", "month")),
            _aggregate_check_payload(grouped=False),
            _aggregate_check_payload(grouped=True),
        ],
    )
    return tmp_path


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.parametrize("publication", ("private", "optional", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_cumulative_private_budget_and_no_extra_disabled_calls(
    project: Path, monkeypatch: pytest.MonkeyPatch, publication: str
) -> None:
    service = RunService(start_path=project)
    before = (project / "warehouse.duckdb").read_bytes()
    baseline = service._execute_invocation()
    assert baseline.evidence is None
    assert baseline.run_result is not None
    checks = baseline.run_result.contract_results[0].check_results
    assert len(checks) == 9
    assert all(check.status is CheckStatus.FAIL and check.executed for check in checks)

    disabled = service._execute_invocation(evidence_policy=_parse_evidence_policy())
    assert disabled.evidence is None
    assert disabled.execution_facts == baseline.execution_facts

    limits = {"rows-per-run": 2, "rows-per-check": 1}
    requirement = "optional" if publication == "private" else publication
    settings: dict[str, Any] = {"failure-details": requirement, "limits": limits}
    if publication != "private":
        settings["report"] = requirement
    policy = _parse_evidence_policy(settings)
    if publication == "private":
        outcome = service._execute_invocation(evidence_policy=policy)
    else:
        outcome, result = _execute_configured_evidence(
            project, monkeypatch, requirement, limits=limits
        )
    assert outcome.run_result is not None
    assert outcome.scope_facts.complete is True
    assert outcome.run_result.contract_results[0].check_results == checks
    assert outcome.evidence is not None
    assert outcome.evidence.policy == policy
    records = outcome.evidence.records
    assert tuple(record.check_ref for record in records) == tuple(range(1, 10))
    assert tuple(len(record.detail.units) for record in records) == (1, 1, 0, 0, 0, 0, 0, 0, 0)
    assert records[2].detail.coverage is _EvidenceCoverage.UNKNOWN
    assert sum(record.encoded_bytes for record in records[2:]) == 0
    assert outcome.execution_facts.attempted_check_count == 9
    assert (project / "warehouse.duckdb").read_bytes() == before
    if publication == "private":
        assert not (project / "target" / "evidence").exists()
        assert not (project / "reports").exists()
        assert not (project / "target" / "run_results.json").exists()
    else:
        _assert_lifecycle_publication(project, outcome, result, requirement)
        snapshot = json.loads((project / "target" / "run_results.json").read_bytes())
        assert snapshot["evidence"]["detail_status_counts"] == {
            "disabled": 0,
            "skipped": 0,
            "unavailable": 7,
            "failed": 0,
            "written": 2,
        }
        assert snapshot["evidence"]["limits"]["rows_per_run"] == 2
        assert snapshot["evidence"]["limits"]["rows_per_check"] == 1
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        (
            "invocation_id",
            "check_ref",
            "encoding_version",
            "check_type",
            "total_failure_units",
            "source",
            "target",
            "difference",
        )
    )
    writer.writerow(
        (outcome.run_id, "1", "1", "row_count_diff", "int:1", "int:4", "int:3", "int:1")
    )
    assert records[0].encoded_bytes == len(stream.getvalue().encode("utf-8"))


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_unavailable_evidence_preserves_primary_outcome_and_privacy(project: Path) -> None:
    service = RunService(start_path=project)
    policy = _parse_evidence_policy(
        {"failure-details": "required", "limits": {"bytes-per-check": 1}}
    )
    outcome = service._execute_invocation(evidence_policy=policy)
    assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE
    assert outcome.evidence is not None
    assert outcome.evidence.policy == policy
    assert len(outcome.evidence.records) == 9
    assert all(
        record.encoded_bytes == 0 and not record.detail.units for record in outcome.evidence.records
    )
    assert all(
        record.detail.coverage is _EvidenceCoverage.UNKNOWN for record in outcome.evidence.records
    )
    assert outcome.execution_facts == service._execute_invocation().execution_facts
    full = service._execute_invocation(
        evidence_policy=_parse_evidence_policy({"failure-details": "optional"})
    )
    assert full.evidence is not None
    assert len(full.evidence.records) == 9
    assert all(record.detail.units for record in full.evidence.records)
    snapshot = _prepare_run_envelope(full, generated_at=full.finished_at)
    assert snapshot["artifact_version"] == 1
    assert "evidence" not in snapshot
    assert "private-canary" not in repr(snapshot)
    assert "private-canary" not in repr(full)
    assert "private-canary" not in repr(full.evidence)


def _execute_configured_evidence(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    requirement: str,
    *,
    limits: dict[str, int] | None = None,
    **kwargs: Any,
) -> tuple[_InvocationOutcome, ServiceResult]:
    config = project / "recon_project.yml"
    settings: dict[str, Any] = {"report": requirement, "failure-details": requirement}
    if limits is not None:
        settings["limits"] = limits
    config.write_text(
        config.read_text(encoding="utf-8") + yaml.safe_dump({"evidence": settings}),
        encoding="utf-8",
    )
    original = RunService._execute_invocation
    outcomes: list[_InvocationOutcome] = []

    def invoke(service, **arguments):
        outcome = original(service, **arguments)
        outcomes.append(outcome)
        return outcome

    monkeypatch.setattr(RunService, "_execute_invocation", invoke)
    result = RunService(start_path=project).execute(**kwargs)
    assert len(outcomes) == 1
    return outcomes[0], result


def _assert_lifecycle_publication(
    project: Path, outcome: _InvocationOutcome, result: ServiceResult, requirement: str
) -> None:
    """Read actual durable receipts against the independently checked sealed records."""
    assert outcome.evidence is not None and outcome.run_result is not None
    snapshot = json.loads((project / "target" / "run_results.json").read_bytes())
    assert snapshot["artifact_version"] == 2
    primary = _prepare_run_envelope(outcome, generated_at=snapshot["generated_at"])
    assert set(snapshot) == set(primary) | {"evidence", "command"}
    for key, value in primary.items():
        if key not in ("artifact_version", "artifact_refs", "contract_results"):
            assert snapshot[key] == value, key
    assert snapshot["evidence"]["report_status"] == "written"
    assert snapshot["evidence"]["failure_details_policy"] == requirement
    assert snapshot["evidence"]["report_policy"] == requirement
    records = {record.check_ref: record for record in outcome.evidence.records}
    expected_written = {ref for ref, record in records.items() if record.detail.units}
    run_id = snapshot["invocation_id"]
    bundle = project / "target" / "evidence" / run_id
    if expected_written:
        assert {path.name for path in bundle.iterdir()} == {
            f"check-{ref}.csv" for ref in expected_written
        }
    else:
        assert not bundle.exists()
    expected_refs = [
        {
            "artifact_type": "run_results",
            "artifact_version": 2,
            "root": "target",
            "path": "run_results.json",
            "invocation_id": run_id,
            "check_ref": None,
        },
        {
            "artifact_type": "html_report",
            "artifact_version": 1,
            "root": "report",
            "path": f"evidence/{run_id}/report.html",
            "invocation_id": run_id,
            "check_ref": None,
        },
    ]
    assert snapshot["evidence"]["report_ref"] == expected_refs[1]
    expected_unavailable = []
    counts = dict.fromkeys(("disabled", "skipped", "unavailable", "failed", "written"), 0)
    for actual_contract, original_contract in zip(
        snapshot["contract_results"], primary["contract_results"], strict=True
    ):
        assert {k: v for k, v in actual_contract.items() if k != "check_results"} == {
            k: v for k, v in original_contract.items() if k != "check_results"
        }
        for actual, original in zip(
            actual_contract["check_results"], original_contract["check_results"], strict=True
        ):
            assert {k: v for k, v in actual.items() if k not in ("artifact_refs", "evidence")} == {
                k: v for k, v in original.items() if k != "artifact_refs"
            }
            ref = actual["check_ref"]
            detail = actual["evidence"]
            if ref in expected_written:
                assert detail["status"] == "written"
                assert detail["coverage"] == records[ref].detail.coverage.value
                assert detail["exported_records"] == len(records[ref].detail.units)
                path = bundle / f"check-{ref}.csv"
                assert path.stat().st_size == records[ref].encoded_bytes
                with path.open(encoding="utf-8", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                assert len(rows) == detail["exported_records"]
                assert all(
                    row["check_ref"] == str(ref) and row["invocation_id"] == run_id for row in rows
                )
                expected_ref = {
                    "artifact_type": "failure_details",
                    "artifact_version": 1,
                    "root": "target",
                    "path": f"evidence/{run_id}/check-{ref}.csv",
                    "invocation_id": run_id,
                    "check_ref": ref,
                }
                assert detail["artifact_ref"] == expected_ref
                assert actual["artifact_refs"] == [expected_ref]
                expected_refs.append(expected_ref)
            else:
                assert detail["artifact_ref"] is None
                assert actual["artifact_refs"] == []
                if actual["executed"] and actual["status"] == "fail":
                    expected_unavailable.append(ref)
                    assert detail["status"] == "unavailable"
                    assert detail["coverage"] == "unknown"
                    assert detail["exported_records"] is None
                    record = records.get(ref)
                    if record is not None and record.reason is _RetentionReason.BUDGET_LIMITED:
                        assert detail["reason_code"] == "budget_limited"
                        assert "budget" in detail["omissions"]
                else:
                    assert detail["status"] == "skipped"
                    assert detail["coverage"] == "not_applicable"
                    assert detail["exported_records"] == 0
            counts[detail["status"]] += 1
    assert snapshot["evidence"]["detail_status_counts"] == counts
    diagnostics = snapshot["command"]["diagnostics"]
    assert [item["code"] for item in diagnostics] == [
        "RC_EVIDENCE_DETAIL_UNAVAILABLE" for _ in expected_unavailable
    ]
    assert [item["resource_name"] for item in diagnostics] == [
        f"check-{ref}" for ref in expected_unavailable
    ]
    assert all(
        item["severity"] == ("error" if requirement == "required" else "warning")
        for item in diagnostics
    )
    expected_code = primary["invocation"]["exit_code"]
    if expected_unavailable and requirement == "required" and expected_code == 1:
        expected_code = 3
    assert snapshot["command"]["exit_code"] == result.to_dict()["exit_code"] == expected_code
    assert result.to_dict()["diagnostics"] == snapshot["diagnostics"] + diagnostics
    assert snapshot["artifact_refs"] == expected_refs
    report = project / "reports" / "evidence" / run_id / "report.html"
    assert report.is_file()
    for surface in (json.dumps(snapshot), report.read_text(encoding="utf-8")):
        for token in (
            "private-canary",
            "private-close-canary",
            "private-native-canary",
            str(project),
        ):
            assert token not in surface
    assert not list((project / "target").rglob("*.tmp"))
    assert not list((project / "reports").rglob("*.tmp"))


@pytest.mark.parametrize("phase", ("cleanup_failure", "cancel_during_cleanup"))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.parametrize("publication", ("private", "optional", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_stop_cleanup_and_private_handoff(
    project: Path, monkeypatch: pytest.MonkeyPatch, phase: str, publication: str
) -> None:
    event = Event()
    close = binding._OwnedDuckDbSession.close
    closed = 0

    def fault(session: binding._OwnedDuckDbSession) -> tuple[Diagnostic, ...]:
        nonlocal closed
        diagnostics = close(session)
        closed += 1
        if closed == 2:
            if phase == "cancel_during_cleanup":
                event.set()
            else:
                diagnostics += (
                    binding._diagnostic("RC_ADAPTER_CLOSE_FAILED", "Read-only cleanup failed."),
                )
        return diagnostics

    monkeypatch.setattr(binding._OwnedDuckDbSession, "close", fault)
    before = (project / "warehouse.duckdb").read_bytes()
    if publication == "private":
        outcome = RunService(start_path=project)._execute_invocation(
            cancel_event=event,
            evidence_policy=_parse_evidence_policy({"failure-details": "optional"}),
        )
    else:
        outcome, result = _execute_configured_evidence(
            project, monkeypatch, publication, cancel_event=event
        )
    assert outcome.evidence is not None
    assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
    assert outcome.run_result is not None
    records = outcome.evidence.records
    assert records[0].check_ref == 1 and records[0].detail.units
    assert 2 not in {record.check_ref for record in records}
    if phase == "cancel_during_cleanup":
        assert tuple(record.check_ref for record in records) == (1,)
        assert outcome.stop_cause is not None
        assert closed == 2
    else:
        assert tuple(record.check_ref for record in records) == (1, 3, 4, 5, 6, 7, 8, 9)
        assert closed == 9
    if publication != "private":
        _assert_lifecycle_publication(project, outcome, result, publication)
    assert (project / "warehouse.duckdb").read_bytes() == before


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_prerequisite_execution_order_charges_budget_but_seals_plan_order(project: Path) -> None:
    first = _compiled_check_payload(check_id="first", name="first", operations=row_count_plan())
    second = _compiled_check_payload(check_id="second", name="second", operations=row_count_plan())
    # The existing scheduler resolves the prerequisite first. Its failure blocks first.
    first["prerequisites"] = ["second"]
    write_compiled_checks(project, checks=[first, second])
    outcome = RunService(start_path=project)._execute_invocation(
        evidence_policy=_parse_evidence_policy(
            {"failure-details": "optional", "limits": {"rows-per-run": 1}}
        ),
    )
    assert outcome.run_result is not None
    assert outcome.scope_facts.complete is True
    assert outcome.evidence is not None
    assert tuple(record.check_ref for record in outcome.evidence.records) == (2,)
    assert outcome.evidence.records[0].detail.units


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_pending_capture_cannot_outlive_handoff(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captures: list[tuple[LoadedCompiledCheck, _EvidenceCapture]] = []
    begin = _EvidenceHandoff.begin

    def observe(owner: _EvidenceHandoff, check: LoadedCompiledCheck) -> _EvidenceCapture:
        capture = begin(owner, check)
        captures.append((check, capture))
        return capture

    monkeypatch.setattr(_EvidenceHandoff, "begin", observe)
    outcome = RunService(start_path=project)._execute_invocation(
        evidence_policy=_parse_evidence_policy({"failure-details": "optional"}),
    )
    assert outcome.evidence is not None and len(outcome.evidence.records) == 9
    assert len(captures) == 9
    for check, capture in captures:
        assert capture.detail is None
        with pytest.raises(_InvalidFailureEvidenceError):
            capture.record(check, _FailureDetail(1, (), _EvidenceCoverage.UNKNOWN))


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.parametrize("publication", ("private", "optional", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_cancel_before_retention_commit(
    project: Path, monkeypatch: pytest.MonkeyPatch, publication: str
) -> None:
    event = Event()
    retain = handoff_module._retain_check_detail
    calls = 0

    def cancel(**kwargs: Any) -> Any:
        nonlocal calls
        record = retain(**kwargs)
        calls += 1
        if calls == 2:
            event.set()
        return record

    monkeypatch.setattr(handoff_module, "_retain_check_detail", cancel)
    before = (project / "warehouse.duckdb").read_bytes()
    if publication == "private":
        outcome = RunService(start_path=project)._execute_invocation(
            cancel_event=event,
            evidence_policy=_parse_evidence_policy({"failure-details": "optional"}),
        )
    else:
        outcome, result = _execute_configured_evidence(
            project, monkeypatch, publication, cancel_event=event
        )
    assert outcome.stop_cause is not None
    assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
    assert outcome.evidence is not None
    assert tuple(record.check_ref for record in outcome.evidence.records) == (1,)
    assert calls == 2
    if publication != "private":
        _assert_lifecycle_publication(project, outcome, result, publication)
    assert (project / "warehouse.duckdb").read_bytes() == before


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_handoff_rejects_foreign_duplicate_and_unconfirmed_capture(project: Path) -> None:
    loaded = CompiledCheckLoader().load(project / "target")
    assert loaded.succeeded
    first, second = loaded.artifacts[0].checks[:2]
    policy = _parse_evidence_policy({"failure-details": "optional"})
    owner = _EvidenceHandoff("run-" + "1" * 32, policy, loaded.artifacts)
    with pytest.raises(_InvalidFailureEvidenceError):
        owner.begin(replace(first))
    capture = owner.begin(first)
    with pytest.raises(_InvalidFailureEvidenceError):
        owner.begin(second)
    with pytest.raises(_InvalidFailureEvidenceError):
        owner.finish(first, _EvidenceCapture(first, policy), None)
    capture.record(first, _FailureDetail(1, (_SummaryUnit(4, 3, 1),), _EvidenceCoverage.COMPLETE))
    primary = CheckResult(
        check_id=first.id,
        name=first.name,
        check_type=first.check_type,
        contract_name=first.contract_name,
        status=CheckStatus.FAIL,
        executed=True,
        message="Comparison failed.",
        source_value=4,
        target_value=3,
        diff_value=1,
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        owner.confirm(second, primary)
    owner.confirm(first, primary)
    with pytest.raises(_InvalidFailureEvidenceError):
        owner.confirm(first, primary)
    owner.finish(first, capture, replace(primary))
    with pytest.raises(_InvalidFailureEvidenceError):
        owner.begin(first)
    assert owner.seal(None, complete=False).records == ()
    with pytest.raises(_InvalidFailureEvidenceError):
        owner.begin(second)


@pytest.mark.parametrize(
    "kind,key_count,unit",
    (
        ("row_count_diff", 0, _SummaryUnit("private-canary", 3, 1)),
        ("row_count_diff", 0, _SummaryUnit(True, 3, 1)),
        ("sum_diff", 0, _SummaryUnit("private-canary", 3, 1)),
        ("duplicate_source_keys", 1, _KeyUnit((1,), 1)),
        ("duplicate_source_keys", 1, _KeyUnit((1,), None)),
    ),
)
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_retention_rejects_invalid_typed_unit(kind: str, key_count: int, unit: Any) -> None:
    with pytest.raises(_InvalidFailureEvidenceError):
        _retain_check_detail(
            invocation_id="run-" + "1" * 32,
            check_ref=1,
            check_type=kind,
            key_count=key_count,
            detail=_FailureDetail(1, (unit,), _EvidenceCoverage.COMPLETE),
            policy=_parse_evidence_policy({"failure-details": "optional"}),
            rows=1,
            available_bytes=10000,
        )


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_retention_exact_escaped_byte_boundary() -> None:
    invocation_id = "run-" + "1" * 32
    value = '=value,"' + chr(0) + "é"
    detail = _FailureDetail(
        2, (_KeyUnit((value,)), _KeyUnit(("other",))), _EvidenceCoverage.COMPLETE
    )
    policy = _parse_evidence_policy({"failure-details": "optional"})
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        (
            "invocation_id",
            "check_ref",
            "encoding_version",
            "check_type",
            "total_failure_units",
            "key_1",
        )
    )
    writer.writerow(
        (
            invocation_id,
            "1",
            "1",
            "missing_keys",
            "int:2",
            "text:" + json.dumps(value, ensure_ascii=True),
        )
    )
    exact = len(stream.getvalue().encode("utf-8"))
    kwargs = {
        "invocation_id": invocation_id,
        "check_ref": 1,
        "check_type": "missing_keys",
        "key_count": 1,
        "detail": detail,
        "policy": policy,
        "rows": 2,
    }
    record = _retain_check_detail(**kwargs, available_bytes=exact)
    assert record.detail.units == detail.units[:1]
    assert record.encoded_bytes == exact
    assert record.detail.coverage is _EvidenceCoverage.TRUNCATED
    assert record.reason is _RetentionReason.BUDGET_LIMITED
    smaller = _retain_check_detail(**kwargs, available_bytes=exact - 1)
    assert smaller.detail.units == ()
    assert smaller.encoded_bytes == 0
    assert smaller.detail.coverage is _EvidenceCoverage.UNKNOWN


@pytest.mark.parametrize(
    "phase,return_at,expected_executes,expected_fetches",
    (
        ("cancel_metadata_execute", 1, 2, 1),
        ("cancel_metadata_fetch", 2, 2, 2),
        ("cancel_candidate_execute", 5, 4, 3),
        ("cancel_candidate_fetch", 6, 4, 4),
        ("deadline_candidate_fetch", 6, 4, 4),
        ("native_fetch_error", 6, 4, 4),
        ("malformed_candidate", 6, 4, 4),
    ),
)
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_key_evidence_native_return_faults(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    phase: str,
    return_at: int,
    expected_executes: int,
    expected_fetches: int,
) -> None:
    """Fault the first key-evidence read, after real native calls and before retention."""
    service = RunService(start_path=project)
    baseline = service._execute_invocation()
    assert baseline.run_result is not None
    baseline_checks = baseline.run_result.contract_results[0].check_results
    assert len(baseline_checks) == 9
    assert all(check.status is CheckStatus.FAIL for check in baseline_checks)

    event = Event()
    now = 0
    if phase.startswith("deadline"):
        monkeypatch.setattr(run_module, "monotonic_ns", lambda: now)

    acquire = binding._OwnedDuckDbSession._read_bound_key_evidence
    record_return = binding._OwnedDuckDbSession._record_comparison_return
    fetch = binding._ControlledReadCursor.fetchmany
    settle = _CheckEvidenceBudget.settle_transport
    active: binding._OwnedDuckDbSession | None = None
    started = False
    returns = 0
    settlements: list[tuple[int, int | None]] = []

    def observe_acquisition(session: binding._OwnedDuckDbSession, *args: Any, **kwargs: Any) -> Any:
        nonlocal active, started
        if started:
            return acquire(session, *args, **kwargs)
        started = True
        active = session
        try:
            return acquire(session, *args, **kwargs)
        finally:
            active = None

    def observe_return(session: binding._OwnedDuckDbSession) -> None:
        nonlocal returns, now
        record_return(session)
        if session is active:
            returns += 1
            if returns == return_at:
                if phase.startswith("cancel"):
                    event.set()
                elif phase.startswith("deadline"):
                    now = 1_000_000_000

    def fault_fetch(cursor: binding._ControlledReadCursor, size: int) -> Any:
        rows = fetch(cursor, size)
        if active is not None and returns == return_at:
            if phase == "native_fetch_error":
                # Inject the native error class; this is not a physical OOM experiment.
                raise _duckdb_module().OutOfMemoryException("private-native-canary")
            if phase == "malformed_candidate":
                assert rows
                return []
        return rows

    def observe_settlement(
        budget: _CheckEvidenceBudget, ticket: _TransportReservation, consumed: int | None
    ) -> None:
        if active is not None:
            settlements.append((ticket.maximum, consumed))
        settle(budget, ticket, consumed)

    monkeypatch.setattr(
        binding._OwnedDuckDbSession, "_read_bound_key_evidence", observe_acquisition
    )
    monkeypatch.setattr(binding._OwnedDuckDbSession, "_record_comparison_return", observe_return)
    monkeypatch.setattr(binding._ControlledReadCursor, "fetchmany", fault_fetch)
    monkeypatch.setattr(_CheckEvidenceBudget, "settle_transport", observe_settlement)
    outcome = service._execute_invocation(
        cancel_event=event,
        timeout_seconds=1 if phase.startswith("deadline") else None,
        evidence_policy=_parse_evidence_policy({"failure-details": "optional"}),
    )
    assert started and returns == return_at
    assert settlements and settlements[-1][1] is None
    assert all(
        0 <= consumed <= maximum for maximum, consumed in settlements[:-1] if consumed is not None
    )
    assert outcome.run_result is not None
    assert outcome.scope_facts.complete is True
    assert outcome.evidence is not None
    checks = outcome.run_result.contract_results[0].check_results
    assert checks[0] == baseline_checks[0]
    records = {record.check_ref: record for record in outcome.evidence.records}
    assert records[1].detail.units
    native = next(
        fact.native for fact in outcome.resource_facts if fact.check_id == checks[1].check_id
    )
    assert native is not None
    assert native.execute_attempts == expected_executes
    assert native.fetch_attempts == expected_fetches
    assert native.native_calls_returned is True
    assert native.native_released is True
    assert native.scratch_release is True
    if phase == "malformed_candidate":
        assert outcome.stop_cause is None
        assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE
        assert checks == baseline_checks
        assert not records[2].detail.units
        assert records[2].detail.coverage is _EvidenceCoverage.UNKNOWN
        assert records[2].encoded_bytes == 0
        assert tuple(records) == tuple(range(1, 10))
    else:
        assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
        assert checks[1].status is CheckStatus.ERROR
        assert 2 not in records
        if phase == "native_fetch_error":
            assert outcome.stop_cause is None
            assert checks[2:] == baseline_checks[2:]
            assert tuple(records) == (1, 3, 4, 5, 6, 7, 8, 9)
        else:
            assert outcome.stop_cause is not None
            assert outcome.stop_cause.value == (
                "run_deadline_exceeded" if phase.startswith("deadline") else "run_cancelled"
            )
            assert tuple(records) == (1,)
            assert all(not check.executed for check in checks[2:])
            assert outcome.execution_facts.attempted_check_count == 2
    snapshot = _prepare_run_envelope(outcome, generated_at=outcome.finished_at)
    assert snapshot["artifact_version"] == 1
    assert "private-native-canary" not in repr(snapshot)
    assert "private-canary" not in repr(snapshot)
    assert not (project / "target" / "evidence").exists()
    assert not (project / "reports").exists()


@pytest.mark.parametrize("failure", ("native_close", "scratch"))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.parametrize("publication", ("private", "optional", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.regression_capture("project-binding-check-local-cleanup")
def test_evidence_cleanup_uncertainty_isolates_database(
    project: Path, monkeypatch: pytest.MonkeyPatch, failure: str, publication: str
) -> None:
    """Do not retain a failed release; retain earlier and independent failures."""
    database = project / "warehouse.duckdb"
    independent = project / "independent.duckdb"
    _write_duckdb_row_count_tables(
        _duckdb_module(), independent, source_rows=((1,), (2,)), target_rows=((3,),)
    )
    before = {path: path.read_bytes() for path in (database, independent)}
    profile_path = project / "connections" / "profiles.yml"
    profile = yaml.safe_load(profile_path.read_text(encoding="utf-8"))
    connections = profile["profiles"]["local"]["outputs"]["dev"]["connections"]
    connections["alias"] = dict(connections["warehouse"])
    connections["independent"] = dict(connections["warehouse"], database=str(independent))
    profile_path.write_text(yaml.safe_dump(profile, sort_keys=False), encoding="utf-8")

    for contract_name, connection_name in (
        ("other_revenue", "alias"),
        ("zeta_revenue", "independent"),
    ):
        check = _compiled_check_payload(
            check_id=f"check.ecommerce_recon.{contract_name}.row_count_diff",
            operations=row_count_plan(),
        )
        check["plan"] = {
            "id": f"plan.ecommerce_recon.{contract_name}.row_count_diff",
            "operations": row_count_plan(),
            "required_capabilities": ["row_count"],
        }
        write_compiled_checks(project, contract_name=contract_name, checks=[check])
        write_compiled_contract(
            project,
            contract_name=contract_name,
            source_connection=connection_name,
            target_connection=connection_name,
        )

    original_open = binding._OwnedDuckDbSession.open
    original_cleanup = _CheckScratch.cleanup
    opened: list[binding._OwnedDuckDbSession] = []
    retained: list[_CheckScratch] = []

    class CloseFailure:
        def __init__(self, native: Any) -> None:
            self.native = native

        def __getattr__(self, name: str) -> Any:
            return getattr(self.native, name)

        def close(self) -> None:
            # Actual native release occurs, but its caller cannot prove that it did.
            self.native.close()
            raise RuntimeError("private-close-canary")

    def open_session(session: binding._OwnedDuckDbSession) -> None:
        original_open(session)
        opened.append(session)
        if len(opened) == 2 and failure == "native_close":
            session._connection = CloseFailure(session._connection)

    def cleanup(scratch: _CheckScratch, *, native_closed: bool) -> None:
        if len(opened) == 2 and scratch is opened[1]._scratch and failure == "scratch":
            assert native_closed
            retained.append(scratch)
            raise _ScratchError()
        original_cleanup(scratch, native_closed=native_closed)

    config = project / "recon_project.yml"
    if publication == "private":
        config.write_text(
            config.read_text(encoding="utf-8")
            + "evidence: {report: optional, failure-details: optional}\n",
            encoding="utf-8",
        )
    try:
        with monkeypatch.context() as patch:
            patch.setattr(binding._OwnedDuckDbSession, "open", open_session)
            patch.setattr(_CheckScratch, "cleanup", cleanup)
            if publication == "private":
                outcome = RunService(start_path=project)._execute_invocation(
                    publication_required=True
                )
            else:
                outcome, result = _execute_configured_evidence(project, patch, publication)
        assert outcome.run_result is not None
        assert outcome.scope_facts.complete is True
        assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
        assert outcome.evidence is not None
        assert tuple(record.check_ref for record in outcome.evidence.records) == (1, 11)
        assert tuple(_project_comparison_facts(outcome)) == (1, 11)
        scope = _prepare_structural_scope(outcome)
        view = _prepare_report_view(
            outcome,
            scope,
            {
                ref: (
                    _ReportDetail("unavailable", "unknown", None, "acquisition_unavailable")
                    if ref in (1, 11)
                    else _ReportDetail("skipped", "not_applicable", 0, "not_executed")
                )
                for ref in range(1, 12)
            },
        )
        html = b"".join(_report_fragments(view)).decode("utf-8")
        assert html.count("Full admitted scope compared.") == 2
        assert html.count("Comparison not executed; effective policy not applied.") == 9
        assert "private-close-canary" not in html
        assert "RC_ADAPTER_CLOSE_FAILED" in html
        assert all(record.detail.units for record in outcome.evidence.records)
        contracts = {
            contract.contract_name: contract for contract in outcome.run_result.contract_results
        }
        checks = contracts["customer_revenue"].check_results
        assert checks[0].status is CheckStatus.FAIL and checks[0].executed
        assert checks[1].status is CheckStatus.ERROR and not checks[1].executed
        assert "RC_ADAPTER_CLOSE_FAILED" in {d.code for d in checks[1].diagnostics}
        assert "RC_RUNTIME_CHECK_FAILURE_BEFORE_CLEANUP" in {d.code for d in checks[1].diagnostics}
        for check in (*checks[2:], *contracts["other_revenue"].check_results):
            assert check.status is CheckStatus.ERROR and not check.executed
            assert "RC_RUNTIME_EXECUTION_CONTEXT_UNAVAILABLE" in {d.code for d in check.diagnostics}
        unrelated = contracts["zeta_revenue"].check_results[0]
        assert unrelated.status is CheckStatus.FAIL and unrelated.executed
        assert outcome.execution_facts.attempted_check_count == 3
        assert [session._identity.path for session in opened] == [database, database, independent]
        failed = next(
            fact for fact in outcome.resource_facts if fact.check_id == checks[1].check_id
        )
        assert failed.native is not None
        assert failed.native.native_calls_returned is True
        assert failed.native.native_released is (failure == "scratch")
        assert failed.native.scratch_release is False
        assert failed.cleanup_status is not None and failed.cleanup_status.value == "failed"
        assert opened[1].released is False
        assert opened[0].released is True and opened[2].released is True
        envelope = _prepare_run_envelope(outcome, generated_at=outcome.finished_at)
        assert envelope["artifact_version"] == 1
        for token in ("private-canary", "private-close-canary", str(project)):
            assert token not in repr(envelope)
        assert all(path.read_bytes() == content for path, content in before.items())
        if publication == "private":
            assert not (project / "target" / "evidence").exists()
            assert not (project / "reports").exists()
        else:
            _assert_lifecycle_publication(project, outcome, result, publication)
    finally:
        # Dispose only test-owned retained resources, never change production release facts.
        if len(opened) >= 2 and failure == "native_close":
            session = opened[1]
            if isinstance(session._connection, CloseFailure):
                session._connection.native.close()
            if session._guard is not None:
                session._guard.close()
            if session._scratch is not None:
                original_cleanup(session._scratch, native_closed=True)
        for scratch in retained:
            original_cleanup(scratch, native_closed=True)


@pytest.mark.parametrize(
    "family,phase",
    (
        ("key", "cancel_execute"),
        ("key", "deadline_execute"),
        ("key", "cancel_fetch"),
        ("key", "cancel_before_metadata"),
        ("key", "cancel_metadata_execute"),
        ("key", "cancel_metadata_fetch"),
        ("key", "malformed_metadata"),
        ("grouped", "cancel_execute"),
        ("grouped", "deadline_execute"),
        ("grouped", "cancel_fetch"),
        ("grouped", "cancel_before_metadata"),
        ("grouped", "cancel_metadata_execute"),
        ("grouped", "cancel_metadata_fetch"),
        ("grouped", "driver_error"),
        ("grouped", "malformed_candidate"),
        ("grouped", "malformed_summary"),
        ("grouped", "malformed_metadata"),
    ),
)
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.parametrize("publication", ("private", "optional", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.regression_capture("duckdb-private-bounded-aggregate-transport")
@pytest.mark.regression_capture("owned-bounded-key-evidence")
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
def test_active_evidence_call_and_grouped_faults(
    project: Path, monkeypatch: pytest.MonkeyPatch, family: str, phase: str, publication: str
) -> None:
    """Exercise the real invocation, driver, interrupt observer and release owner."""
    if family == "grouped":
        write_compiled_checks(
            project,
            checks=[
                _compiled_check_payload(operations=row_count_plan()),
                _aggregate_check_payload(grouped=True),
                *_all_key_safety_checks(keys=("customer_id", "month")),
                _aggregate_check_payload(grouped=False),
            ],
        )
    service = RunService(start_path=project)
    policy = _parse_evidence_policy({"failure-details": "optional"})
    baseline = service._execute_invocation(evidence_policy=policy)
    assert baseline.run_result is not None and baseline.evidence is not None
    checks_before = baseline.run_result.contract_results[0].check_results
    assert len(checks_before) == 9
    assert all(check.status is CheckStatus.FAIL for check in checks_before)
    baseline_native = next(
        fact.native
        for fact in baseline.resource_facts
        if fact.check_id == checks_before[1].check_id
    )
    assert baseline_native is not None
    before = (project / "warehouse.duckdb").read_bytes()

    event = Event()
    interrupted = Event()
    now = 0
    if phase == "deadline_execute":
        monkeypatch.setattr(run_module, "monotonic_ns", lambda: now)

    native_driver = _duckdb_module()
    native_errors: list[str] = []
    calls: list[str] = []
    settlements: list[tuple[int, int | None]] = []
    selected: binding._OwnedDuckDbSession | None = None
    selected_counts: tuple[int, int] | None = None
    reader = binding._OwnedDuckDbSession._verified_reader
    settle = _CheckEvidenceBudget.settle_transport

    def request_stop() -> None:
        nonlocal now
        calls.append("stop_requested")
        if phase == "deadline_execute":
            now = 1_000_000_000
        else:
            event.set()

    def stop_gate() -> None:
        calls.append("gate_enter")
        request_stop()
        if not interrupted.wait(timeout=10):
            raise AssertionError("Active evidence interrupt did not return.")
        calls.append("gate_exit")

    def request_during_execute() -> None:
        # Give the real native call a chance to enter the driver. The test
        # requires the actual native interrupt exception, not elapsed time.
        sleep(0.05)
        request_stop()

    class FaultConnection:
        def __init__(self, native: Any, query: str) -> None:
            self.native = native
            self.query = query

        def __getattr__(self, name: str) -> Any:
            return getattr(self.native, name)

        def interrupt(self) -> None:
            self.native.interrupt()
            calls.append("interrupt_return")
            interrupted.set()

        def execute(self, statement: str, *args: Any) -> Any:
            if statement == "ROLLBACK":
                calls.append("rollback")
            if statement != self.query:
                return self.native.execute(statement, *args)
            calls.append("execute")
            stopper: Thread | None = None
            try:
                # Add a bounded, streaming CPU workload to the test driver call.
                # No UDF, extra dependency, stored data or production SQL change.
                if phase.endswith("execute"):
                    statement = (
                        f"select * from ({statement}) q where "
                        "(select sum(hash(i)) from range(100000000) work(i)) > 0"
                    )
                    calls.append("driver_enter")
                    stopper = Thread(target=request_during_execute)
                    stopper.start()
                elif phase == "driver_error":
                    statement = (
                        f"select * from ({statement}) q "
                        "where cast(error('private-native-canary') as boolean)"
                    )
                self.native.execute(statement, *args)
                return self
            except native_driver.Error as exc:
                native_errors.append(type(exc).__name__)
                raise
            finally:
                calls.append("execute_return")
                if stopper is not None:
                    stopper.join(timeout=10)
                    assert not stopper.is_alive()

        def fetchmany(self, size: int) -> Any:
            calls.append("fetch")
            try:
                if phase.endswith("fetch"):
                    # The native API call is held at its fetch entry. This
                    # proves active-span ownership, not native fetch preemption.
                    stop_gate()
                rows = self.native.fetchmany(size)
                if phase == "malformed_candidate":
                    assert any(row[0] != 0 for row in rows)
                    return [(*row[:-3], 99, *row[-2:]) if row[0] != 0 else row for row in rows]
                if phase == "malformed_summary":
                    assert sum(row[0] == 0 for row in rows) == 1
                    return [row for row in rows if row[0] != 0]
                if phase == "malformed_metadata":
                    assert rows
                    return []
                return rows
            finally:
                calls.append("fetch_return")

        def close(self) -> None:
            calls.append("close")
            self.native.close()

    def select_reader(
        session: binding._OwnedDuckDbSession,
        lease: binding._BindingLease,
        scope: binding._BindingScope,
        query: str,
        *,
        describe: bool = False,
    ) -> binding._VerifiedReadConnection:
        nonlocal selected, selected_counts
        if "metadata" in phase:
            target_query = query.startswith("with evidence_projection")
        elif family == "grouped":
            target_query = (
                query.startswith("with source_aggregate") and "classified as materialized" in query
            )
        else:
            target_query = (
                query.startswith("select ") and "as failures(" in query and " as s0" in query
            )
        if selected is None and scope.check_id == checks_before[1].check_id and target_query:
            selected = session
            facts = session.resource_facts
            assert facts.execute_attempts is not None and facts.fetch_attempts is not None
            selected_counts = (facts.execute_attempts, facts.fetch_attempts)
            session._connection = FaultConnection(session._connection, query)
            if phase == "cancel_before_metadata":
                request_stop()
        return reader(session, lease, scope, query, describe=describe)

    def observe_settlement(
        budget: _CheckEvidenceBudget, ticket: _TransportReservation, consumed: int | None
    ) -> None:
        if selected is not None and "close" not in calls:
            settlements.append((ticket.maximum, consumed))
        settle(budget, ticket, consumed)

    monkeypatch.setattr(binding._OwnedDuckDbSession, "_verified_reader", select_reader)
    monkeypatch.setattr(_CheckEvidenceBudget, "settle_transport", observe_settlement)
    timeout = 1 if phase == "deadline_execute" else None
    if publication == "private":
        outcome = service._execute_invocation(
            evidence_policy=policy, cancel_event=event, timeout_seconds=timeout
        )
    else:
        outcome, result = _execute_configured_evidence(
            project, monkeypatch, publication, cancel_event=event, timeout_seconds=timeout
        )
    assert selected is not None and selected_counts is not None
    expected_calls = int(phase != "cancel_before_metadata")
    assert calls.count("execute") == calls.count("execute_return") == expected_calls
    assert calls.count("close") == calls.count("rollback") == 1
    assert settlements and settlements[-1][1] is None
    assert outcome.run_result is not None and outcome.evidence is not None
    assert outcome.scope_facts.complete is True
    checks = outcome.run_result.contract_results[0].check_results
    assert checks[0] == checks_before[0]
    retained = {record.check_ref: record for record in outcome.evidence.records}
    assert retained[1].detail.units
    native = next(
        fact.native for fact in outcome.resource_facts if fact.check_id == checks[1].check_id
    )
    assert native is not None
    assert native.native_calls_returned is True
    assert native.native_released is True
    assert native.scratch_release is True
    if phase.startswith(("cancel", "deadline")):
        if phase == "cancel_before_metadata":
            assert not interrupted.is_set()
            assert native.native_interrupt_requested is False
            assert calls.count("fetch") == 0
        else:
            assert interrupted.is_set()
            assert native.native_interrupt_requested is True
            assert calls.index("stop_requested") < calls.index("interrupt_return")
            assert calls.index("interrupt_return") < calls.index("rollback")
            if phase.endswith("execute"):
                assert calls.index("driver_enter") < calls.index("stop_requested")
                assert calls.index("execute_return") < calls.index("rollback")
                assert "InterruptException" in native_errors
                assert calls.count("fetch") == 0
            else:
                assert calls.index("gate_enter") < calls.index("interrupt_return")
                assert calls.index("interrupt_return") < calls.index("gate_exit")
                assert calls.count("fetch") == calls.count("fetch_return") == 1
                assert calls.index("fetch_return") < calls.index("rollback")
        assert native.execute_attempts == selected_counts[0] + expected_calls
        assert native.fetch_attempts == selected_counts[1] + int(phase.endswith("fetch"))
        if "metadata" not in phase:
            assert native.execute_attempts == baseline_native.execute_attempts
            assert native.fetch_attempts == baseline_native.fetch_attempts - int(
                phase.endswith("execute")
            )
        assert outcome.stop_cause is not None
        assert outcome.stop_cause.value == (
            "run_deadline_exceeded" if phase.startswith("deadline") else "run_cancelled"
        )
        assert checks[1].status is CheckStatus.ERROR
        assert all(not check.executed for check in checks[2:])
        assert outcome.execution_facts.attempted_check_count == 2
        assert tuple(retained) == (1,)
        assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
    elif phase in ("malformed_candidate", "malformed_metadata"):
        assert outcome.stop_cause is None
        assert checks == checks_before
        assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE
        assert not retained[2].detail.units and retained[2].encoded_bytes == 0
        assert retained[2].detail.coverage is _EvidenceCoverage.UNKNOWN
        assert tuple(retained) == tuple(range(1, 10))
        if phase == "malformed_candidate":
            assert native.execute_attempts == baseline_native.execute_attempts
            assert native.fetch_attempts == baseline_native.fetch_attempts
    else:
        assert outcome.stop_cause is None
        assert checks[1].status is CheckStatus.ERROR and not checks[1].executed
        assert checks[2:] == checks_before[2:]
        assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
        assert tuple(retained) == (1, 3, 4, 5, 6, 7, 8, 9)
        assert native.execute_attempts == baseline_native.execute_attempts
        if phase == "driver_error":
            assert native_errors
            assert native.fetch_attempts == baseline_native.fetch_attempts - 1
        else:
            assert native.fetch_attempts == baseline_native.fetch_attempts
    snapshot = _prepare_run_envelope(outcome, generated_at=outcome.finished_at)
    assert snapshot["artifact_version"] == 1
    for token in ("private-native-canary", "private-canary"):
        assert token not in repr(snapshot) + repr(outcome.service_result)
    assert (project / "warehouse.duckdb").read_bytes() == before
    if publication == "private":
        assert not (project / "target" / "evidence").exists()
        assert not (project / "reports").exists()
    else:
        _assert_lifecycle_publication(project, outcome, result, publication)


@pytest.mark.parametrize("mode", ("fixed_unknown", "reduced", "unknown_percentage", "zero", "view"))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.parametrize("publication", ("private", "optional", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.regression_capture("local-resource-config-strict-validation")
def test_evidence_native_resource_admission(
    project: Path, monkeypatch: pytest.MonkeyPatch, mode: str, publication: str
) -> None:
    database = project / "warehouse.duckdb"
    duckdb = _duckdb_module()
    if mode == "view":
        with duckdb.connect(str(database)) as conn:
            conn.execute("alter table qa.target_customers rename to hidden_target")
            conn.execute("create view qa.target_customers as select * from qa.hidden_target")
    scratch = project / "scratch"
    scratch.mkdir()
    project_file = project / "recon_project.yml"
    config = yaml.safe_load(project_file.read_text(encoding="utf-8"))
    config["execution"] = {
        "adapters": {
            "duckdb": {
                "managed-memory": (
                    {"percent": 50} if mode == "unknown_percentage" else {"mib": 128}
                ),
                "threads": 1,
                "spill": {"mib": 16},
                "scratch-directory": "scratch",
            }
        }
    }
    project_file.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    capacity = 64 << 20 if mode == "reduced" else 0 if mode == "zero" else None

    def observe(path: Path) -> _LocalObservation:
        assert path.is_relative_to(scratch)
        return _LocalObservation(
            host_available_bytes=capacity,
            platform_cpu_count=None,
            affinity_count=None,
            linux_constraints=None,
            scratch_free_bytes=None,
            scratch_memory_backed=None,
            platform="synthetic",
        )

    monkeypatch.setattr(binding, "_observe_local_resources", observe)
    before = database.read_bytes()
    service = RunService(start_path=project)
    disabled = service._execute_invocation()
    if publication == "private":
        enabled = service._execute_invocation(
            evidence_policy=_parse_evidence_policy({"failure-details": "optional"})
        )
    else:
        enabled, result = _execute_configured_evidence(project, monkeypatch, publication)
    assert enabled.run_result is not None and disabled.run_result is not None
    assert enabled.evidence is not None and disabled.evidence is None
    assert enabled.scope_facts.complete is True
    checks = enabled.run_result.contract_results[0].check_results
    assert checks == disabled.run_result.contract_results[0].check_results
    assert len(checks) == 9
    assert enabled.service_result.exit_category == disabled.service_result.exit_category
    actual = [fact.native for fact in enabled.resource_facts if fact.native is not None]
    baseline = [fact.native for fact in disabled.resource_facts if fact.native is not None]
    assert actual and len(actual) == len(baseline)
    if mode in ("unknown_percentage", "zero", "view"):
        assert enabled.service_result.exit_category is ExitCategory.RUNTIME_ERROR
        assert enabled.evidence.records == ()
        assert all(not check.executed for check in checks)
        assert actual == baseline
        assert all(fact.execute_attempts == fact.fetch_attempts == 0 for fact in actual)
        codes = {d.code for d in enabled.service_result.diagnostics}
        assert (
            "RC_RUNTIME_BOUNDED_LOCAL_SCAN_REQUIRED"
            if mode == "view"
            else "RC_RUNTIME_RESOURCE_CONTROL_UNAVAILABLE"
        ) in codes
    else:
        assert enabled.service_result.exit_category is ExitCategory.CHECK_FAILURE
        assert all(check.status is CheckStatus.FAIL and check.executed for check in checks)
        assert len(enabled.evidence.records) == 9
        assert all(record.detail.units for record in enabled.evidence.records)
        assert any(
            a.execute_attempts > b.execute_attempts for a, b in zip(actual, baseline, strict=True)
        )
    for fact in actual:
        assert fact.memory_capacity_known is (capacity is not None)
        assert fact.cpu_capacity_known is False
        assert fact.spill_capacity_known is False
        assert fact.native_released is True and fact.scratch_release is True
        assert fact.physical_enforcement_proven is False
        if mode not in ("unknown_percentage", "zero"):
            expected = capacity if capacity is not None else 128 << 20
            assert fact.readback_verified
            assert fact.memory.requested == 128 << 20
            assert fact.memory.adjusted == fact.memory.assignment == expected
            assert fact.memory.reported_lower <= expected <= fact.memory.reported_upper
            assert fact.threads.assignment == fact.threads.reported_lower == 1
            assert fact.spill.assignment == 16 << 20
            assert fact.spill.reported_lower <= 16 << 20 <= fact.spill.reported_upper
        else:
            assert not fact.readback_verified
            assert fact.memory.assignment is None
    assert not any(scratch.iterdir())
    assert database.read_bytes() == before
    if publication == "private":
        assert not (project / "target" / "evidence").exists()
    else:
        _assert_lifecycle_publication(project, enabled, result, publication)
        snapshot = json.loads((project / "target" / "run_results.json").read_bytes())
        counts = snapshot["evidence"]["detail_status_counts"]
        assert counts["unavailable"] == counts["failed"] == 0
        if mode in ("unknown_percentage", "zero", "view"):
            assert counts["skipped"] == 9 and counts["written"] == 0
            assert not (project / "target" / "evidence").exists()
        else:
            assert counts["written"] == 9 and counts["skipped"] == 0


@pytest.mark.parametrize("memory_mib", (16, 256))
@pytest.mark.parametrize("publication", ("private", "optional", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_evidence_actual_managed_memory_pressure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, memory_mib: int, publication: str
) -> None:
    """Real wide/high-cardinality grouped input, not an injected exception."""
    database = tmp_path / "warehouse.duckdb"
    duckdb = _duckdb_module()
    cardinality = 100000
    wide = "||".join(f"md5((i+{j * cardinality})::varchar)" for j in range(6))
    with duckdb.connect(str(database), config={"threads": "1", "memory_limit": "256MiB"}) as conn:
        conn.execute("create schema qa")
        conn.execute(
            f"create table qa.source_customers as select i::integer customer_id, "
            f"{wide} as month, 7::bigint revenue from range({cardinality}) t(i)"
        )
        conn.execute(
            "create table qa.target_customers as select customer_id, month, "
            "2::bigint revenue from qa.source_customers where customer_id % 2 = 0"
        )
    write_duckdb_key_safety_run_inputs(
        tmp_path,
        database,
        checks=[
            _compiled_check_payload(operations=row_count_plan()),
            _aggregate_check_payload(grouped=True),
            _aggregate_check_payload(grouped=False),
        ],
    )
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    project_file = tmp_path / "recon_project.yml"
    config = yaml.safe_load(project_file.read_text(encoding="utf-8"))
    config["execution"] = {
        "adapters": {
            "duckdb": {
                "managed-memory": {"mib": memory_mib},
                "threads": 1,
                "spill": {"mib": 1},
                "scratch-directory": "scratch",
                "warn-estimated-input-rows": 1,
            }
        }
    }
    project_file.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")

    def observe(path: Path) -> _LocalObservation:
        assert path.is_relative_to(scratch)
        return _LocalObservation(
            host_available_bytes=None,
            platform_cpu_count=None,
            affinity_count=None,
            linux_constraints=None,
            scratch_free_bytes=None,
            scratch_memory_backed=None,
            platform="synthetic",
        )

    monkeypatch.setattr(binding, "_observe_local_resources", observe)
    errors: list[str] = []
    fused_queries: list[str] = []
    reader = binding._OwnedDuckDbSession._verified_reader

    class TraceNative:
        def __init__(self, connection: Any) -> None:
            self.connection = connection

        def __getattr__(self, name: str) -> Any:
            return getattr(self.connection, name)

        def execute(self, query: str, *args: Any) -> Any:
            if query.startswith("with source_aggregate") and "classified as materialized" in query:
                fused_queries.append(query)
            try:
                return self.connection.execute(query, *args)
            except duckdb.OutOfMemoryException:
                errors.append(query)
                raise

    def trace(
        session: binding._OwnedDuckDbSession,
        lease: binding._BindingLease,
        scope: binding._BindingScope,
        query: str,
        *,
        describe: bool = False,
    ) -> binding._VerifiedReadConnection:
        if scope.operation == "grouped_aggregate_diff" and not isinstance(
            session._connection, TraceNative
        ):
            session._connection = TraceNative(session._connection)
        return reader(session, lease, scope, query, describe=describe)

    monkeypatch.setattr(binding._OwnedDuckDbSession, "_verified_reader", trace)
    before = database.read_bytes()
    service = RunService(start_path=tmp_path)
    limits = {"rows-per-check": 3}
    if publication == "private":
        outcome = service._execute_invocation(
            evidence_policy=_parse_evidence_policy(
                {"failure-details": "optional", "limits": limits}
            )
        )
    else:
        outcome, result = _execute_configured_evidence(
            tmp_path, monkeypatch, publication, limits=limits
        )
    assert outcome.run_result is not None and outcome.evidence is not None
    assert outcome.scope_facts.complete is True
    first, grouped, last = outcome.run_result.contract_results[0].check_results
    assert first.status is last.status is CheckStatus.FAIL
    assert first.executed and last.executed
    facts = next(f.native for f in outcome.resource_facts if f.check_id == grouped.check_id)
    assert facts is not None and facts.readback_verified
    assert facts.memory.assignment == memory_mib << 20
    assert facts.memory.reported_lower <= memory_mib << 20 <= facts.memory.reported_upper
    assert facts.spill.assignment == 1 << 20
    assert facts.threads.assignment == 1
    assert facts.native_calls_returned and facts.native_released and facts.scratch_release
    assert not facts.physical_enforcement_proven
    records = outcome.evidence.records
    if memory_mib == 16:
        assert len(errors) == 1, (errors, fused_queries, grouped)
        assert len(fused_queries) <= 1
        # A native memory failure may arise in the evidence shape proof or
        # its final classified query, depending on the native optimizer.
        if fused_queries:
            assert errors == fused_queries
        else:
            assert errors[0].startswith("with evidence_projection"), errors[0]
        assert grouped.status is CheckStatus.ERROR and not grouped.executed
        assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
        assert tuple(record.check_ref for record in records) == (1, 3)
        assert "RC_ADAPTER_QUERY_FAILED" in {d.code for d in grouped.diagnostics}
    else:
        assert len(fused_queries) == 1
        assert errors == []
        assert grouped.status is CheckStatus.FAIL and grouped.executed
        assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE
        assert tuple(record.check_ref for record in records) == (1, 2, 3)
        detail = records[1].detail
        assert len(detail.units) == 3
        assert detail.coverage is _EvidenceCoverage.TRUNCATED
        # The fixture has N/2 source-only keys and N/2 differing matched groups.
        # Truncated examples must not alter primary coverage or total truth.
        assert all(0 <= unit.keys[0] < cardinality for unit in detail.units)
    assert not any(scratch.iterdir())
    assert database.read_bytes() == before
    if publication == "private":
        assert not (tmp_path / "target" / "evidence").exists()
    else:
        _assert_lifecycle_publication(tmp_path, outcome, result, publication)
        snapshot = json.loads((tmp_path / "target" / "run_results.json").read_bytes())
        expected = 3 if memory_mib == 16 else 1
        assert snapshot["invocation"]["exit_code"] == expected
        assert snapshot["command"]["exit_code"] == result.to_dict()["exit_code"] == expected
        assert snapshot["command"]["diagnostics"] == []
        assert snapshot["diagnostics"] == result.to_dict()["diagnostics"]
        assert snapshot["evidence"]["report_status"] == "written"
        checks = snapshot["contract_results"][0]["check_results"]
        assert [check["evidence"]["status"] for check in checks] == [
            "written",
            "skipped" if memory_mib == 16 else "written",
            "written",
        ]
        if memory_mib == 16:
            assert checks[1]["evidence"]["reason_code"] == "not_executed"
        else:
            assert checks[1]["evidence"]["coverage"] == "truncated"
            assert checks[1]["evidence"]["exported_records"] == 3
        run_id = snapshot["invocation_id"]
        report = tmp_path / "reports" / "evidence" / run_id / "report.html"
        assert report.is_file()
        for surface in (json.dumps(snapshot), report.read_text(encoding="utf-8")):
            assert str(tmp_path) not in surface
            assert "qa.source_customers" not in surface
        assert not list(tmp_path.rglob("*.tmp"))


def _summary_csv_size(run_id: str, ordinal: int) -> int:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        (
            "invocation_id",
            "check_ref",
            "encoding_version",
            "check_type",
            "total_failure_units",
            "source",
            "target",
            "difference",
        )
    )
    writer.writerow(
        (run_id, str(ordinal), "1", "row_count_diff", "int:1", "int:4", "int:3", "int:1")
    )
    return len(stream.getvalue().encode("utf-8"))


@pytest.mark.parametrize("shortfall", (0, 1))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.parametrize("publication", ("private", "optional", "required"))
@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_cumulative_encoded_budget_at_actual_invocation_boundary(
    project: Path, monkeypatch: pytest.MonkeyPatch, shortfall: int, publication: str
) -> None:
    checks = [
        _compiled_check_payload(check_id=f"count{i}", name=f"count{i}", operations=row_count_plan())
        for i in range(1, 5)
    ]
    checks.append(_key_safety_payload_for("missing_keys", keys=("customer_id", "month")))
    write_compiled_checks(project, checks=checks)
    service = RunService(start_path=project)
    baseline = service._execute_invocation()
    assert baseline.run_result is not None
    exact = sum(_summary_csv_size(baseline.run_id, i) for i in (1, 2))
    cap = exact - shortfall
    before = (project / "warehouse.duckdb").read_bytes()
    if publication == "private":
        outcome = service._execute_invocation(
            evidence_policy=_parse_evidence_policy(
                {"failure-details": "optional", "limits": {"bytes-per-run": cap}}
            )
        )
    else:
        outcome, result = _execute_configured_evidence(
            project, monkeypatch, publication, limits={"bytes-per-run": cap}
        )
    assert outcome.run_result is not None and outcome.evidence is not None
    assert outcome.run_result.contract_results == baseline.run_result.contract_results
    assert outcome.scope_facts.complete is True
    assert outcome.execution_facts.attempted_check_count == 5
    records = outcome.evidence.records
    assert tuple(record.check_ref for record in records) == (1, 2, 3, 4, 5)
    expected = (1,) if shortfall else (1, 2)
    assert tuple(r.check_ref for r in records if r.detail.units) == expected
    assert sum(r.encoded_bytes for r in records) == sum(
        _summary_csv_size(outcome.run_id, i) for i in expected
    )
    assert all(r.encoded_bytes == 0 for r in records if not r.detail.units)
    # A one-byte shortfall leaves some encoded allowance, permitting one
    # bounded metadata read but not a candidate or retained CSV row.
    assert outcome.execution_facts == replace(
        baseline.execution_facts,
        native_execute_attempts=baseline.execution_facts.native_execute_attempts + shortfall,
        native_fetch_attempts=baseline.execution_facts.native_fetch_attempts + shortfall,
    )
    if publication == "private":
        assert not (project / "target" / "evidence").exists()
    else:
        _assert_lifecycle_publication(project, outcome, result, publication)
        snapshot = json.loads((project / "target" / "run_results.json").read_bytes())
        counts = snapshot["evidence"]["detail_status_counts"]
        assert counts["written"] == len(expected)
        assert counts["unavailable"] == 5 - len(expected)
        assert snapshot["evidence"]["limits"]["bytes_per_run"] == cap
        bundle = project / "target" / "evidence" / snapshot["invocation_id"]
        assert sum(path.stat().st_size for path in bundle.glob("*.csv")) <= cap
    assert (project / "warehouse.duckdb").read_bytes() == before


@pytest.mark.parametrize("malformed", (False, True))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_cumulative_transport_charges_discarded_candidates(
    project: Path, monkeypatch: pytest.MonkeyPatch, malformed: bool
) -> None:
    # Independently calculate the reservation from the known INTEGER/VARCHAR
    # fixture, the documented 9-byte row/field framing and 32-byte text cap.
    metadata = 9 + 2 * (9 + 16)
    shape = 9 + 4 * (9 + 16)
    candidate = 9 + 4 * 9 + 40 + 40 + 32 + 40
    cap = metadata + 2 * shape + 2 * candidate
    service = RunService(start_path=project)
    baseline = service._execute_invocation()
    assert baseline.run_result is not None
    acquire = binding._OwnedDuckDbSession._read_bound_key_evidence
    fetch = binding._ControlledReadCursor.fetchmany
    settle = _CheckEvidenceBudget.settle_transport
    active = False
    first = True
    fetches = 0
    trace: list[tuple[int, int | None]] = []

    def observe_acquisition(session: binding._OwnedDuckDbSession, *args: Any, **kwargs: Any) -> Any:
        nonlocal active, first
        if not first:
            return acquire(session, *args, **kwargs)
        first = False
        active = True
        try:
            return acquire(session, *args, **kwargs)
        finally:
            active = False

    def read(cursor: binding._ControlledReadCursor, size: int) -> Any:
        nonlocal fetches
        rows = fetch(cursor, size)
        if active:
            fetches += 1
            if malformed and fetches == 3:
                assert len(rows) == 1
                return []
        return rows

    def record(
        budget: _CheckEvidenceBudget, ticket: _TransportReservation, consumed: int | None
    ) -> None:
        trace.append((ticket.maximum, consumed))
        settle(budget, ticket, consumed)

    monkeypatch.setattr(
        binding._OwnedDuckDbSession, "_read_bound_key_evidence", observe_acquisition
    )
    monkeypatch.setattr(binding._ControlledReadCursor, "fetchmany", read)
    monkeypatch.setattr(_CheckEvidenceBudget, "settle_transport", record)
    outcome = service._execute_invocation(
        evidence_policy=_parse_evidence_policy(
            {"failure-details": "optional", "limits": {"bytes-per-run": cap, "value-bytes": 32}}
        )
    )
    assert outcome.run_result is not None and outcome.evidence is not None
    assert outcome.run_result.contract_results == baseline.run_result.contract_results
    assert outcome.execution_facts.attempted_check_count == 9
    assert fetches == 3
    assert trace[:3] == [
        (2 * metadata, metadata),
        (2 * shape, shape),
        (2 * candidate, None if malformed else candidate),
    ]
    charged = 0
    for maximum, consumed in trace:
        assert maximum <= cap - charged
        charged += maximum if consumed is None else consumed
    assert charged <= cap
    if malformed:
        # The uncertain final candidate charges its full reservation. No
        # later native evidence metadata or candidate fits the remaining 109 B.
        assert len(trace) == 3
        assert charged == metadata + shape + 2 * candidate
        assert not outcome.evidence.records[1].detail.units
    else:
        assert len(trace) > 3
        assert outcome.evidence.records[1].detail.units
    assert all(not record.detail.units for record in outcome.evidence.records[2:7])
    assert outcome.evidence.records[7].detail.units
    assert sum(record.encoded_bytes for record in outcome.evidence.records) <= cap
    assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE


@pytest.mark.parametrize("authorized", ("keys", "counts", "aggregates", "differences"))
@pytest.mark.parametrize("report_enabled", (False, True))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.regression_capture("owned-bounded-key-evidence")
@pytest.mark.regression_capture("owned-grouped-evidence-single-evaluation")
@pytest.mark.regression_capture("owned-evidence-evaluator-integration")
@pytest.mark.regression_capture("private-failure-unit-semantics")
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_independent_data_class_authorization_in_sealed_evidence(
    project: Path, authorized: str, report_enabled: bool
) -> None:
    service = RunService(start_path=project)
    baseline = service._execute_invocation()
    if report_enabled:
        config = project / "recon_project.yml"
        config.write_text(
            config.read_text(encoding="utf-8")
            + f"evidence: {{report: optional, failure-details: optional, "
            f"data-classes: [{authorized}]}}\n",
            encoding="utf-8",
        )
        outcome = service._execute_invocation(publication_required=True)
    else:
        outcome = service._execute_invocation(
            evidence_policy=_parse_evidence_policy(
                {"failure-details": "optional", "data-classes": [authorized]}
            )
        )
    assert outcome.run_result is not None and baseline.run_result is not None
    assert outcome.run_result.contract_results == baseline.run_result.contract_results
    assert outcome.evidence is not None
    records = outcome.evidence.records
    assert tuple(record.check_ref for record in records) == tuple(range(1, 10))
    expected = {
        "keys": (2, 3, 4, 5, 6, 7, 9),
        "counts": (1, 4, 5),
        "aggregates": (8, 9),
        "differences": (1, 8, 9),
    }[authorized]
    assert tuple(r.check_ref for r in records if r.detail.units) == expected
    for record in records:
        assert (record.detail.total_units is _OmittedValue.POLICY) is (authorized != "counts")
        assert (record.encoded_bytes > 0) == bool(record.detail.units)
        for unit in record.detail.units:
            if isinstance(unit, _KeyUnit | _GroupUnit):
                assert all((v is _OmittedValue.POLICY) == (authorized != "keys") for v in unit.keys)
            if isinstance(unit, _KeyUnit) and record.check_type.startswith("duplicate_"):
                assert (unit.occurrences is _OmittedValue.POLICY) == (authorized != "counts")
            if isinstance(unit, _SummaryUnit | _GroupUnit):
                operands = "counts" if record.check_type == "row_count_diff" else "aggregates"
                assert (unit.source is _OmittedValue.POLICY) == (authorized != operands)
                assert (unit.target is _OmittedValue.POLICY) == (authorized != operands)
                assert (unit.difference is _OmittedValue.POLICY) == (authorized != "differences")
    with pytest.raises(FrozenInstanceError):
        outcome.evidence.records = ()  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        records[0].encoded_bytes = 0  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        records[0].detail.units = ()  # type: ignore[misc]
    assert "private-canary" not in repr(outcome)
    if report_enabled:
        # Retained values are not committed receipts. Exercise the structural report
        # without pretending that any CSV has been published.
        view = _prepare_report_view(
            outcome,
            _prepare_structural_scope(outcome),
            {
                ref: _ReportDetail("unavailable", "unknown", None, "acquisition_unavailable")
                for ref in range(1, 10)
            },
        )
        html = b"".join(_report_fragments(view)).decode("utf-8")
        assert html.count("Full admitted scope compared.") == 9
        assert "private-canary" not in html
        assert "customer_id" not in html
        assert "qa.source_customers" not in html
        assert "qa.target_customers" not in html
        assert str(project) not in html
        assert ".csv" not in html

        # Carry the exact same sealed acquisition into the actual finalizer.
        # Inspect committed CSV cells independently of the production encoder.
        before = (project / "warehouse.duckdb").read_bytes()
        result = run_module._finalize_run_publication(
            outcome, generated_at=outcome.finished_at, artifact_version=2
        )
        assert result.exit_category is ExitCategory.CHECK_FAILURE
        snapshot_text = (project / "target" / "run_results.json").read_text(encoding="utf-8")
        snapshot = json.loads(snapshot_text)
        assert snapshot["artifact_version"] == 2
        assert snapshot["invocation_id"] == outcome.run_id
        assert snapshot["invocation"]["exit_code"] == snapshot["command"]["exit_code"] == 1
        _assert_lifecycle_publication(project, outcome, result, "optional")
        assert snapshot["command"]["diagnostics"] == [
            {
                "code": "RC_EVIDENCE_DETAIL_UNAVAILABLE",
                "severity": "warning",
                "message": "Requested failure details could not be obtained.",
                "resource_type": "failure_details",
                "resource_name": f"check-{ref}",
                "path": None,
                "line": None,
                "column": None,
                "hint": "Inspect the check outcome and evidence limits locally.",
            }
            for ref in range(1, 10)
            if ref not in expected
        ]
        assert snapshot["evidence"]["report_status"] == "written"
        bundle = project / "target" / "evidence" / outcome.run_id
        assert {p.name for p in bundle.glob("*.csv")} == {f"check-{ref}.csv" for ref in expected}
        actual = snapshot["contract_results"][0]["check_results"]
        for record, check in zip(records, actual, strict=True):
            path = bundle / f"check-{record.check_ref}.csv"
            if not record.detail.units:
                assert not path.exists()
                assert check["evidence"]["status"] == "unavailable"
                continue
            assert check["evidence"]["status"] == "written"
            assert path.stat().st_size == record.encoded_bytes
            with path.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            assert len(rows) == len(record.detail.units) == check["evidence"]["exported_records"]
            for row in rows:
                assert row["invocation_id"] == outcome.run_id
                assert row["check_ref"] == str(record.check_ref)
                assert row["check_type"] == record.check_type
                assert row["encoding_version"] == "1"
                for column, cell in row.items():
                    if column.startswith("key_"):
                        data_class = "keys"
                    elif column in ("total_failure_units", "occurrences"):
                        data_class = "counts"
                    elif column in ("source", "target"):
                        data_class = (
                            "counts" if record.check_type == "row_count_diff" else "aggregates"
                        )
                    elif column == "difference":
                        data_class = "differences"
                    else:
                        assert column in (
                            "invocation_id",
                            "check_ref",
                            "encoding_version",
                            "check_type",
                            "category",
                        )
                        continue
                    if data_class != authorized:
                        assert cell == "omitted:policy"
                    else:
                        assert cell != "omitted:policy"
        report = project / "reports" / "evidence" / outcome.run_id / "report.html"
        rendered = report.read_text(encoding="utf-8")
        for token in (
            "private-canary",
            "customer_id",
            "qa.source_customers",
            "qa.target_customers",
            str(project),
        ):
            assert token not in snapshot_text
            assert token not in rendered
            assert token not in result.message
        assert (project / "warehouse.duckdb").read_bytes() == before


@pytest.mark.parametrize(
    "mutation",
    (
        "foreign_run",
        "foreign_project",
        "foreign_check",
        "foreign_unretained",
        "reordered",
        "cloned_result",
    ),
)
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_final_scope_or_result_identity_rejects_private_evidence(
    project: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    if mutation == "foreign_unretained":
        blocked = _compiled_check_payload(
            check_id="blocked", name="blocked", operations=row_count_plan()
        )
        blocked["prerequisites"] = ["check.ecommerce_recon.customer_revenue.sum_diff"]
        write_compiled_checks(
            project,
            checks=[
                _compiled_check_payload(operations=row_count_plan()),
                *_all_key_safety_checks(keys=("customer_id", "month")),
                _aggregate_check_payload(grouped=False),
                _aggregate_check_payload(grouped=True),
                blocked,
            ],
        )
    run = CheckEngine.run
    owners: list[_EvidenceHandoff] = []
    seal = _EvidenceHandoff.seal

    def observe_seal(owner: _EvidenceHandoff, result: RunResult | None, *, complete: bool) -> Any:
        owners.append(owner)
        # The genuine native results were retained before final scope proof.
        assert len(owner._records) == 9
        return seal(owner, result, complete=complete)

    def altered(engine: CheckEngine, *args: Any, **kwargs: Any) -> RunResult:
        result = run(engine, *args, **kwargs)
        if mutation == "foreign_run":
            return replace(result, run_id="run-" + "f" * 32)
        if mutation == "foreign_project":
            return replace(result, project_name="foreign")
        contract = result.contract_results[0]
        checks = contract.check_results
        if mutation in ("foreign_check", "foreign_unretained"):
            if mutation == "foreign_unretained":
                assert checks[-1].status is CheckStatus.BLOCKED
            checks = (*checks[:-1], replace(checks[-1], check_id="foreign"))
        elif mutation == "reordered":
            checks = (checks[1], checks[0], *checks[2:])
        else:
            checks = (replace(checks[0]), *checks[1:])
        return replace(result, contract_results=(replace(contract, check_results=checks),))

    monkeypatch.setattr(CheckEngine, "run", altered)
    monkeypatch.setattr(_EvidenceHandoff, "seal", observe_seal)
    outcome = RunService(start_path=project)._execute_invocation(
        evidence_policy=_parse_evidence_policy({"failure-details": "optional"})
    )
    assert len(owners) == 1
    assert outcome.evidence is not None and outcome.evidence.records == ()
    assert outcome.scope_facts.complete is (mutation == "cloned_result")
    if mutation != "cloned_result":
        assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
    else:
        assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE
    assert owners[0]._records == {} and owners[0]._checks == {}
    with pytest.raises(_InvalidFailureEvidenceError):
        seal(owners[0], outcome.run_result, complete=True)
    assert not (project / "target" / "evidence").exists()


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.regression_capture("local-evidence-report-structure")
def test_passing_and_blocked_checks_do_not_consume_evidence(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    duckdb = _duckdb_module()
    with duckdb.connect(str(project / "warehouse.duckdb")) as conn:
        conn.execute("delete from qa.source_customers where customer_id is null")
    keys = ("customer_id", "month")
    duplicate = _key_safety_payload_for("duplicate_source_keys", keys=keys)
    blocked = _compiled_check_payload(
        check_id="blocked", name="blocked", operations=row_count_plan()
    )
    blocked["prerequisites"] = [duplicate["id"]]
    write_compiled_checks(
        project,
        checks=[
            _compiled_check_payload(operations=row_count_plan()),
            _key_safety_payload_for("null_source_keys", keys=keys),
            duplicate,
            blocked,
            _key_safety_payload_for("null_target_keys", keys=keys),
        ],
    )
    service = RunService(start_path=project)
    baseline = service._execute_invocation()
    assert baseline.run_result is not None
    observed: list[str] = []
    acquire = binding._OwnedDuckDbSession._read_bound_key_evidence

    def observe(session: binding._OwnedDuckDbSession, *args: Any, **kwargs: Any) -> Any:
        observed.append(args[1].operation)
        return acquire(session, *args, **kwargs)

    monkeypatch.setattr(binding._OwnedDuckDbSession, "_read_bound_key_evidence", observe)
    config = project / "recon_project.yml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + "evidence: {report: optional, failure-details: optional, limits: {rows-per-run: 1}}\n",
        encoding="utf-8",
    )
    outcome = service._execute_invocation(publication_required=True)
    assert outcome.run_result is not None and outcome.evidence is not None
    assert outcome.run_result.contract_results == baseline.run_result.contract_results
    checks = outcome.run_result.contract_results[0].check_results
    assert tuple(check.status for check in checks) == (
        CheckStatus.PASS,
        CheckStatus.PASS,
        CheckStatus.FAIL,
        CheckStatus.BLOCKED,
        CheckStatus.FAIL,
    )
    assert outcome.scope_facts.complete is True
    assert tuple(_project_comparison_facts(outcome)) == (1, 2, 3, 5)
    assert checks[3]._comparison_facts is None
    scope = _prepare_structural_scope(outcome)
    view = _prepare_report_view(
        outcome,
        scope,
        {
            1: _ReportDetail("skipped", "not_applicable", 0, "not_failed"),
            2: _ReportDetail("skipped", "not_applicable", 0, "not_failed"),
            3: _ReportDetail("unavailable", "unknown", None, "acquisition_unavailable"),
            4: _ReportDetail("skipped", "not_applicable", 0, "not_executed"),
            5: _ReportDetail("unavailable", "unknown", None, "budget_limited"),
        },
    )
    assert view.attention_refs == (3, 4, 5)
    assert view.contracts[0].checks[3].blockers == (3,)
    assert view.contracts[0].checks[3].comparison == (
        "Comparison not executed; effective policy not applied.",
    )
    html = b"".join(_report_fragments(view)).decode("utf-8")
    assert "BLOCKED" in html
    assert 'href="#check-3">Check 3</a>' in html
    assert "Comparison not executed; effective policy not applied." in html
    assert "private-canary" not in html
    assert outcome.execution_facts.attempted_check_count == 4
    assert observed == ["duplicate_source_keys"]
    records = outcome.evidence.records
    assert tuple(record.check_ref for record in records) == (3, 5)
    assert len(records[0].detail.units) == 1
    assert records[1].detail.units == () and records[1].encoded_bytes == 0
    assert outcome.service_result.exit_category == baseline.service_result.exit_category

    # Extend the existing private proof through the actual public finalizer.
    # Mixed requiredness must not treat a blocked check as missing evidence.
    original_database = (project / "warehouse.duckdb").read_bytes()
    initial_config = config.read_text(encoding="utf-8").split("evidence: {", 1)[0]
    for report_policy, detail_policy in (("required", "optional"), ("optional", "required")):
        config.write_text(
            initial_config
            + f"evidence: {{report: {report_policy}, failure-details: {detail_policy}, "
            + "limits: {rows-per-run: 1}}\n",
            encoding="utf-8",
        )
        observed.clear()
        result = service.execute()
        expected = (
            ExitCategory.RUNTIME_ERROR
            if detail_policy == "required"
            else ExitCategory.CHECK_FAILURE
        )
        assert result.exit_category is expected
        assert observed == ["duplicate_source_keys"]
        snapshot = json.loads((project / "target" / "run_results.json").read_bytes())
        assert snapshot["artifact_version"] == 2
        assert snapshot["invocation"]["exit_code"] == 1
        assert snapshot["command"]["exit_code"] == (3 if detail_policy == "required" else 1)
        actual = snapshot["contract_results"][0]["check_results"]
        assert [check["status"] for check in actual] == ["pass", "pass", "fail", "blocked", "fail"]
        assert [check["executed"] for check in actual] == [True, True, True, False, True]
        assert actual[3]["blocked_by_refs"] == [3]
        assert actual[3]["evidence"] == {
            "status": "skipped",
            "coverage": "not_applicable",
            "exported_records": 0,
            "omissions": [],
            "reason_code": "not_executed",
            "artifact_ref": None,
        }
        assert actual[3]["artifact_refs"] == []
        assert snapshot["execution"]["attempted_check_count"] == 4
        evidence = snapshot["evidence"]
        assert evidence["report_policy"] == report_policy
        assert evidence["failure_details_policy"] == detail_policy
        assert evidence["report_status"] == "written"
        assert evidence["detail_status_counts"] == {
            "disabled": 0,
            "skipped": 3,
            "unavailable": 1,
            "written": 1,
            "failed": 0,
        }
        run_id = snapshot["invocation_id"]
        csv_paths = sorted((project / "target" / "evidence" / run_id).glob("*.csv"))
        assert [path.name for path in csv_paths] == ["check-3.csv"]
        report = project / "reports" / "evidence" / run_id / "report.html"
        rendered = report.read_text(encoding="utf-8")
        assert "BLOCKED" in rendered
        assert 'href="#check-3">Check 3</a>' in rendered
        assert "private-canary" not in rendered
        assert "private-canary" not in json.dumps(snapshot)
        diagnostics = snapshot["command"]["diagnostics"]
        assert [diagnostic["code"] for diagnostic in diagnostics] == [
            "RC_EVIDENCE_DETAIL_UNAVAILABLE"
        ]
        assert diagnostics[0]["severity"] == ("error" if detail_policy == "required" else "warning")
        assert (project / "warehouse.duckdb").read_bytes() == original_database


@pytest.mark.parametrize("requirement", ("optional", "required"))
@pytest.mark.parametrize("fault", ("none", "malformed", "native_error"))
@pytest.mark.parametrize("report_enabled", (False, True, "failed-optional", "failed-required"))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.regression_capture("duckdb-private-typed-numeric-transport")
@pytest.mark.regression_capture("aggregate-core-result-privacy")
@pytest.mark.regression_capture("owned-evidence-evaluator-integration")
def test_private_evidence_actual_cli_and_committed_v1_privacy(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    requirement: str,
    fault: str,
    report_enabled: bool | str,
) -> None:
    """Preserve the historical privacy capture through actual public v2 publication."""
    caplog.set_level("DEBUG")
    duckdb = _duckdb_module()
    with duckdb.connect(str(project / "warehouse.duckdb")) as conn:
        conn.execute("update qa.source_customers set revenue=12345678901234567 where customer_id=3")
    before = (project / "warehouse.duckdb").read_bytes()
    report_fault = isinstance(report_enabled, str)
    report_written = report_enabled is True
    report_policy = (
        report_enabled.removeprefix("failed-")
        if isinstance(report_enabled, str)
        else requirement
        if report_enabled
        else "disabled"
    )
    policy = _parse_evidence_policy({"failure-details": requirement, "report": report_policy})
    service = RunService(start_path=project)
    baseline = service._execute_invocation()
    assert baseline.run_result is not None
    config = project / "recon_project.yml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + f"evidence: {{failure-details: {requirement}, report: {report_policy}}}\n",
        encoding="utf-8",
    )
    invoke = RunService._execute_invocation
    reader = binding._OwnedDuckDbSession._verified_reader
    fetch = binding._ControlledReadCursor.fetchmany
    selected: binding._OwnedDuckDbSession | None = None
    active = False
    driver_errors: list[str] = []
    invocations: list[_InvocationOutcome] = []

    class FaultNative:
        def __init__(self, native: Any, query: str) -> None:
            self.native = native
            self.query = query

        def __getattr__(self, name: str) -> Any:
            return getattr(self.native, name)

        def execute(self, query: str, *args: Any) -> Any:
            if query == self.query and fault == "native_error":
                try:
                    return self.native.execute("select error('private-native-error-canary')")
                except duckdb.Error as exc:
                    driver_errors.append(str(exc))
                    raise
            return self.native.execute(query, *args)

    def select_reader(
        session: binding._OwnedDuckDbSession,
        lease: binding._BindingLease,
        scope: binding._BindingScope,
        query: str,
        *,
        describe: bool = False,
    ) -> binding._VerifiedReadConnection:
        nonlocal selected, active
        active = (
            fault != "none"
            and scope.operation == "duplicate_source_keys"
            and query.startswith("select ")
            and "as failures(" in query
            and " as s0" in query
        )
        if active:
            assert selected is None
            selected = session
            session._connection = FaultNative(session._connection, query)
        return reader(session, lease, scope, query, describe=describe)

    def fetch_fault(cursor: binding._ControlledReadCursor, size: int) -> Any:
        nonlocal active
        rows = fetch(cursor, size)
        if active and fault == "malformed":
            active = False
            assert rows
            return [("private-malformed-canary",)]
        return rows

    def invoke_private(service: RunService, **kwargs: Any) -> _InvocationOutcome:
        assert kwargs["publication_required"] is True
        outcome = invoke(service, **kwargs)
        invocations.append(outcome)
        return outcome

    original_replace = os.replace
    report_attempts: list[str] = []

    def replace_file(stage, final):
        if final.name == "report.html" and report_fault:
            report_attempts.append(final.name)
            raise OSError("private-report-fault-canary")
        return original_replace(stage, final)

    monkeypatch.setattr(os, "replace", replace_file)
    monkeypatch.setattr(binding._OwnedDuckDbSession, "_verified_reader", select_reader)
    monkeypatch.setattr(binding._ControlledReadCursor, "fetchmany", fetch_fault)
    monkeypatch.setattr(RunService, "_execute_invocation", invoke_private)
    monkeypatch.chdir(project)
    cli = CliRunner().invoke(main, ["run"])
    assert len(invocations) == 1, cli.output
    assert report_attempts == (["report.html"] if report_fault else [])
    outcome = invocations[0]
    assert outcome.run_result is not None and outcome.evidence is not None
    assert outcome.evidence.policy == policy
    assert outcome.evidence_policy == policy
    assert outcome.scope_facts.complete is True
    records = {r.check_ref: r for r in outcome.evidence.records}
    checks = outcome.run_result.contract_results[0].check_results
    original = baseline.run_result.contract_results[0].check_results
    assert checks[:3] == original[:3] and checks[4:] == original[4:]
    assert records[8].detail.units
    # The sensitive fixtures actually reach the private sealed result.
    assert any(
        type(unit) is _KeyUnit and "private-canary" in unit.keys for unit in records[6].detail.units
    )
    assert any(
        type(unit) is _GroupUnit and unit.source == 12345678901234567
        for unit in records[9].detail.units
    )
    if fault == "native_error":
        assert len(driver_errors) == 1 and "private-native-error-canary" in driver_errors[0]
        assert checks[3].status is CheckStatus.ERROR and not checks[3].executed
        assert 4 not in records
        assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
        assert cli.exit_code == 3
        diagnostics = [
            d for d in outcome.service_result.diagnostics if d.code == "RC_ADAPTER_QUERY_FAILED"
        ]
        assert diagnostics and all(d.message and d.hint for d in diagnostics)
        assert "RC_ADAPTER_QUERY_FAILED" in cli.output
    else:
        assert checks == original
        required_failure = (fault == "malformed" and requirement == "required") or (
            report_fault and report_policy == "required"
        )
        assert cli.exit_code == (3 if required_failure else 1)
        assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE
        assert bool(records[4].detail.units) is (fault == "none")
        assert (records[4].encoded_bytes == 0) is (fault == "malformed")
        if fault == "malformed":
            assert records[4].detail.coverage is _EvidenceCoverage.UNKNOWN
    snapshot_path = project / "target" / "run_results.json"
    snapshot_text = snapshot_path.read_text(encoding="utf-8")
    snapshot = json.loads(snapshot_text)
    # Compare every original primary field with the historical v1 oracle.
    # Only the explicitly approved v2 fields differ.
    primary = _prepare_run_envelope(outcome, generated_at=snapshot["generated_at"])
    assert snapshot["artifact_version"] == 2
    assert set(snapshot) == set(primary) | {"evidence", "command"}
    for field, value in primary.items():
        if field not in ("artifact_version", "artifact_refs", "contract_results"):
            assert snapshot[field] == value, field
    assert snapshot["publication"]["status"] == "written"
    assert snapshot["invocation"]["exit_code"] == (3 if fault == "native_error" else 1)
    assert snapshot["command"]["exit_code"] == cli.exit_code
    diagnostics = snapshot["command"]["diagnostics"]
    expected_diagnostics = []
    if fault == "malformed":
        expected_diagnostics.append(
            {
                "code": "RC_EVIDENCE_DETAIL_UNAVAILABLE",
                "severity": "error" if requirement == "required" else "warning",
                "message": "Requested failure details could not be obtained.",
                "resource_type": "failure_details",
                "resource_name": "check-4",
                "path": None,
                "line": None,
                "column": None,
                "hint": "Inspect the check outcome and evidence limits locally.",
            }
        )
    if report_fault:
        expected_diagnostics.append(
            {
                "code": "RC_EVIDENCE_REPORT_PUBLICATION_FAILED",
                "severity": "error" if report_policy == "required" else "warning",
                "message": "Report publication failed.",
                "resource_type": "html_report",
                "resource_name": None,
                "path": None,
                "line": None,
                "column": None,
                "hint": "Inspect the configured report destination and available storage locally.",
            }
        )
    assert diagnostics == expected_diagnostics
    positions = []
    for diagnostic in expected_diagnostics:
        code = f"Code: {diagnostic['code']}"
        assert cli.output.count(code) == 1
        positions.append(cli.output.index(code))
        label = "Warning" if diagnostic["severity"] == "warning" else "Message"
        assert f"{label}: {diagnostic['message']}" in cli.output
        assert f"Hint: {diagnostic['hint']}" in cli.output
    assert positions == sorted(positions)
    if fault == "native_error" and report_fault:
        assert cli.output.index("Code: RC_ADAPTER_QUERY_FAILED") < positions[0]
    assert "run_results.json written" in cli.output
    run_id = snapshot["invocation_id"]
    expected_refs = [
        {
            "artifact_type": "run_results",
            "artifact_version": 2,
            "root": "target",
            "path": "run_results.json",
            "invocation_id": run_id,
            "check_ref": None,
        }
    ]
    evidence = snapshot["evidence"]
    assert evidence["failure_details_policy"] == requirement
    assert evidence["report_policy"] == report_policy
    assert evidence["report_status"] == (
        "failed" if report_fault else "written" if report_written else "disabled"
    )
    report_path = project / "reports" / "evidence" / run_id / "report.html"
    if report_written:
        expected_report = {
            "artifact_type": "html_report",
            "artifact_version": 1,
            "root": "report",
            "path": f"evidence/{run_id}/report.html",
            "invocation_id": run_id,
            "check_ref": None,
        }
        assert evidence["report_ref"] == expected_report
        expected_refs.append(expected_report)
        assert report_path.is_file()
    else:
        assert evidence["report_ref"] is None
        assert not report_path.exists()
        if not report_fault:
            assert not (project / "reports").exists()
    assert len(snapshot["contract_results"]) == len(primary["contract_results"]) == 1
    actual_contract = snapshot["contract_results"][0]
    original_contract = primary["contract_results"][0]
    assert {k: v for k, v in actual_contract.items() if k != "check_results"} == {
        k: v for k, v in original_contract.items() if k != "check_results"
    }
    csv_contents = {}
    for actual, original_check in zip(
        actual_contract["check_results"], original_contract["check_results"], strict=True
    ):
        assert {k: v for k, v in actual.items() if k not in ("artifact_refs", "evidence")} == {
            k: v for k, v in original_check.items() if k != "artifact_refs"
        }
        ref = actual["check_ref"]
        detail = actual["evidence"]
        if ref == 4 and fault != "none":
            assert detail["status"] == ("unavailable" if fault == "malformed" else "skipped")
            assert detail["artifact_ref"] is None
            assert actual["artifact_refs"] == []
            assert not (project / "target" / "evidence" / run_id / "check-4.csv").exists()
            continue
        assert detail["status"] == "written"
        expected_csv = {
            "artifact_type": "failure_details",
            "artifact_version": 1,
            "root": "target",
            "path": f"evidence/{run_id}/check-{ref}.csv",
            "invocation_id": run_id,
            "check_ref": ref,
        }
        assert actual["artifact_refs"] == [expected_csv]
        assert detail["artifact_ref"] == expected_csv
        expected_refs.append(expected_csv)
        csv_path = project / "target" / expected_csv["path"]
        raw = csv_path.read_bytes()
        assert len(raw) == records[ref].encoded_bytes
        csv_contents[ref] = raw.decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(csv_contents[ref], newline="")))
        assert len(rows) == detail["exported_records"] == len(records[ref].detail.units)
        assert all(row["invocation_id"] == run_id and row["check_ref"] == str(ref) for row in rows)
    assert snapshot["artifact_refs"] == expected_refs
    assert set(csv_contents) == (set(range(1, 10)) if fault == "none" else set(range(1, 10)) - {4})
    assert "private-canary" in csv_contents[6]
    assert "12345678901234567" in csv_contents[9]
    for content in csv_contents.values():
        assert "private-native-error-canary" not in content
        assert "private-malformed-canary" not in content
        assert "private-report-fault-canary" not in content
        assert str(project) not in content
        assert "qa.source_customers" not in content and "qa.target_customers" not in content
    assert not list((project / "target").rglob("*.tmp"))
    assert not list((project / "reports").rglob("*.tmp"))
    surfaces = (
        cli.output,
        snapshot_text,
        json.dumps(outcome.service_result.to_dict()),
        repr(outcome),
        repr(outcome.evidence),
        repr(outcome.evidence.records),
        caplog.text,
    )
    if report_written:
        html = report_path.read_text(encoding="utf-8")
        assert "Full admitted scope compared." in html
        assert ".csv" in html
        if fault == "native_error":
            assert "RC_ADAPTER_QUERY_FAILED" in html
        surfaces += (html,)
    for surface in surfaces:
        for canary in (
            "private-canary",
            "private-native-error-canary",
            "private-malformed-canary",
            "private-report-fault-canary",
            "12345678901234567",
            "qa.source_customers",
            "qa.target_customers",
            str(project),
        ):
            assert canary not in surface
    assert (project / "warehouse.duckdb").read_bytes() == before


@pytest.mark.parametrize("collaborator", ("engine", "check_loader", "contract_loader", "registry"))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_untrusted_collaborator_never_receives_evidence_owner(
    project: Path, monkeypatch: pytest.MonkeyPatch, collaborator: str
) -> None:
    """A delegating custom collaborator cannot gain trusted acquisition authority."""
    constructed: list[object] = []
    begin = _EvidenceHandoff.__init__

    def track(owner: _EvidenceHandoff, *args: Any, **kwargs: Any) -> None:
        constructed.append(owner)
        begin(owner, *args, **kwargs)

    class DelegatingEngine(CheckEngine):
        pass

    class DelegatingCheckLoader(CompiledCheckLoader):
        pass

    class DelegatingContractLoader(CompiledContractLoader):
        pass

    registry = AdapterRegistry()
    registry.register("duckdb", DuckDbAdapter)
    kwargs = {
        "engine": {"engine": DelegatingEngine()},
        "check_loader": {"loader": DelegatingCheckLoader()},
        "contract_loader": {"contract_loader": DelegatingContractLoader()},
        "registry": {"adapter_registry": registry},
    }[collaborator]
    monkeypatch.setattr(_EvidenceHandoff, "__init__", track)
    service = RunService(start_path=project, **kwargs)
    baseline = service._execute_invocation()
    outcome = service._execute_invocation(
        evidence_policy=_parse_evidence_policy({"failure-details": "required"})
    )
    assert not constructed
    assert outcome.evidence is None and baseline.evidence is None
    assert outcome.service_result.exit_category == baseline.service_result.exit_category
    assert outcome.execution_facts == baseline.execution_facts
    assert outcome.scope_facts == baseline.scope_facts
    assert outcome.run_result is not None and baseline.run_result is not None
    assert outcome.run_result.contract_results == baseline.run_result.contract_results
    assert "private-canary" not in json.dumps(
        _prepare_run_envelope(outcome, generated_at=outcome.finished_at)
    )
    assert not (project / "target" / "evidence").exists()


@pytest.mark.parametrize("requirement", ("optional", "required"))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_missing_grouped_candidate_preserves_primary_and_discards_detail(
    project: Path, monkeypatch: pytest.MonkeyPatch, requirement: str
) -> None:
    # Independent real mixed-sign groups supplement the existing structural
    # mismatch fixture. Preserve the primary comparison and all other checks.
    database = project / "warehouse.duckdb"
    with _duckdb_module().connect(str(database)) as conn:
        conn.execute(
            "insert into qa.source_customers values "
            "(11,'signed',0),(12,'signed',2),(13,'signed',12),(14,'signed',20)"
        )
        conn.execute(
            "insert into qa.target_customers values "
            "(11,'signed',10),(12,'signed',10),(13,'signed',4),(14,'signed',10)"
        )
    before = database.read_bytes()
    service = RunService(start_path=project)
    policy = _parse_evidence_policy({"failure-details": requirement})
    baseline = service._execute_invocation(evidence_policy=policy)
    assert baseline.run_result is not None and baseline.evidence is not None
    assert baseline.evidence.records[-1].check_ref == 9
    assert len(baseline.evidence.records[-1].detail.units) >= 4
    reader = binding._OwnedDuckDbSession._verified_reader
    fetch = binding._ControlledReadCursor.fetchmany
    settle = _CheckEvidenceBudget.settle_transport
    active = False
    discarded = 0
    charged: list[tuple[int, int | None]] = []

    def trace(
        session: binding._OwnedDuckDbSession,
        lease: binding._BindingLease,
        scope: binding._BindingScope,
        query: str,
        *,
        describe: bool = False,
    ) -> binding._VerifiedReadConnection:
        nonlocal active
        active = (
            scope.operation == "grouped_aggregate_diff"
            and query.startswith("with source_aggregate")
            and "classified as materialized" in query
        )
        return reader(session, lease, scope, query, describe=describe)

    def read(cursor: binding._ControlledReadCursor, size: int) -> Any:
        nonlocal discarded
        rows = fetch(cursor, size)
        if active:
            filtered = [row for row in rows if row[0] != 4 or row[14] != -8]
            discarded += len(rows) - len(filtered)
            return filtered
        return rows

    def record(
        allocation: _CheckEvidenceBudget, ticket: _TransportReservation, consumed: int | None
    ) -> None:
        if active:
            charged.append((ticket.maximum, consumed))
        settle(allocation, ticket, consumed)

    monkeypatch.setattr(binding._OwnedDuckDbSession, "_verified_reader", trace)
    monkeypatch.setattr(binding._ControlledReadCursor, "fetchmany", read)
    monkeypatch.setattr(_CheckEvidenceBudget, "settle_transport", record)
    outcome = service._execute_invocation(evidence_policy=policy)
    assert discarded == 1 and len(charged) == 1 and charged[0][1] is None
    assert outcome.run_result is not None and outcome.evidence is not None
    assert outcome.run_result.contract_results == baseline.run_result.contract_results
    assert outcome.execution_facts == baseline.execution_facts
    assert outcome.scope_facts.complete is True
    assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE
    records = outcome.evidence.records
    assert tuple(record.check_ref for record in records) == tuple(range(1, 10))
    assert all(record.detail.units for record in records[:-1])
    assert records[-1].detail.units == () and records[-1].encoded_bytes == 0
    assert records[-1].detail.coverage is _EvidenceCoverage.UNKNOWN
    assert (project / "warehouse.duckdb").read_bytes() == before
    assert not (project / "target" / "evidence").exists()


@pytest.mark.parametrize(
    ("settings", "details"),
    [
        ("", False),
        ("evidence: {report: optional}\n", False),
        ("evidence: {failure-details: optional}\n", True),
        ("evidence: {report: required, failure-details: required}\n", True),
        ("evidence: {mode: terminal_only}\n", False),
    ],
)
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_configured_native_evidence_modes(
    project: Path, monkeypatch: pytest.MonkeyPatch, settings: str, details: bool
) -> None:
    reads: list[str] = []
    reader = binding._OwnedDuckDbSession._verified_reader

    def observe(
        session: binding._OwnedDuckDbSession,
        lease: binding._BindingLease,
        scope: binding._BindingScope,
        query: str,
        *,
        describe: bool = False,
    ) -> binding._VerifiedReadConnection:
        reads.append(scope.operation)
        return reader(session, lease, scope, query, describe=describe)

    monkeypatch.setattr(binding._OwnedDuckDbSession, "_verified_reader", observe)
    service = RunService(start_path=project)
    baseline = service._execute_invocation()
    assert baseline.run_result is not None and reads
    expected_reads = tuple(reads)
    reads.clear()
    config = project / "recon_project.yml"
    config.write_text(config.read_text(encoding="utf-8") + settings, encoding="utf-8")
    before = (project / "warehouse.duckdb").read_bytes()
    outcome = service._execute_invocation(publication_required=True)
    assert outcome.run_result is not None
    assert outcome.run_result.contract_results == baseline.run_result.contract_results
    assert outcome.execution_facts.attempted_check_count == 9
    assert outcome.evidence_policy is not None
    if details:
        assert outcome.evidence is not None
        assert outcome.evidence.policy == outcome.evidence_policy
        assert len(outcome.evidence.records) == 9
        assert all(record.detail.units for record in outcome.evidence.records)
    else:
        assert outcome.evidence is None
        assert tuple(reads) == expected_reads
    assert (project / "warehouse.duckdb").read_bytes() == before
    assert not (project / "reports").exists()
    assert not (project / "target" / "evidence").exists()


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ("", False),
        ("evidence: {report: optional}\n", True),
        ("evidence: {report: required, failure-details: optional}\n", True),
        ("evidence: {mode: terminal_only}\n", False),
    ],
)
@pytest.mark.regression_capture("run-result-projection-privacy")
def test_report_uses_confirmed_execution_metadata(
    project: Path, monkeypatch: pytest.MonkeyPatch, settings: str, expected: bool
) -> None:
    reads: list[str] = []
    reader = binding._OwnedDuckDbSession._verified_reader

    def observe(
        session: binding._OwnedDuckDbSession,
        lease: binding._BindingLease,
        scope: binding._BindingScope,
        query: str,
        *,
        describe: bool = False,
    ) -> binding._VerifiedReadConnection:
        reads.append(scope.operation)
        return reader(session, lease, scope, query, describe=describe)

    monkeypatch.setattr(binding._OwnedDuckDbSession, "_verified_reader", observe)
    service = RunService(start_path=project)
    baseline = service._execute_invocation()
    assert baseline.run_result is not None
    baseline_reads = tuple(reads)
    reads.clear()
    config = project / "recon_project.yml"
    config.write_text(config.read_text(encoding="utf-8") + settings, encoding="utf-8")
    before = (project / "warehouse.duckdb").read_bytes()
    outcome = service._execute_invocation(publication_required=True)
    assert outcome.scope_facts.complete is True and outcome.run_result is not None
    checks = outcome.run_result.contract_results[0].check_results
    assert checks == baseline.run_result.contract_results[0].check_results
    assert all(check.status is CheckStatus.FAIL for check in checks)
    if "failure-details" not in settings:
        assert outcome.evidence is None
        assert tuple(reads) == baseline_reads
    facts = _project_comparison_facts(outcome)
    if not expected:
        assert facts == {}
    else:
        assert tuple(facts) == tuple(range(1, 10))
        for ordinal, check in enumerate(checks, 1):
            fact = facts[ordinal]
            assert fact.family == check.check_type
            assert fact.identity_kind == ("grain" if 2 <= ordinal <= 7 else "none")
            assert fact.full_admitted_scope is True
            assert fact.sampling_applied is False
            assert fact.window_applied is False
            assert fact.normalization_applied is False
            assert fact.grouping_applied is (ordinal == 9)
            assert check._comparison_facts is fact
            assert replace(check)._comparison_facts is None
            assert "_comparison_facts" not in check.to_dict()
        assert facts[1].tolerance_mode == "exact"
        assert all(facts[i].tolerance_mode is None for i in range(2, 8))
        assert facts[8].tolerance_mode == facts[9].tolerance_mode == "absolute_default"
        assert facts[8].numeric_tolerance_evaluated is True
        assert facts[9].numeric_tolerance_evaluated is True
        assert "private-canary" not in repr(facts)
        assert "customer_id" not in repr(facts)
    assert (project / "warehouse.duckdb").read_bytes() == before
    snapshot = _prepare_run_envelope(outcome, generated_at=outcome.finished_at)
    assert "_comparison_facts" not in json.dumps(snapshot)
    assert "absolute_default" not in json.dumps(snapshot)


@pytest.mark.parametrize("null_only", (False, True))
@pytest.mark.regression_capture("run-result-projection-privacy")
def test_report_attests_explicit_tolerance_and_actual_numeric_branch(
    project: Path, null_only: bool
) -> None:
    scalar = _aggregate_check_payload(grouped=False)
    grouped = _aggregate_check_payload(grouped=True)
    for check in (scalar, grouped):
        check["tolerance"] = {"type": "absolute", "value": 0}
    write_compiled_checks(project, checks=[scalar, grouped])
    if null_only:
        with _duckdb_module().connect(str(project / "warehouse.duckdb")) as conn:
            for side in ("source", "target"):
                conn.execute(f"update qa.{side}_customers set revenue=null")
    config = project / "recon_project.yml"
    config.write_text(
        config.read_text(encoding="utf-8") + "evidence: {report: optional}\n",
        encoding="utf-8",
    )
    outcome = RunService(start_path=project)._execute_invocation(publication_required=True)
    assert outcome.scope_facts.complete is True
    facts = _project_comparison_facts(outcome)
    assert tuple(facts) == (1, 2)
    for fact in facts.values():
        assert fact.tolerance_mode == "absolute_explicit"
        assert fact.numeric_tolerance_evaluated is (not null_only)
    view = _prepare_report_view(
        outcome,
        _prepare_structural_scope(outcome),
        {ref: _ReportDetail("disabled", "not_applicable", 0) for ref in (1, 2)},
    )
    html = b"".join(_report_fragments(view)).decode("utf-8")
    assert html.count("Resolved explicit absolute tolerance.") == 2
    expected = (
        "Numeric tolerance not evaluated on this branch."
        if null_only
        else "Numeric tolerance evaluated."
    )
    assert html.count(expected) == 2


@pytest.mark.parametrize(
    "mutation", ("clone", "copied_proof", "replaced_proof", "foreign_run", "custom_engine")
)
@pytest.mark.regression_capture("run-result-projection-privacy")
def test_report_rejects_unconfirmed_comparison_facts(
    project: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    config = project / "recon_project.yml"
    config.write_text(
        config.read_text(encoding="utf-8") + "evidence: {report: optional}\n",
        encoding="utf-8",
    )
    run = CheckEngine.run

    def altered(engine: CheckEngine, *args: Any, **kwargs: Any) -> RunResult:
        result = run(engine, *args, **kwargs)
        if mutation == "foreign_run":
            return replace(result, run_id="run-" + "f" * 32)
        contract = result.contract_results[0]
        checks = contract.check_results
        first = checks[0]
        proof = first._comparison_facts
        assert proof is not None
        if mutation == "replaced_proof":
            # Simulate a corrupted private carrier, not a hostile-process security boundary.
            object.__setattr__(
                first, "_comparison_facts", replace(proof, null_rule="private-canary")
            )
            return result
        clone = replace(first)
        if mutation == "copied_proof":
            object.__setattr__(clone, "_comparison_facts", proof)
        return replace(
            result,
            contract_results=(replace(contract, check_results=(clone, *checks[1:])),),
        )

    class DelegatingEngine(CheckEngine):
        pass

    if mutation != "custom_engine":
        monkeypatch.setattr(CheckEngine, "run", altered)
    service = RunService(
        start_path=project, engine=DelegatingEngine() if mutation == "custom_engine" else None
    )
    outcome = service._execute_invocation(publication_required=True)
    facts = _project_comparison_facts(outcome)
    if mutation in ("clone", "copied_proof", "replaced_proof"):
        assert outcome.scope_facts.complete is True
        assert tuple(facts) == tuple(range(2, 10))
    else:
        assert facts == {}
    scope = _prepare_structural_scope(outcome)
    details = {
        record["check_ref"]: _ReportDetail("disabled", "not_applicable", 0)
        for contract in scope["contract_results"] or ()
        for record in contract["check_results"]
    }
    view = _prepare_report_view(outcome, scope, details)
    html = b"".join(_report_fragments(view)).decode("utf-8")
    assert "private-canary" not in html
    assert html.count("Full admitted scope compared.") == len(facts)
    if view.contracts:
        assert "Comparison facts not confirmed; effective policy unknown." in html
    else:
        assert "Check records unavailable." in html


@pytest.mark.regression_capture("local-evidence-report-structure")
@pytest.mark.regression_capture("run-result-projection-privacy")
def test_attention_and_check_details_share_owner_facts(project: Path) -> None:
    config = project / "recon_project.yml"
    config.write_text(
        config.read_text(encoding="utf-8") + "evidence: {report: optional}\n",
        encoding="utf-8",
    )
    before = (project / "warehouse.duckdb").read_bytes()
    outcome = RunService(start_path=project)._execute_invocation(publication_required=True)
    scope = _prepare_structural_scope(outcome)
    view = _prepare_report_view(
        outcome,
        scope,
        {ref: _ReportDetail("disabled", "not_applicable", 0) for ref in range(1, 10)},
    )
    assert view.attention_refs == tuple(range(1, 10))
    expected = {
        "row_count_diff": "Row counts differ.",
        "null_source_keys": "Source contains null grain identity components.",
        "null_target_keys": "Target contains null grain identity components.",
        "duplicate_source_keys": "Source contains duplicate non-null grain identities.",
        "duplicate_target_keys": "Target contains duplicate non-null grain identities.",
        "missing_keys": "Non-null source identities are missing from the target.",
        "extra_keys": "Non-null target identities are missing from the source.",
        "sum_diff": "Scalar SUM comparison found a mismatch.",
        "grouped_aggregate_diff": "Grouped SUM comparison found a mismatch.",
    }
    html = b"".join(_report_fragments(view)).decode("utf-8")
    for check in view.contracts[0].checks:
        assert check.family is not None
        explanation = expected[check.family]
        assert check.explanation == explanation
        assert html.count(explanation) == 3
        assert "Full admitted scope compared." in check.comparison
        assert "No sampling applied." in check.comparison
        assert "No incremental window applied." in check.comparison
        assert "No normalization applied." in check.comparison
    assert html.count("Identity: verified grain; CDC not applied.") == 6
    assert html.count("Identity: no row identity; CDC not applied.") == 3
    assert html.count("Default zero absolute tolerance.") == 2
    assert html.count("Numeric tolerance evaluated.") == 2
    assert "Exact comparison; no tolerance applied." in html
    assert "private-canary" not in html
    assert "customer_id" not in html
    assert "qa.source_customers" not in html
    assert "qa.target_customers" not in html
    assert str(project) not in html
    assert str(project / "warehouse.duckdb") not in html
    assert outcome.evidence is None
    assert (project / "warehouse.duckdb").read_bytes() == before


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
@pytest.mark.parametrize("ordinal", range(2, 8))
@pytest.mark.parametrize("contradictory", (False, True))
def test_handoff_key_evidence_agrees_with_authoritative_count(
    project: Path, ordinal: int, contradictory: bool
) -> None:
    policy = _parse_evidence_policy({"failure-details": "optional"})
    outcome = RunService(start_path=project)._execute_invocation(evidence_policy=policy)
    assert outcome.run_result is not None and outcome.evidence is not None
    loaded = CompiledCheckLoader().load(project / "target")
    assert loaded.succeeded
    check = loaded.artifacts[0].checks[ordinal - 1]
    primary = outcome.run_result.contract_results[0].check_results[ordinal - 1]
    original = next(record for record in outcome.evidence.records if record.check_ref == ordinal)
    assert type(primary.failure_count) is int and primary.failure_count > 0
    assert original.detail.total_units == primary.failure_count
    assert original.detail.units
    detail = original.detail
    if contradictory:
        detail = replace(
            detail, total_units=primary.failure_count + 1, coverage=_EvidenceCoverage.TRUNCATED
        )
    owner = _EvidenceHandoff(outcome.run_id, policy, loaded.artifacts)
    capture = owner.begin(check)
    capture.record(check, detail)
    owner.confirm(check, primary)
    owner.finish(check, capture, primary)
    sealed = owner.seal(outcome.run_result, complete=True)
    assert len(sealed.records) == 1
    record = sealed.records[0]
    if contradictory:
        assert record.reason is _RetentionReason.INVALID_DETAIL
        assert record.detail.units == ()
        assert record.encoded_bytes == 0
    else:
        assert record == original
    assert primary.failure_count == original.detail.total_units
