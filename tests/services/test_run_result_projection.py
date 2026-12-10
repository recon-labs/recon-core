"""Regression tests for the private allowlisted run-result projection."""

import json
from dataclasses import replace

import pytest

from recon_core._run_control import _StopCause
from recon_core._version import __version__
from recon_core.adapters._project_binding import _NativeControlFact, _NativeResourceFacts
from recon_core.check_engine.models import (
    CheckReason,
    CheckResult,
    CheckStatus,
    ContractResult,
    RunResult,
    RunStatus,
)
from recon_core.config._local_resource_policy import (
    _merge_local_resource_layers,
    _parse_duckdb_resource_layer,
    _ResourceSettingFact,
    _SettingMode,
    _SettingScope,
)
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.services import _run_result_projection as projection_module
from recon_core.services._run_lifecycle import (
    _CheckResourceFacts,
    _CompiledRunPlan,
    _ExecutionLedger,
    _InvocationOutcome,
    _PlannedCheck,
    _PlannedContract,
    _RunInvocation,
    _RunStage,
)
from recon_core.services._run_publication import _finalize_run_publication
from recon_core.services._run_result_projection import _project_run_scope
from recon_core.services.results import ExitCategory, ServiceResult

_PROJECT = "shop"
_CONTRACT = "orders"
_RUN_ID = "run-0123456789abcdef0123456789abcdef"
_TIMESTAMP = "2026-11-28T00:00:00Z"


def _planned(name: str, *, prerequisites: tuple[str, ...] = ()) -> _PlannedCheck:
    return _PlannedCheck(
        check_id=f"check.{_PROJECT}.{_CONTRACT}.{name}",
        plan_id=f"plan.{_PROJECT}.{_CONTRACT}.{name}",
        name=name,
        check_type="row_count_diff",
        prerequisites=prerequisites,
    )


def _passed(check: _PlannedCheck) -> CheckResult:
    return CheckResult(
        check_id=check.check_id,
        name="private-engine-name",
        check_type=check.check_type,
        contract_name=_CONTRACT,
        status=CheckStatus.PASS,
        executed=True,
        identity="private-key-canary",
        message="private-message-canary",
        source_value={"private-data-canary": [987654321]},
        target_value="private-target-canary",
        normalized_source_value="private-normalized-canary",
        normalized_target_value="private-normalized-target-canary",
        diff_value="private-difference-canary",
        failure_count=987654321,
        tolerance={"private-policy-canary": True},
        artifact_refs=({"path": "private-artifact-canary"},),
        sink_refs=({"path": "private-sink-canary"},),
    )


def _plan(*checks: _PlannedCheck) -> _CompiledRunPlan:
    return _CompiledRunPlan(
        project_name=_PROJECT,
        contracts=(
            _PlannedContract(
                contract_id=f"contract.{_PROJECT}.{_CONTRACT}",
                contract_name=_CONTRACT,
                project_version=None,
                checks=checks,
            ),
        ),
    )


def _result(*checks: CheckResult) -> RunResult:
    return RunResult.from_contract_results(
        run_id=_RUN_ID,
        project_name=_PROJECT,
        started_at=_TIMESTAMP,
        finished_at=_TIMESTAMP,
        contract_results=(
            ContractResult.from_check_results(contract_name=_CONTRACT, check_results=checks),
        ),
    )


def _outcome(
    plan: _CompiledRunPlan | None,
    result: RunResult | None,
    *,
    known_empty: bool = False,
    category: ExitCategory = ExitCategory.RUNTIME_ERROR,
) -> _InvocationOutcome:
    invocation = _RunInvocation(
        run_id=_RUN_ID,
        started_at=_TIMESTAMP,
        started_ns=100,
        project_name=_PROJECT,
        plan=plan,
        known_empty_scope=known_empty,
    )
    return invocation.finish(
        finished_at=_TIMESTAMP,
        finished_ns=200,
        run_result=result,
        service_result=ServiceResult(exit_category=category),
    )


@pytest.mark.regression_capture("run-loaded-compiled-scope")
@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.regression_capture("run-aggregate-status-precedence")
def test_projection_uses_plan_identity_and_structural_counts() -> None:
    first = _planned("first")
    second = _planned("second", prerequisites=(first.check_id, "private-missing-id"))
    third = _planned("third")
    blocked = CheckResult(
        check_id=second.check_id,
        name="private-engine-name",
        check_type=second.check_type,
        contract_name=_CONTRACT,
        status=CheckStatus.BLOCKED,
        reason_code=CheckReason.PREREQUISITE_MISSING,
        message="private-blocker-canary",
        blocked_by=(first.check_id, "private-missing-id", third.check_id),
        diagnostics=(
            Diagnostic(
                code="RC_TEST_PRIVATE",
                severity=DiagnosticSeverity.ERROR,
                message="private-diagnostic-canary",
            ),
        ),
    )
    outcome = _outcome(
        _plan(first, second, third), _result(_passed(first), blocked, _passed(third))
    )
    projected = _project_run_scope(outcome)

    assert projected["project_name"] == _PROJECT
    assert projected["scope"] == {
        "kind": "whole_compiled",
        "planned_contract_count": 1,
        "planned_check_count": 3,
        "finalized_check_count": 3,
        "executed_check_count": 2,
        "complete": True,
        "selection": None,
    }
    assert projected["reconciliation_status"] == "blocked"
    assert projected["summary"] == {
        "pass": 2,
        "fail": 0,
        "warn": 0,
        "error": 0,
        "skipped": 0,
        "blocked": 1,
        "not_executable": 0,
    }
    contracts = projected["contract_results"]
    assert contracts is not None
    assert contracts[0]["contract_id"] == "contract.shop.orders"
    checks = contracts[0]["check_results"]
    assert [check["check_ref"] for check in checks] == [1, 2, 3]
    assert checks[0]["check_id"] == first.check_id
    assert checks[0]["name"] == "first"
    assert checks[1]["prerequisite_refs"] == [1]
    assert checks[1]["blocked_by_refs"] == [1]
    assert checks[1]["missing_prerequisite_count"] == 1
    encoded = json.dumps(projected, allow_nan=False)
    assert "private-" not in encoded
    assert "987654321" not in encoded


@pytest.mark.regression_capture("run-loaded-compiled-scope")
@pytest.mark.parametrize("variant", ["name", "check_id", "plan_id"])
def test_projection_redacts_noncanonical_identity_without_losing_ordinal(
    variant: str,
) -> None:
    check = _planned("first")
    if variant == "name":
        check = replace(check, name="private-name-canary")
    elif variant == "check_id":
        check = replace(check, check_id="private-check-canary")
    else:
        check = replace(check, plan_id="private-plan-canary")
    projected = _project_run_scope(_outcome(_plan(check), _result(_passed(check))))

    assert projected["scope"]["complete"] is True
    contracts = projected["contract_results"]
    assert contracts is not None
    record = contracts[0]["check_results"][0]
    assert record["check_ref"] == 1
    assert record["check_id"] is None
    assert record["name"] is None
    assert record["status"] == "pass"
    assert "private-" not in json.dumps(projected, allow_nan=False)


@pytest.mark.regression_capture("run-loaded-compiled-scope")
@pytest.mark.parametrize("variant", ["foreign", "missing", "severity", "aggregate"])
def test_projection_suppresses_untrustworthy_records(variant: str) -> None:
    check = _planned("first")
    result = _result(_passed(check))
    if variant == "foreign":
        result = replace(result, run_id="private-foreign-id")
    elif variant == "missing":
        result = _result()
    elif variant == "severity":
        result = _result(replace(_passed(check), severity="private-severity"))
    else:
        result = replace(result, status=RunStatus.FAIL)
    projected = _project_run_scope(_outcome(_plan(check), result))

    assert projected["scope"]["planned_check_count"] == 1
    assert projected["scope"]["complete"] is False
    assert projected["scope"]["finalized_check_count"] is None
    assert projected["scope"]["executed_check_count"] is None
    assert projected["reconciliation_status"] is None
    assert projected["summary"] is None
    assert projected["contract_results"] is None
    assert "private-" not in json.dumps(projected, allow_nan=False)


@pytest.mark.regression_capture("run-loaded-compiled-scope")
def test_projection_distinguishes_known_empty_from_unavailable_scope() -> None:
    empty = _project_run_scope(_outcome(None, None, known_empty=True))
    unknown = _project_run_scope(_outcome(None, None))

    assert empty["scope"]["planned_contract_count"] is None
    assert empty["scope"]["planned_check_count"] == 0
    assert empty["scope"]["finalized_check_count"] == 0
    assert empty["scope"]["executed_check_count"] == 0
    assert empty["scope"]["complete"] is None
    assert empty["reconciliation_status"] == "no_checks"
    assert empty["contract_results"] is None
    assert empty["summary"] == dict.fromkeys((status.value for status in CheckStatus), 0)
    assert unknown["scope"]["planned_check_count"] is None
    assert unknown["scope"]["finalized_check_count"] is None
    assert unknown["scope"]["executed_check_count"] is None
    assert unknown["reconciliation_status"] is None
    assert unknown["summary"] is None
    assert unknown["contract_results"] is None

    # A returned record without a validated plan is inconsistent, not merely unknown.
    unplanned = _project_run_scope(_outcome(None, _result(_passed(_planned("first")))))
    assert unplanned["scope"]["complete"] is False
    assert unplanned["scope"]["finalized_check_count"] is None
    assert unplanned["scope"]["executed_check_count"] is None
    assert unplanned["reconciliation_status"] is None
    assert unplanned["summary"] is None
    assert unplanned["contract_results"] is None


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    ("category", "code"),
    [
        (ExitCategory.SUCCESS, 0),
        (ExitCategory.CHECK_FAILURE, 1),
        (ExitCategory.VALIDATION_ERROR, 2),
        (ExitCategory.RUNTIME_ERROR, 3),
        (ExitCategory.CONFIGURATION_ERROR, 4),
    ],
)
def test_prepared_envelope_uses_owned_lifecycle_and_reserved_references(
    category: ExitCategory, code: int
) -> None:
    if category in {ExitCategory.SUCCESS, ExitCategory.CHECK_FAILURE}:
        check = _planned("first")
        result = _passed(check)
        if category is ExitCategory.CHECK_FAILURE:
            result = replace(result, status=CheckStatus.FAIL)
        outcome = _outcome(_plan(check), _result(result), category=category)
    else:
        outcome = _outcome(None, None, category=category)
    outcome = replace(outcome, stage=_RunStage.RESULT_PROJECTION, timeout_seconds=20)
    prepared_at = "2026-11-28T00:00:01Z"
    envelope = projection_module._prepare_run_envelope(outcome, generated_at=prepared_at)
    assert envelope["artifact_type"] == "run_results"
    assert type(envelope["artifact_version"]) is int and envelope["artifact_version"] == 1
    assert envelope["recon_version"] == __version__
    assert envelope["generated_at"] == prepared_at
    assert envelope["invocation_id"] == outcome.run_id
    assert envelope["invocation"] == {
        "started_at": outcome.started_at,
        "finished_at": outcome.finished_at,
        "elapsed_ns": 100,
        "stage": "result_projection",
        "status": outcome.status.value,
        "stop_cause": None,
        "timeout_seconds": 20,
        "exit_category": category.value,
        "exit_code": code,
    }
    assert envelope["publication"] == {
        "mode": "local_artifacts",
        "required": True,
        "status": "written",
        "artifact_type": "run_results",
        "path": "run_results.json",
    }
    assert envelope["artifact_refs"] == [
        {"artifact_type": "run_results", "path": "run_results.json"}
    ]
    assert envelope["sink_refs"] == []
    contracts = envelope["contract_results"]
    if category in {ExitCategory.SUCCESS, ExitCategory.CHECK_FAILURE}:
        assert contracts is not None
        assert contracts[0]["check_results"][0]["artifact_refs"] == []
        assert contracts[0]["check_results"][0]["sink_refs"] == []
    else:
        assert contracts is None
        assert envelope["summary"] is None
    assert "private-" not in json.dumps(envelope, allow_nan=False)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("variant", ["run_id", "elapsed", "timeout", "timestamp"])
def test_prepared_envelope_rejects_invalid_lifecycle_metadata(variant: str) -> None:
    outcome = _outcome(None, None)
    generated_at = _TIMESTAMP
    if variant == "run_id":
        outcome = replace(outcome, run_id="private-run-id")
    elif variant == "elapsed":
        outcome = replace(outcome, elapsed_ns=-1)
    elif variant == "timeout":
        outcome = replace(outcome, timeout_seconds=True)
    else:
        generated_at = "private-timestamp"
    with pytest.raises(ValueError, match="Invalid run"):
        projection_module._prepare_run_envelope(outcome, generated_at=generated_at)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("cause", list(_StopCause))
def test_prepared_envelope_preserves_sealed_stop_without_inventing_scope(cause: _StopCause) -> None:
    outcome = replace(_outcome(None, None), stop_cause=cause)
    envelope = projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    assert envelope["invocation"]["stop_cause"] == cause.value
    assert envelope["invocation"]["timeout_seconds"] is None
    assert envelope["invocation"]["status"] == "failed"
    assert envelope["scope"]["planned_check_count"] is None
    assert envelope["contract_results"] is None
    assert envelope["reconciliation_status"] is None


def _observed_native(check_id: str, *, execute: int, fetch: int) -> _CheckResourceFacts:
    control = _NativeControlFact(None, None, None, None, None)
    return _CheckResourceFacts(
        check_id,
        None,
        None,
        None,
        None,
        native=_NativeResourceFacts(
            memory=control,
            threads=control,
            spill=control,
            memory_capacity_known=None,
            cpu_capacity_known=None,
            spill_capacity_known=None,
            estimate=None,
            readback_verified=False,
            advisory_codes=(),
            execute_attempts=execute,
            fetch_attempts=fetch,
        ),
    )


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_native_accounting_missing_attempt_evidence_is_not_zero_or_partial() -> None:
    ledger = _ExecutionLedger()
    ledger.begin("first")
    ledger.end()
    ledger.begin("second")
    ledger.end()
    facts = ledger.snapshot((_observed_native("first", execute=2, fetch=1),))
    assert facts.attempted_check_count == 2
    assert facts.peak_active_native_checks == 1
    assert facts.native_execute_attempts is None
    assert facts.native_fetch_attempts is None


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_prepared_envelope_distinguishes_native_counts_from_physical_usage() -> None:
    outcome = _outcome(None, None)
    envelope = projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    assert envelope["execution"] == {
        "attempted_check_count": 0,
        "native_execute_attempts": 0,
        "native_fetch_attempts": 0,
        "peak_active_native_checks": 0,
        "actual_scanned_rows": None,
        "actual_cpu_ns": None,
        "actual_disk_bytes": None,
        "actual_transport_bytes": None,
        "actual_cost": None,
        "actual_resource_evidence": "unavailable",
        "physical_enforcement_proven": False,
    }


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    ("variant", "execute", "fetch"),
    [
        ("complete", 5, 3),
        ("foreign", None, None),
        ("duplicate", None, None),
        ("invalid_execute", None, 3),
        ("invalid_fetch", 5, None),
        ("unknown", None, None),
    ],
)
def test_native_accounting_matches_attempted_ids_and_validates_each_counter(
    variant: str, execute: int | None, fetch: int | None
) -> None:
    ledger = _ExecutionLedger()
    for check_id in ("first", "second"):
        ledger.begin(check_id)
        ledger.end()
    first = _observed_native("first", execute=2, fetch=1)
    second = _observed_native("second", execute=3, fetch=2)
    if variant == "foreign":
        second = replace(second, check_id="unattempted")
    elif variant == "duplicate":
        second = replace(second, check_id="first")
    elif variant == "invalid_execute":
        second = _observed_native("second", execute=-1, fetch=2)
    elif variant == "invalid_fetch":
        second = _observed_native("second", execute=3, fetch=True)
    elif variant == "unknown":
        ledger.known = False
    facts = ledger.snapshot((first, second))
    assert facts.native_execute_attempts == execute
    assert facts.native_fetch_attempts == fetch
    assert facts.attempted_check_count == (None if variant == "unknown" else 2)
    assert facts.peak_active_native_checks == (None if variant == "unknown" else 1)
    outcome = replace(_outcome(None, None), execution_facts=facts)
    envelope = projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    evidence = envelope["execution"]
    assert evidence["native_execute_attempts"] == execute
    assert evidence["native_fetch_attempts"] == fetch
    assert evidence["actual_scanned_rows"] is None
    assert evidence["physical_enforcement_proven"] is False


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_policy_only_projection_preserves_explicit_resets_and_normalized_units() -> None:
    project = _parse_duckdb_resource_layer(
        {
            "managed-memory": {"mib": 128},
            "threads": 2,
            "spill": {"mib": 256},
            "max-database-mib": 64,
            "warn-estimated-input-rows": 200,
            "scratch-directory": "private-project-scratch",
        }
    )
    target = _parse_duckdb_resource_layer(
        {"managed-memory": {"percent": 40}, "warn-estimated-input-rows": "none"}
    )
    connection = _parse_duckdb_resource_layer({"threads": "auto", "scratch-directory": "auto"})
    source = _merge_local_resource_layers(project, target, connection)
    other = _merge_local_resource_layers(project, target, _parse_duckdb_resource_layer({}))
    check = _planned("first")
    facts = _CheckResourceFacts(
        check.check_id,
        False,
        CheckReason.BOUNDED_LOCAL_SCAN_REQUIRED,
        source._setting_facts,
        other._setting_facts,
    )
    outcome = replace(_outcome(_plan(check), _result(_passed(check))), resource_facts=(facts,))
    contracts = _project_run_scope(outcome)["contract_results"]
    assert contracts is not None
    controls = contracts[0]["check_results"][0]["execution"]["native_controls"]
    assert controls is not None
    assert controls["source_policy"] is not None and controls["target_policy"] is not None
    source_by_name = {fact["setting"]: fact for fact in controls["source_policy"]}
    target_by_name = {fact["setting"]: fact for fact in controls["target_policy"]}
    assert [
        (fact["setting"], fact["scope"], fact["mode"], fact["requested_value"], fact["unit"])
        for fact in source_by_name.values()
    ] == [
        ("managed-memory", "target", "percent", 40, "percent"),
        ("threads", "connection", "auto", None, None),
        ("spill", "project", "fixed", 256 << 20, "bytes"),
        ("max-database-mib", "project", "fixed", 64 << 20, "bytes"),
        ("warn-estimated-input-rows", "target", "none", None, None),
        ("scratch-directory", "connection", "auto", None, None),
    ]
    assert target_by_name["threads"]["requested_value"] == 2
    assert target_by_name["threads"]["unit"] == "threads"
    assert target_by_name["scratch-directory"]["mode"] == "path"
    assert target_by_name["scratch-directory"]["requested_value"] is None
    for field in (
        "memory",
        "threads",
        "spill",
        "memory_capacity_known",
        "cpu_capacity_known",
        "spill_capacity_known",
        "estimate",
        "readback_verified",
        "advisory_codes",
    ):
        assert controls[field] is None
    assert controls["physical_enforcement_proven"] is False
    assert "private-" not in json.dumps(contracts, allow_nan=False)


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_native_controls_never_emit_unknown_setting_or_advisory_names() -> None:
    check = _planned("first")
    facts = _observed_native(check.check_id, execute=0, fetch=0)
    assert facts.native is not None
    facts = replace(
        facts,
        source_policy=(
            _ResourceSettingFact("private-setting", _SettingScope.PROJECT, _SettingMode.FIXED, 1),
        ),
        native=replace(
            facts.native,
            memory=_NativeControlFact(None, 0, 0, 7, 3),
            advisory_codes=("private-advisory", "RC_RUNTIME_RESOURCE_ADVISORY"),
        ),
    )
    outcome = replace(_outcome(_plan(check), _result(_passed(check))), resource_facts=(facts,))
    contracts = _project_run_scope(outcome)["contract_results"]
    assert contracts is not None
    controls = contracts[0]["check_results"][0]["execution"]["native_controls"]
    assert controls is not None and controls["source_policy"] is None
    assert controls["advisory_codes"] == ["RC_RUNTIME_RESOURCE_ADVISORY"]
    assert controls["threads"] is None and controls["spill"] is None
    assert controls["memory"] == {
        "requested": None,
        "adjusted": 0,
        "assignment": 0,
        "reported_lower": None,
        "reported_upper": None,
        "unit": "bytes",
    }
    assert "private-" not in json.dumps(contracts, allow_nan=False)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    "variant",
    [
        "extra_root",
        "missing_nested",
        "bool_count",
        "float_count",
        "negative_count",
        "nonfinite",
        "wrong_version",
        "unknown_status",
        "wrong_known_status",
        "wrong_observed_count",
        "unknown_capability",
        "wrong_exit",
        "wrong_scope_count",
        "wrong_summary",
        "wrong_contract_id",
        "wrong_check_id",
        "foreign_reference",
        "unproved_diagnostic",
        "unknown_admission",
        "wrong_publication",
        "unexpected_sink",
        "invalid_policy_unit",
        "inverted_interval",
    ],
)
def test_strict_v1_validation_rejects_invalid_candidate_without_echoing_values(
    variant: str,
) -> None:
    check = _planned("first")
    outcome = _outcome(_plan(check), _result(_passed(check)), category=ExitCategory.SUCCESS)
    envelope = projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    projection_module._validate_run_envelope(envelope, outcome=outcome)
    candidate = json.loads(json.dumps(envelope))
    contract = candidate["contract_results"][0]
    record = contract["check_results"][0]
    execution = record["execution"]
    if variant == "extra_root":
        candidate["private-extra"] = "private-value"
    elif variant == "missing_nested":
        del execution["native_calls_returned"]
    elif variant == "bool_count":
        candidate["scope"]["planned_check_count"] = True
    elif variant == "float_count":
        candidate["scope"]["planned_check_count"] = 1.0
    elif variant == "negative_count":
        execution["native_execute_attempts"] = -1
    elif variant == "nonfinite":
        execution["native_fetch_attempts"] = float("nan")
    elif variant == "wrong_version":
        candidate["artifact_version"] = 2
    elif variant == "unknown_status":
        record["status"] = "private-status"
    elif variant == "wrong_known_status":
        record["status"] = "fail"
        candidate["summary"]["pass"] = 0
        candidate["summary"]["fail"] = 1
        contract["status"] = candidate["reconciliation_status"] = "fail"
    elif variant == "wrong_observed_count":
        candidate["execution"]["native_execute_attempts"] = 12
    elif variant == "unknown_capability":
        execution["required_capabilities"] = ["private-capability"]
    elif variant == "wrong_exit":
        candidate["invocation"]["exit_code"] = 4
    elif variant == "wrong_scope_count":
        candidate["scope"]["finalized_check_count"] = 2
    elif variant == "wrong_summary":
        candidate["summary"]["pass"] = 0
        candidate["summary"]["fail"] = 1
    elif variant == "wrong_contract_id":
        contract["contract_id"] = "contract.shop.private"
    elif variant == "wrong_check_id":
        record["check_id"] = "check.shop.orders.private"
    elif variant == "foreign_reference":
        record["prerequisite_refs"] = [2]
    elif variant == "unproved_diagnostic":
        record["diagnostics"] = [
            Diagnostic(
                code="RC_RUNTIME_RESOURCE_ADVISORY",
                severity=DiagnosticSeverity.WARNING,
                message="private-diagnostic",
            ).to_dict()
        ]
    elif variant == "unknown_admission":
        execution["admission"] = "private-admission"
    elif variant == "wrong_publication":
        candidate["publication"]["path"] = "private-path"
    elif variant == "unexpected_sink":
        record["sink_refs"] = ["private-sink"]
    else:
        facts = _observed_native(check.check_id, execute=0, fetch=0)
        assert facts.native is not None
        facts = replace(
            facts,
            source_policy=(
                _ResourceSettingFact("threads", _SettingScope.PROJECT, _SettingMode.FIXED, 2),
            ),
            native=replace(facts.native, memory=_NativeControlFact(2, 2, 2, 1, 3)),
        )
        outcome = replace(outcome, resource_facts=(facts,))
        candidate = json.loads(
            json.dumps(projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP))
        )
        execution = candidate["contract_results"][0]["check_results"][0]["execution"]
        controls = execution["native_controls"]
        if variant == "invalid_policy_unit":
            controls["source_policy"][0]["unit"] = "bytes"
        else:
            controls["memory"]["reported_lower"] = 4
    with pytest.raises(ValueError, match="Invalid run result snapshot") as exc:
        projection_module._validate_run_envelope(candidate, outcome=outcome)
    assert "private-" not in str(exc.value)


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_snapshot_validation_rejects_known_diagnostic_in_wrong_check() -> None:
    first = _planned("first")
    second = _planned("second")
    record = Diagnostic(
        code="RC_TEST_UNPROVED",
        severity=DiagnosticSeverity.WARNING,
        message="private-warning",
    )
    outcome = _outcome(
        _plan(first, second),
        _result(replace(_passed(first), diagnostics=(record,)), _passed(second)),
    )
    candidate = projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    contracts = candidate["contract_results"]
    assert contracts is not None
    first_check, second_check = contracts[0]["check_results"]
    assert len(first_check["diagnostics"]) == 1
    assert second_check["diagnostics"] == []
    first_check["diagnostics"], second_check["diagnostics"] = (
        second_check["diagnostics"],
        first_check["diagnostics"],
    )
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection_module._validate_run_envelope(candidate, outcome=outcome)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    "variant", ["native_count", "control_value", "invented_blocker", "removed_blocker"]
)
def test_snapshot_validation_rejects_fabricated_owner_facts(variant: str) -> None:
    first = _planned("first")
    second = _planned("second", prerequisites=(first.check_id,))
    actual_second = _passed(second)
    if variant == "removed_blocker":
        actual_second = CheckResult(
            check_id=second.check_id,
            name=second.name,
            check_type=second.check_type,
            contract_name=_CONTRACT,
            status=CheckStatus.BLOCKED,
            executed=False,
            reason_code=CheckReason.PREREQUISITE_MISSING,
            message="Blocked by prerequisite.",
            blocked_by=(first.check_id,),
            diagnostics=(
                Diagnostic(
                    code="RC_TEST_BLOCKED",
                    severity=DiagnosticSeverity.ERROR,
                    message="Blocked by prerequisite.",
                ),
            ),
        )
    outcome = _outcome(_plan(first, second), _result(_passed(first), actual_second))
    facts = _observed_native(first.check_id, execute=2, fetch=1)
    assert facts.native is not None
    facts = replace(facts, native=replace(facts.native, memory=_NativeControlFact(2, 2, 2, 1, 3)))
    outcome = replace(outcome, resource_facts=(facts,))
    envelope = projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    projection_module._validate_run_envelope(envelope, outcome=outcome)
    candidate = json.loads(json.dumps(envelope))
    first_record, second_record = candidate["contract_results"][0]["check_results"]
    if variant == "native_count":
        first_record["execution"]["native_execute_attempts"] = 5
    elif variant == "control_value":
        first_record["execution"]["native_controls"]["memory"]["requested"] = 8
    elif variant == "invented_blocker":
        second_record["blocked_by_refs"] = [1]
    else:
        second_record["blocked_by_refs"] = []
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection_module._validate_run_envelope(candidate, outcome=outcome)


@pytest.mark.regression_capture("run-loaded-compiled-scope")
@pytest.mark.regression_capture("run-aggregate-status-precedence")
@pytest.mark.parametrize("mixed_contracts", (False, True))
def test_shared_structural_view_preserves_all_statuses_and_dependencies(
    mixed_contracts: bool,
) -> None:
    first = _planned("first")
    second = _planned("second")
    third = _planned("third")
    fourth = _planned("fourth")
    fifth = _planned("fifth")
    sixth = _planned("sixth", prerequisites=(second.check_id, fourth.check_id, "private-missing"))
    seventh = _planned("seventh")
    diagnostic = Diagnostic(
        code="RC_TEST_PRIVATE",
        severity=DiagnosticSeverity.ERROR,
        message="private-message",
    )

    def nonexecuted(
        check: _PlannedCheck,
        status: CheckStatus,
        reason: CheckReason | None = None,
        blockers: tuple[str, ...] = (),
    ) -> CheckResult:
        return CheckResult(
            check_id=check.check_id,
            name=check.name,
            check_type=check.check_type,
            contract_name=_CONTRACT,
            status=status,
            reason_code=reason,
            blocked_by=blockers,
            message="private-message",
            diagnostics=(diagnostic,),
        )

    checks = (
        _passed(first),
        replace(_passed(second), status=CheckStatus.FAIL),
        replace(_passed(third), status=CheckStatus.WARN),
        nonexecuted(fourth, CheckStatus.ERROR),
        nonexecuted(fifth, CheckStatus.SKIPPED, CheckReason.SKIPPED_BY_POLICY),
        nonexecuted(
            sixth, CheckStatus.BLOCKED, CheckReason.PREREQUISITE_MISSING, sixth.prerequisites
        ),
        nonexecuted(seventh, CheckStatus.NOT_EXECUTABLE, CheckReason.RUN_CANCELLED),
    )
    plan = _plan(first, second, third, fourth, fifth, sixth, seventh)
    result = _result(*checks)
    if mixed_contracts:
        other_contract = "payments"
        later = tuple(
            replace(
                check,
                check_id=check.check_id.replace(".orders.", ".payments."),
                plan_id=check.plan_id.replace(".orders.", ".payments."),
            )
            for check in (fifth, sixth, seventh)
        )
        plan = replace(
            plan,
            contracts=(
                replace(plan.contracts[0], checks=(first, second, third, fourth)),
                _PlannedContract(
                    contract_id="contract.shop.payments",
                    contract_name=other_contract,
                    project_version=None,
                    checks=later,
                ),
            ),
        )
        result = RunResult.from_contract_results(
            run_id=_RUN_ID,
            project_name=_PROJECT,
            started_at=_TIMESTAMP,
            finished_at=_TIMESTAMP,
            contract_results=(
                ContractResult.from_check_results(
                    contract_name=_CONTRACT, check_results=checks[:4]
                ),
                ContractResult.from_check_results(
                    contract_name=other_contract,
                    check_results=tuple(
                        replace(actual, check_id=planned.check_id, contract_name=other_contract)
                        for actual, planned in zip(checks[4:], later, strict=True)
                    ),
                ),
            ),
        )
    outcome = _outcome(plan, result)
    snapshot = projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    terminal = _finalize_run_publication(outcome, generated_at=_TIMESTAMP)
    assert terminal.message is not None
    assert "reconciliation: error" in terminal.message
    assert "planned: 7; finalized: 7; executed: 3" in terminal.message
    assert all(f"{status.value}=1" in terminal.message for status in CheckStatus)
    scope = projection_module._prepare_structural_scope(outcome)
    assert all(snapshot[key] == value for key, value in scope.items())
    assert scope["summary"] == dict.fromkeys((status.value for status in CheckStatus), 1)
    assert projection_module._attention_check_refs(scope) == (2, 3, 4, 6, 7)
    contracts = scope["contract_results"]
    assert contracts is not None
    assert [contract["contract_ref"] for contract in contracts] == (
        [1, 2] if mixed_contracts else [1]
    )
    records = [record for contract in contracts for record in contract["check_results"]]
    assert [record["check_ref"] for record in records] == list(range(1, 8))
    assert records[5]["prerequisite_refs"] == [2, 4]
    assert records[5]["blocked_by_refs"] == [2, 4]
    assert records[5]["missing_prerequisite_count"] == 1
    assert "private-" not in json.dumps(scope, allow_nan=False)


@pytest.mark.regression_capture("run-loaded-compiled-scope")
@pytest.mark.parametrize("variant", ("known_empty", "unknown", "foreign", "missing", "duplicate"))
def test_shared_structural_view_distinguishes_absent_and_invalid_scope(variant: str) -> None:
    check = _planned("first")
    plan = _plan(check)
    result = _result(_passed(check))
    if variant == "known_empty":
        outcome = _outcome(None, None, known_empty=True)
    elif variant == "unknown":
        outcome = _outcome(None, None)
    elif variant == "foreign":
        outcome = _outcome(plan, replace(result, run_id="private-foreign"))
    elif variant == "missing":
        outcome = _outcome(plan, _result())
    else:
        outcome = _outcome(plan, _result(_passed(check), _passed(check)))
    terminal = _finalize_run_publication(outcome, generated_at=_TIMESTAMP)
    assert terminal.message is not None
    expected = "0" if variant == "known_empty" else "unknown"
    assert all(f"{status.value}={expected}" in terminal.message for status in CheckStatus)
    scope = projection_module._prepare_structural_scope(outcome)
    snapshot = projection_module._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    assert all(snapshot[key] == value for key, value in scope.items())
    assert scope["contract_results"] is None
    assert projection_module._attention_check_refs(scope) == ()
    assert scope["summary"] == (
        dict.fromkeys((status.value for status in CheckStatus), 0)
        if variant == "known_empty"
        else None
    )
    assert scope["reconciliation_status"] == ("no_checks" if variant == "known_empty" else None)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("variant", ("shadowed_field", "wrong_summary", "foreign_scope"))
def test_shared_scope_rejects_invalid_supplied_candidate(variant: str) -> None:
    first = _planned("first")
    outcome = _outcome(_plan(first), _result(_passed(first)))
    scope = projection_module._prepare_structural_scope(outcome)
    if variant == "shadowed_field":
        scope["publication"] = "private-canary"  # type: ignore[typeddict-unknown-key]
    elif variant == "wrong_summary":
        scope["summary"] = dict.fromkeys((status.value for status in CheckStatus), 0)
    else:
        second = _planned("second")
        scope = projection_module._prepare_structural_scope(
            _outcome(_plan(second), _result(_passed(second)))
        )
    with pytest.raises(ValueError, match="Invalid run result snapshot") as exc:
        projection_module._prepare_run_envelope(
            outcome, generated_at=_TIMESTAMP, structural_scope=scope
        )
    assert "private-canary" not in str(exc.value)
