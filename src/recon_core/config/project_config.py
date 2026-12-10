"""Project configuration loading."""

from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path

import yaml

from recon_core._yaml import (
    load_yaml_with_unique_keys,
    safe_yaml_error_message,
    yaml_error_position,
)
from recon_core.config._evidence_policy import (
    _EvidencePolicy,
    _InvalidEvidencePolicyError,
    _parse_evidence_policy,
)
from recon_core.config._execution_policy import _parse_project_execution
from recon_core.config._local_resource_policy import (
    _InvalidResourcePolicyError,
    _LocalResourceLayer,
)
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import _with_run_projection

INVALID_PROJECT_YAML = "RC_CONFIG_INVALID_PROJECT_YAML"
INVALID_PROJECT_CONFIG = "RC_CONFIG_INVALID_PROJECT_CONFIG"
SUPPORTED_CONFIG_VERSIONS = frozenset({1})

_ALLOWED_FIELDS = frozenset(
    {
        "name",
        "version",
        "config-version",
        "profile",
        "contract-paths",
        "sample-policy-paths",
        "tolerance-policy-paths",
        "schema-policy-paths",
        "check-pack-paths",
        "macro-paths",
        "target-path",
        "report-path",
        "state-path",
        "execution",
        "evidence",
    }
)

_PATH_LIST_DEFAULTS: dict[str, tuple[str, ...]] = {
    "contract-paths": ("contracts",),
    "sample-policy-paths": ("sample_policies",),
    "tolerance-policy-paths": ("tolerances",),
    "schema-policy-paths": ("schema_policies",),
    "check-pack-paths": ("check_packs",),
    "macro-paths": ("macros",),
}

_SCALAR_PATH_DEFAULTS: dict[str, str] = {
    "target-path": "target",
    "report-path": "reports",
    "state-path": "state",
}


class PathOrigin(StrEnum):
    """Where a project resource path came from."""

    DEFAULTED = "defaulted"
    AUTHORED = "authored"


@dataclass(frozen=True, slots=True)
class ConfiguredPath:
    """Project resource path with authoring origin metadata."""

    value: str
    origin: PathOrigin
    field_name: str


@dataclass(frozen=True, slots=True)
class ProjectConfig:
    """Typed project configuration from recon_project.yml."""

    name: str
    version: str | None
    config_version: int
    profile: str | None
    contract_paths: tuple[str, ...]
    sample_policy_paths: tuple[str, ...]
    tolerance_policy_paths: tuple[str, ...]
    schema_policy_paths: tuple[str, ...]
    check_pack_paths: tuple[str, ...]
    macro_paths: tuple[str, ...]
    target_path: str
    report_path: str
    state_path: str
    resource_path_entries: tuple[ConfiguredPath, ...] = field(
        default=(),
        compare=False,
        repr=False,
    )

    _execution_adapter_defaults: dict[str, _LocalResourceLayer] = field(
        default_factory=dict, repr=False, kw_only=True
    )

    _evidence_policy: _EvidencePolicy = field(default=_EvidencePolicy(), repr=False, kw_only=True)

    def path_entries_for(self, field_name: str) -> tuple[ConfiguredPath, ...]:
        """Return resource path entries for a project config field."""
        return tuple(
            entry for entry in self.resource_path_entries if entry.field_name == field_name
        )


@dataclass(frozen=True, slots=True)
class ProjectConfigLoadResult:
    """Result for project config loading."""

    config: ProjectConfig | None = None
    diagnostics: tuple[Diagnostic, ...] = ()

    @property
    def succeeded(self) -> bool:
        return self.config is not None and not self.diagnostics


def load_project_config(project_file: Path) -> ProjectConfigLoadResult:
    """Load and validate a Recon project config file."""
    try:
        raw_content = project_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ProjectConfigLoadResult(
            diagnostics=(
                _invalid_config_diagnostic(
                    project_file,
                    "Project config file does not exist.",
                    private_message=f"Project config file does not exist: {project_file}",
                    hint="Run this command from a Recon project directory.",
                ),
            )
        )
    except OSError as error:
        return ProjectConfigLoadResult(
            diagnostics=(
                _invalid_config_diagnostic(
                    project_file,
                    "Could not read project config file.",
                    private_message=f"Could not read project config file: {project_file}",
                    hint="Check that the project config file is readable.",
                    private_hint=f"Check that the path points to a readable file. Error: {error}",
                ),
            )
        )

    try:
        loaded = load_yaml_with_unique_keys(raw_content)
    except yaml.YAMLError as error:
        return ProjectConfigLoadResult(diagnostics=(_invalid_yaml_diagnostic(project_file, error),))

    raw_config, diagnostic = _coerce_project_mapping(loaded, project_file)
    if diagnostic is not None:
        return ProjectConfigLoadResult(diagnostics=(diagnostic,))

    assert raw_config is not None
    return _project_config_from_mapping(raw_config, project_file)


def _coerce_project_mapping(
    loaded: object, project_file: Path
) -> tuple[dict[str, object] | None, Diagnostic | None]:
    if not isinstance(loaded, dict):
        return None, _invalid_config_diagnostic(
            project_file,
            "recon_project.yml must contain a top-level mapping.",
            hint="Use key-value YAML entries such as `name: ecommerce_recon`.",
        )

    config: dict[str, object] = {}
    for key, value in loaded.items():
        if not isinstance(key, str):
            return None, _invalid_config_diagnostic(
                project_file,
                "recon_project.yml keys must be strings.",
                hint="Use documented project config field names.",
            )
        config[key] = value

    return config, None


def _project_config_from_mapping(
    raw_config: dict[str, object], project_file: Path
) -> ProjectConfigLoadResult:
    diagnostics = _validate_unknown_fields(raw_config, project_file)

    name = _required_string(raw_config, "name", project_file, diagnostics)
    version = _optional_string(raw_config, "version", project_file, diagnostics)
    profile = _optional_string(raw_config, "profile", project_file, diagnostics)
    config_version = _config_version(raw_config, project_file, diagnostics)

    contract_paths, contract_path_entries = _path_list(
        raw_config, "contract-paths", project_file, diagnostics
    )
    sample_policy_paths, sample_policy_path_entries = _path_list(
        raw_config, "sample-policy-paths", project_file, diagnostics
    )
    tolerance_policy_paths, tolerance_policy_path_entries = _path_list(
        raw_config, "tolerance-policy-paths", project_file, diagnostics
    )
    schema_policy_paths, schema_policy_path_entries = _path_list(
        raw_config, "schema-policy-paths", project_file, diagnostics
    )
    check_pack_paths, check_pack_path_entries = _path_list(
        raw_config, "check-pack-paths", project_file, diagnostics
    )
    macro_paths, macro_path_entries = _path_list(
        raw_config, "macro-paths", project_file, diagnostics
    )

    target_path = _string_with_default(raw_config, "target-path", project_file, diagnostics)
    report_path = _string_with_default(raw_config, "report-path", project_file, diagnostics)
    state_path = _string_with_default(raw_config, "state-path", project_file, diagnostics)

    policy: dict[str, _LocalResourceLayer] = {}
    try:
        policy = _parse_project_execution(raw_config.get("execution", {}))
    except _InvalidResourcePolicyError as error:
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file, str(error), hint="Use documented project resource policy fields."
            )
        )

    evidence_policy = _EvidencePolicy()
    try:
        if "evidence" in raw_config:
            evidence_policy = _parse_evidence_policy(raw_config["evidence"])
        else:
            evidence_policy = _parse_evidence_policy()
    except _InvalidEvidencePolicyError as error:
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file, str(error), hint="Use documented project evidence settings."
            )
        )

    if diagnostics:
        return ProjectConfigLoadResult(diagnostics=tuple(diagnostics))

    return ProjectConfigLoadResult(
        config=ProjectConfig(
            name=name,
            version=version,
            config_version=config_version,
            profile=profile,
            contract_paths=contract_paths,
            sample_policy_paths=sample_policy_paths,
            tolerance_policy_paths=tolerance_policy_paths,
            schema_policy_paths=schema_policy_paths,
            check_pack_paths=check_pack_paths,
            macro_paths=macro_paths,
            target_path=target_path,
            report_path=report_path,
            state_path=state_path,
            _execution_adapter_defaults=policy,
            _evidence_policy=evidence_policy,
            resource_path_entries=(
                contract_path_entries
                + sample_policy_path_entries
                + tolerance_policy_path_entries
                + schema_policy_path_entries
                + check_pack_path_entries
                + macro_path_entries
            ),
        )
    )


def _validate_unknown_fields(raw_config: dict[str, object], project_file: Path) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    unknown_fields = sorted(set(raw_config) - _ALLOWED_FIELDS)

    for field_name in unknown_fields:
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                "Unknown project config field.",
                private_message=f"Unknown project config field: {field_name}",
                hint="Remove the field or use a documented recon_project.yml field.",
            )
        )

    return diagnostics


def _required_string(
    raw_config: dict[str, object],
    field_name: str,
    project_file: Path,
    diagnostics: list[Diagnostic],
) -> str:
    value = raw_config.get(field_name)
    if value is None:
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                f"Missing required project config field: {field_name}",
                hint=f"Add `{field_name}: <value>` to recon_project.yml.",
            )
        )
        return ""

    string_value = _string_value(value, field_name, project_file, diagnostics)
    if string_value == "":
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                f"Project config field `{field_name}` cannot be empty.",
                hint=f"Set `{field_name}` to a non-empty string.",
            )
        )

    return string_value


def _optional_string(
    raw_config: dict[str, object],
    field_name: str,
    project_file: Path,
    diagnostics: list[Diagnostic],
) -> str | None:
    if field_name not in raw_config or raw_config[field_name] is None:
        return None

    value = _string_value(raw_config[field_name], field_name, project_file, diagnostics)
    if value == "":
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                f"Project config field `{field_name}` cannot be empty.",
                hint=f"Set `{field_name}` to a non-empty string or remove it.",
            )
        )

    return value


def _integer(
    raw_config: dict[str, object],
    field_name: str,
    default: int,
    project_file: Path,
    diagnostics: list[Diagnostic],
) -> int:
    value = raw_config.get(field_name, default)
    if type(value) is not int:
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                f"Project config field `{field_name}` must be an integer.",
                hint=f"Set `{field_name}` to an integer value.",
            )
        )
        return default

    return value


def _config_version(
    raw_config: dict[str, object],
    project_file: Path,
    diagnostics: list[Diagnostic],
) -> int:
    config_version = _integer(raw_config, "config-version", 1, project_file, diagnostics)
    if config_version not in SUPPORTED_CONFIG_VERSIONS:
        supported_versions = ", ".join(
            str(version) for version in sorted(SUPPORTED_CONFIG_VERSIONS)
        )
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                f"Unsupported project config-version. Supported versions: {supported_versions}.",
                private_message=(
                    "Unsupported project config-version: "
                    f"{config_version}. Supported versions: {supported_versions}."
                ),
                hint=(
                    "Use a supported `config-version`, or upgrade Recon Core "
                    "to a version that supports this project config schema."
                ),
            )
        )
        return 1

    return config_version


def _path_list(
    raw_config: dict[str, object],
    field_name: str,
    project_file: Path,
    diagnostics: list[Diagnostic],
) -> tuple[tuple[str, ...], tuple[ConfiguredPath, ...]]:
    was_authored = field_name in raw_config
    value = raw_config.get(field_name, _PATH_LIST_DEFAULTS[field_name])
    if not isinstance(value, list | tuple):
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                f"Project config field `{field_name}` must be a list of strings.",
                hint=f"Use `{field_name}: [path_name]` or a YAML list.",
            )
        )
        return _default_path_list_with_entries(field_name)

    paths: list[str] = []
    for item in value:
        if not isinstance(item, str) or item == "":
            diagnostics.append(
                _invalid_config_diagnostic(
                    project_file,
                    f"Project config field `{field_name}` must contain only non-empty strings.",
                    hint=f"Remove invalid entries from `{field_name}`.",
                )
            )
            return _default_path_list_with_entries(field_name)
        paths.append(item)

    origin = PathOrigin.AUTHORED if was_authored else PathOrigin.DEFAULTED
    path_values = tuple(paths)
    return path_values, _configured_path_entries(path_values, origin, field_name)


def _default_path_list_with_entries(
    field_name: str,
) -> tuple[tuple[str, ...], tuple[ConfiguredPath, ...]]:
    values = _PATH_LIST_DEFAULTS[field_name]
    return values, _configured_path_entries(values, PathOrigin.DEFAULTED, field_name)


def _configured_path_entries(
    values: tuple[str, ...],
    origin: PathOrigin,
    field_name: str,
) -> tuple[ConfiguredPath, ...]:
    return tuple(
        ConfiguredPath(value=value, origin=origin, field_name=field_name) for value in values
    )


def _string_with_default(
    raw_config: dict[str, object],
    field_name: str,
    project_file: Path,
    diagnostics: list[Diagnostic],
) -> str:
    value = raw_config.get(field_name, _SCALAR_PATH_DEFAULTS[field_name])
    string_value = _string_value(value, field_name, project_file, diagnostics)
    if string_value == "":
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                f"Project config field `{field_name}` cannot be empty.",
                hint=f"Set `{field_name}` to a non-empty path string.",
            )
        )
        return _SCALAR_PATH_DEFAULTS[field_name]

    return string_value


def _string_value(
    value: object,
    field_name: str,
    project_file: Path,
    diagnostics: list[Diagnostic],
) -> str:
    if not isinstance(value, str):
        diagnostics.append(
            _invalid_config_diagnostic(
                project_file,
                f"Project config field `{field_name}` must be a string.",
                hint=f"Set `{field_name}` to a string value.",
            )
        )
        return ""

    return value


def _invalid_yaml_diagnostic(project_file: Path, error: yaml.YAMLError) -> Diagnostic:
    line, column = yaml_error_position(error)

    diagnostic = Diagnostic(
        code=INVALID_PROJECT_YAML,
        severity=DiagnosticSeverity.ERROR,
        message=safe_yaml_error_message("Invalid YAML in project config", error),
        resource_type="project_config",
        path=str(project_file),
        line=line,
        column=column,
        hint="Fix the YAML syntax in recon_project.yml.",
    )
    return _with_run_projection(diagnostic, replace(diagnostic, path=None))


def _invalid_config_diagnostic(
    project_file: Path,
    message: str,
    *,
    hint: str | None = None,
    private_message: str | None = None,
    private_hint: str | None = None,
) -> Diagnostic:
    public = Diagnostic(
        code=INVALID_PROJECT_CONFIG,
        severity=DiagnosticSeverity.ERROR,
        message=message,
        resource_type="project_config",
        hint=hint,
    )
    diagnostic = replace(
        public,
        message=private_message if private_message is not None else message,
        path=str(project_file),
        hint=private_hint if private_hint is not None else hint,
    )
    return _with_run_projection(diagnostic, public)
