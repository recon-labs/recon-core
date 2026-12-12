"""Run-only public diagnostic privacy regressions."""

import json
from dataclasses import replace
from pathlib import Path
from threading import Event
from typing import Any

import pytest
from click.testing import CliRunner

from recon_core.adapters import (
    AdapterRegistry,
    AdapterResolutionResult,
    ConnectionConfig,
    QueryResult,
)
from recon_core.artifacts import (
    CompiledCheckLoader,
    CompiledCheckLoadResult,
    CompiledContractLoader,
    CompiledContractLoadResult,
    LoadedCompiledChecksArtifact,
)
from recon_core.check_engine.execution import _parse_row_count_result
from recon_core.check_engine.execution_support import adapter_exception_diagnostic
from recon_core.check_engine.key_safety import _failure_diagnostic, _parse_key_safety_count_result
from recon_core.check_engine.models import CheckResult, CheckStatus, ContractResult, RunResult
from recon_core.check_engine.scan_budget import (
    ScanBudgetContext,
    ScanEstimateState,
    ScanExecutionEnvironment,
    classify_scan_budget,
)
from recon_core.cli.main import main
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import (
    _project_run_diagnostic,
    _with_run_projection,
)
from recon_core.services import RunService
from recon_core.services._run_result_projection import _prepare_run_envelope
from recon_core.services.results import ExitCategory
from tests.services._run_service_fixtures import (
    _assert_report_only_publication,
    _compiled_check_payload,
    _duckdb_module,
    _enable_report_only,
    _key_safety_check_payload,
    _write_duckdb_row_count_tables,
    row_count_plan,
    write_compiled_checks,
    write_compiled_contract,
    write_duckdb_row_count_run_inputs,
    write_profiles,
    write_project,
)

_FALLBACK = "RC_RUNTIME_DIAGNOSTIC_UNAVAILABLE"


def _spoof(label: str) -> dict[str, object]:
    return {
        "code": "RC_RUNTIME_RUN_CANCELLED",
        "severity": "error",
        "message": f"private-message-{label}",
        "resource_type": f"private-type-{label}",
        "resource_name": f"private-name-{label}",
        "path": f"private-path-{label}",
        "hint": f"private-hint-{label}",
        "line": 123456789,
        "column": 987654321,
    }


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_run_rejects_persisted_known_code_diagnostic_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_project(tmp_path)
    write_compiled_checks(
        tmp_path,
        checks=[
            _compiled_check_payload(
                operations=row_count_plan(),
                rendering={"status": "failed", "sql_paths": []},
                diagnostics=[_spoof("check")],
            )
        ],
        diagnostics=[_spoof("contract")],
    )
    write_compiled_contract(tmp_path)
    service = RunService(start_path=tmp_path)
    outcome = service._execute_invocation()
    result = outcome.service_result
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    encoded = json.dumps(result.to_dict())
    projection = _prepare_run_envelope(outcome, generated_at=outcome.finished_at)
    assert projection["diagnostics"] == result.to_dict()["diagnostics"]
    contracts = projection["contract_results"]
    assert contracts is not None
    nested = contracts[0]["check_results"][0]["diagnostics"]
    assert any(d["code"] == "RC_RUNTIME_COMPILED_RENDERING_UNAVAILABLE" for d in nested)
    assert all(record in projection["diagnostics"] for record in nested)
    assert "private-" not in json.dumps(projection)
    assert "123456789" not in json.dumps(projection)
    assert "987654321" not in json.dumps(projection)
    monkeypatch.chdir(tmp_path)
    cli = CliRunner().invoke(main, ["run"])
    assert cli.exit_code == 3
    for output in (encoded, cli.output):
        assert "private-" not in output
        assert "123456789" not in output
        assert "987654321" not in output
        assert "RC_RUNTIME_RUN_CANCELLED" not in output
        assert output.count(_FALLBACK) == 2
        assert "RC_RUNTIME_COMPILED_RENDERING_UNAVAILABLE" in output
        assert "recon compile --render-sql" in output


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_run_project_discovery_does_not_publish_start_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    start = tmp_path / "private-project-location"
    start.mkdir()
    result = RunService(start_path=start).execute()
    assert result.exit_category is ExitCategory.CONFIGURATION_ERROR
    monkeypatch.chdir(start)
    cli = CliRunner().invoke(main, ["run"])
    assert cli.exit_code == 4
    for output in (json.dumps(result.to_dict()), cli.output):
        assert "private-project-location" not in output
        assert str(tmp_path) not in output
        assert "RC_CONFIG_PROJECT_NOT_FOUND" in output
        assert "recon init" in output


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_run_injected_loader_cannot_claim_known_empty_by_diagnostic_code(
    tmp_path: Path,
) -> None:
    write_project(tmp_path)

    class InjectedLoader:
        def load(self, target_path: Path) -> CompiledCheckLoadResult:
            return CompiledCheckLoadResult(
                diagnostics=(
                    Diagnostic(
                        code="RC_RUNTIME_NO_COMPILED_CHECKS",
                        severity=DiagnosticSeverity.ERROR,
                        message="private-injected-empty",
                    ),
                )
            )

    service = RunService(start_path=tmp_path, loader=InjectedLoader())
    outcome = service._execute_invocation()
    result = service.execute()
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert outcome.scope_facts.planned_check_count is None
    assert "private-injected-empty" not in json.dumps(result.to_dict())
    assert [d.code for d in result.diagnostics] == [_FALLBACK]


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_run_preserves_real_stop_diagnostic(tmp_path: Path) -> None:
    event = Event()
    event.set()
    result = RunService(start_path=tmp_path).execute(cancel_event=event)
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert [d.code for d in result.diagnostics] == ["RC_RUNTIME_RUN_CANCELLED"]
    assert result.diagnostics[0].message == "Run cancellation was requested."
    assert result.diagnostics[0].hint == "Start a new invocation when ready."


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_run_diagnostic_proof_does_not_survive_unreviewed_field_replacement() -> None:
    original = Diagnostic(
        "RC_CONFIG_PROJECT_NOT_FOUND", DiagnosticSeverity.ERROR, "private-original"
    )
    safe = Diagnostic(original.code, original.severity, "Project not found.")
    attested = _with_run_projection(original, safe)

    assert attested == original
    assert attested.to_dict() == original.to_dict()
    assert _project_run_diagnostic(attested, ordinal=1) == safe
    replaced = replace(attested, message="private-replacement")
    assert _project_run_diagnostic(replaced, ordinal=1).code == _FALLBACK
    assert "private-" not in repr(_project_run_diagnostic(replaced, ordinal=1).to_dict())


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_run_configuration_diagnostics_hide_unknown_fields_and_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_project(tmp_path)
    project = tmp_path / "recon_project.yml"
    project.write_text(
        project.read_text(encoding="utf-8").replace(
            "config-version: 1", "config-version: 987654321"
        )
        + "\nprivate-unknown-field: private-value\n",
        encoding="utf-8",
    )
    result = RunService(start_path=tmp_path).execute()
    assert result.exit_category is ExitCategory.CONFIGURATION_ERROR
    monkeypatch.chdir(tmp_path)
    cli = CliRunner().invoke(main, ["run"])
    assert cli.exit_code == 4
    for output in (json.dumps(result.to_dict()), cli.output):
        assert "private-" not in output
        assert "987654321" not in output
        assert str(tmp_path) not in output
        assert output.count("RC_CONFIG_INVALID_PROJECT_CONFIG") == 2
        assert "Unknown project config field" in output
        assert "Supported versions:" in output


@pytest.mark.regression_capture("yaml-diagnostic-redaction")
@pytest.mark.regression_capture("local-resource-config-strict-validation")
@pytest.mark.parametrize(
    ("settings", "code"),
    (
        ("private-key: private-value: invalid", "RC_CONFIG_INVALID_PROJECT_YAML"),
        (
            "private-key: private-value\nprivate-key: private-other",
            "RC_CONFIG_INVALID_PROJECT_YAML",
        ),
        (
            "execution: {adapters: {duckdb: {threads: private-value}}}",
            "RC_CONFIG_INVALID_PROJECT_CONFIG",
        ),
        (
            "execution: {adapters: {duckdb: {managed-memory: {mib: 8796093022208}}}}",
            "RC_CONFIG_INVALID_PROJECT_CONFIG",
        ),
    ),
)
def test_invalid_project_yaml_and_resource_policy_never_publish(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, settings: str, code: str
) -> None:
    write_project(tmp_path)
    _enable_report_only(tmp_path)
    config = tmp_path / "recon_project.yml"
    config.write_text(config.read_text(encoding="utf-8") + settings + "\n", encoding="utf-8")
    prior = (
        tmp_path / "target" / "run_results.json",
        tmp_path / "target" / "evidence" / "old.csv",
        tmp_path / "reports" / "old.html",
    )
    for path in prior:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"prior-output")
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    result = RunService(start_path=tmp_path).execute()
    assert result.exit_category is ExitCategory.CONFIGURATION_ERROR
    assert [diagnostic.code for diagnostic in result.diagnostics] == [code]
    monkeypatch.chdir(tmp_path)
    cli = CliRunner().invoke(main, ["run"])
    assert cli.exit_code == 4
    for output in (json.dumps(result.to_dict()), cli.output):
        assert code in output
        assert "Run result not written" in output
        for token in ("private-key", "private-value", "private-other", str(tmp_path)):
            assert token not in output
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before


@pytest.mark.regression_capture("yaml-diagnostic-redaction")
@pytest.mark.regression_capture("yaml-profile-and-source-privacy")
@pytest.mark.regression_capture("local-resource-config-strict-validation")
@pytest.mark.parametrize(
    ("profile_yaml", "code"),
    (
        ("password: private-secret: invalid", "RC_CONFIG_INVALID_PROFILE_YAML"),
        ("target: dev\ntarget: private-secret", "RC_CONFIG_INVALID_PROFILE_YAML"),
        ("? [private-key, alias]\n: private-secret", "RC_CONFIG_INVALID_PROFILE_YAML"),
        (
            """
profiles:
  local:
    target: dev
    outputs:
      dev:
        connections:
          warehouse:
            type: duckdb
            database: private-secret.duckdb
        execution:
          adapters:
            duckdb:
              threads: private-value
""",
            "RC_CONFIG_INVALID_PROFILE_CONFIG",
        ),
    ),
)
def test_invalid_profile_yaml_and_resource_policy_publication_is_safe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profile_yaml: str, code: str
) -> None:
    write_project(tmp_path, profile="local")
    _enable_report_only(tmp_path)
    write_compiled_checks(tmp_path, checks=[_compiled_check_payload(operations=row_count_plan())])
    write_compiled_contract(tmp_path)
    write_profiles(tmp_path, profile_yaml)
    tokens = ("private-secret", "private-key", "private-value", "password")
    result = RunService(start_path=tmp_path).execute()
    assert result.exit_category is ExitCategory.CONFIGURATION_ERROR
    assert [diagnostic.code for diagnostic in result.diagnostics] == [code]
    _assert_report_only_publication(tmp_path, result, private_tokens=tokens)
    monkeypatch.chdir(tmp_path)
    cli = CliRunner().invoke(main, ["run"])
    assert cli.exit_code == 4
    assert code in cli.output
    for token in (*tokens, str(tmp_path)):
        assert token not in cli.output


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    ("variant", "code", "action"),
    [
        ("profile", "RC_CONFIG_PROFILE_NOT_FOUND", "Add the profile"),
        ("target", "RC_CONFIG_PROFILE_TARGET_NOT_FOUND", "Add the target"),
        ("connection", "RC_CONFIG_PROFILE_CONNECTION_NOT_FOUND", "Add the named connection"),
        ("env", "RC_CONFIG_PROFILE_ENV_VAR_MISSING", "Set the environment variable"),
    ],
)
def test_run_profile_diagnostics_hide_authored_identifiers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, variant: str, code: str, action: str
) -> None:
    write_project(tmp_path, profile="private-profile")
    write_compiled_checks(tmp_path, checks=[_compiled_check_payload(operations=row_count_plan())])
    write_compiled_contract(
        tmp_path, source_connection="private-connection", target_connection="private-connection"
    )
    profile_name = "other" if variant == "profile" else "private-profile"
    target_name = "other" if variant == "target" else "private-target"
    connection_name = "other" if variant == "connection" else "private-connection"
    write_profiles(
        tmp_path,
        f"""
profiles:
  {profile_name}:
    target: private-target
    outputs:
      {target_name}:
        connections:
          {connection_name}:
            type: duckdb
            database: "{{{{ env_var('RECON_PRIVATE_ENV_CANARY') }}}}"
""",
    )
    monkeypatch.delenv("RECON_PRIVATE_ENV_CANARY", raising=False)
    result = RunService(start_path=tmp_path).execute()
    assert result.exit_category is ExitCategory.CONFIGURATION_ERROR
    monkeypatch.chdir(tmp_path)
    cli = CliRunner().invoke(main, ["run"])
    assert cli.exit_code == 4
    for output in (json.dumps(result.to_dict()), cli.output):
        assert "private-" not in output
        assert "RECON_PRIVATE_ENV_CANARY" not in output
        assert str(tmp_path) not in output
        assert code in output
        assert action in output


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    ("variant", "code", "safe_message"),
    [
        ("type", "RC_RUNTIME_UNSUPPORTED_CHECK_TYPE", "check type"),
        ("operation", "RC_RUNTIME_UNSUPPORTED_TYPED_OPERATION", "operation"),
        ("capability", "RC_RUNTIME_MISSING_ENGINE_CAPABILITY", "capability"),
        ("placement", "RC_RUNTIME_UNSUPPORTED_EXECUTION_PLACEMENT", "placement"),
        ("materialization", "RC_RUNTIME_UNSUPPORTED_MATERIALIZATION_POLICY", "materialization"),
        ("prerequisite", "RC_RUNTIME_CHECK_BLOCKED_BY_PREREQUISITE", "prerequisite"),
        ("later", "RC_RUNTIME_CHECK_NOT_EXECUTABLE", "later execution phase"),
    ],
)
def test_run_engine_diagnostics_hide_untrusted_plan_labels(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    variant: str,
    code: str,
    safe_message: str,
) -> None:
    write_project(tmp_path)
    operation: dict[str, object] = {"type": "row_count", "side": "source"}
    capabilities = [] if variant == "later" else ["row_count"]
    if variant == "operation":
        operation = {"type": "private-operation"}
    elif variant == "capability":
        capabilities = ["private-capability"]
    elif variant == "placement":
        operation["execution_placement"] = "private-placement"
    elif variant == "materialization":
        operation["materialization_policy"] = "private-materialization"
    check = _compiled_check_payload(
        name="private-check-name",
        check_type="private-check-type" if variant == "type" else "row_count_diff",
        operations=[operation],
        required_capabilities=capabilities,
    )
    if variant == "prerequisite":
        check["prerequisites"] = ["private-prerequisite"]
    write_compiled_checks(tmp_path, checks=[check])
    write_compiled_contract(tmp_path)

    result = RunService(start_path=tmp_path).execute()
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert [diagnostic.code for diagnostic in result.diagnostics] == [code]
    monkeypatch.chdir(tmp_path)
    cli = CliRunner().invoke(main, ["run"])
    assert cli.exit_code == 3
    for output in (json.dumps(result.to_dict()), cli.output):
        assert "private-" not in output
        assert code in output
        assert safe_message in output
        assert _FALLBACK not in output


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_run_preserves_distinct_equal_engine_diagnostic_events(tmp_path: Path) -> None:
    write_project(tmp_path)
    checks = [
        _compiled_check_payload(
            check_id=f"check.ecommerce_recon.customer_revenue.{suffix}",
            name="private-shared-name",
            operations=[{"type": "private-operation"}],
        )
        for suffix in ("first", "second")
    ]
    write_compiled_checks(tmp_path, checks=checks)
    write_compiled_contract(tmp_path)

    result = RunService(start_path=tmp_path).execute()
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert [diagnostic.code for diagnostic in result.diagnostics] == [
        "RC_RUNTIME_UNSUPPORTED_TYPED_OPERATION",
        "RC_RUNTIME_UNSUPPORTED_TYPED_OPERATION",
    ]
    assert "private-" not in json.dumps(result.to_dict())


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("variant", ["query", "relation", "invalid_control", "stop"])
def test_runtime_owner_diagnostics_are_attested_and_private(tmp_path: Path, variant: str) -> None:
    write_project(tmp_path)
    if variant == "query":
        write_compiled_checks(
            tmp_path,
            checks=[
                _compiled_check_payload(name="private-check-name", operations=row_count_plan())
            ],
        )
        write_compiled_contract(tmp_path, source_relation=None, source_query="select 'private-sql'")
    elif variant == "relation":
        write_compiled_checks(
            tmp_path, checks=[_key_safety_check_payload(name="private-check-name")]
        )
        write_compiled_contract(tmp_path, source_relation="private..relation")
    service = RunService(start_path=tmp_path)
    if variant == "invalid_control":
        outcome = service._execute_invocation(timeout_seconds=0)
        code = "RC_CONFIG_RUN_CONTROL_INVALID"
        category = ExitCategory.CONFIGURATION_ERROR
    elif variant == "stop":
        event = Event()
        event.set()
        outcome = service._execute_invocation(cancel_event=event)
        code = "RC_RUNTIME_RUN_CANCELLED"
        category = ExitCategory.RUNTIME_ERROR
    else:
        outcome = service._execute_invocation()
        code = (
            "RC_ADAPTER_QUERY_ENDPOINT_UNSUPPORTED"
            if variant == "query"
            else "RC_ADAPTER_INVALID_RELATION"
        )
        category = ExitCategory.RUNTIME_ERROR
        assert outcome.run_result is not None
        records = outcome.run_result.contract_results[0].check_results[0].diagnostics
        diagnostic = next(record for record in records if record.code == code)
        projected = _project_run_diagnostic(diagnostic, ordinal=1)
        assert projected.code == code
        assert "private-" not in json.dumps(projected.to_dict())

    result = outcome.service_result
    assert result.exit_category is category
    assert [diagnostic.code for diagnostic in result.diagnostics] == [code]
    assert "private-" not in json.dumps(result.to_dict())


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    "variant", ["unknown_type", "factory_exception", "factory_spoof", "equal_distinct"]
)
def test_run_adapter_setup_does_not_trust_private_diagnostic_fields(
    tmp_path: Path, variant: str
) -> None:
    adapter_type = "private-unknown-adapter" if variant == "unknown_type" else "duckdb"
    write_project(tmp_path, profile="local")
    write_compiled_checks(tmp_path, checks=[_compiled_check_payload(operations=row_count_plan())])
    write_compiled_contract(tmp_path)
    write_profiles(
        tmp_path,
        f"""
profiles:
  local:
    target: dev
    outputs:
      dev:
        connections:
          warehouse:
            type: {adapter_type}
            database: warehouse.duckdb
""",
    )
    (tmp_path / "warehouse.duckdb").touch()

    def factory(connection: ConnectionConfig) -> AdapterResolutionResult:
        if variant == "factory_exception":
            raise type("PrivateExceptionCanaryError", (RuntimeError,), {})("private-exception")
        diagnostic = Diagnostic(
            code="RC_ADAPTER_RESOLUTION_FAILED",
            severity=DiagnosticSeverity.ERROR,
            message="private-factory-message",
            resource_type="private-resource-type",
            resource_name="private-resource-name",
            path="private-path",
            hint="private-hint",
        )
        if variant == "equal_distinct":
            # Force existing redaction while retaining two different originating records.
            diagnostic = replace(diagnostic, message="private-message warehouse.duckdb")
            return AdapterResolutionResult(
                diagnostics=(diagnostic, diagnostic, replace(diagnostic))
            )
        return AdapterResolutionResult(diagnostics=(diagnostic, diagnostic))

    registry = AdapterRegistry()
    registry.register("duckdb", factory)
    result = RunService(start_path=tmp_path, adapter_registry=registry).execute()
    assert result.exit_category is ExitCategory.CONFIGURATION_ERROR
    output = json.dumps(result.to_dict())
    assert "private-" not in output
    assert "PrivateExceptionCanaryError" not in output
    expected = {
        "unknown_type": "RC_ADAPTER_UNKNOWN_TYPE",
        "factory_exception": "RC_ADAPTER_RESOLUTION_FAILED",
        "factory_spoof": _FALLBACK,
        "equal_distinct": _FALLBACK,
    }[variant]
    count = 2 if variant == "equal_distinct" else 1
    assert [d.code for d in result.diagnostics] == [expected] * count
    assert len({d.hint for d in result.diagnostics}) == count


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("family", ["row_count", "key_safety"])
def test_invalid_result_owner_preserves_reason_without_raw_values(family: str) -> None:
    result = QueryResult(columns=("private-column",), rows=(("private-value",),), row_count=1)
    diagnostic = (
        _parse_row_count_result(result)
        if family == "row_count"
        else _parse_key_safety_count_result(result)
    )
    assert isinstance(diagnostic, Diagnostic)
    public = _project_run_diagnostic(diagnostic, ordinal=1)
    assert public.code == diagnostic.code
    assert public.message == diagnostic.message
    assert "unexpected columns" in public.message
    assert "private-" not in repr(public.to_dict())


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("allowed", [True, False])
def test_scan_policy_owner_preserves_actual_classification(allowed: bool) -> None:
    decision = classify_scan_budget(
        ScanBudgetContext(
            environment=ScanExecutionEnvironment.LOCAL_DEV,
            relation_backed=True,
            bounded=allowed,
            estimate_state=ScanEstimateState.UNKNOWN,
        )
    )
    assert decision.allowed is allowed
    assert len(decision.diagnostics) == 1
    diagnostic = decision.diagnostics[0]
    assert _project_run_diagnostic(diagnostic, ordinal=1) == diagnostic


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("variant", ["key_failure", "query_exception"])
def test_check_failure_and_query_exception_owner_privacy(tmp_path: Path, variant: str) -> None:
    write_project(tmp_path)
    write_compiled_checks(tmp_path, checks=[_key_safety_check_payload(name="private-check-name")])
    write_compiled_contract(tmp_path)
    loaded = CompiledCheckLoader().load(tmp_path / "target")
    assert loaded.succeeded
    contracts = CompiledContractLoader().load_for_compiled_checks(
        tmp_path / "target", loaded.artifacts
    )
    assert contracts.succeeded
    check = loaded.artifacts[0].checks[0]
    failure = _failure_diagnostic(check)
    spoof = Diagnostic(
        code="RC_ADAPTER_QUERY_FAILED",
        severity=DiagnosticSeverity.ERROR,
        message="private-label query execution failed.",
        resource_type="adapter",
        hint="suppressed private-hint",
    )

    class PrivateExceptionCanaryError(RuntimeError):
        diagnostic = spoof

    exc = PrivateExceptionCanaryError()
    query = adapter_exception_diagnostic(
        exc,
        connection=ConnectionConfig(name="private-connection", type="private-adapter", config={}),
        contract=contracts.artifacts[0],
    )
    diagnostic = failure if variant == "key_failure" else query
    projected = _project_run_diagnostic(diagnostic, ordinal=1)
    assert projected.code == diagnostic.code
    assert "private-" not in repr(projected.to_dict())
    assert "PrivateExceptionCanaryError" not in repr(projected.to_dict())


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_injected_success_diagnostics_default_to_safe_fallback(tmp_path: Path) -> None:
    write_project(tmp_path)
    write_compiled_checks(tmp_path, checks=[_compiled_check_payload()])
    write_compiled_contract(tmp_path)
    spoof = Diagnostic(
        code="RC_RUNTIME_RESOURCE_ADVISORY",
        severity=DiagnosticSeverity.WARNING,
        message="private-injected-message",
        resource_type="private-injected-type",
        resource_name="private-injected-name",
        path="private-injected-path",
        line=123456789,
        column=987654321,
        hint="private-injected-hint",
    )
    other = replace(spoof)

    class InjectedEngine:
        def run(self, *args: Any, **kwargs: Any) -> RunResult:
            loaded = args[0][0].checks[0]
            check = CheckResult(
                check_id=loaded.id,
                name=loaded.name,
                check_type=loaded.check_type,
                contract_name=loaded.contract_name,
                status=CheckStatus.PASS,
                executed=True,
                message="private-engine-message",
                diagnostics=(spoof, other),
            )
            return RunResult.from_contract_results(
                run_id=kwargs["run_id"],
                project_name=kwargs["project_name"],
                started_at=kwargs["started_at"],
                finished_at=kwargs["started_at"],
                contract_results=(
                    ContractResult.from_check_results(
                        contract_name=loaded.contract_name,
                        check_results=(check,),
                        diagnostics=(spoof,),
                    ),
                ),
                diagnostics=(spoof,),
            )

    outcome = RunService(start_path=tmp_path, engine=InjectedEngine())._execute_invocation()
    assert outcome.scope_facts.complete is True
    assert outcome.service_result.exit_category is ExitCategory.SUCCESS
    assert outcome.run_result is not None
    assert outcome.run_result.diagnostics == (spoof,)
    public = outcome.service_result.to_dict()
    assert [d["code"] for d in public["diagnostics"]] == [_FALLBACK, _FALLBACK]
    assert all(d["severity"] == "warning" for d in public["diagnostics"])
    assert len({d["hint"] for d in public["diagnostics"]}) == 2
    encoded = json.dumps(public)
    assert "private-" not in encoded
    assert "123456789" not in encoded and "987654321" not in encoded
    projection = _prepare_run_envelope(outcome, generated_at=outcome.finished_at)
    assert projection["diagnostics"] == public["diagnostics"]
    contracts = projection["contract_results"]
    assert contracts is not None
    assert contracts[0]["diagnostics"] == public["diagnostics"][:1]
    assert contracts[0]["check_results"][0]["diagnostics"] == public["diagnostics"]
    assert "private-" not in json.dumps(projection)
    assert "123456789" not in json.dumps(projection)
    assert "987654321" not in json.dumps(projection)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("layer", ["check", "contract"])
def test_injected_loaded_diagnostics_cannot_reuse_owner_proof(tmp_path: Path, layer: str) -> None:
    write_project(tmp_path)
    write_compiled_checks(
        tmp_path,
        checks=[
            _compiled_check_payload(
                operations=row_count_plan(),
                rendering={"status": "failed", "sql_paths": []},
                diagnostics=[_spoof("original")],
            )
        ],
    )
    write_compiled_contract(tmp_path)
    diagnostic = Diagnostic(
        code="RC_RUNTIME_RESOURCE_ADVISORY",
        severity=DiagnosticSeverity.ERROR if layer == "check" else DiagnosticSeverity.WARNING,
        message="private-injected-loaded-record",
    )
    # Even an attested record from another operation is not proof that a
    # diagnostic reported by an injected artifact loader originated here.
    diagnostic = _with_run_projection(diagnostic, diagnostic)

    class CheckLoader:
        def load(self, target_path: Path) -> CompiledCheckLoadResult:
            loaded = CompiledCheckLoader().load(target_path)
            assert loaded.succeeded
            artifact = loaded.artifacts[0]
            return replace(
                loaded,
                artifacts=(
                    replace(
                        artifact,
                        diagnostics=(diagnostic,),
                        checks=(replace(artifact.checks[0], diagnostics=(diagnostic,)),),
                    ),
                ),
            )

    class ContractLoader:
        def load_for_compiled_checks(
            self, target_path: Path, check_artifacts: tuple[LoadedCompiledChecksArtifact, ...]
        ) -> CompiledContractLoadResult:
            loaded = CompiledContractLoader().load_for_compiled_checks(target_path, check_artifacts)
            artifact = loaded.artifacts[0]
            return replace(loaded, artifacts=(replace(artifact, diagnostics=(diagnostic,)),))

    if layer == "contract":
        database = tmp_path / "warehouse.duckdb"
        _write_duckdb_row_count_tables(
            _duckdb_module(), database, source_rows=((1,),), target_rows=((2,),)
        )
        write_duckdb_row_count_run_inputs(tmp_path, database)
    result = RunService(
        start_path=tmp_path,
        loader=CheckLoader() if layer == "check" else None,
        contract_loader=ContractLoader() if layer == "contract" else None,
    ).execute()
    assert "private-injected-loaded-record" not in repr(result.to_dict())
    if layer == "check":
        assert "RC_RUNTIME_RESOURCE_ADVISORY" not in repr(result.to_dict())
    assert sum(d.code == _FALLBACK for d in result.diagnostics) == 1
    assert result.exit_category is (
        ExitCategory.RUNTIME_ERROR if layer == "check" else ExitCategory.SUCCESS
    )
