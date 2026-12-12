# Config Models

## Purpose

This document defines implementation expectations for configuration models.

Config models should turn project files and resource files into typed structures that the parser, compiler, runner, and artifact writers can use safely.

## Project config

`recon_project.yml` should map to a typed `ProjectConfig`.

Suggested fields:

```python
@dataclass(frozen=True)
class ProjectConfig:
    name: str
    version: str | None
    config_version: int
    profile: str | None
    contract_paths: list[str]
    sample_policy_paths: list[str]
    tolerance_policy_paths: list[str]
    schema_policy_paths: list[str]
    check_pack_paths: list[str]
    macro_paths: list[str]
    target_path: str
    report_path: str
    state_path: str
```

Default paths may be applied by the config loader.

Current implementation status:

- `ProjectConfig` stores the configured resource path fields,
- path-origin metadata records whether resource paths were authored or
  defaulted,
- contract paths are parsed by parse and compile,
- non-contract resource path fields are used for source-file indexing only
  until their semantic resource loaders are implemented through ADR 0017.

Non-contract resource loading should preserve whether each configured path was
authored or defaulted. ADR 0017 requires this so missing default optional
resource directories can be skipped while explicitly configured missing paths
can fail clearly.

Project config diagnostics are public output. Invalid `recon_project.yml`
messages should summarize YAML parser failures rather than echoing raw parser
snippets, because future config and package fields may contain private project
details. Preserve safe context such as diagnostic code, severity, path, and
hint instead of copying low-level exception text into the message.

Recommended implementation shape:

```python
@dataclass(frozen=True)
class ConfiguredPath:
    value: str
    origin: Literal["defaulted", "authored"]
    field_name: str
```

Path resolution should carry this metadata forward instead of reducing resource
paths to bare `Path` values before discovery. Public config serialization should
continue to expose documented path strings, not Python implementation details.

### Evidence configuration

The version-1 project schema accepts an optional `evidence` mapping:

```yaml
evidence:
  mode: local_artifacts
  report: disabled
  failure-details: disabled
  data-classes: [keys, counts, aggregates, differences]
  limits:
    rows-per-check: 100
    rows-per-run: 1000
    bytes-per-check: 1048576
    bytes-per-run: 8388608
    value-bytes: 4096
```

These are the defaults. Each writer accepts disabled, optional or required.
Terminal-only mode requires both writers disabled. Explicit classes must be
a unique list of the documented names; enabled details require at least one.
Limits are positive integers in the signed 64-bit positive range; booleans,
nulls and unknown fields are invalid. The parser owns validation before
any output preflight. Invalid settings produce safe configuration diagnostics
without reflecting private supplied values. Target and report roots use
existing path configuration; no permission control or detection setting is
introduced. See [Evidence](../user-guide/evidence.md).

## Profiles config

Profiles should describe connection definitions.

Real profiles should not be committed.

Profile loading, environment-variable resolution, referenced-connection
selection, and secret-safe adapter configuration are implemented for
adapter-aware compile. Plain project config loading still does not implicitly
load `connections/profiles.yml`.

Suggested model:

```python
@dataclass(frozen=True)
class ProfileConfig:
    name: str
    target: str
    outputs: dict[str, ProfileTargetConfig]
```

```python
@dataclass(frozen=True)
class ProfileTargetConfig:
    name: str
    connections: dict[str, ConnectionConfig]
```

```python
@dataclass(frozen=True)
class ConnectionConfig:
    name: str
    type: str
    config: dict[str, Any]
```

Profile targets are environment entries. Contract `source.connection` and
`target.connection` values resolve to named `ConnectionConfig` entries inside
the selected target. Connection details should remain adapter-specific.

Profile rendering rules:

- render only the selected profile target and the named connections referenced
  by selected contracts,
- support `env_var('NAME')` and `env_var('NAME', 'default')` initially for
  non-routing connection config fields,
- require connection `type` values to be literal adapter types,
- reject resolved adapters whose `adapter_type` metadata differs from the
  literal profile connection `type`,
- fail when a referenced connection payload contains a missing environment
  variable,
- fail when a referenced connection payload contains unsupported template
  syntax, including `{{ ... }}`, `{% ... %}`, and `{# ... #}`, instead of
  passing raw template text to adapters,
- ignore missing environment variables in unselected targets and unreferenced
  connections for contract-specific invocations,
- never write secrets or fully rendered credential payloads into generated
  artifacts, diagnostics, or terminal output.

Profile YAML and rendered-profile diagnostics must follow the same rule. Raw
parser errors, template errors, adapter exceptions, and database errors should
not be surfaced when they can quote rendered profile values, credentials, DSN
fragments, or source/target context.



## Adapter-scoped execution policy and precedence (unreleased)

The implemented local execution policy resolves adapter-scoped project defaults,
selected profile target adapter defaults, and selected target named connection
overrides, in that order after adapter defaults. Operational policy stays out
of connection identity/factory payloads, credentials and comparison contracts.
Resolve each logical setting atomically, with explicit reset to automatic or
absent; no generic deep merge or global engine-specific default. Unreferenced
policy values and inactive targets do not affect selected work; validate
applicable policy, adapter namespace, connection names and conflicting same-
context aliases before affected data reads. Preserve existing binding and
profile-selection/redaction, plain parse/compile and public API. No new generic
adapter method, shared native setting syntax, or hard quota guarantee.

See [approved M8.1.2 configuration](../planning/milestone-8-1-2-prework.md#exact-proposed-policy-and-configuration). Use private typed authored policy, single resolver and independent adapter calculation; no public signature changes or connection payload mutation.

## Resource config

Resources include:

- contracts,
- check packs,
- sample policies,
- tolerance policies,
- schema policies,
- endpoint definitions,
- macros.

Each resource should include a stable name and source location.

Resource loading and reference resolution should follow
`docs/decisions/adr-0017-project-resource-loading-and-precedence.md`.
Resource identity is:

```text
resource_kind + namespace + resource_name
```

Unqualified references resolve only in the root project namespace. Package and
framework references use `<namespace>.<resource_name>`. The `recon_core`
namespace is reserved for framework built-ins.

Current source-file indexing should not introduce typed config models for local
check-pack, sampling-policy, tolerance-policy, schema-policy, or macro
resources. It should index those files as source-file metadata only until each
resource schema is locked and implemented.

```python
@dataclass(frozen=True)
class SourceLocation:
    path: str
    line: int | None = None
    column: int | None = None
```

## Authored contract model

The authored contract model preserves user intent.

It should not already contain fully resolved defaults or expanded check packs.

Suggested top-level fields:

```python
@dataclass(frozen=True)
class AuthoredContract:
    name: str
    version: int
    source: AuthoredEndpoint
    target: AuthoredEndpoint
    grain: AuthoredGrain | None
    columns: AuthoredColumns | None
    metrics: list[AuthoredMetric]
    checks: AuthoredChecks
    sampling: AuthoredSampling | None
    tolerance_policy: str | None
    schema: AuthoredSchemaPolicy | None
    cdc: AuthoredCdcPolicy | None
    evidence: AuthoredEvidence | None
    owners: dict[str, str]
    tags: list[str]
    source_location: SourceLocation
```

`AuthoredColumns` should follow ADR 0019 when typed column parsing is
implemented. Current code preserves authored `columns` as raw contract data.

`AuthoredCdcPolicy` should preserve CDC identity separately from `grain`.
`cdc.keys` may declare explicit non-empty keys or `same_as: grain`; it should
not be resolved by the parser.

## Unknown fields

Unknown fields should produce diagnostics.

Recommended default:

- error for unknown fields in strict schema areas,
- warning only where extension fields are intentionally allowed.

## Naming rules

Contract names should be unique within a project.

Check names should be unique within a compiled contract.

Metric names should be unique within a contract.

Policy names should be unique per policy type.

## Source locations

All parsed resources should preserve file path. The current implementation
preserves path-level locations. Best-effort line and column information is a
future diagnostic improvement.

This enables actionable diagnostics.

## Serialization

Config and resource models should support serialization to JSON/YAML artifact shapes.

Do not serialize Python-specific implementation details.

## Design principle

Config models should make invalid states hard to represent and diagnostics easy to produce.
