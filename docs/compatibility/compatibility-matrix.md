# Compatibility Matrix

## Purpose

This document records which Recon components are expected to work together.

Today the matrix is mostly a current-state record. Later it should become the
cross-repo compatibility source for `recon-core`, adapters, packages, the
adapter test kit, Hub metadata, and integrations.

## Current matrix

| Component or surface | Current version or status | Compatibility position |
| --- | --- | --- |
| `recon-core` package | `0.0.0`, pre-alpha | No stable public API guarantee yet. Current package facades are classified and tested as pre-alpha import surfaces: existing imports may remain compatibility aliases, adapter/test-kit-facing imports require compatibility review before narrowing, and neutral facades must not import concrete optional adapters or expose private runtime wiring as generic public API. |
| Python runtime | `>=3.11` | Declared in `pyproject.toml`. |
| Contract YAML | Authored contract `version: 1` parser scope | Implemented parser scope, not frozen before 1.0. |
| Contract schema stabilization | Planned | Schema freeze, machine-readable schema reference, deprecation lifecycle, and migration policy are gated before 1.0. |
| Named identities and multi-grain contracts | Planned | Current contract model supports one default `grain.keys` and one default `cdc.keys`; advanced identity roles are gated. |
| Manifest artifact | `artifact_version: 1` | Implemented for `recon parse`; pre-alpha compatibility. |
| Compiled contract artifact | `artifact_version: 1` | Implemented for `recon compile`; pre-alpha compatibility. |
| Compiled checks artifact | `artifact_version: 1` | Implemented for `recon compile`; pre-alpha compatibility. |
| Compiled SQL artifacts | Implemented for `recon compile --render-sql` | Current path is `target/compiled_sql/<contract_name>/<check_id>/<side_or_step>.sql`; compiled checks reference target-relative `compiled_sql/...` paths and include `rendering.adapter_type` when an adapter is known. A rendered check must have at least one SQL path. Empty renderer output, empty compiled SQL writer requests, and malformed rendered SQL writer requests are failures, not successful empty or misleading directories. Failed compiled YAML writes must not leave orphaned compiled SQL output or partial compiled YAML from the same invocation. |
| Generated artifact lifecycle and cleanup | Implemented for compile outputs, local JSON and optional HTML/CSV | Current writers reject unsafe paths and avoid misleading stale, partial or unowned outputs. The run-result writer stages complete JSON and atomically replaces the reserved snapshot after optional invocation-owned files are verified; only successful references are included. Cleanup is ownership-checked and uncertainty is reported. Earlier evidence bundles are preserved; terminal-only writes nothing. No power-loss durability or retained snapshot history guarantee. Future state, docs and selector-scoped artifacts still require lifecycle proof. |
| Artifact freshness and cache semantics | Planned | Cache optimization and skip-unchanged behavior are gated before generated artifacts can be reused silently. |
| Typed check plan | Draft typed operation catalog | Produced in compiled checks artifacts; current adapter-aware rendering renders current operations only and does not expand the catalog. |
| Check-pack invocation config | Strings and `{name}` mappings implemented; `config` and `on_empty` design locked by ADR 0018. | `config`, `on_empty: warn`, and `on_empty: skip` are not implemented yet. |
| Local custom check-pack resources | Planned | Local check-pack file schema, config schema, expansion, diagnostics, and artifact visibility are gated. |
| Local reusable policy resources | Planned | Local sampling, tolerance, and schema policy file schemas and reference resolution are gated. |
| Column and value comparison | Raw authored columns preserved; current typed column declaration/reference validation implemented under ADR 0019. | Row-level value checks, all-column expansion, resolved column metadata, eligibility enforcement, and adapter metadata validation are not implemented yet. |
| Tolerance, null, and normalization | High-level fields exist; MVP policy surface locked by ADR 0009. Absolute numeric tolerance is implemented for current bounded explicit sum aggregate checks. | Full typed resolver, reusable policy files, row-level execution and broader policy execution remain future work. Local run results and reports describe only confirmed current comparison facts. |
| Endpoint resources and query execution | Planned query endpoint support | Endpoint refs and executable query endpoints are gated before implementation; current adapter-aware rendering, row-count execution, and bounded local/dev grain-key safety and aggregate execution are relation-backed only. |
| Selector readiness and subset execution | Planned in stages | `selectors.yml`, `--select`, `--exclude`, partial compile, and partial run are not implemented yet. MVP run-result and evidence surfaces should avoid whole-project-only assumptions. Early selector work should start with explicit contract/path scope for compile, SQL rendering, and run. `path:...` selectors should use project-relative manifest paths; exact file-path selection comes before directory-prefix selection. Contract-only `--exclude`, including simple contract-name patterns such as `contract:experimental_*`, may join the early selector surface only if pattern syntax and select/exclude precedence are locked in that gate. Named selectors such as `selector:critical_reconciliations`, check-level selection such as `check:customer_revenue.row_count`, tag/domain/package selectors, state/result selectors, and rich composition remain later compatibility surfaces. |
| Sampling execution and stateful policies | Planned | Deterministic execution, anchor-side semantics, persisted samples, previous-failure samples, and multi-policy composition are gated. |
| CDC policy and delete semantics | Planned | First CDC execution, asymmetric delete representation, and advanced CDC modes are gated before implementation. |
| Semi-structured comparison | Planned | JSON path and semi-structured projection semantics are not implemented yet. |
| Profile and secret handling | Implemented for adapter-aware compile, current row-count execution, and current bounded local/dev grain-key safety and aggregate execution | Selected-target rendering, referenced-connection filtering, `{{ env_var(...) }}` and bare `env_var(...)` rendering for non-routing connection config, unsupported bare env-var expression rejection before adapter resolution, unsupported template-fragment rejection for `{{ ... }}`, `{% ... %}`, and `{# ... #}`, literal non-empty adapter `type` enforcement, templated `type` rejection before adapter resolution, factory-returned adapter metadata/profile `type` mismatch rejection before renderer selection, profile-backed adapter diagnostic suppression including adapter API compatibility and render-phase diagnostics, unsafe adapter-provided diagnostic code replacement, `rendering.adapter_type` redaction, non-string rendered-value redaction and unsafe config-key diagnostic-code redaction including key/value embeddings such as `RC_PASSWORD_LEAK`, `RCPASSWORDLEAK`, `RCsuper-secretLEAK`, and `RC12LEAK`, parsed DSN component and derived-fragment redaction, safe diagnostic-code preservation for incidental non-secret config-key substrings such as `RC_ADAPTER_CAPABILITY_UNSUPPORTED`, numeric `line`/`column` diagnostic fields, and short numeric rendered scalars such as port values in diagnostic codes, diagnostic text, unsafe resource metadata, and `rendering.adapter_type`, including integer-equivalent formatted variants such as `12.0`, `+12`, and `1.2e1`, and same adapter connection-context enforcement are implemented for `--render-sql`, current relation-backed row-count execution, and bounded local/dev grain-key safety and aggregate execution; debug/profile validation commands and shared conformance tests are future work. |
| Adapter/Profile Diagnostic Conformance Gate | Applied to current row-count and bounded local/dev grain-key safety and aggregate execution; required for future adapter/profile surfaces | Current relation-backed row-count and bounded local/dev grain-key safety and aggregate execution maps applicable rows in `docs/compatibility/adapter-api.md` to core tests. Before profile/debug commands, run results, evidence, logs, shared adapter test-kit publication, `recon-duckdb` split, production adapter package publication, broader adapter execution, or external adapter compatibility claims, the matrix must remain current and applicable rows must map to tests in core, the shared test kit, or the adapter repository. The gate requires literal adapter `type` routing, factory-returned adapter metadata/profile `type` mismatch rejection, unsupported template-fragment rejection for `{{ ... }}`, `{% ... %}`, and `{# ... #}`, field-by-field profile-backed adapter diagnostic redaction including DSN components and derived fragments, unsafe diagnostic-code suppression, safe public diagnostic-code preservation, explicit renderer binding checks before `render_plan()`, and explicit out-of-scope rationale for deferred execution surfaces. |
| Debug command and secure debug artifacts | Planned future CLI surfaces | Future debug work is split into `recon debug profile`, `recon debug connection`, `recon debug contract`, `recon debug run --check ...`, and an explicitly opted-in local secure debug artifact. Each surface must resolve the future CLI commands/options gate, diagnostic output message conformance, source/target privacy, and the feature-specific service gate before implementation. Profile-backed adapter resolution, connection checks, metadata reads, capability reads, adapter query attempts, and adapter test-kit debug snapshots must also satisfy Adapter/Profile Diagnostic Conformance. Local secure debug artifacts must satisfy generated-artifact lifecycle, path safety, retention, cleanup, and redaction rules before they are written. Default terminal/log output must not print raw SQL, rendered SQL, raw database engine error text, tracebacks, credentials, DSN fragments, rendered profile values, source/target query text, or raw row/value data. Opt-in native database error and rendered SQL disclosure belongs with advanced secure debug/evidence artifact work, and adapter debug snapshots belong with the adapter test-kit/package split. |
| Rendered SQL step capability enforcement | Implemented for current Core render-sql orchestration; gated for shared renderer/test-kit surfaces | Current Core `render_check_sql()` and `recon compile --render-sql` enforce `RenderedSql.required_capabilities` in addition to compiled check-plan requirements before compiled SQL is published. Before a shared renderer helper, renderer registry, adapter test kit, extracted `recon-duckdb`, production adapter package, or external adapter compatibility claim treats rendered SQL as compatible, conformance must preserve that invariant and cover unsupported, not-implemented, unknown, versioned, malformed, or extra step-level capability declarations before SQL artifacts, run results, evidence, or adapter test snapshots are published. |
| Renderer Output And Artifact Publication Conformance Gate | Required for shared renderer, test-kit, adapter, and future generated-artifact surfaces | Before a shared adapter test kit, extracted `recon-duckdb`, production adapter package, renderer registry, execution path, or external adapter compatibility claim treats rendered SQL or generated artifacts as compatible, `docs/compatibility/adapter-api.md` must map renderer-output and publication rows to tests. The gate requires non-empty renderer output, exported writer rejection of empty or malformed rendered SQL requests, batch rejection of later empty or malformed rendered SQL requests, malformed-output rejection, step-level capability enforcement, exact output non-file rejection, and all-or-nothing artifact publication before SQL artifacts, run results, evidence, reports, logs, snapshots, or state are published. Core owns filesystem publication safety; adapter repositories prove valid, capability-coherent renderer output and must not bypass Core preflight. |
| Native SQL optimization and dialect validation conformance | Planned for shared adapter test-kit and production adapter claims | Before an adapter claims execution compatibility, shared conformance must prove adapter-native SQL is rendered from typed operation payloads, not authored YAML strings or untyped raw SQL templates. Conformance must reject untyped `select *` comparison plans, naive full-row joins, unbounded row movement into Core, hidden Python fallback, and implicit partition/window filtering. Adapter SQL snapshots, dialect syntax validation where useful, and semantic execution tests must support the claim, but syntax validation alone is not correctness proof. Row-hash comparison, materialization, external comparison engines, and large failure exports remain separately gated. |
| Source/target data privacy | Implemented for current runtime and local structural outputs; bounded CSV is explicit opt-in | ADR 0022 and ADR 0029 protect terminal, logs, diagnostics, JSON and HTML from private comparison values, raw rows, SQL, relation/profile details, paths, credentials and raw exceptions. CSV exports only relevant authorized bounded failure-unit classes, with tagged values and explicit omissions; no full-row or unrelated-column export. Future debug, result tables, external sinks and adapter test-kit snapshots remain gated. Authored YAML diagnostics also suppress unsafe parser snippets. |
| Check engine boundary and result model | Implemented first check-engine boundary | The check-engine boundary owns the service boundary behind `recon run`, locked status taxonomy, reason-code taxonomy, internal dispatch for already compiled checks, prerequisite/blocking representation, and diagnostic/result behavior. Check statuses are `pass`, `fail`, `warn`, `error`, `skipped`, `blocked`, and `not_executable`; aggregate run/contract statuses also include `no_checks`. `unsupported` and `not_yet_executable` are reason-code concepts under `not_executable`, not statuses. Empty compiled-check scope aggregates to `no_checks` and maps to command-level `RC_RUNTIME_NO_COMPILED_CHECKS`. Known later-phase operations use `not_implemented_in_current_phase`; unknown valid operation types use `unsupported_typed_operation`; declared unavailable engine capabilities use `missing_engine_capability`; not-executable prerequisites block dependents with `prerequisite_not_executable`; malformed operation payloads, non-string artifact mapping keys, fields not valid for a known operation type, empty operation lists, and symlinked compiled-check artifact paths are artifact-invalid diagnostics. In-memory result objects and dictionary serialization remain pre-alpha internal surfaces for service plumbing and tests until a generated result artifact or stable result API is introduced. The result-model boundary preserves required-capability metadata for non-execution classification and reserves internal in-memory fields for future execution placement, artifact-reference, and sink-reference metadata. Current adapter execution is limited to same-context DuckDB row-count and bounded local/dev grain-key safety and explicit sum aggregate execution surfaces; local JSON and evidence publication belong to the separate run-service boundary; external sinks, selectors, selected-scope outputs and explicit authored `checks: [...]` support remain out of scope for this row. Result-like public output remains pre-alpha and must not imply checks ran when execution is blocked, not executable, errored, skipped, or empty. |
| Adapter execution lifecycle and current check execution | Implemented for same-context DuckDB `row_count_diff` checks and bounded local/dev grain-key safety and explicit sum aggregate checks | Current row-count, bounded local/dev grain-key safety and explicit sum aggregate execution owns runtime loading of matching compiled-contract artifacts, compiled-check to compiled-contract joining, run-time profile loading for referenced connections, literal adapter type routing at execution time, adapter factory resolution and lifecycle, capability validation, same-context DuckDB relation-backed execution, internal bounded scan classification for key-safety and aggregate checks, and sanitized adapter/runtime diagnostics. All supported project-run checks require verified project-local regular DuckDB files without retained sidecars and canonical local base tables, bound in a privately owned read-only transaction. There is no default database footprint cap; an optional authored footprint ceiling applies to all nine supported check families. Native failures are check-local; cleanup failure invalidates the result and uncertain release blocks later eligible native work for the affected database, not unrelated databases. Query endpoints, views, externally backed relations, authored YAML parsing, recompilation, cross-adapter execution, unsupported aggregate families remain out of scope; local result and evidence publication belong to the separate run-service boundary. |
| Grain-key safety execution | Implemented only for bounded local/dev same-context DuckDB relation-backed compiled checks | The grain-key safety execution surface owns null source/target key checks, duplicate source/target key checks, missing key checks, extra key checks, and prerequisite/blocking semantics for dependent future row-level value checks only after the internal bounded local/dev scan guard allows execution. It preserves locked key semantics: `grain.keys` is comparison identity, `cdc.keys` is CDC/change propagation identity, row-level checks require `grain.keys`, duplicate-key checks count only fully non-null grain-key tuples, missing/extra key checks compare distinct fully non-null grain-key tuples, and sampling cannot bypass non-null or uniqueness requirements. Raw full-row export, row-level value comparison and CDC key execution remain gated; local bounded authorized CSV key details are supported. |
| Scan-budget and query-plan safety | Scoped local policy implemented; broader production settings planned | Scan-heavy execution must classify scope and budget status before running source/target scans. For all supported project-run checks, verified project-local base-table scope is mandatory. All nine supported check families use the optional authored footprint ceiling; no default size cap applies. Catalog proof and data reads use the same owned transaction, with active binding verified before each native read. File footprint is not a resource bound. Production estimate-present, unknown, unavailable, unsupported, malformed, unsafe, or over-budget scan preflight outcomes are `not_executable`, not data failures. General user-facing budget settings, contract-level scan-budget policy, production within-budget execution, broad allow-unestimated production overrides, and production adapter scan-estimation compatibility remain future gated surfaces. Scoped adaptive native controls, calibrated defaults, optional footprint ceiling, native interruption and confirmed current-check cleanup are implemented; optional invocation-wide cooperative deadline and cancellation are implemented for current project-run execution. Total physical resource guarantees and hard termination deadlines are not. Scoped adapter-aware resource advisories are implemented under ADR 0025 and ADR 0026; no stable estimate, warning threshold or recommendation schema is promised. Advisory guidance cannot override hard admission or silently narrow scope. |
| Aggregate metric execution | Runtime implemented; merged and validated | The aggregate metric execution phase owns current ungrouped `sum_diff`, current grouped aggregate diff, numeric tolerance for supported numeric aggregate comparisons, empty aggregate semantics, and aggregate type-mismatch behavior. It must preserve exact numeric precision, compare finite native floating-point differences using strict inclusive tolerance, block unresolved applicable named policy, and use a private bounded grouped runtime summary while preserving compile rendering. It is gated by tolerance policy and numeric-domain proof, comparison execution placement, typed operation catalog re-check, adapter compatibility, scan safety and source/target privacy. Timestamp/string tolerance execution, normalization/null-equivalence execution, schema policy execution, new metric catalog expansion remain future scope; local result and evidence publication belong to the run-service boundary. |
| Adapter API | `ADAPTER_API_VERSION = "1"`, pre-alpha | No stable external adapter API release yet; current boundary separates minimum `BaseAdapter`, optional `RelationMetadataAdapter`, and `SqlRenderer` responsibilities. Relation metadata access requires the nominal metadata interface plus the relevant metadata capability; compatibility shims or method presence alone are not support signals. |
| Capability catalog | Draft with ADR 0020 support states and ADR 0021/0022 future capability families | Support-state validation exists; the in-core DuckDB local adapter declares the current rendering, row-count execution, and bounded local/dev grain-key safety and aggregate execution subset. Broader execution placement, materialization/staging, and result/evidence sink-write capabilities are planned compatibility surfaces but not implemented. External adapters cannot claim broad execution placement, comparison-engine, staging, or table-sink compatibility until the relevant capability names, semantics, and adapter test-kit rows exist. |
| Adapter install extras and packaging strategy | `recon-core[duckdb]` implemented | The DuckDB local development adapter remains in-core; separate production adapter packages are future work. |
| Adapter packages | Planned | No official external adapter packages released yet; experimental external adapters may be incubated after MVP readiness under ADR 0024, subject to existing pre-creation and safety gates. DuckDB stays in-core until adapter API and test-kit stability and the extraction gate. |
| Adapter test kit | Planned | No test-kit package or workflow exists yet; before it is created or split into a repository, it must define adapter API conformance tests for registry/factory resolution, including empty or malformed factory results, malformed factory diagnostic payloads including invalid `Diagnostic` field values, factories that return both adapters and diagnostics, sanitized factory exceptions, missing or invalid adapter API version declarations, invalid, mismatched, or exception-raising `adapter_type` metadata, sanitized capability declaration exceptions, malformed capability support states, adapter API compatibility diagnostics, render-phase diagnostics, profile-rendering behavior including `{{ env_var(...) }}` and bare `env_var(...)` rendering for non-routing fields, defaults, missing variables, unsupported bare env-var expression rejection before adapter resolution, unsupported template-fragment rejection for `{{ ... }}`, `{% ... %}`, and `{# ... #}`, literal adapter `type` enforcement and templated `type` rejection before adapter resolution, factory-returned adapter metadata/profile `type` mismatch rejection before renderer selection, field-by-field adapter diagnostic redaction across diagnostic code, message, hint, path, `resource_type`, `resource_name`, `line`, `column`, `rendering.adapter_type`, and future structured diagnostic fields, parsed DSN component and derived-fragment redaction for username, password, host, path, query values, percent-decoded values, and substrings, diagnostic-code embeddings for unsafe config keys and rendered values such as `RC_PASSWORD_LEAK`, `RCPASSWORDLEAK`, `RCsuper-secretLEAK`, and `RC12LEAK`, safe diagnostic-code preservation for incidental non-secret config-key substrings such as `RC_ADAPTER_CAPABILITY_UNSUPPORTED`, case-variant and non-string rendered-config redaction, short numeric rendered-scalar cases such as `port: 12` and formatted equivalents such as `12.0`, `+12`, and `1.2e1` in diagnostic codes, text fields, unsafe resource metadata, numeric `line`/`column`, and `rendering.adapter_type`, safe non-empty diagnostic messages, adapter setup failures that write no compiled SQL, mark affected compiled checks blocked, de-duplicate repeated same-connection service diagnostics, preserve distinct source/target connection diagnostics in service output and blocked compiled-check artifacts, and preserve independent render diagnostics from otherwise resolvable contracts when setup diagnostics also exist, core render-sql compile-validation blocked-metadata integration cases when the test kit drives core compile flows, empty or malformed renderer output failures, public/shared rendering helper cases that reject missing, malformed, exception-raising, or mismatched renderer `adapter_type` before rendering when an explicit renderer is supplied, and rendered SQL step `required_capabilities` enforcement cases for unsupported, not-implemented, unknown, versioned, malformed, and extra step-level capability declarations, plus generated-artifact full-batch preflight cases for empty or malformed direct rendered SQL writer requests, later empty or malformed rendered SQL batch requests, invalid later rendered steps, unsafe path segments, exact output paths that already exist as directories or other non-files, and case-insensitive duplicate output collisions that leave no partial compiled SQL, plus a SQL comparison conformance matrix for null-safe equality, key-diff semantics, grouped nullable keys, cross-type comparisons, key/group and aggregate-value type-mismatch failures including empty-relation, boolean aggregate, same-type unsupported/non-numeric aggregate-input, unsigned-large-integer aggregate cases such as DuckDB `UHUGEINT`, exact numeric aggregate preservation for large integers and decimals, empty aggregate result semantics where engines such as DuckDB return `NULL` for `sum` on empty groups rather than zero, no cross-type grouped-key coalescing, same-context rendering requirements, and unsupported-capability behavior. Required adapter capability semantic CI jobs must install the adapter package or optional extra and fail when that dependency is missing or unimportable; required conformance jobs must not silently skip semantic coverage through optional imports. Invalid diagnostic field value cases must include string severities instead of `DiagnosticSeverity`, empty or non-string `code` or `message`, non-string optional context fields, and non-integer `line` or `column` values. |
| Regression capture carryover gates | Implemented as compatibility metadata | `docs/compatibility/regression-capture/index.yml` maps future capability homes, trigger surfaces, and carryover gates to reusable regression rows. Before a future adapter, package, artifact, CLI, parser/compiler, diagnostics, or check-engine surface claims compatibility, matching rows must be reviewed and marked `covered`, `migrated`, `deferred`, or `not_applicable` with required rationale or references. |
| Comparison execution placement | Implemented for same-context DuckDB row count and bounded local/dev grain-key safety and aggregates; broader placement planned | Placement has three independent axes: operation execution location, comparison location, and materialization/staging policy. Current row-count and bounded local/dev grain-key safety and aggregate execution are limited to same-context DuckDB relation-backed execution. Aggregate operations and subtraction stay adapter-native; Core validates bounded typed results and applies the inclusive threshold. No execution phase may silently fall back to Python, adapter dialect casts, inferred mappings, or unsupported comparison behavior. Broad source/target/third-engine placement support is planned and gated, not implemented. |
| Materialization and staging policy | Planned; gated by ADR 0021 | No compatibility promise exists yet for moving source or target data into temporary tables, staged extracts, adapter-managed intermediate engines, or third configured comparison engines. Any future materialization policy must define explicit data movement, cleanup, memory/row limits, privacy, capability requirements, and generated artifact or result references before implementation. |
| Probabilistic key-diff and sketch summaries | Planned; gated before any Bloom/sketch implementation or compatibility claim | No Bloom filter, set sketch, or probabilistic key-coverage behavior is implemented. Any future support must define exact versus probabilistic semantics, false-positive-rate policy, hash/canonicalization rules, canonical composite-key serialization, bidirectional A-to-B and B-to-A behavior, partition/window scope, multi-phase build/transport/store/probe/compare/cleanup lifecycle, privacy handling for serialized summaries, intermediate summary/result storage, adapter capabilities, layered strategy selection with row counts and exact key diff, result/evidence wording, and whether suspected missing/extra records require exact confirmation before failure-detail export. |
| Result/evidence sink placement and modes | Local modes implemented under ADR 0029; external sinks gated by ADR 0022 | Sink placement is separate from execution placement. `terminal_only` and `local_artifacts` are implemented local output modes. Future sink modes may include `table_sink`, `both`, and `disabled`, with explicit requiredness and sink-write status. Source, target, or third-connection result/evidence sinks are planned only for later sink phases and require explicit destination configuration; Recon must not infer sink destinations from available adapters. |
| CLI command and option behavior | MVP commands are pre-alpha | Future commands/options, documentation generation, and destructive init overwrite behavior are gated before becoming automation contracts. |
| Check and policy packages | Planned | Package loading, official package content releases, and domain-package boundaries are gated. |
| Package dependency installer and lock workflow | Planned | `recon deps`, `packages.yml`, package locks, and install/update behavior are not implemented yet. |
| Run results | Implemented, pre-alpha artifact version 2 | Local `run_results.json` preserves primary v1 comparison and resource facts and adds command outcome, evidence status and verified references. Terminal-only is explicit; v1 is historical and not dual-written. No state, retained snapshot history or external sink is implied. |
| Evidence reports | Implemented local HTML version 1 and CSV encoding version 1 | Independent disabled/optional/required writers; offline structural HTML with verified relative references and explicitly authorized bounded typed failure CSV. Coverage and omissions are distinct. Optional faults warn; required faults follow command precedence without changing comparison facts. See the evidence writers contract. |
| Result table writer | Planned production result-store work | No database/table result writer schema exists yet. Production result tables may later target source, target, or a third configured connection only with explicit destination configuration, schema/versioning, migration, idempotency, retry, retention, partial-write behavior, privacy policy, and adapter write/sink capabilities. |
| Failure detail JSONL and large-result handling | Bounded local CSV implemented; advanced formats remain planned | Typed CSV v1 supports bounded authorized failure units for current supported comparisons. JSONL, general masking/redaction transforms, pagination, chunked external movement and result-store history are gated. Large failure records must not be moved unbounded through Core memory by default. |
| State backend | Planned | Local state is gated; remote/database-backed state has a separate gate before production use. |
| Hub and integration metadata | Planned | No Hub index, action, orchestrator, catalog, issue, or vault metadata contract exists yet. |
| Docs site and examples repo split | Planned | External docs/examples repos should not split until ownership, CI, and release coordination are defined. |
| Hosted service, UI, and enterprise controls | Planned only if product direction expands | These must integrate through public core contracts and must not redefine core semantics. |
| Diagnostic output rendering | Safe code and message implemented for current CLI failures, run results and local evidence reports | Future debug/profile commands, adapters, and adapter test-kit surfaces must preserve safe actionable messages with diagnostic codes. Redaction may replace unsafe text, but must not leave users with only a code or hint. |
| Low-level exception diagnostic sanitization | Implemented for current project-config, resource YAML, adapter-aware compile, row-count, grain-key safety and aggregate runtime diagnostics; gated for future parser, database, evidence, and test-kit surfaces | Public diagnostics must not directly surface raw YAML parser, adapter, database, runtime, or evidence-writer exception text when it can include authored snippets, rendered connection values, credentials, source/target query text, relation names, row values, or database error payloads. Future adapter test-kit and external adapter repos must prove this before claiming diagnostic, execution, run-result, evidence, report, log, or snapshot compatibility. |
| Diagnostic source locations | Path-level only | Line, column, span, and range output is gated before artifact shape changes. |

## Future adapter matrix format

When adapter repositories exist, track them with a table like:

| Adapter package | Adapter version | Supported `recon-core` | Adapter API | Typed plan support | Test kit | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `recon-duckdb` | TBD | TBD | TBD | TBD | TBD | Planned after in-core DuckDB adapter and shared adapter test kit stabilize. |
| `recon-postgres` | TBD | TBD | TBD | TBD | TBD | Planned |
| `recon-snowflake` | TBD | TBD | TBD | TBD | TBD | Planned |

Adapter repositories should not independently invent compatibility promises.
They should reference the versions and contracts defined by `recon-core`.

## Future package matrix format

When check, policy, evidence template, or integration packages exist, track them
with a table like:

| Package | Package version | Supported `recon-core` | Resource schema support | Status |
| --- | --- | --- | --- | --- |
| `recon-checks-cdc` | TBD | TBD | TBD | Planned |
| `recon-policies-sampling` | TBD | TBD | TBD | Planned |

## Update rules

Update this matrix when any of the following change:

- supported Python versions,
- supported `recon-core` versions,
- package-level import paths, package `__all__`, or adapter/test-kit-facing
  import compatibility,
- contract schema compatibility,
- artifact schema versions,
- artifact freshness or cache semantics,
- typed check-plan versions or operation support,
- adapter API versions,
- adapter capability support,
- execution placement, comparison placement, materialization, or staging
  compatibility,
- probabilistic key-diff, Bloom/sketch, or approximate key-coverage
  compatibility,
- result/evidence sink modes, sink placement, sink requiredness, sink-write
  status, table schemas, or table migration compatibility,
- adapter test-kit compatibility,
- regression capture carryover gate status,
- package resource compatibility,
- package lock or installer compatibility,
- official adapter, package, Hub, or integration release status.

If a new compatibility dimension appears later, add it to this matrix rather
than leaving it implicit.

## Related docs

- `docs/compatibility/adapter-api.md`
- `docs/compatibility/typed-check-plan.md`
- `docs/compatibility/capability-catalog.md`
- `docs/compatibility/artifact-versions.md`
- `docs/decisions/adr-0021-execution-placement-and-comparison-engine-strategy.md`
- `docs/decisions/adr-0022-evidence-privacy-failure-detail-and-result-sinks.md`
- `docs/framework/repository-strategy.md`
- `docs/planning/ecosystem-roadmap.md`

## Execution scope restoration checkpoint

The current protected local base-table restriction is temporary. Safe broader local contexts, cross-context execution, query endpoints and shared adapter conformance require their own proof; see the [execution scope restoration assignments](../planning/execution-scope-assignments.md). No permanent scope restriction or unproven capability is implied.

## Platform and resource-control compatibility evidence

[Gate 4L P1-P6](../planning/execution-resource-safety-assignments.md#mandatory-platform-compatibility-and-graceful-degradation-gate-4l) requires explicit platform evidence separate from runtime capability decisions. Untested OS/engine/dependency versions alone do not block execution; required protection must be proven at actual scope. Optional missing observations warn where independently safe. No implied broad support claim.

The local adaptive resource implementation is unreleased. Initial native
compatibility proof [46017023573](https://github.com/recon-labs/recon-core/actions/runs/46017023573)
at `1c354e1f341e5fe8ad406f7375823a3761f49a4f` passed all nine lanes;
standard [46017023550](https://github.com/recon-labs/recon-core/actions/runs/46017023550)
passed all ten jobs. The subsequent memory-aware automatic tuning
implementation at `42f0a3995a303dcfa37c4f9a678d5d5418381558` passed
[standard CI 46020772943](https://github.com/recon-labs/recon-core/actions/runs/46020772943)
and [native compatibility CI 46020772995](https://github.com/recon-labs/recon-core/actions/runs/46020772995).
Measured constrained/capable calibration and remaining physical-memory
limitations are recorded in the approved prework. Final exact-head
validation and separate exit approval remain required. The table below
records the initial actual environment evidence, not a broad support
declaration. All initial lanes use psutil 7.2.2.

| Lane | Actual OS / kernel or build | Architecture | Python | DuckDB | Job ID |
| --- | --- | --- | --- | --- | --- |
| Linux older | Ubuntu 22.04.5 / 6.8.0-1073-azure | x86_64 | 3.11.18 | 1.0.0 | 140566647454 |
| Linux current | Ubuntu 24.04.5 / 7.0.0-1018-aws | x86_64 | 3.12.16 | 1.4.5 | 140566647110 |
| Linux rolling | Ubuntu 26.04.1 / 7.0.0-1018-aws | x86_64 | 3.13.18 | 2.0.1 | 140566647448 |
| macOS older | 15.8.2 / Darwin 24.6.0 | arm64 | 3.11.9 | 1.0.0 | 140566647410 |
| macOS current | 26.7.2 / Darwin 25.6.0 | arm64 | 3.12.10 | 1.4.5 | 140566647557 |
| macOS rolling | 26.7.2 / Darwin 25.6.0 | arm64 | 3.13.17 | 2.0.1 | 140566647441 |
| Windows older | Server 2022 / 10.0.20348 | AMD64 | 3.11.9 | 1.0.0 | 140566647307 |
| Windows current | Server 2025 / 10.0.26100 | AMD64 | 3.12.10 | 1.4.5 | 140566647643 |
| Windows rolling | Server 2025 / 10.0.26100 | AMD64 | 3.13.17 | 2.0.1 | 140566647584 |

Job logs retain exact runner image labels/versions and OS build strings,
Python builds and dependency versions. Each lane exercises the native
adapter, check-engine, service and CLI suites, including exact native
binding and results, actual spill controls, cancellation, private scratch,
cleanup, partial/unknown observations and portable committed WAL refusal.
Linux: 1442 passed/23 skipped; macOS: 1443/22; Windows: 1458/7, plus
86 numeric tests or 76 passed/10 deselected on the older 1.0.0 pin under
the existing M9.5 BIGNUM disposition. Standard CI independently covers
1.3.2. No new numeric-domain exclusion. Actual privacy/ownership proof is
scope-specific, not a hostile same-user/privileged sandbox guarantee.

Coverage gaps: no exhaustive OS/engine/Python Cartesian matrix, Linux
arm64, macOS x86_64, Windows ARM64/client releases, arbitrary filesystems,
or every container hierarchy/remote deployment. Current and rolling
macOS/Windows resolve to the same OS releases, but different native
dependency lanes; count each actual OS only once. The Linux constrained
calibration demonstrates that managed native limits are not physical
quotas; see the [measured tuning evidence and remaining limitations](../planning/milestone-8-1-2-prework.md#implementation-level-calibration-evidence-and-open-decision-2026-11-27).
No runtime version allowlist. M8.1.2 owns final validation; M10/M10.8
readiness, M29 and each future adapter owner recheck the actual matrix,
new version/dependency changes and coverage gaps before promotion or
scope expansion. Recheck periodic/manual/change/release runs and triage
failures; synthetic fault injection does not certify untested platforms.

Use the [testing plan](../implementation/testing-plan.md#platform-and-dependency-compatibility)
for persistent pinned and rolling coverage, periodic/on-demand checks and
regression triage. Future PostgreSQL, Snowflake, distributed or other adapters
must record their own applicable client/driver/server/cluster scope and
native evidence; no DuckDB platform mechanisms imposed.

### Run-result publication checkpoint

The historical version 1 local snapshot follows
[ADR 0028](../decisions/adr-0028-run-result-publication-and-cli-finalization.md).
Current version 2 and local optional evidence follow
[ADR 0029](../decisions/adr-0029-local-evidence-and-reporting.md) and the
[evidence writers contract](../implementation/evidence-writers.md). The snapshot
remains structural, not embedded failure rows or a physical resource guarantee.
No new adapter capability, retained snapshot history or external sink is implied.
