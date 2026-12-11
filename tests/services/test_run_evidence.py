"""Live public evidence publication over actual native comparison results."""

import csv
import json
import os
from copy import deepcopy
from pathlib import Path

import pytest
from click.testing import CliRunner

import recon_core.services._run_publication as publication

from recon_core.adapters.duckdb import _bound_execution as binding
from recon_core.cli.main import main
from recon_core.services import RunService
from recon_core.services._run_lifecycle import _InvocationOutcome, _RunInvocation
from recon_core.services._run_result_projection import _prepare_run_envelope
from recon_core.services.results import ExitCategory
from tests.services._run_service_fixtures import (
    _aggregate_check_payload,
    _duckdb_module,
    _key_safety_payload_for,
    _write_duckdb_key_safety_tables,
    write_compiled_checks,
    write_duckdb_key_safety_run_inputs,
    write_duckdb_row_count_run_inputs,
    write_project,
)

_FAMILIES = (
    "row_count_diff",
    "null_source_keys",
    "null_target_keys",
    "duplicate_source_keys",
    "duplicate_target_keys",
    "missing_keys",
    "extra_keys",
    "sum_diff",
    "grouped_aggregate_diff",
)

# Literal fixture-derived CSV values, independent of the production encoder.
_SUMMARY_FIELDS = ("source", "target", "difference")
_FAILURE_FIELDS = {
    "row_count_diff": dict(zip(_SUMMARY_FIELDS, ("int:2", "int:1", "int:1"), strict=True)),
    "null_source_keys": {"key_1": "null:"},
    "null_target_keys": {"key_1": "null:"},
    "duplicate_source_keys": {"key_1": "int:1", "occurrences": "int:2"},
    "duplicate_target_keys": {"key_1": "int:1", "occurrences": "int:2"},
    "missing_keys": {"key_1": "int:2"},
    "extra_keys": {"key_1": "int:2"},
    "sum_diff": dict(zip(_SUMMARY_FIELDS, ("int:7", "int:3", "int:4"), strict=True)),
    "grouped_aggregate_diff": {
        "key_1": "int:1",
        "key_2": 'text:"month"',
        "category": "outside_tolerance",
        "source": "int:7",
        "target": "int:3",
        "difference": "int:4",
    },
}


def _native_rows(family, failing):
    source = ((1, "a"),)
    target = source
    if not failing:
        return source, target
    if family in ("row_count_diff", "missing_keys"):
        source += ((2, "b"),)
    elif family == "extra_keys":
        target += ((2, "b"),)
    elif family == "null_source_keys":
        source += ((None, "b"),)
    elif family == "null_target_keys":
        target += ((None, "b"),)
    elif family == "duplicate_source_keys":
        source += ((1, "b"),)
    elif family == "duplicate_target_keys":
        target += ((1, "b"),)
    return source, target


def _native_project(root, family, failing):
    database = root / "warehouse.duckdb"
    if family in ("sum_diff", "grouped_aggregate_diff"):
        columns = ("customer_id integer", "month varchar", "revenue bigint")
        source = ((1, "month", 7),)
        target = ((1, "month", 3 if failing else 7),)
        _write_duckdb_key_safety_tables(
            _duckdb_module(),
            database,
            source_rows=source,
            target_rows=target,
            source_column_definitions=columns,
            target_column_definitions=columns,
        )
        write_duckdb_key_safety_run_inputs(
            root,
            database,
            checks=[_aggregate_check_payload(grouped=family == "grouped_aggregate_diff")],
        )
        return database
    source, target = _native_rows(family, failing)
    _write_duckdb_key_safety_tables(
        _duckdb_module(), database, source_rows=source, target_rows=target
    )
    if family == "row_count_diff":
        write_duckdb_row_count_run_inputs(root, database)
    else:
        write_duckdb_key_safety_run_inputs(root, database, checks=[_key_safety_payload_for(family)])
    return database


def _read_snapshot(root):
    return json.loads((root / "target" / "run_results.json").read_bytes())


def _single_check(snapshot):
    contracts = snapshot["contract_results"]
    assert len(contracts) == 1
    checks = contracts[0]["check_results"]
    assert len(checks) == 1
    return checks[0]


def _stable_execution(execution, expected_calls):
    # Compare every stable execution fact, including admission and release.
    # Automatic memory and spill targets use fresh host capacity observations.
    # Require each assignment and readback to agree in its own invocation,
    # while retaining every other stable control and execution fact.
    stable = deepcopy(execution)
    for setting, minimum in (("memory", 1), ("spill", 0)):
        control = stable["native_controls"][setting]
        adjusted = control.pop("adjusted")
        assigned = control.pop("assignment")
        assert type(adjusted) is int and adjusted >= minimum
        assert type(assigned) is int and assigned == adjusted
        lower = control.pop("reported_lower")
        upper = control.pop("reported_upper")
        assert type(lower) is int and type(upper) is int
        assert 0 <= lower <= assigned <= upper
    # M9.1 bounded acquisition uses the existing key-safety reader; row-count
    # summary evidence reuses comparison values without another native query.
    assert stable.pop("native_execute_attempts") == expected_calls
    assert stable.pop("native_fetch_attempts") == expected_calls
    return stable


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("family", _FAMILIES)
@pytest.mark.parametrize("failing", (False, True), ids=("pass", "fail"))
@pytest.mark.parametrize(
    ("mode", "requirement"),
    (
        pytest.param("disabled", "required", id="disabled"),
        pytest.param("report", "required", id="report"),
        pytest.param("details", "required", id="details"),
        pytest.param("both", "required", id="both"),
        pytest.param("report", "optional", id="report-optional"),
        pytest.param("details", "optional", id="details-optional"),
        pytest.param("both", "optional", id="both-optional"),
    ),
)
def test_real_native_evidence_preserves_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, family, failing, mode, requirement
):
    root = tmp_path.resolve()
    database = _native_project(root, family, failing)
    original_database = database.read_bytes()
    configuration = root / "recon_project.yml"
    original_config = configuration.read_text(encoding="utf-8")
    service = RunService(start_path=root)
    expected = ExitCategory.CHECK_FAILURE if failing else ExitCategory.SUCCESS

    invoke = RunService._execute_invocation
    finish = _RunInvocation.finish
    open_session = binding._OwnedDuckDbSession.open
    execute = binding._VerifiedReadConnection.execute
    fetchmany = binding._ControlledReadCursor.fetchmany
    fetchall = binding._ControlledReadCursor.fetchall
    outcomes: list[_InvocationOutcome] = []
    sealed: list[int] = []
    native_calls: list[tuple[int, str]] = []
    late_calls: list[tuple[int, str]] = []
    invocation_number = 0
    finalizing = True

    def observe_invocation(service, **kwargs):
        nonlocal invocation_number, finalizing
        assert finalizing
        invocation_number += 1
        finalizing = False
        outcome = invoke(service, **kwargs)
        outcomes.append(outcome)
        return outcome

    def observe_finish(invocation, **kwargs):
        nonlocal finalizing
        finalizing = True
        sealed.append(invocation_number)
        return finish(invocation, **kwargs)

    def record(kind):
        event = (invocation_number, kind)
        native_calls.append(event)
        if finalizing:
            late_calls.append(event)

    def observe_open(session):
        record("open")
        return open_session(session)

    def observe_execute(connection, query, *args):
        record("execute")
        return execute(connection, query, *args)

    def observe_fetchmany(cursor, size):
        record("fetch")
        return fetchmany(cursor, size)

    def observe_fetchall(cursor):
        record("fetch")
        return fetchall(cursor)

    # Invocation finalization and bound native reads exist even when optional
    # timeout/cancellation control is absent. Observe before the evidence seal.
    monkeypatch.setattr(RunService, "_execute_invocation", observe_invocation)
    monkeypatch.setattr(_RunInvocation, "finish", observe_finish)
    monkeypatch.setattr(binding._OwnedDuckDbSession, "open", observe_open)
    monkeypatch.setattr(binding._VerifiedReadConnection, "execute", observe_execute)
    monkeypatch.setattr(binding._ControlledReadCursor, "fetchmany", observe_fetchmany)
    monkeypatch.setattr(binding._ControlledReadCursor, "fetchall", observe_fetchall)

    baseline_result = service.execute()
    assert baseline_result.exit_category is expected, baseline_result
    baseline = _read_snapshot(root)
    baseline_check = _single_check(baseline)
    assert baseline_check["executed"]
    assert baseline_check["status"] == ("fail" if failing else "pass")
    assert not (root / "reports").exists()
    assert not (root / "target" / "evidence").exists()

    report = mode in ("report", "both")
    details = mode in ("details", "both")
    configuration.write_text(
        original_config
        + "evidence: {report: "
        + (requirement if report else "disabled")
        + ", failure-details: "
        + (requirement if details else "disabled")
        + "}\n",
        encoding="utf-8",
    )
    result = service.execute()
    assert result.exit_category is expected, result
    assert len(outcomes) == 2 and sealed == [1, 2]
    assert set(native_calls) == {
        (number, kind) for number in (1, 2) for kind in ("open", "execute", "fetch")
    }
    assert not late_calls
    baseline_run, actual_run = (outcome.run_result for outcome in outcomes)
    assert baseline_run is not None and actual_run is not None
    original = baseline_run.contract_results[0].check_results[0]
    observed = actual_run.contract_results[0].check_results[0]
    assert observed == original
    assert observed._comparison_facts is not None
    assert observed._comparison_facts == original._comparison_facts
    if family not in ("row_count_diff", "sum_diff", "grouped_aggregate_diff"):
        assert observed.failure_count == int(failing)

    snapshot = _read_snapshot(root)
    assert snapshot["artifact_version"] == 2
    assert snapshot["invocation"]["exit_code"] == (1 if failing else 0)
    assert snapshot["command"]["exit_code"] == (1 if failing else 0)
    assert snapshot["scope"] == baseline["scope"]
    assert snapshot["summary"] == baseline["summary"]
    assert snapshot["reconciliation_status"] == baseline["reconciliation_status"]
    assert (
        snapshot["execution"]["attempted_check_count"]
        == baseline["execution"]["attempted_check_count"]
    )
    check = _single_check(snapshot)
    for field, value in baseline_check.items():
        if field not in ("evidence", "artifact_refs", "execution"):
            assert check[field] == value, field
    if family in ("sum_diff", "grouped_aggregate_diff"):
        # Scalar: input-type guard, domain guard, final comparison.
        # Grouped also has a group-key type guard.
        baseline_calls = 3 if family == "sum_diff" else 4
        # Grouped M9.1 fusion adds bounded type metadata and projection
        # description reads, not a second comparison or post-seal query.
        expected_calls = 6 if details and family == "grouped_aggregate_diff" else baseline_calls
    else:
        baseline_calls = 1
        expected_calls = 4 if details and failing and family != "row_count_diff" else 1
    assert _stable_execution(check["execution"], expected_calls) == _stable_execution(
        baseline_check["execution"], baseline_calls
    )
    status = "written" if details and failing else "skipped" if details else "disabled"
    assert check["evidence"]["status"] == status
    assert snapshot["evidence"]["detail_status_counts"][status] == 1
    assert snapshot["evidence"]["report_status"] == ("written" if report else "disabled")
    run_id = snapshot["invocation_id"]
    assert run_id != baseline["invocation_id"]
    assert run_id in result.message
    csv_path = root / "target" / "evidence" / run_id / "check-1.csv"
    html = root / "reports" / "evidence" / run_id / "report.html"
    assert csv_path.is_file() == (details and failing)
    if details and failing:
        with csv_path.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == check["evidence"]["exported_records"] == 1
        assert rows[0]["invocation_id"] == run_id
        assert rows[0]["check_ref"] == "1"
        assert rows[0]["encoding_version"] == "1"
        assert rows[0]["check_type"] == family
        assert rows[0]["total_failure_units"] == "int:1"
        assert rows[0] == {
            "invocation_id": run_id,
            "check_ref": "1",
            "encoding_version": "1",
            "check_type": family,
            "total_failure_units": "int:1",
            **_FAILURE_FIELDS[family],
        }
    assert html.is_file() == report
    assert len(snapshot["artifact_refs"]) == 1 + report + (details and failing)
    assert all(ref["invocation_id"] == run_id for ref in snapshot["artifact_refs"])
    for ref in snapshot["artifact_refs"]:
        base = root / ("reports" if ref["root"] == "report" else "target")
        assert (base / ref["path"]).is_file()
    if not (details and failing):
        assert not (root / "target" / "evidence").exists()
    if not report:
        assert not (root / "reports").exists()
    assert database.read_bytes() == original_database
    assert str(root) not in json.dumps(snapshot)
    assert not list((root / "target").rglob("*.tmp"))
    if report:
        rendered = html.read_text(encoding="utf-8")
        assert run_id in rendered
        assert str(root) not in rendered


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize(
    ("primary", "primary_code"),
    (
        ("pass", 0),
        ("fail", 1),
        ("missing", 3),
        ("empty", 3),
        ("profile", 4),
    ),
)
@pytest.mark.parametrize("requirement", ("optional", "required"))
@pytest.mark.parametrize("fault", ("prepare", "write"))
def test_command_precedence_and_publication_diagnostics(
    tmp_path, monkeypatch, primary, primary_code, requirement, fault
):
    root = tmp_path.resolve()
    if primary in ("pass", "fail", "profile"):
        database = _native_project(root, "row_count_diff", primary == "fail")
    else:
        database = None
        write_project(root)
        if primary == "empty":
            write_compiled_checks(root, checks=[])
    config = root / "recon_project.yml"
    contents = config.read_text(encoding="utf-8")
    if primary == "profile":
        assert "profile: local" in contents
        contents = contents.replace("profile: local", "profile: missing")
    config.write_text(
        contents + f"evidence: {{report: {requirement}, failure-details: required}}\n",
        encoding="utf-8",
    )
    target = root / "target"
    target.mkdir(exist_ok=True)
    prior_csv = target / "evidence" / ("run-" + "f" * 32) / "check-1.csv"
    prior_report = root / "reports" / "evidence" / ("run-" + "f" * 32) / "report.html"
    for path in (prior_csv, prior_report):
        path.parent.mkdir(parents=True)
        path.write_bytes(b"prior-bundle")
    before = database.read_bytes() if database is not None else None
    outcomes = []
    results = []
    attempts = []
    original_invoke = RunService._execute_invocation
    original_execute = RunService.execute
    original_replace = os.replace

    def observe_invocation(service, **kwargs):
        outcome = original_invoke(service, **kwargs)
        outcomes.append(outcome)
        return outcome

    def observe_execute(service, **kwargs):
        result = original_execute(service, **kwargs)
        results.append(result)
        return result

    def prepare(*args, **kwargs):
        attempts.append("prepare")
        raise OSError("private-publication-canary")

    def replace_file(stage, final, *args, **kwargs):
        if Path(final).name == "report.html":
            attempts.append("write")
            raise OSError("private-publication-canary")
        return original_replace(stage, final, *args, **kwargs)

    monkeypatch.setattr(RunService, "_execute_invocation", observe_invocation)
    monkeypatch.setattr(RunService, "execute", observe_execute)
    if fault == "prepare":
        monkeypatch.setattr(publication, "_prepare_report_view", prepare)
    else:
        monkeypatch.setattr(os, "replace", replace_file)
    monkeypatch.chdir(root)
    cli = CliRunner().invoke(main, ["run"])
    expected = 3 if requirement == "required" and primary_code in (0, 1) else primary_code
    assert cli.exit_code == expected, cli.output
    assert attempts == [fault]
    assert len(outcomes) == len(results) == 1
    outcome = outcomes[0]
    result = results[0]
    snapshot = _read_snapshot(root)
    original = _prepare_run_envelope(outcome, generated_at=snapshot["generated_at"])
    assert outcome.service_result.to_dict()["exit_code"] == primary_code
    assert snapshot["invocation"]["exit_code"] == primary_code
    assert snapshot["command"]["exit_code"] == result.to_dict()["exit_code"] == expected
    assert snapshot["artifact_version"] == 2
    for key, value in original.items():
        if key not in ("artifact_version", "artifact_refs", "contract_results"):
            assert snapshot[key] == value, key
    code, message, hint = (
        (
            "RC_EVIDENCE_REPORT_UNAVAILABLE",
            "Requested report could not be prepared from verified outcome facts.",
            "Inspect the invocation diagnostics locally.",
        )
        if fault == "prepare"
        else (
            "RC_EVIDENCE_REPORT_PUBLICATION_FAILED",
            "Report publication failed.",
            "Inspect the configured report destination and available storage locally.",
        )
    )
    diagnostic = {
        "code": code,
        "severity": "warning" if requirement == "optional" else "error",
        "message": message,
        "resource_type": "html_report",
        "resource_name": None,
        "path": None,
        "line": None,
        "column": None,
        "hint": hint,
    }
    assert snapshot["command"]["diagnostics"] == [diagnostic]
    assert result.to_dict()["diagnostics"] == snapshot["diagnostics"] + [diagnostic]
    assert cli.output.count(f"Code: {code}") == 1
    assert f"Hint: {hint}" in cli.output
    assert message in cli.output
    assert "run_results.json written" in cli.output
    assert snapshot["evidence"]["report_status"] == (
        "unavailable" if fault == "prepare" else "failed"
    )
    assert snapshot["evidence"]["report_ref"] is None
    run_id = snapshot["invocation_id"]
    assert not (root / "reports" / "evidence" / run_id / "report.html").exists()
    if primary == "fail":
        check = _single_check(snapshot)
        assert check["status"] == "fail"
        assert check["evidence"]["status"] == "written"
        assert (target / "evidence" / run_id / "check-1.csv").is_file()
        assert len(snapshot["artifact_refs"]) == 2
    else:
        assert len(snapshot["artifact_refs"]) == 1
        assert not (target / "evidence" / run_id).exists()
    if primary in ("missing", "empty"):
        assert snapshot["scope"]["planned_check_count"] == (0 if primary == "empty" else None)
        assert snapshot["evidence"]["detail_status_counts"] == (
            {"disabled": 0, "skipped": 0, "unavailable": 0, "failed": 0, "written": 0}
            if primary == "empty"
            else None
        )
    assert prior_csv.read_bytes() == prior_report.read_bytes() == b"prior-bundle"
    assert not list(target.rglob("*.tmp"))
    assert not list((root / "reports").rglob("*.tmp"))
    if database is not None:
        assert database.read_bytes() == before
    for surface in (cli.output, json.dumps(snapshot), repr(result.to_dict())):
        assert "private-publication-canary" not in surface
        assert str(root) not in surface
