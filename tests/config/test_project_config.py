from pathlib import Path

import pytest

from recon_core.config import ConfiguredPath, PathOrigin, ProjectConfig, load_project_config
from recon_core.config._evidence_policy import _EvidenceClass
from recon_core.diagnostics import DiagnosticSeverity


def write_project_config(tmp_path: Path, content: str) -> Path:
    project_file = tmp_path / "recon_project.yml"
    project_file.write_text(content, encoding="utf-8")
    return project_file


def test_load_project_config_applies_documented_defaults(tmp_path: Path) -> None:
    project_file = write_project_config(tmp_path, "name: ecommerce_recon\n")

    result = load_project_config(project_file)

    assert result.succeeded
    assert result.diagnostics == ()
    assert result.config == ProjectConfig(
        name="ecommerce_recon",
        version=None,
        config_version=1,
        profile=None,
        contract_paths=("contracts",),
        sample_policy_paths=("sample_policies",),
        tolerance_policy_paths=("tolerances",),
        schema_policy_paths=("schema_policies",),
        check_pack_paths=("check_packs",),
        macro_paths=("macros",),
        target_path="target",
        report_path="reports",
        state_path="state",
    )


def test_load_project_config_preserves_default_resource_path_origins(
    tmp_path: Path,
) -> None:
    project_file = write_project_config(tmp_path, "name: ecommerce_recon\n")

    result = load_project_config(project_file)

    assert result.succeeded
    assert result.config is not None
    assert result.config.path_entries_for("contract-paths") == (
        ConfiguredPath(
            value="contracts",
            origin=PathOrigin.DEFAULTED,
            field_name="contract-paths",
        ),
    )
    assert result.config.path_entries_for("check-pack-paths") == (
        ConfiguredPath(
            value="check_packs",
            origin=PathOrigin.DEFAULTED,
            field_name="check-pack-paths",
        ),
    )
    assert result.config.path_entries_for("macro-paths") == (
        ConfiguredPath(
            value="macros",
            origin=PathOrigin.DEFAULTED,
            field_name="macro-paths",
        ),
    )


def test_load_project_config_preserves_authored_resource_path_origins(
    tmp_path: Path,
) -> None:
    project_file = write_project_config(
        tmp_path,
        """
name: finance_recon
contract-paths:
  - recon_contracts
  - shared/contracts
check-pack-paths:
  - packs
macro-paths:
  - sql_helpers
""".lstrip(),
    )

    result = load_project_config(project_file)

    assert result.succeeded
    assert result.config is not None
    assert result.config.path_entries_for("contract-paths") == (
        ConfiguredPath(
            value="recon_contracts",
            origin=PathOrigin.AUTHORED,
            field_name="contract-paths",
        ),
        ConfiguredPath(
            value="shared/contracts",
            origin=PathOrigin.AUTHORED,
            field_name="contract-paths",
        ),
    )
    assert result.config.path_entries_for("check-pack-paths") == (
        ConfiguredPath(
            value="packs",
            origin=PathOrigin.AUTHORED,
            field_name="check-pack-paths",
        ),
    )
    assert result.config.path_entries_for("sample-policy-paths") == (
        ConfiguredPath(
            value="sample_policies",
            origin=PathOrigin.DEFAULTED,
            field_name="sample-policy-paths",
        ),
    )
    assert result.config.path_entries_for("macro-paths") == (
        ConfiguredPath(
            value="sql_helpers",
            origin=PathOrigin.AUTHORED,
            field_name="macro-paths",
        ),
    )


def test_load_project_config_maps_hyphenated_yaml_keys_to_snake_case_fields(
    tmp_path: Path,
) -> None:
    project_file = write_project_config(
        tmp_path,
        """
name: finance_recon
version: 0.2.0
config-version: 1
profile: dev
contract-paths:
  - recon_contracts
sample-policy-paths:
  - policies/samples
tolerance-policy-paths:
  - policies/tolerances
schema-policy-paths:
  - policies/schemas
check-pack-paths:
  - packs
macro-paths:
  - macros
target-path: build/target
report-path: build/reports
state-path: build/state
""".lstrip(),
    )

    result = load_project_config(project_file)

    assert result.succeeded
    assert result.config is not None
    assert result.config.name == "finance_recon"
    assert result.config.version == "0.2.0"
    assert result.config.config_version == 1
    assert result.config.profile == "dev"
    assert result.config.contract_paths == ("recon_contracts",)
    assert result.config.sample_policy_paths == ("policies/samples",)
    assert result.config.tolerance_policy_paths == ("policies/tolerances",)
    assert result.config.schema_policy_paths == ("policies/schemas",)
    assert result.config.check_pack_paths == ("packs",)
    assert result.config.macro_paths == ("macros",)
    assert result.config.target_path == "build/target"
    assert result.config.report_path == "build/reports"
    assert result.config.state_path == "build/state"


@pytest.mark.regression_capture("yaml-diagnostic-redaction")
def test_load_project_config_reports_invalid_yaml(tmp_path: Path) -> None:
    project_file = write_project_config(
        tmp_path, "name: ecommerce_recon\nprofile: local: secret-profile\n"
    )

    result = load_project_config(project_file)

    assert not result.succeeded
    assert result.config is None
    assert len(result.diagnostics) == 1

    diagnostic = result.diagnostics[0]
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_YAML"
    assert diagnostic.severity is DiagnosticSeverity.ERROR
    assert diagnostic.message == "Invalid YAML in project config."
    assert diagnostic.path == str(project_file)
    assert diagnostic.line is not None
    assert diagnostic.column is not None
    assert diagnostic.hint is not None
    assert "secret-profile" not in diagnostic.message


@pytest.mark.regression_capture("yaml-loader-duplicate-key-protection")
def test_load_project_config_reports_duplicate_yaml_keys(tmp_path: Path) -> None:
    project_file = write_project_config(
        tmp_path,
        """
name: ecommerce_recon
name: finance_recon
""".lstrip(),
    )

    result = load_project_config(project_file)

    assert not result.succeeded
    assert result.config is None
    assert len(result.diagnostics) == 1

    diagnostic = result.diagnostics[0]
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_YAML"
    assert diagnostic.severity is DiagnosticSeverity.ERROR
    assert diagnostic.path == str(project_file)
    assert diagnostic.line is not None
    assert diagnostic.column is not None
    assert diagnostic.message == "Invalid YAML in project config: duplicate YAML key."


@pytest.mark.regression_capture("yaml-loader-duplicate-key-protection")
def test_load_project_config_reports_unhashable_yaml_mapping_key(tmp_path: Path) -> None:
    project_file = write_project_config(
        tmp_path,
        """
? [name, alias]
: ecommerce_recon
""".lstrip(),
    )

    result = load_project_config(project_file)

    assert not result.succeeded
    assert result.config is None
    assert len(result.diagnostics) == 1

    diagnostic = result.diagnostics[0]
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_YAML"
    assert diagnostic.severity is DiagnosticSeverity.ERROR
    assert diagnostic.path == str(project_file)
    assert diagnostic.line is not None
    assert diagnostic.column is not None
    assert diagnostic.message == "Invalid YAML in project config: unsupported YAML mapping key."


def test_load_project_config_reports_non_mapping_yaml(tmp_path: Path) -> None:
    project_file = write_project_config(tmp_path, "- ecommerce_recon\n")

    result = load_project_config(project_file)

    diagnostic = result.diagnostics[0]
    assert not result.succeeded
    assert result.config is None
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert diagnostic.path == str(project_file)
    assert "top-level mapping" in diagnostic.message


def test_load_project_config_reports_unreadable_config_path(tmp_path: Path) -> None:
    result = load_project_config(tmp_path)

    assert not result.succeeded
    assert result.config is None
    assert len(result.diagnostics) == 1

    diagnostic = result.diagnostics[0]
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert diagnostic.severity is DiagnosticSeverity.ERROR
    assert diagnostic.path == str(tmp_path)
    assert "Could not read project config file" in diagnostic.message
    assert diagnostic.hint is not None


def test_load_project_config_reports_missing_required_name(tmp_path: Path) -> None:
    project_file = write_project_config(tmp_path, "profile: dev\n")

    result = load_project_config(project_file)

    diagnostic = result.diagnostics[0]
    assert not result.succeeded
    assert result.config is None
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert diagnostic.path == str(project_file)
    assert "name" in diagnostic.message


def test_load_project_config_reports_wrong_field_type(tmp_path: Path) -> None:
    project_file = write_project_config(
        tmp_path,
        """
name: ecommerce_recon
contract-paths: contracts
""".lstrip(),
    )

    result = load_project_config(project_file)

    diagnostic = result.diagnostics[0]
    assert not result.succeeded
    assert result.config is None
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert diagnostic.path == str(project_file)
    assert "contract-paths" in diagnostic.message
    assert diagnostic.hint is not None


def test_load_project_config_reports_unsupported_config_version(tmp_path: Path) -> None:
    project_file = write_project_config(
        tmp_path,
        """
name: ecommerce_recon
config-version: 2
""".lstrip(),
    )

    result = load_project_config(project_file)

    diagnostic = result.diagnostics[0]
    assert not result.succeeded
    assert result.config is None
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert diagnostic.path == str(project_file)
    assert "config-version" in diagnostic.message
    assert "1" in diagnostic.message
    assert diagnostic.hint is not None


def test_load_project_config_reports_unknown_field(tmp_path: Path) -> None:
    project_file = write_project_config(
        tmp_path,
        """
name: ecommerce_recon
unexpected-setting: true
""".lstrip(),
    )

    result = load_project_config(project_file)

    diagnostic = result.diagnostics[0]
    assert not result.succeeded
    assert result.config is None
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert diagnostic.path == str(project_file)
    assert "unexpected-setting" in diagnostic.message


@pytest.mark.parametrize(
    "settings",
    [
        "",
        "execution: {}\n",
        "execution:\n  adapters: {}\n",
        "execution:\n  adapters:\n    duckdb: {}\n",
    ],
)
def test_local_resource_policy_defaults(tmp_path: Path, settings: str) -> None:
    result = load_project_config(write_project_config(tmp_path, "name: recon\n" + settings))
    baseline = load_project_config(write_project_config(tmp_path, "name: recon\n"))
    assert result.succeeded
    assert result.config == baseline.config
    assert result.config is not None
    assert result.config._execution_adapter_defaults == {}


@pytest.mark.regression_capture("local-resource-config-strict-validation")
def test_local_resource_policy_values(tmp_path: Path) -> None:
    project_file = write_project_config(
        tmp_path,
        """name: recon
execution:
  adapters:
    duckdb:
      max-database-mib: 8796093022207
      warn-estimated-input-rows: 9223372036854775807
      managed-memory: {mib: 8192}
      threads: 8
      spill: {mib: 20480}
      scratch-directory: private-scratch
""",
    )
    result = load_project_config(project_file)
    assert result.succeeded
    assert result.config is not None
    policy = result.config._execution_adapter_defaults["duckdb"].policy
    mib = 1 << 20
    assert policy.max_database_bytes == 8796093022207 * mib
    assert policy.warn_estimated_input_rows == (1 << 63) - 1
    assert policy.managed_memory_bytes == 8192 * mib
    assert policy.threads == 8
    assert policy.spill_bytes == 20480 * mib
    assert policy.managed_memory_percent is None
    assert policy.spill_percent is None
    assert policy.scratch_directory == "private-scratch"
    assert not (tmp_path / "private-scratch").exists()
    assert "private-scratch" not in repr(result.config)


@pytest.mark.parametrize(
    "field",
    [
        "max-database-mib",
        "warn-estimated-input-rows",
        "managed-memory",
        "threads",
        "spill",
    ],
)
@pytest.mark.parametrize("value", ["0", "-1", "true", "1.0", "'1'", "null", "9223372036854775808"])
def test_local_resource_policy_invalid_integer(tmp_path: Path, field: str, value: str) -> None:
    setting = f"{{mib: {value}}}" if field in {"managed-memory", "spill"} else value
    project_file = write_project_config(
        tmp_path, f"name: recon\nexecution:\n  adapters:\n    duckdb:\n      {field}: {setting}\n"
    )
    result = load_project_config(project_file)
    assert not result.succeeded
    assert result.config is None
    assert result.diagnostics[0].code == "RC_CONFIG_INVALID_PROJECT_CONFIG"


@pytest.mark.parametrize(
    "field",
    [
        "max-database-mib",
        "managed-memory",
        "spill",
    ],
)
@pytest.mark.regression_capture("local-resource-config-strict-validation")
def test_local_resource_policy_mib_overflow(tmp_path: Path, field: str) -> None:
    value = "{mib: 8796093022208}" if field in {"managed-memory", "spill"} else "8796093022208"
    project_file = write_project_config(
        tmp_path,
        f"name: recon\nexecution:\n  adapters:\n    duckdb:\n      {field}: {value}\n",
    )
    assert not load_project_config(project_file).succeeded


@pytest.mark.parametrize(
    "settings",
    [
        "execution: null\n",
        "execution: []\n",
        "execution: {PRIVATE_SENTINEL: true}\n",
        "execution: {1: true}\n",
        "execution: {adapters: null}\n",
        "execution: {adapters: []}\n",
        "execution: {adapters: {PRIVATE_SENTINEL: true}}\n",
        "execution: {adapters: {duckdb: null}}\n",
        "execution: {adapters: {duckdb: []}}\n",
        "execution: {adapters: {duckdb: {PRIVATE_SENTINEL: true}}}\n",
        "execution: {adapters: {duckdb: {1: true}}}\n",
        "execution: {adapters: {duckdb: {scratch-directory: null}}}\n",
        "execution: {adapters: {duckdb: {scratch-directory: 1}}}\n",
        "execution: {adapters: {duckdb: {scratch-directory: ''}}}\n",
        "execution: {adapters: {duckdb: {scratch-directory: '   '}}}\n",
        "execution: {adapters: {duckdb: {scratch-directory: [PRIVATE_SENTINEL]}}}\n",
        "execution: {adapters: {duckdb: {threads: PRIVATE_SENTINEL}}}\n",
        "execution: {adapters: {duckdb: {memory-reserve-mib: 1}}}\n",
        "execution: {adapters: {duckdb: {disk-reserve-mib: 1}}}\n",
    ],
)
@pytest.mark.regression_capture("local-resource-config-strict-validation")
def test_local_resource_policy_invalid_mapping(tmp_path: Path, settings: str) -> None:
    result = load_project_config(write_project_config(tmp_path, "name: recon\n" + settings))
    assert not result.succeeded
    assert result.config is None
    assert result.diagnostics[0].code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert "PRIVATE_SENTINEL" not in repr(result.diagnostics)


@pytest.mark.regression_capture("yaml-loader-duplicate-key-protection")
def test_local_resource_policy_duplicate_key(tmp_path: Path) -> None:
    result = load_project_config(
        write_project_config(
            tmp_path,
            "name: recon\nexecution: {adapters: {duckdb: {threads: 1, threads: 2}}}\n",
        )
    )
    assert not result.succeeded
    assert result.diagnostics[0].code == "RC_CONFIG_INVALID_PROJECT_YAML"


@pytest.mark.parametrize(
    "settings",
    [
        "execution: {adapters: {}}",
        "execution: {adapters: {duckdb: {}}}",
        "execution: {adapters: {duckdb: {managed-memory: auto, spill: auto}}}",
        "execution: {adapters: {duckdb: {managed-memory: {percent: 1}}}}",
        "execution: {adapters: {duckdb: {managed-memory: {percent: 100}}}}",
        "execution: {adapters: {duckdb: {spill: {percent: 90}}}}",
        "execution: {adapters: {duckdb: {managed-memory: {mib: 65536}, threads: 8}}}",
        "execution: {adapters: {duckdb: {spill: {mib: 8796093022207}}}}",
        "execution: {adapters: {duckdb: {threads: auto, scratch-directory: auto}}}",
        "execution: {adapters: {duckdb: {max-database-mib: none}}}",
        "execution: {adapters: {duckdb: {warn-estimated-input-rows: none}}}",
    ],
)
@pytest.mark.regression_capture("local-resource-config-strict-validation")
def test_scoped_resource_policy_accepts_documented_modes(tmp_path: Path, settings: str) -> None:
    result = load_project_config(write_project_config(tmp_path, f"name: recon\n{settings}\n"))

    assert result.succeeded
    assert result.config is not None
    assert result.diagnostics == ()


@pytest.mark.parametrize(
    "setting",
    [
        "managed-memory: {percent: 0}",
        "managed-memory: {percent: 101}",
        "managed-memory: {percent: -1}",
        "managed-memory: {percent: true}",
        "managed-memory: {percent: 1.0}",
        "managed-memory: {percent: '1'}",
        "managed-memory: {percent: null}",
        "managed-memory: {percent: 75, mib: 1024}",
        "managed-memory: {}",
        "managed-memory: null",
        "managed-memory: PRIVATE_SENTINEL",
        "spill: {percent: 101}",
        "spill: {mib: 0}",
        "spill: {mib: 8796093022208}",
        "spill: {mib: 10, percent: 20}",
        "threads: 0",
        "threads: true",
        "threads: '8'",
        "threads: null",
        "scratch-directory: ''",
        "scratch-directory: null",
        "scratch-directory: [PRIVATE_SENTINEL]",
        "max-database-mib: 0",
        "warn-estimated-input-rows: 9223372036854775808",
        "PRIVATE_SENTINEL: 1",
    ],
)
@pytest.mark.regression_capture("local-resource-config-strict-validation")
def test_scoped_resource_policy_rejects_invalid_modes_without_leak(
    tmp_path: Path, setting: str
) -> None:
    result = load_project_config(
        write_project_config(
            tmp_path,
            f"name: recon\nexecution: {{adapters: {{duckdb: {{{setting}}}}}}}\n",
        )
    )

    assert not result.succeeded
    assert result.config is None
    assert result.diagnostics[0].code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert "PRIVATE_SENTINEL" not in repr(result.diagnostics)


@pytest.mark.parametrize(
    "settings",
    [
        "execution: {adapters: {PRIVATE_SENTINEL: {}}}",
        "execution: {adapters: {duckdb: null}}",
        "execution: {adapters: []}",
        "execution: {connections: {legacy: {}}}",
        "execution: {scan-budget: {local: {threads: 2}}}",
    ],
)
@pytest.mark.regression_capture("local-resource-config-strict-validation")
def test_scoped_resource_policy_rejects_wrong_envelope(tmp_path: Path, settings: str) -> None:
    result = load_project_config(write_project_config(tmp_path, f"name: recon\n{settings}\n"))

    assert not result.succeeded
    assert result.config is None
    assert result.diagnostics[0].code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert "PRIVATE_SENTINEL" not in repr(result.diagnostics)


@pytest.mark.regression_capture("yaml-loader-duplicate-key-protection")
def test_scoped_resource_policy_rejects_duplicate_mode_key(tmp_path: Path) -> None:
    result = load_project_config(
        write_project_config(
            tmp_path,
            "name: recon\n"
            "execution: {adapters: {duckdb: {managed-memory: {percent: 75, percent: 80}}}}\n",
        )
    )

    assert not result.succeeded
    assert result.diagnostics[0].code == "RC_CONFIG_INVALID_PROJECT_YAML"


@pytest.mark.parametrize(
    "settings",
    [
        pytest.param("", id="absent"),
        pytest.param("evidence: {}\n", id="empty"),
        pytest.param(
            "evidence: {mode: local_artifacts, report: disabled, failure-details: disabled}\n",
            id="explicit-default",
        ),
    ],
)
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_project_evidence_policy_contract(tmp_path: Path, settings: str) -> None:
    result = load_project_config(write_project_config(tmp_path, "name: recon\n" + settings))
    assert result.succeeded
    assert result.config is not None
    assert result.config.config_version == 1
    policy = result.config._evidence_policy
    assert policy.mode.value == "local_artifacts"
    assert policy.report.value == policy.failure_details.value == "disabled"
    assert tuple(item.value for item in policy.data_classes) == (
        "keys",
        "counts",
        "aggregates",
        "differences",
    )
    assert (
        policy.limits.rows_per_check,
        policy.limits.rows_per_run,
        policy.limits.bytes_per_check,
        policy.limits.bytes_per_run,
        policy.limits.value_bytes,
    ) == (100, 1000, 1048576, 8388608, 4096)
    assert not any(policy.permits(kind) for kind in _EvidenceClass)


@pytest.mark.parametrize("report", ["disabled", "optional", "required"])
@pytest.mark.parametrize("details", ["disabled", "optional", "required"])
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_project_evidence_writer_requirements(tmp_path: Path, report: str, details: str) -> None:
    result = load_project_config(
        write_project_config(
            tmp_path,
            f"name: recon\nevidence: {{report: {report}, failure-details: {details}}}\n",
        )
    )
    assert result.succeeded
    assert result.config is not None
    policy = result.config._evidence_policy
    assert policy.mode.value == "local_artifacts"
    assert policy.report.value == report
    assert policy.failure_details.value == details
    assert all(policy.permits(kind) == (details != "disabled") for kind in _EvidenceClass)


@pytest.mark.parametrize("mask", range(16), ids=[f"classes-{mask:02x}" for mask in range(16)])
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_project_evidence_class_subsets(tmp_path: Path, mask: int) -> None:
    canonical = ("keys", "counts", "aggregates", "differences")
    selected = tuple(name for i, name in enumerate(canonical) if mask & (1 << i))
    authored = ", ".join(reversed(selected))
    requirement = "optional" if selected else "disabled"
    result = load_project_config(
        write_project_config(
            tmp_path,
            f"name: recon\nevidence: {{failure-details: {requirement}, "
            f"data-classes: [{authored}]}}\n",
        )
    )
    assert result.succeeded
    assert result.config is not None
    policy = result.config._evidence_policy
    assert tuple(item.value for item in policy.data_classes) == selected
    assert tuple(kind.value for kind in _EvidenceClass if policy.permits(kind)) == selected


@pytest.mark.parametrize("limit", [1, 2**63 - 1], ids=["minimum", "maximum"])
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_project_evidence_terminal_only_and_limit_boundaries(tmp_path: Path, limit: int) -> None:
    result = load_project_config(
        write_project_config(
            tmp_path,
            "name: recon\nevidence:\n  mode: terminal_only\n  limits:\n"
            f"    rows-per-check: {limit}\n    rows-per-run: {limit}\n"
            f"    bytes-per-check: {limit}\n    bytes-per-run: {limit}\n"
            f"    value-bytes: {limit}\n",
        )
    )
    assert result.succeeded
    assert result.config is not None
    policy = result.config._evidence_policy
    assert policy.mode.value == "terminal_only"
    assert policy.report.value == policy.failure_details.value == "disabled"
    assert not any(policy.permits(kind) for kind in _EvidenceClass)
    assert (
        policy.limits.rows_per_check,
        policy.limits.rows_per_run,
        policy.limits.bytes_per_check,
        policy.limits.bytes_per_run,
        policy.limits.value_bytes,
    ) == (limit,) * 5


@pytest.mark.parametrize(
    "settings,message",
    [
        pytest.param("null", "Evidence settings must be a mapping.", id="null"),
        pytest.param("[]", "Evidence settings must be a mapping.", id="sequence"),
        pytest.param("true", "Evidence settings must be a mapping.", id="boolean"),
        pytest.param("PRIVATE_CANARY", "Evidence settings must be a mapping.", id="scalar"),
        pytest.param("{PRIVATE_CANARY: 1}", "Unknown or invalid evidence setting.", id="unknown"),
        pytest.param(
            "{permissions: private}", "Unknown or invalid evidence setting.", id="permissions"
        ),
        pytest.param("{sink: remote}", "Unknown or invalid evidence setting.", id="sink"),
        pytest.param("{mode: table_sink}", "Invalid evidence setting value.", id="mode"),
        pytest.param("{report: true}", "Invalid evidence setting value.", id="report-bool"),
        pytest.param("{report: null}", "Invalid evidence setting value.", id="report-null"),
        pytest.param(
            "{failure-details: PRIVATE_CANARY}", "Invalid evidence setting value.", id="detail-enum"
        ),
        pytest.param(
            "{mode: terminal_only, report: optional}",
            "Terminal-only mode requires disabled evidence writers.",
            id="terminal-report",
        ),
        pytest.param(
            "{mode: terminal_only, failure-details: required}",
            "Terminal-only mode requires disabled evidence writers.",
            id="terminal-detail",
        ),
        pytest.param(
            "{failure-details: optional, data-classes: []}",
            "Enabled failure details require authorized data classes.",
            id="empty-enabled-classes",
        ),
        pytest.param(
            "{data-classes: [keys, keys]}", "Duplicate evidence data class.", id="duplicate-class"
        ),
        pytest.param(
            "{data-classes: keys}", "Evidence data classes must be a list.", id="class-scalar"
        ),
        pytest.param(
            "{data-classes: null}", "Evidence data classes must be a list.", id="class-null"
        ),
        pytest.param(
            "{data-classes: [PRIVATE_CANARY]}", "Invalid evidence setting value.", id="class-enum"
        ),
        pytest.param("{limits: null}", "Evidence settings must be a mapping.", id="limits-null"),
        pytest.param(
            "{limits: {PRIVATE_CANARY: 1}}", "Unknown or invalid evidence setting.", id="limit-key"
        ),
    ],
)
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_project_evidence_policy_rejects_invalid_mapping(
    tmp_path: Path, settings: str, message: str
) -> None:
    result = load_project_config(
        write_project_config(tmp_path, f"name: recon\nevidence: {settings}\n")
    )
    assert not result.succeeded
    assert result.config is None
    assert len(result.diagnostics) == 1
    diagnostic = result.diagnostics[0]
    assert diagnostic.code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert diagnostic.message == message
    assert diagnostic.severity is DiagnosticSeverity.ERROR
    assert diagnostic.hint
    assert "PRIVATE_CANARY" not in repr(diagnostic)
    assert diagnostic._run_public is not None
    assert diagnostic._run_public.path is None
    assert "PRIVATE_CANARY" not in repr(diagnostic._run_public.to_dict())


@pytest.mark.parametrize(
    "field",
    ["rows-per-check", "rows-per-run", "bytes-per-check", "bytes-per-run", "value-bytes"],
)
@pytest.mark.parametrize("value", ["null", "true", "1.0", "'1'", "0", "-1", str(2**63)])
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_project_evidence_policy_rejects_invalid_limits(
    tmp_path: Path, field: str, value: str
) -> None:
    result = load_project_config(
        write_project_config(tmp_path, f"name: recon\nevidence: {{limits: {{{field}: {value}}}}}\n")
    )
    assert not result.succeeded
    assert result.config is None
    assert len(result.diagnostics) == 1
    assert result.diagnostics[0].code == "RC_CONFIG_INVALID_PROJECT_CONFIG"
    assert result.diagnostics[0].message == (
        "Evidence limits must be positive integers within the supported range."
    )


@pytest.mark.parametrize(
    "settings",
    [
        pytest.param("evidence: {}\nevidence: {}\n", id="top-level"),
        pytest.param("evidence: {report: disabled, report: required}\n", id="nested"),
        pytest.param("evidence: {limits: {rows-per-run: 1, rows-per-run: 2}}\n", id="limit"),
        pytest.param("evidence: {<<: {report: optional}, report: required}\n", id="merged"),
    ],
)
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_project_evidence_policy_rejects_duplicate_yaml(tmp_path: Path, settings: str) -> None:
    result = load_project_config(write_project_config(tmp_path, "name: recon\n" + settings))
    assert not result.succeeded
    assert result.config is None
    assert len(result.diagnostics) == 1
    assert result.diagnostics[0].code == "RC_CONFIG_INVALID_PROJECT_YAML"
    assert result.diagnostics[0].message == "Invalid YAML in project config: duplicate YAML key."
