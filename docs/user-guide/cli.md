# CLI

## Overview

Recon is designed as a CLI-first framework.

Core commands:

```bash
recon init
recon parse
recon compile
recon run
```

Current implementation status:

- `recon init` is implemented.
- `recon parse` is implemented for structural contract parsing, local resource
  file indexing, and manifest generation.
- `recon compile` is implemented for the current compiler scope.
- `recon compile --render-sql` is implemented for DuckDB relation endpoints
  and current typed check-plan operations.
- `recon run` is implemented as the first check-engine boundary for already
  compiled checks. It executes supported relation-backed same-context DuckDB
  row-count, grain-key safety and explicit SUM checks only on verified
  project-local base tables. All nine supported check families use adaptive
  native settings, with no default database size cap. Other current or later-phase checks
  remain blocked or not executable.

## `recon init`

Creates a starter Recon project.

Expected command:

```bash
recon init ecommerce_recon
```

Expected output:

```text
recon_project.yml
.gitignore
connections/profiles.yml.example
contracts/
check_packs/
macros/
sample_policies/
tolerances/
schema_policies/
target/
reports/
state/
```

`check_packs/`, `sample_policies/`, `tolerances/`, `schema_policies/`, and
`macros/` are indexed by `recon parse` as source-file metadata in
`target/manifest.json`. Recon still parses contract YAML only; local
check-pack, policy, and macro semantics remain future work.

`recon init` should not overwrite an existing path unless an explicit overwrite option is added later.

`PROJECT_NAME` must be a single directory name that can be used in stable
compiled artifact IDs. It must start with a letter or underscore and contain
only letters, numbers, and underscores. It must not be an absolute path, a
nested path, or contain path traversal.

## `recon parse`

Validates authored project structure and writes a manifest.

```bash
recon parse
```

Expected output:

```text
target/manifest.json
```

Current `parse` behavior:

- loads `recon_project.yml`,
- discovers configured contract files and indexable local resource files,
- loads duplicate-key-safe YAML,
- parses single-contract files and simple `contracts:` multi-contract files,
- validates required contract fields,
- validates source and target endpoint shape,
- rejects unknown top-level contract fields,
- detects duplicate contract names,
- records local check-pack, sampling-policy, tolerance-policy, schema-policy,
  and macro source files in `target/manifest.json.files`,
- writes parse diagnostics into `target/manifest.json`.

If project config loads but contract parsing fails, `recon parse` still writes
`target/manifest.json` with diagnostics and exits with code `2`.

If one entry in a multi-contract file is invalid, valid entries from that file
are still included in the manifest while diagnostics report the invalid entry.

Malformed YAML diagnostics are concise and do not print raw YAML parser
snippets. Contract endpoints may include source/target query text or private
literals, so terminal output and manifest diagnostics summarize invalid YAML
without echoing the offending line.

If project root discovery or project config loading fails, `recon parse` exits
with code `4` and does not write a manifest.

If the manifest cannot be written, `recon parse` exits with code `3` and prints
a runtime diagnostic.

`recon parse` rejects symlinked manifest output paths instead of following them
when writing `target/manifest.json`.

`recon parse` does not parse local check-pack or policy files into named
resources, validate references to them, render or execute macros, compile
checks, expand check packs, resolve sampling or tolerances, validate adapter
capabilities, execute queries, or produce evidence.

## `recon compile`

Generates human-readable execution artifacts.

```bash
recon compile
```

Expected output:

```text
target/compiled_contracts/
target/compiled_checks/
```

For optional adapter-aware SQL rendering with the in-core DuckDB local
development adapter, install `recon-core[duckdb]`, create
`connections/profiles.yml`, and set any referenced environment variables such as
`RECON_DUCKDB_PATH` before running:

```bash
recon compile --render-sql
```

`compile` should resolve defaults, refs, check packs, metrics, sampling,
tolerances, schema policies, CDC behavior, and adapter capabilities. SQL files
under `target/compiled_sql/` are produced only by optional adapter-aware compile.

Current `compile` behavior:

- loads project configuration,
- discovers local resource files through the shared parser and parses contract
  files only,
- expands `recon_core.basic_equivalence`,
- compiles explicit `sum` metrics into aggregate comparison checks,
- removes old top-level compiled contract and compiled checks YAML files once
  `target-path` is known,
- rejects symlinked compiled artifact directories and symlinked `target-path`
  ancestry, and rejects exact compiled artifact output paths that are symlinks,
  directories, or other non-files,
- writes `target/compiled_contracts/<contract_name>.yml`,
- writes `target/compiled_checks/<contract_name>.yml`,
- sets `rendering.status: not_rendered` for plain compile,
- supports optional `--render-sql` for adapter-aware rendering,
- loads `connections/profiles.yml` only when `--render-sql` is requested,
- resolves the selected profile target and only the named connections
  referenced by compiled contracts,
- requires source and target DuckDB connections for a contract to resolve to the
  same adapter connection config; cross-connection rendering is not implemented,
- validates literal profile adapter type, resolved adapter metadata, adapter API
  compatibility, and required capabilities before writing SQL,
- writes `target/compiled_sql/<contract_name>/<check_id>/<side_or_step>.sql`
  plus target-relative `rendering.sql_paths` and `rendering.adapter_type` when
  SQL rendering succeeds,
- sets rendering status to `rendered`, `blocked`, or `failed` for
  adapter-aware compile results,
- writes no compiled SQL files and marks checks `blocked` or `failed` when any
  rendering diagnostic prevents adapter-aware SQL artifact output; checks blocked
  only because SQL output was suppressed include a suppression diagnostic in
  their compiled checks artifact,
- removes stale `target/compiled_sql/` output on plain compile,
- validates duplicate contract names and stable ID-safe project, contract, and
  metric names before writing compiled artifacts,
- validates case-insensitive contract filename collisions before writing
  compiled artifacts,
- rejects unsupported check-pack invocation config, nested `checks` mappings
  with non-string keys, unknown metric fields, invalid sampling config, and
  contracts that compile into no checks,
- rejects projects where no contracts are discovered,
- exits with code `2` when parse or compile diagnostics contain errors.

Current limitations:

- explicit authored checks outside supported check-pack and metric compilation
  fail with a clear diagnostic,
- adapter-aware rendering is relation-only; `source.query` and `target.query`
  endpoints return clear unsupported diagnostics for `--render-sql`,
- DuckDB `--render-sql` currently targets one adapter connection context and
  does not attach or bridge multiple DuckDB database files,
- the in-core DuckDB adapter renders SQL and supports current same-context
  relation-backed row-count and bounded local/dev grain-key safety and explicit
  sum aggregate execution, but does not provide general metadata fetching yet,
- query endpoint execution, other aggregate metric types, row-level value
  checks are not implemented
  yet.

## `recon run`

Use `recon run --timeout-seconds 60` for an optional shared invocation deadline.
Without this option there is no deadline. Ctrl+C, when delivered, requests
cooperative cancellation. Recon waits for native execution to stop and cleanup
to finish; it may take longer than the timeout. Stopped runs return runtime
exit 3 unless an independent configuration or validation failure takes
precedence. Earlier finalized checks are retained and projected into the local
run-result snapshot when the destination is available. A new invocation is an
explicit retry, not an automatic retry.

Loads compiled checks and routes them through the check-engine boundary. The
current command executes supported same-context DuckDB row-count, grain-key
safety and explicit SUM checks only when both relations are bound to local
base tables within a fresh owned read-only transaction. Use an existing regular
database file inside the project, without retained sidecars. Views, external
relations, in-memory and outside-project contexts are outside the temporary
scope; no borrowed or writable fallback is used. Close conflicting writable
connections before running. The optional authored database footprint cap
applies to all nine check families; no default size cap is imposed. Checks
that cannot execute receive explicit diagnostics.

```bash
recon run
```

Current behavior:

- loads project configuration, `target/compiled_checks/*.yml`, and matching
  `target/compiled_contracts/*.yml` metadata,
- fails with `RC_RUNTIME_COMPILED_CHECK_ARTIFACT_NOT_FOUND` when compiled-check
  artifacts are missing,
- fails with `RC_RUNTIME_COMPILED_CHECK_ARTIFACT_INVALID` when compiled-check
  artifacts are malformed or incompatible,
- fails with `RC_RUNTIME_NO_COMPILED_CHECKS` when the compiled-check scope is
  empty,
- returns `not_executable` check results with reason codes and diagnostics for
  known later-phase checks, unsupported check types, unsupported typed
  operations, missing required engine capabilities, unsupported execution
  placement, or unsupported materialization policy,
- returns `blocked` check results when prerequisites are missing, failed, or
  errored,
- loads runtime profiles and validates adapter metadata and capabilities for
  supported same-context DuckDB checks,
- opens a fresh owned read-only session per eligible check, verifies exact
  local base-table binding before data queries, and cleans up before finalizing
  the result,
- reports native failures per check; uncertain session release blocks further
  eligible native execution for the affected database, not unrelated databases,
  without changing structural or prerequisite blockers,
- executes the final DuckDB row-count comparison query for admitted
  relation-backed `row_count_diff` checks,
- executes supported grain-key safety checks as bounded count queries for
  null-key, duplicate-key, missing-key, and extra-key checks only after explicit
  bounded local/dev scan classification over a project-local DuckDB file whose
  compiled source and target relations resolve to local base tables,
- executes current compiled `sum_diff` and `grouped_aggregate_diff` checks
  only after bounded scan classification, capability and type validation;
  applies inclusive absolute numeric tolerance in Core and returns in-memory
  statuses without exposing aggregate values or grouped keys,
- does not parse authored contract YAML,
- does not recompile contracts,
- does not execute query endpoints, cross-context checks, other aggregate
  metric types, or row-level value checks,
- by default writes one version 2 `run_results.json` at the configured target
  path after safe destination preflight and sealed outcome,
- optionally publishes bounded failure-detail CSV and offline HTML, using
  independently configured optional or required writers before JSON commit,
- supports explicit terminal-only mode without result or evidence writes,
- does not write state, result tables or external sinks.

Default output roots (CSV and HTML require explicit opt-in):

```text
target/run_results.json
target/evidence/<invocation-id>/check-<check-ref>.csv
reports/evidence/<invocation-id>/report.html
```

Configure writers in `recon_project.yml` as described in [Evidence](evidence.md).
Optional evidence failures warn; required failures return runtime exit 3
unless configuration or validation errors take precedence. Primary check
outcomes do not change. Terminal-only preserves earlier outputs.

Later runner phases may parse or compile automatically after artifact freshness
semantics are locked.

### Adaptive DuckDB execution (unreleased)

The native path uses fresh available memory, CPU and scratch capacity for
each check, in CLI and embedded runs. No extra executor, live resizing,
automatic retry or database-size-based tuning.

Optional project defaults in `recon_project.yml`:

```yaml
execution:
  adapters:
    duckdb:
      managed-memory: {percent: 50}
      spill: auto
      threads: auto
```

A selected target in `connections/profiles.yml` can override these settings
under its sibling `execution.adapters.duckdb` mapping, or per named connection
under `execution.connections.<name>`. Precedence is adapter default, project,
selected target, named connection. Each setting replaces the inherited mode
as a whole; omission inherits. Same-context aliases must agree after
normalization; conflicts refuse the affected check before data reads.

| Setting | Accepted values / default |
| --- | --- |
| managed-memory | `auto` (default), `{mib: positive integer}`, or `{percent: 1..100}` |
| spill | Same modes, independently selected |
| threads | `auto` (default) or positive integer |
| scratch-directory | `auto` (standard temporary base) or existing directory path |
| max-database-mib | `none` (default) or positive integer; explicit admission limit |
| warn-estimated-input-rows | `none` (default) or positive integer; optional catalog-only advisory |

Auto resets inherited tuning, and none resets the optional thresholds.
Percent uses freshly observed available capacity, not total machine capacity.
If its denominator is unknown, use auto or an explicit MiB value. Auto
managed memory uses half observed headroom, bounded by known native
recommendations; auto spill uses 90% observed free scratch bytes or verified
native automatic behavior. Automatic threads use available CPU/native
recommendations and, when memory headroom is known, Recon's measured DuckDB
125 MB-per-thread heuristic against the managed target, with at least
one thread for otherwise usable execution. This is a tuning heuristic, not
a minimum resource requirement. Authored thread counts override the
memory-aware heuristic, subject to known CPU capacity. Explicit managed
targets may be reduced to known capacity. MiB is 1,048,576 bytes.

For a constrained workload, try `threads: 1`, a smaller
`managed-memory` percentage or MiB setting, or more available memory.
These options can change throughput or cause native query errors; no
setting guarantees success. Native-managed memory excludes some allocations
and does not bound total process memory. The OS may terminate even a
one-thread invocation. An OS-killed invocation cannot return a Recon
result or perform guaranteed cleanup. Memory-backed scratch shares RAM;
prefer an existing private disk-backed base for independent spill space.
Paths are project-relative or absolute, existing only; no implicit parent
creation or alternate base.

Normal successful and failed runs deliver safe actionable advisories through
terminal diagnostics (and orchestration logs if captured). Warnings do not
change comparison status or exit code. Known required control or binding
failure refuses the affected execution; actual returned native query errors
are ERROR, not mismatch. Optional observation uncertainty is advisory when
required protection is independently verified; no OS-version allowlist.
Private current-check scratch is cleaned after confirmed native close.
After abrupt exit, only an operator or OS retention policy should remove
known inactive owned folders; Recon never adopts or sweeps unknown residue.

See the [platform evidence](../compatibility/compatibility-matrix.md#platform-and-resource-control-compatibility-evidence)
and [measured tuning limitations](../planning/milestone-8-1-2-prework.md#implementation-level-calibration-evidence-and-open-decision-2026-11-27).
Final milestone validation and separate merge approval remain required.

## Exit codes

Expected behavior:

- zero when all error-severity checks pass,
- non-zero when error-severity checks fail or execution cannot continue,
- configurable behavior for warnings later.

Recommended exit code categories:

```text
0  success
1  check failure with error severity
2  parse, validation, or compile error
3  execution or runtime error
4  configuration error
```

When a command fails, Recon should print concise diagnostic output:

```text
Error: <message>
Code: <diagnostic code>
Message: <diagnostic message>
Path: <path when available>
Hint: <fix when available>
```

## Selectors

Future illustrative selector examples by gated stage:

Minimal contract/path selector examples:

```bash
recon compile --select "contract:customer_revenue"
recon compile --render-sql --select "path:contracts/revenue/customer_revenue.yml"
recon run --select "contract:customer_revenue"
```

Later gated selector examples:

```bash
recon run --select "selector:critical_reconciliations"
recon run --select "check:customer_revenue.row_count"
recon run --exclude "contract:experimental_*"
```

Selectors are not implemented yet, and the exact selector syntax is not locked.
Before adding `--select`, `--exclude`, or `selectors.yml`, Recon needs a
selector design covering syntax, manifest metadata, partial compile/run
behavior, and run result semantics.

Selector support should be introduced in stages. The first implementation should
stay narrow around explicit contract/path scope for compile, SQL rendering, and
run. Named selectors, check-level selectors, tag/domain/package selectors,
state/result selectors, and richer composition remain later design work.
Contract-only exclusion, including simple contract-name patterns such as
`contract:experimental_*`, may be included in the first selector implementation
only if the selector gate locks pattern syntax and select/exclude precedence;
otherwise it remains part of richer selector expansion.

Selectors should use parsed project metadata rather than scanning files
independently from the parser.

Future `path:...` selectors should match project-relative manifest paths such
as `contracts/revenue/customer_revenue.yml`. Exact file-path selection should be
defined before directory-prefix selection. Selecting a multi-contract YAML file
should include all contracts in that file unless a later selector design
explicitly combines file selection with a narrower contract or check selector.
Metrics currently live inside contracts, so contract/path selectors select the
metric-generated checks for the selected contracts; individual metric/check
selection waits for later `check:...` support.

## Artifact directories

Generated artifacts should be written under:

```text
target/
reports/
state/
```

These should be gitignored.
