# Testing Plan

## Purpose

This document defines the implementation testing plan for Recon Core.

Tests should protect public behavior and prevent misleading evidence.

## Milestone test planning

Every milestone test plan should follow
`docs/planning/milestone-process.md` and be derived from the milestone prework
artifact. For normal or low-risk milestones, the test plan must cover the
documented scope, expected behavior, non-goals, and Definition of Done.

High-risk milestones and public-surface changes must map tests to a
dimension-expanded acceptance/conformance matrix before implementation. Each
required matrix row must map to a new test, an existing test, or an explicit
out-of-scope rationale. Matrix examples are not complete coverage unless the
relevant dimensions and sibling variants are enumerated.

Milestone test plans must also check
`docs/compatibility/regression-capture/index.yml` for applicable carryover gates
and map matching capture rows to current tests, future shared suites, or an
explicit deferred/not-applicable rationale.

When a milestone is split into decimal sub-milestones, each sub-milestone needs
its own test plan and, when high-risk, its own conformance matrix. Do not use the
umbrella milestone as the implementation test boundary.

## Proof preservation for fixes

Bug fixes and code-review fixes must keep proving the original finding or
missed requirement. A fix is incomplete when tests are made easier to pass by
deleting the failing assertion, loosening expected diagnostics,
over-broadening accepted outputs, or moving coverage away from the behavior
that failed.

When practical, the new or changed test should fail against the original bug,
finding, or missed requirement and pass because the behavior is corrected. If
the implementation needs a same-scope refactor, preserve the behavioral
assertion while moving helper-level coverage to the new owner boundary.

Tests for a fix must also demonstrate preservation of nearby supported
behavior. Derive that support boundary from documented, tested, intentionally
implemented, and in-scope behavior, including compatibility records. Do not
make a failing supported case pass by reclassifying it as unsupported unless
the scope reduction has been explicitly approved and the related proofs and
public contracts have been updated.

After focused tests pass, recheck sibling cases, ownership and imports,
diagnostic and privacy behavior, public contracts, regression-capture
routing, fixtures, and documentation. Preserve or add coverage when a
same-scope correction exposes secondary drift. If a complete fix requires a
future gate, record the affected conformance cases, required future tests,
and rationale; do not claim coverage that has not run.

When a test with a `@pytest.mark.regression_capture("<id>")` marker is moved,
split, renamed, or meaningfully changed, update the matching capture row and
rationale at the same time, preserving the marker-to-row pairing enforced by
the regression-capture validator. If the changed test no longer proves the
capture row's requirement, point `current_tests` at the test that does, add
replacement coverage, or update the relevant carryover-gate status and
rationale according to the regression-capture README.

## Test layers

### Regression capture metadata validation

Regression capture rows under `docs/compatibility/regression-capture/` preserve
reusable conformance memory for high-risk surfaces. Local validation must run:

```bash
python3 scripts/check_regression_capture.py
```

This hard validator fails stale capture metadata, duplicate capture IDs, invalid
carryover gates or statuses, stale pytest node references, mismatched capture
markers, and orphan capture markers with no matching row. The local pre-commit
configuration runs the same validator when capture metadata, tests, or the
validator script change.

`scripts/check_regression_capture_decisions.py` is advisory. Review its output
during branch-wide reviews, high-risk or public-contract fixes, and final branch
validation, but do not make it a blocking gate until false positives are
understood. The default command checks local WIP and untracked files. Use
`--base-ref origin/main` for branch-wide or final branch validation. The
advisory validates its `path_surface_routing` metadata before evaluating changed
paths and fails closed if routing metadata is missing or malformed.

### Unit tests

Fast tests for pure functions and small models.

Examples:

- config defaults,
- path resolution,
- name validation,
- tolerance precedence,
- schema ignore matching,
- sampling precedence.

### Parser tests

Tests for authored YAML.

Examples:

- one contract per file,
- multiple contracts per file,
- duplicate contract names,
- missing source/target,
- invalid YAML,
- invalid YAML diagnostics do not expose raw parser snippets, source/target
  query text, credentials, or other private literals from the offending file,
- unknown fields.

Milestone 4.6 resource-indexing tests should cover:

- missing default optional non-contract paths are skipped,
- explicitly configured missing optional paths fail with
  `RC_PARSE_RESOURCE_PATH_NOT_FOUND`,
- catalog entries with `explicit_missing_is_error: false` skip missing authored
  paths,
- non-contract source-file discovery is deterministic,
- overlapping configured paths deduplicate by real path,
- file checksums are stable,
- macro files are indexed only as `macro_file` source files,
- index-only non-contract YAML files are not parsed as named resources,
- endpoint files are not loaded before `endpoint-paths` is implemented.

### Compiler tests

Tests for explicit generated behavior.

Examples:

- stable compiled IDs,
- compiled model serialization,
- check packs expand,
- metrics compile into checks,
- columns do not create checks,
- empty check pack errors,
- sampling resolves per check,
- tolerances resolve by precedence,
- schema policies apply,
- CDC config validates.
- typed check plans include expected operations,
- compiled artifacts reference typed plans and rendered SQL.

### Validation tests

Each locked validation rule should have tests.

Milestone 5 validation tests should assert the diagnostic code, severity, and
phase ownership defined in
`docs/decisions/adr-0016-validation-timing-and-diagnostic-codes.md`.
Future validation expansions for sampling, tolerance, columns, check-pack
config, resource references, adapters, results, or evidence should lock their
rule-specific diagnostics before implementation and test those diagnostics
explicitly.

Check-pack invocation config tests should follow ADR 0018. Before accepting
`config`, `on_empty: warn`, or `on_empty: skip`, tests should cover typed
invocation parsing, schema validation, unknown keys, duplicate invocations,
empty-expansion diagnostics, precedence, and compiled artifact visibility.

Column and value-comparison tests should follow ADR 0019. Current typed column
validation tests should cover duplicate declarations, unknown categories,
undeclared references, invalid selectors, and check/category incompatibility.
Before accepting column-level eligibility, unused-column warnings, all-column
expansion, resolved column metadata, adapter metadata validation, or row-level
value checks, tests should cover those behaviors explicitly.

Tolerance, null, and normalization tests should follow ADR 0009. Before
accepting policy resolution or execution, tests should cover numeric shorthand
and object equivalence, invalid tolerance shapes, unsupported relative or
timestamp tolerance in the current milestone, invalid null policy values,
invalid or duplicate null sentinels, invalid normalization steps, invalid or
unsupported MVP regex, adapter capability blocking for regex-dependent
execution, type incompatibility, precedence, and resolved policy artifact
visibility.

Rules include:

- no silent all-column comparison,
- row-level checks require keys,
- duplicate keys block dependent row-level value checks,
- null keys block dependent row-level value checks,
- CDC propagation checks require CDC keys,
- `basic_equivalence` without grain fails validation,
- invalid check/column types error,
- random sampling requires persisted keys,
- hash sampling does not assume portability,
- schema ignores are explicit,
- CDC mode is required for CDC checks.

### Check engine tests

Tests for built-in checks.

Examples:

- row count pass/fail,
- missing keys,
- extra keys,
- duplicate source keys,
- duplicate target keys,
- sum diff,
- grouped aggregate diff later.

Milestone 7 is split and should not be tested as one umbrella implementation
unit. Each sub-milestone below needs its own final test plan and phase exit
review before coding, but these rows assign the required coverage so no test
expectation remains owned only by umbrella Milestone 7.

Milestone 7 BDD/workflow scenarios:

| Scenario | Sub-milestone | Expected behavior | Planned coverage |
| --- | --- | --- | --- |
| Compiled checks are loaded but adapter execution is still out of scope. | 7.1 | Recon reports explicit `blocked` or `not_executable` status without implying checks ran. | Service/model tests for result status, prerequisite/blocking metadata, and diagnostics. |
| A relation-backed DuckDB row-count check passes, fails, or errors. | 7.2 | Recon loads the compiled check and matching compiled contract, executes only the row-count operation through the selected literal adapter connection, and emits sanitized diagnostics/results. | Service, compiled-contract loader, and adapter lifecycle tests with pass, fail, setup failure, runtime error, and privacy assertions. |
| Null, duplicate, missing, or extra grain-key checks run before dependent row-level value checks. | 7.3 | Key-safety results are explicit; null or duplicate keys block dependent future row-level checks instead of allowing misleading comparison evidence, and scan-budget blockers prevent execution instead of producing data-failure evidence. | Key-check execution tests, scan-budget allowed/fail-closed tests, and prerequisite/blocking tests for dependent row-level value checks. |
| Ungrouped and grouped `sum` metric checks compare aggregates with numeric tolerance. | 7.4 | Aggregate checks execute only current compiled `sum` plans and report pass/fail/error with explicit empty-result and type-mismatch behavior. | Aggregate execution tests for ungrouped/grouped sums, tolerance, empty aggregates, and type mismatches. |

Milestone 7 split acceptance/conformance matrix:

| Dimension | Cases | Expected behavior | Test coverage | Docs or gate impact | Out-of-scope rationale |
| --- | --- | --- | --- | --- | --- |
| Check-engine boundary and result model | Result status taxonomy, reason-code taxonomy, prerequisite/blocking representation, unsupported or not-yet-executable checks, empty compiled-check scope, diagnostic preservation. | Results preserve status, reason code, diagnostic code, severity, message, path, resource context, and hint; non-executed checks are explicit and cannot look like passing evidence. Empty compiled-check scope aggregates to `no_checks` and maps to command-level `RC_RUNTIME_NO_COMPILED_CHECKS`. Known later-phase operations use `not_implemented_in_current_phase`; unknown valid operation types use `unsupported_typed_operation`; declared unavailable engine capabilities use `missing_engine_capability`; malformed operation payloads are artifact-invalid diagnostics. | 7.1 unit/service tests for result serialization, blocked/prerequisite metadata, `not_executable` reason codes, `no_checks` aggregation and command mapping, later-phase versus unsupported-operation and missing-capability mapping, and diagnostics. | `docs/implementation/mvp-build-order.md`, result-model docs, diagnostic output conformance gate. | Adapter execution, generated run results, evidence, reports, and failure details remain Milestones 7.2, 8, and 9. |
| Internal dispatch versus public check registry | Already compiled check types, internal dispatch mapping, explicit authored `checks: [...]` still unsupported. | Internal dispatch may route compiled checks, but public authored check registry behavior does not become supported silently. | 7.1 unit tests for dispatch of compiled check types and unsupported authored checks. | Explicit authored checks/check registry gate. | Public explicit authored checks remain future scope until their gate and docs are resolved. |
| Run boundary and compiled inputs | Existing compiled-check artifacts, matching compiled-contract artifacts, multiple contracts, compile diagnostics. | `recon run` consumes already compiled artifacts only, joins each executable compiled check to its compiled contract, preserves safe diagnostics, and never parses authored YAML or recompiles contracts. | 7.2 service and artifact-loader tests for compiled-check loading, compiled-contract loading, check-to-contract joins, and no parser/compiler invocation. | Check-engine docs, compiled artifact docs, runtime diagnostics docs. | Recompilation, partial compile, selectors, and artifact freshness remain later work. |
| Compiled-contract runtime loader | Missing compiled-contract path, invalid YAML, wrong artifact type/version, symlinked path, missing source/target metadata, check reference mismatch. | Runtime returns `RC_RUNTIME_COMPILED_CONTRACT_ARTIFACT_NOT_FOUND` or `RC_RUNTIME_COMPILED_CONTRACT_ARTIFACT_INVALID`; no adapter/profile resolution starts. | 7.2 artifact-loader and run-service tests for missing, malformed, unsafe, incompatible, and mismatched compiled contracts. | Runtime diagnostics docs and public contract inventory. | Changing compiled artifact schemas is out of scope unless a separate compatibility decision is made. |
| Adapter execution lifecycle | Literal adapter `type`, selected profile/target, referenced connections, adapter API metadata, setup failures, same-context execution. | Execution loads only referenced profile connections, preserves literal type routing, validates adapter metadata/API, and fails setup safely with sanitized diagnostics. | 7.2 service/adapter tests for profile loading, adapter resolution, lifecycle, setup failure, and same-context enforcement. | Adapter/Profile Diagnostic Conformance Gate and adapter API compatibility docs. | Query endpoints, cross-adapter execution, and cross-connection comparison remain future/gated. |
| Adapter/profile diagnostic privacy | Unsafe rendered profile keys or values in code, message, hint, path, resource metadata, line/column, and future structured fields. | Unsafe profile-backed diagnostic data is redacted or replaced with safe actionable diagnostics before public output. | 7.2 redaction tests for runtime adapter/profile diagnostics, including short numeric and transformed values where applicable. | Adapter/Profile Diagnostic Conformance Gate; source/target data privacy gate for runtime surfaces. | Evidence/report/failure-detail redaction remains Milestone 9 unless execution output introduces that surface earlier. |
| Row-count execution | Pass, fail, adapter setup failure, runtime adapter error, database error, row count value visibility. | Row-count checks execute through adapter pushdown only where explicitly supported; public output follows the source/target privacy policy. | 7.2 row-count tests for pass/fail/error and sanitized output. | Comparison execution placement strategy and source/target privacy gate. | Run-result artifact writing remains Milestone 8. |
| Grain-key null and duplicate checks | Source null keys, target null keys, source duplicate keys, target duplicate keys, composite keys, duplicate fully non-null key tuples, null-containing duplicate candidates, sampled contracts. | Null and duplicate grain-key results are explicit. Duplicate-key checks count only fully non-null grain-key tuples, null-containing tuples belong to null-key checks, and sampling does not remove non-null or uniqueness requirements. | 7.3 execution tests for each side, composite keys, duplicate-plus-null cases, and sampled/non-sampled cases. | Key semantics ADRs, source/target privacy gate, sampling safety rules. | Raw key examples and failure exports remain evidence/failure-detail scope. |
| Missing and extra key checks | Source-minus-target missing keys, target-minus-source extra keys, distinct fully non-null key tuples, duplicates present, nulls present, empty sides, type mismatch. | Missing/extra key checks compare distinct fully non-null grain-key tuples only and fail clearly without inferred mappings, silent coercion, or misleading empty output. Nulls and duplicates remain owned by their own safety checks. | 7.3 execution tests for missing/extra keys, duplicate and null interactions, empty sides, mismatched key types, and prerequisite interactions. | Comparison execution placement strategy and no silent mapping/coercion rules. | Row-level value comparison remains later scope. |
| Dependent row-level check blocking | Null grain keys, duplicate grain keys, missing prerequisite results, future row-level value checks. | Dependent row-level value checks are blocked when source or target grain keys are null or non-unique. | 7.3 prerequisite/blocking tests; no value comparison execution required. | Locked key semantics and high-risk phase exit review. | Implementing row-level value checks remains a later milestone. |
| Scan-budget and query-plan safety | Bounded local/dev relation-backed fixture, local base-table metadata, retained DuckDB sidecars, DuckDB views, externally backed relations, production estimate present before M8 settings, production unknown estimate, unavailable estimate, unsupported or malformed estimate capability, unsafe executing profile/analyze preflight, over-budget estimate when representable. | Key-safety checks may execute only when scan scope and budget status are explicit. Bounded local/dev execution requires internal local, relation-backed, file-size-bounded classification with no retained local DuckDB sidecars and non-executing catalog proof that both endpoints are local DuckDB base tables; it is the only M7.3 allowed scan path. Production estimate-present, unknown, unavailable, unsupported, malformed, unsafe, or over-budget outcomes are `not_executable`, not data failures. | 7.3 tests for allowed bounded local/dev execution, local base-table metadata, retained DuckDB sidecars blocked before adapter setup, DuckDB views and externally backed relations blocked before data queries (catalog proof now occurs inside an owned read-only session), recorded bounded-local classification, production estimate-present blocked before M8 settings, production unknown estimate, unavailable/unsupported/malformed estimate capability, unsafe preflight, over-budget signals when representable, and no scan after a hard budget block. | Gate 4L, comparison placement gate, source/target privacy gate. | Full user-facing budget settings, contract-level budget policy, production within-budget execution, and production adapter scan-estimation conformance remain later work. |
| Aggregate metric execution | Ungrouped `sum_diff`, grouped aggregate diff, numeric domains, inclusive tolerance, unresolved named policy, empty aggregates, group presence, non-finite results, overflow, type mismatch, bounded summaries, renderer separation. | Current bounded compiled `sum` execution preserves exact arithmetic, validates finite native floating-point differences, blocks unresolved applicable policies, and uses a private bounded grouped runtime summary without changing compile rendering. | 7.4 helper, real DuckDB renderer/service, loader and lifecycle tests for all cases in the prework matrix; existing compile detail proof retained. | ADR 0009; Gate 3D; typed operation catalog re-check; comparison execution placement; source/target privacy gate. | Timestamp/string tolerance, normalization, schema policy, and new metrics remain future scope. |
| Public output and generated artifacts | Terminal output, diagnostics, logs, run-result artifacts, evidence/report/failure-detail links. | Milestone 7 public output is limited to assigned execution/result surfaces; no generated run-result/evidence artifacts appear before Milestones 8 and 9. | 7.1-7.4 negative tests for absent `target/run_results.json`, evidence, report, and failure-detail output unless scope changes. | Generated artifact lifecycle gate; Milestone 8 and 9 boundaries. | `target/run_results.json` belongs to Milestone 8; evidence/report/failure details belong to Milestone 9. |
| Execution placement and no silent fallback | Row count, key checks, aggregate checks, unsupported placement, missing capability, materialization requested too early, third-engine comparison requested too early, and in-memory/Python fallback temptation. | Each executing sub-milestone uses only its locked placement strategy. Unsupported or unavailable placement fails with explicit blocked/not-executable diagnostics rather than silently changing execution engine. | Pre-7.2, 7.3, and 7.4 placement tests for supported pushdown, unsupported placement, missing capability, and no fallback/materialization cases. | ADR 0021 and comparison execution placement gate. | Generic placement syntax, staging/materialization, third-engine comparison, and fallback policies remain future scope unless separately designed. |

The final Milestone 7.1 acceptance/conformance matrix, edge-case matrix, and
BDD workflow scenarios live in `docs/planning/milestone-7-1-prework.md`. The
same prework artifact also contains the 7.1 gate satisfaction proof and
phase-exit checklist, plus the exact future implementation file/test map.

Future result, evidence, state, sink, probabilistic, and adapter conformance matrix:

| Dimension | Owning milestone | Cases | Expected behavior | Test coverage | Docs or gate impact | Out-of-scope rationale |
| --- | --- | --- | --- | --- | --- | --- |
| Scan-budget configuration and execution advisories | 8.1 | Config validation/precedence, bounded local admission, trustworthy non-executing estimates, unknown/over-budget, scan versus returned/transfer size, workload/cost limitations, warning versus hard block, safe recommendations. | Preserve supported semantics; no scan after hard block and no silent scope change. | Config, scan guard, policy and runtime admission tests; advisory redaction and no-auto-rewrite tests. | Gate 4L, 4I, 3F2, 6, applicable adapter gates; ADR 0025 and ADR 0026; [verified scoped resource prework](../planning/milestone-8-1-2-prework.md), A1-A13. | Engine-specific production estimates and deeper suggestions remain later work. |
| Local resource policy and calibrated admission | 8.1 | Hardware/cgroup, RAM/CPU/disk, native controls across pins, large efficient and small expensive fixtures, compression/skew/repeated scans, unknown evidence, overrides. | Useful measured defaults, no arbitrary footprint restriction or false resource guarantees. | Expanded A10-A13 and existing cases; bounded version-pinned probes. | Gate 4L/4I/4B/4J/8C; ADR 0026. | Scoped native-first policy verified; preserve its regression cases. Scoped configuration: test project/target/connection precedence, atomic setting replacement and reset, wrong adapter, unknown names, inactive/unreferenced values, same-context alias conflict, identity and factory payload invariance, parse/compile and injected loaders, private diagnostics. Approved percentage extension: test independent auto/fixed/relative memory and spill, strict 1-100 and conflicts, exact arithmetic and units, capacity increase/decrease at next check, unknown denominator refusal vs automatic advisory, fixed adjustment, native effects in both invocation modes; retain all other gates. |
| Resource lifecycle | 8.2 | Deadlines, timeout/cancel confirmation, cumulative resources, concurrency, spill/connection cleanup and retries. | No hidden retry/escalation or false stopped outcome. | B8-B10, lifecycle tests. | Gate 5/4L/4I/3F2/6; ADR 0027 and [lifecycle prework](../planning/milestone-8-2-prework.md). | Reuse verified M8.1.2 prerequisite controls; production invocation proof remains required. |
| Safe resource metadata | 8.3 | Effective policy, estimate/actual/unknown, enforcement, timeout/cancel/cleanup and privacy. | Safe allowlist and truthful outcomes. | C10, artifact and CLI tests. | Gate 5/5E/4L/6. | No raw host/plan/data metadata. |
| Native resource and workload conformance | 11-13, 12.5, 29 | PostgreSQL/Snowflake native controls/evidence, richer analysis, cross-adapter safety/performance. | No universal cost score or unsupported claims. | Experimental checkpoint tests and shared conformance. | Gate 4L/4I/3L/8/8C; [assignments](../planning/execution-resource-safety-assignments.md). | Preserve prior regressions. |
| Execution planning and lifecycle | 8.2 | Identity, timing, status/reason aggregation, setup/execution/cleanup failures, scope, admission/advisory metadata. | Existing RunService owns lifecycle, including distinct failures and truthful timing; no writer or selector. | Service/check-engine lifecycle and status tests; privacy and no-write tests. | Gate 5, 4I, 4L, 3F2, 6, selector readiness; ADR 0014/0021/0022/0025/0027 and [lifecycle prework](../planning/milestone-8-2-prework.md). | Durable output is the next phase. |
| Local run-result artifact ([C1-C10 prework](../planning/milestone-8-3-prework.md)) | 8.3 | Run metadata, placement metadata, adapter/capability status, artifact references, sink-reference placeholders, scan-budget and advisory metadata, terminal summary, exit codes, diagnostic preservation, privacy defaults, whole-project scope metadata that can later represent selected scope. | `target/run_results.json` is the first local machine-readable result artifact and records safe metadata without writing evidence, result tables, state, or external sinks. It must not bake in whole-project-only assumptions that would make future selected-scope runs misleading. | Runner/result artifact tests for pass, fail, error, blocked, diagnostic preservation, privacy redaction, atomic publication, stale-output and failure cleanup, local artifact path/versioning, scope metadata, and no sink writes. | Generated artifact lifecycle gate, selector-readiness gate, ADR 0021 placement metadata, ADR 0022 result/evidence boundary. | Evidence reports, failure details, result tables, state, and selector execution remain later milestones. |
| Private evidence acquisition | 9.1 | All existing nine families, strict private policy, exact failure units and typed metadata, row/byte/width and cumulative budgets, native binding, cancellation/cleanup, privacy and sealed handoff. | Preserve existing comparison and v1/CLI/config behavior; no new durable evidence files. | [A01-A12 acquisition acceptance and 72 capture dispositions](../planning/milestone-9-1-prework.md), existing native/standard CI and targeted actual implementation tests. | ADR 0029, existing execution/resource/type/diagnostic/privacy gates. | Public config, CSV/HTML and v2 publication belong to 9.2. M9.5 retains type expansion/collation. |
| Basic local evidence and failure details | 9.2 | Local report, typed bounded failure details, disabled/local/terminal-only modes, truncation/omission, privacy, verified artifact references and scope. | Approved report and evidence contract, explicit local output policy and independent command/publication outcomes. | [B1-B4 implementation contract](../planning/milestone-9-implementation-design.md), [RH01-RH11 report contract](../planning/milestone-9-report-design.md), [B01-B22 focused prework and validation ledger](../planning/milestone-9-2-prework.md), actual publication/CLI/privacy/native CI, standard CI, browser and scale proof. | ADR 0022/0029, diagnostic, privacy, generated artifact lifecycle, selector-readiness and sink boundary gates. | Production result tables, external stores, advanced evidence/state/selector execution remain later work. |
| Minimal contract/path selectors | 10.6 | Contract selector, exact project-relative path selector, nested contract files, multi-contract YAML file selection, metric-generated checks inside selected contracts, optional contract exclusion, optional simple contract-name pattern exclusion such as `contract:experimental_*`, compile, SQL rendering, run, selected-scope metadata, empty selection, invalid selector method, unsupported resource kind. | Early selectors operate only on explicit contract/path scope and fail clearly for unsupported syntax. `path:...` uses manifest paths, not independent filesystem scans. Selecting a multi-contract file includes all contracts in that file unless later composition narrows it. Contract exclusion and simple contract-name patterns are included only if the selector gate locks pattern syntax and select/exclude precedence. Generated artifacts, terminal output, run results, and evidence references identify the selected scope. | CLI/service tests for `compile --select`, `compile --render-sql --select`, `run --select`, `run --exclude` when admitted, nested paths, multi-contract files, metric-generated checks, invalid syntax, no matches, unsupported method, artifact cleanup, and selected-scope metadata. | Selector semantics gate, generated artifact lifecycle gate, artifact freshness gate, compatibility matrix. | `selectors.yml`, named selectors, check-level selectors, tag/domain/package selectors, state/result selectors, graph operators, directory-prefix path selection, and partial parse remain later scope. |
| Rich selector expansion | 19 | Named selectors such as `selector:critical_reconciliations`, check-level selection such as `check:customer_revenue.row_count`, richer select/exclude composition, contract-pattern exclusion not admitted into the minimal selector subset, optional tag/domain/package selectors, optional state/result selectors after supporting artifacts exist, selected-scope metadata across generated outputs. | Rich selectors build on the minimal selector surface without changing existing selector meaning or making partial artifacts/evidence look like whole-project results. | Selector parser and resolver tests, CLI composition tests, artifact freshness and cleanup tests, run/evidence scope tests, empty/invalid selector diagnostics, and compatibility regression tests for minimal selectors. | Selector semantics gate, generated artifact lifecycle gate, state/run-result compatibility gates when state/result selectors are included. | Transformation-style graph selection, dependency expansion, or state/result selectors remain out of scope until their supporting project graph, state, and result artifacts are stable. |
| Sampling and probabilistic key coverage | 24 and 26 when used for sampling or CDC | Bloom/sketch-like summary build, transport/storage, probe, compare, cleanup, false-positive policy, false-negative prohibition, canonical composite-key serialization, partition/window scope, bidirectional A-to-B and B-to-A probing, exact-confirmation behavior. | Probabilistic summaries never look exact unless exact confirmation runs. Suspected missing/extra records use explicit wording and cannot drive raw failure-detail export without the locked confirmation policy. | Sampling/CDC tests only after Gate 4K: deterministic serialization, partition/window isolation, bidirectional probing, false-positive safeguards, cleanup, privacy, and exact-confirmation gates. | Gate 4K plus ADR 0021/0022 follow-up, sampling execution gate, CDC implementation gate, adapter capability gates. | No Bloom/sketch behavior is required for Milestone 7.1, 7.2, 7.3, 7.4, 8, or 9 unless explicitly re-split. |
| State, watermarks, and persisted samples | 25 | Local state format, watermark bootstrap, advancement, rollback/retry, persisted sample keys, previous-failure keys, versioning, recovery, state/result/evidence separation. | Recurring validation state is explicit, versioned, reproducible, and not confused with result tables or evidence sinks. | State backend tests for bootstrap, advancement, failed-run behavior, persisted samples, previous-failure state, versioning, recovery, and no result/evidence sink writes. | State/watermark gate and compatibility docs. | Remote or database-backed state remains Milestone 37; production result tables remain 25.5. |
| Production result tables and sink writes | 25.5 | Source, target, or third configured destination, sink requiredness, unsupported/missing/malformed capability, unsafe destination config, schema versioning/migration, append/upsert semantics, idempotency, retry, partial write, retention, sink-write status, privacy. | Table-backed result/evidence sinks write only when explicitly configured and adapter-supported. Sink failures are distinguishable from reconciliation failures and never fall back silently to local-only success. | Sink writer tests for each destination class, capability mismatch, unsafe config, migration failure, partial write/retry/idempotency, retention, required/optional sink behavior, privacy, and sink status. | ADR 0022, result table writer gate, adapter write/sink conformance gate. | No table sink writes before 25.5; adapter packages cannot claim sink compatibility before Milestone 29 conformance. |
| Adapter write/sink conformance | 29 | Adapter API support states, write capability declarations, result/evidence table writes, schema migration hooks, required sink failure behavior, privacy-safe diagnostics, unsupported/unknown/malformed states. | Shared adapter conformance proves write/sink behavior before external adapters claim compatibility. Unsupported or malformed support fails clearly before data movement. | Shared adapter test-kit rows for write/sink APIs, capability support states, schema migration, destination validation, sanitized diagnostics, and no silent fallback. | Gate 8 plus ADR 0022 and capability catalog updates. | Adapter package split can proceed only after the relevant conformance surface is locked. |
| Adapter probabilistic-summary conformance | 29 | Summary build/probe/compare APIs, canonical composite-key serialization, hash/canonicalization rules, partition/window scope, intermediate storage/cleanup, false-positive policy, exact-confirmation hooks, privacy. | Adapters cannot claim Bloom/sketch-like support until shared tests prove deterministic, privacy-safe, bounded behavior and clear exact/probabilistic result semantics. | Shared adapter test-kit rows for summary lifecycle, serialization compatibility, bidirectional probing, cleanup, capability mismatch, and exact-confirmation signaling. | Gate 4K, Gate 8, ADR 0021/0022 follow-up, capability catalog updates. | Probabilistic support is optional and future-gated; exact checks remain the default safe path. |
| Native SQL optimization and dialect validation conformance | 29 | Typed-operation rendering, adapter-native SQL snapshots, optional dialect syntax validation, semantic comparison coverage, no direct YAML-to-SQL compilation, no untyped `select *` comparison plans, no naive full-row joins, no unbounded row movement, no hidden partition/window filters, no blind transpilation compatibility claims. | Production adapters cannot claim execution compatibility until shared tests prove their rendered SQL preserves Core typed-plan semantics, stays within the locked execution placement, and fails clearly instead of falling back to unsafe or expensive comparison strategies. | Shared adapter test-kit rows for SQL snapshots, dialect validation where useful, capability-specific semantic execution, unsupported-placement diagnostics, and privacy-safe snapshots. | Gate 4I plus Gate 8, with Gate 4G required before row-hash comparison and Gate 6 required for source/target output. | Syntax validation alone is not correctness proof; row-hash, materialization, external engines, and large failure exports remain separately gated. |
| Advanced evidence and large-result stores | 31 | JSONL/streaming failure details, pagination, chunking, row limits, truncation, external store references, retry/idempotency, cleanup, retention, masking/redaction, exact-confirmation before probabilistic export. | Large mismatch sets move through bounded artifacts or sink references, not embedded run-result rows. Large-result failures report separately from reconciliation failures. | Advanced evidence tests for JSONL/streaming, pagination/chunking, truncation, privacy, external reference metadata, cleanup, retries, retention, and exact-confirmation gating. | Gate 6C, ADR 0022, advanced evidence gate. | Basic local evidence remains Milestone 9; production result tables remain 25.5. |

Aggregate execution tests must independently prove exact integer and decimal
arithmetic (including high precision and context independence), native finite
FLOAT/DOUBLE subtraction and canonical tolerance boundaries, BIGNUM result
domain and transport, signed extrema, malformed summaries, non-finite
operands/differences, and overflow. Parameterize grouped and ungrouped
comparisons over the supported domains and both directions of a difference.
Assert missing or unresolved applicable tolerance policy blocks before data
queries and explicit valid metric overrides remain executable. Preserve the
existing compile renderer tests and use a separate runtime-summary suite to
prove one-row output for high cardinality, null-safe composite groups, full
coverage, and strict shape validation. The detailed acceptance matrix and
file map are in `docs/planning/milestone-7-4-prework.md`. Required DuckDB CI
must execute the actual semantic tests, not only SQL snapshots.

The representative DuckDB version compatibility lane pins Python 3.11 and
DuckDB 1.0.0, 1.3.2, 1.4.5 and 2.0.1. It runs existing semantic coverage
and the isolated numeric suite separately and fails on either failure.
The older-engine cases explicitly test arbitrary-size native operation
availability rather than require modern BIGNUM syntax. Preserve ordinary
numeric proof, actual native type evidence and existing capability; no
lossy fallback or dependency-floor change. The existing mandatory three
Python-version semantic jobs retain all current numeric probes.
Add exact arbitrary-size transport beyond Python's digit limit, cancellation
and multi-threaded SUM cases. Representative engine proof is not a claim
of all-version or production support.

### Adapter tests

Base adapter tests should cover:

- adapter API version compatibility,
- capability declarations,
- metadata shape,
- relation existence,
- query execution,
- quoting,
- limit compilation,
- typed operation rendering,
- unsupported capability diagnostics.

Adapter tests for key-dependent operations should cover null-key detection,
duplicate-key detection, key-diff rendering, and CDC-key operation rendering
where supported.

The in-core DuckDB semantic tests must be gated in CI with the optional DuckDB
extra installed. The required CI job installs `.[dev,duckdb]`, sets
`RECON_REQUIRE_DUCKDB_TESTS=1`, and runs the adapter, check-engine, service,
and CLI test directories in full. This includes renderer comparison tests,
actual DuckDB run-service execution, and CLI privacy tests. Directory-level
selection keeps new and reorganized test modules in the required job rather
than relying on a fixed list of filenames. Required DuckDB coverage must fail
rather than silently skip when the dependency cannot be imported.

Future shared adapter test-kit and adapter-repository semantic jobs must follow
the same rule: required capability conformance jobs install the adapter package
or optional extra under test and fail when the dependency is missing or
unimportable. Local developer convenience skips are acceptable only outside
required conformance gates.

Production adapters should eventually use a shared adapter test kit. The same
test kit should run in every adapter repo and should include operation-rendering
golden tests. Experimental incubation under ADR 0024 must satisfy existing
pre-creation gate requirements, pin the tested Core/test-kit/adapter revisions,
and carry over applicable regression capture cases. Keep in-core regression
coverage until equivalent shared coverage is proven. Experimental semantic
jobs must also fail when a required dependency is missing; only proven scoped
capabilities may be exercised.

The shared adapter test kit should include adapter API conformance tests
separate from SQL comparison conformance. These tests should verify adapter
registry and factory behavior, including that a factory returning neither an
adapter nor diagnostics, or returning a malformed resolution result, fails with
`RC_ADAPTER_RESOLUTION_FAILED` instead of allowing adapter-aware rendering or
execution to succeed. Malformed diagnostic containers or entries inside a
factory resolution result are malformed resolution results and must also fail
with `RC_ADAPTER_RESOLUTION_FAILED` before diagnostic redaction, rendering, or
artifact-writing, or execution consumes them. Malformed field values are part
of this boundary: representative conformance cases should include a string
severity such as `"error"` instead of `DiagnosticSeverity`, empty or non-string
`code` or `message`, non-string optional context fields, and non-integer
`line` or `column` values. The same conformance suite should verify that missing
or invalid adapter API version declarations fail with
`RC_ADAPTER_API_VERSION_UNSUPPORTED`, malformed capability support states become
structured diagnostics, invalid or exception-raising `adapter_type` metadata
fails with `RC_ADAPTER_METADATA_INVALID`, profile `type`/adapter metadata
mismatches fail with `RC_ADAPTER_TYPE_MISMATCH`, empty renderer output fails
with `RC_ADAPTER_RENDERED_SQL_EMPTY`, malformed non-empty renderer output fails
with `RC_ADAPTER_OPERATION_RENDER_FAILED`, including unsafe or duplicate
renderer step names, public/shared rendering helpers that accept explicit
renderers fail before rendering when adapter API compatibility fails or the
renderer `adapter_type` is missing, malformed, exception-raising, or different
from the resolved adapter type, and adapter factory exceptions, adapter metadata
exceptions, and capability declaration exceptions become sanitized structured
diagnostics instead of raw exceptions that can leak rendered profile keys or
values.
It should also verify adapter interface segregation: a minimal `BaseAdapter`
does not need relation metadata methods, relation metadata access requires the
nominal `RelationMetadataAdapter` interface, inherited compatibility shims or
method presence alone do not make an adapter metadata-capable, and
`metadata_columns` support does not authorize metadata calls without that
interface.
Malformed renderer-output coverage must include invalid later rendered steps
and case-insensitive output collisions, and artifact writer tests must prove
direct empty or malformed rendered SQL writer requests and later empty or
malformed rendered SQL batch requests fail before any compiled SQL directory or
file is created. Artifact preflight tests must include exact output paths that
already exist as directories or other non-files, including overwrite-enabled
calls. Batched artifact writer tests must prove the full batch is validated and
preflighted before the first compiled SQL file is written. Current Core tests
cover `RenderedSql.required_capabilities` as executable requirements before SQL
publication. Shared renderer and adapter-repository tests must preserve and
expand that coverage: supported step-level capabilities pass, while unsupported,
not-implemented, unknown, versioned, malformed, or extra renderer-declared
capabilities fail clearly before SQL artifacts, run results, evidence, or
adapter test snapshots are published.
Factories that return both an adapter and diagnostics, or both an adapter and
malformed diagnostics, should be treated as setup failures; the returned adapter
must not be used for rendering or execution.
Adapter setup failure cases must also verify that adapter-aware compile writes
no compiled SQL, marks affected compiled checks blocked with structured
diagnostics, de-duplicates repeated same-connection setup diagnostics in service
and CLI output, and preserves distinct source/target connection setup
diagnostics. They should also prove that adapter setup diagnostics do not hide
render diagnostics from otherwise resolvable contracts in the same
adapter-aware compile invocation.

Profile-backed diagnostic redaction tests must include DSN component and
derived-fragment cases, not only whole rendered connection strings. Required
cases include username, password, host, path, query values, percent-decoded
values, and substrings appearing independently in diagnostic code, message,
hint, path, `resource_type`, `resource_name`, `line`, `column`,
`rendering.adapter_type`, logs, run results, evidence, and adapter test
snapshots for every surface that claims compatibility.

Adapter-aware compile tests should also cover the core-owned case where compile
validation fails before adapter rendering starts. When `--render-sql` was
requested, otherwise renderable checks must be marked `blocked` with
`RC_ADAPTER_RENDERING_BLOCKED_BY_COMPILE_DIAGNOSTICS`, compiled SQL must not be
written, and adapter factories/renderers must not be invoked. A future shared
adapter test kit only needs this case when it drives core compile flows; pure
adapter API conformance should reference the core artifact requirement instead
of duplicating compiler validation tests.

The same adapter API conformance suite must satisfy the Adapter/Profile
Diagnostic Conformance Gate in `docs/compatibility/adapter-api.md` before
adapter execution, connection debug or profile validation commands, external
adapter repositories, or compatibility claims rely on rendered profiles. It
should verify selected profile/target loading, referenced-connection filtering,
missing environment variables,
environment-variable defaults, `{{ env_var(...) }}` and bare `env_var(...)`
forms in non-routing connection fields, unsupported template syntax including
`{{ ... }}`, `{% ... %}`, and `{# ... #}`, unsupported bare env-var
expressions, embedded env-var calls, filters, literal adapter `type` handling,
and adapter diagnostics returned after rendered profile config is available.
Unsupported env-var/template cases should verify that invalid syntax fails
before adapter resolution and does not survive as literal connection config.
Literal adapter `type` cases should verify that connection `type` is a
non-empty literal string; `{{ ... }}`, `{% ... %}`, `{# ... #}`, or
`env_var(...)` in `type` fails profile config before adapter resolution;
adapter factories and renderers are not invoked; compiled SQL is not written;
and the rendered environment value does not appear in diagnostics or artifacts.
Adapter choices
that vary by environment should be represented by separate selected targets or
separate named connections, each with a literal `type`, not by rendering the
adapter type from environment variables.
Factory, optional dependency, API compatibility, capability, metadata,
rendering, and execution diagnostics should be tested as public output and must
not leak rendered connection config keys or values classified as unsafe for
diagnostics. Adapter API compatibility diagnostics are part of this
conformance surface because they can be derived from profile-backed adapter
instances; render-phase diagnostics and `rendering.adapter_type` metadata are
part of the same surface. Adapter diagnostic conformance tests should also
assert that adapter-provided diagnostics include safe non-empty messages and
that core redaction replaces unsafe message text with a generic safe message
instead of dropping the message field. Redaction tests should include
case-variant and simple transformation cases, including uppercase or lowercase
config keys, non-string rendered values, case-changed rendered values, DSN
substrings, tokens, and passwords appearing independently in diagnostic
`code`, message, hint, path, `resource_type`, `resource_name`, `line`, `column`,
`rendering.adapter_type`, and any future structured diagnostic fields.
Diagnostic `code` cases must include unsafe config keys and rendered values in
both delimiter-separated and separatorless forms, such as `RC_PASSWORD_LEAK`,
`RCPASSWORDLEAK`, `RCsuper-secretLEAK`, and `RC12LEAK`. They must also verify
safe adapter diagnostic-code preservation for incidental non-secret config-key
substrings, such as `RC_ADAPTER_CAPABILITY_UNSUPPORTED`. Numeric field cases
must cover integer-valued `line` and `column` diagnostics as well as numeric
strings that match rendered scalar profile values. They must include short
numeric rendered scalars, for example `port: 12`, in diagnostic `code`,
diagnostic text, unsafe resource metadata, numeric `line`/`column`, and
`rendering.adapter_type`, so the suite proves exact short-token redaction and
not only long secret-like tokens. Short numeric scalar cases should include
alternate integer-equivalent representations such as `12.0`, `+12`, and
`1.2e1`. They must cover both directions: an integer-like profile scalar emitted
by an adapter as a decimal or scientific string, and a rendered numeric-string
profile scalar such as `"12.0"` or an env-var-rendered string emitted by an
adapter as `12`, `+12`, or `1.2e1`. Assertions should inspect the specific
public diagnostic or rendering fields under test rather than scanning whole
generated artifacts where checksums or stable IDs can contain unrelated short
numerals.

Before check execution, runner/results, evidence/reporting, debug commands, or
adapter test-kit execution surfaces are implemented or claimed compatible, add
source/target data privacy conformance tests. These tests should assert that
terminal output, logs, diagnostics, `run_results.json`, failure details,
reports, evidence, adapter runtime errors, database error text, and test
snapshots do not expose raw rows, comparison keys, normalized values, aggregate
values, row counts, relation names, query text, or other source/target context
unless the source/target data privacy policy explicitly classifies the output
as public or allows controlled export. Cases should cover pass, fail, error,
skipped, truncation, disabled failure export, masked/hash-only output, adapter
runtime errors, database errors, and raw adapter/database/runtime exception text
so a value suppressed in one public surface cannot leak through another.

Before creating, publishing, or splitting a shared adapter test-kit repository,
define a SQL comparison conformance matrix. The matrix should make comparison
semantics executable across adapters and should cover:

- null-safe equality,
- distinct non-null key-diff semantics,
- nullable grouped aggregate keys,
- no implicit type coercion or combination-casting matches,
- representative cross-type value cases such as numeric/string,
  boolean/numeric/string, decimal/float, and date/timestamp where supported,
- key-diff type mismatches fail instead of returning misleading missing/extra
  key rows,
- grouped aggregate key type mismatches fail with clear Recon or adapter-level
  errors instead of raw dialect binder errors,
- aggregate input column and value type mismatches fail instead of being
  compared through dialect implicit casts,
- same-type unsupported or non-numeric aggregate metric inputs fail with clear
  Recon or adapter-level errors instead of raw dialect binder errors,
- boolean aggregate inputs fail for `sum` semantics when an engine treats them
  as true-value counts instead of numeric aggregates,
- valid exact numeric aggregate inputs, including large integers and decimals,
  are not rounded or widened through lossy casts before comparison,
- unsigned large-integer aggregate inputs, such as DuckDB `UHUGEINT`, either
  prove exact aggregate comparison behavior or fail with clear adapter-level
  errors,
- empty aggregate result semantics are explicit before execution conformance is
  claimed, including cases where an engine returns `NULL` for `sum` on empty
  groups rather than zero, how two empty aggregate results compare, how empty
  aggregate `NULL` is distinguished from numeric zero, and how run
  results/evidence surface that distinction,
- empty source/target relations with mismatched key or group-key types still
  fail instead of producing empty trustworthy-looking comparison output,
- grouped aggregate renderers do not use cross-type coalescing for source and
  target group keys,
- same-context rendering requirements fail clearly when a renderer cannot safely
  bridge multiple connection configs,
- capability-specific behavior for unsupported casts, normalization, hashing,
  timestamp, semi-structured, or metadata-dependent comparisons,
- clear diagnostics or unsupported capability results when an adapter cannot
  safely perform a comparison.

### Artifact tests

Tests for generated artifacts.

Examples:

- manifest JSON shape,
- top-level artifact headers,
- compiled contract shape,
- compiled checks shape,
- invocation IDs included for compile and run artifacts,
- run results shape,
- diagnostics included,
- check requirements included,
- identity metadata included,
- blocked checks include `blocked_by` and a machine-readable reason code,
- render-sql requests blocked by compile validation use `rendering.status:
  blocked` with `RC_ADAPTER_RENDERING_BLOCKED_BY_COMPILE_DIAGNOSTICS`, not
  `not_rendered`,
- artifact versions included.
- diagnostics preserve code, severity, message, path, resource context, and
  hint where available.

Manifest tests for resource indexing should assert that non-contract files are
included in `files` with path, `resource_type`, and checksum only, and that no
top-level parsed resource summaries are emitted before those schemas exist.

### CLI tests

Tests for command behavior.

Examples:

- `recon init`,
- `recon parse`,
- `recon compile`,
- `recon run`,
- exit codes,
- terminal summaries,
- failed commands print each diagnostic code and message, including profile,
  adapter, runtime, and evidence diagnostics as those phases are implemented.
- failed parse/config commands do not print raw YAML parser snippets,
  source/target query text, rendered profile values, credentials, or private
  literals from malformed authored files.

## Golden tests

Golden files can be used for compiled artifacts.

Use golden tests carefully so they verify public behavior without becoming brittle.

## Test fixtures

Fixtures should be small and deterministic.

Avoid real customer data.

Use fake business examples.

## Continuous integration

CI should run:

```text
format check
lint
type check
unit tests
parser tests
compiler tests
artifact tests
CLI tests
```

Adapter integration tests that require external services can run separately.

## Design principle

If a behavior can affect evidence trust, it needs tests.

## Mandatory M9.5 delivery checkpoint

M9.5 mandatory pre-MVP regression suite: execute existing key and scalar/grouped aggregate checks across proven lossless differing physical types (INTEGER/BIGINT and exact decimals), with independent truth, boundary/overflow, null/composite/collision, stale binding, negative capability and privacy cases, same-type regression and pinned native conformance. Expand T1-T10 and applicable R1-R10 to exact test IDs in approved prework; M10 exit requires implementation proof, not planned tests. See [type compatibility assignments](../planning/type-compatibility-assignments.md).

## Equivalent validation when local execution is unavailable

Local execution is preferred, not a prerequisite when unavailable. Required
validation and milestone gates remain unchanged. Use equivalent repository
revision/diff inspection and CI proof without a separate local-execution
waiver. Pin base/head, inspect complete changed surfaces, review all
applicable gates, acceptance/test ownership, compatibility, privacy,
design integrity and orphaned requirements. Review branch-wide regression
capture decisions using the actual advisory command or an explicitly
documented equivalent inspection of its routing and capture requirements;
never claim an unexecuted command ran.

Prefer existing CI on the exact revision, including required pre-commit,
lint, formatting, typing, tests and supported native-version suites. Verify
actual jobs, commands, results and skips. Write tests before implementation;
when local execution is unavailable, routine changes may use reviewed expected
failure followed by verified GREEN CI without a separate RED CI run. Actual
RED evidence remains mandatory for critical regressions, uncertain
reproduction, material safety/correctness negative proof, and explicit gate
requirements. Record observed versus expected failure and rationale; preserve
all GREEN coverage and cumulative review requirements. When required proof is unavailable
from existing jobs, use narrowly scoped temporary CI validation on an
isolated branch with bounded synthetic fixtures, exact revision/version
and commands, minimum permissions, no secrets or production data, and
verified removal of temporary files. No temporary execution infrastructure
on main or product branches. Respect repository security and branch
protection. Record exact evidence, equivalent checks, missing proof and
cleanup. Missing required proof remains a blocker to readiness or gate
satisfaction, not a reason to weaken tests. Ordinary design, implementation,
merge and release approval requirements are unaffected.

## Targeted M7.4 grouped correction testing checkpoint

Follow the [correction prework](../planning/milestone-7-4-prework.md#targeted-bound-grouped-runtime-correction---approved-prework),
including G1-G11 and exact-head review. Preserve strict low-level and public
rendering, require actual owned binding and ordered guards for the optimized
private grouped path, and verify native truth and scale across the four
pinned engines. Test-first critical regressions require actual RED proof;
no new timing SLA or version exclusions. The existing legacy collation
finding is assigned to M9.5 by maintainer approval; preserve explicit
four-pin differential evidence here without new exclusions. Implementation
was separately approved; final acceptance, cumulative review and exit
approval remain required.

## Platform and dependency compatibility

[Gate 4L P1-P6](../planning/execution-resource-safety-assignments.md#mandatory-platform-compatibility-and-graceful-degradation-gate-4l) is a mandatory native and shared-conformance requirement. The tested matrix describes evidence, not a runtime version allowlist.

The approved native-first implementation retains outcome-based compatibility
testing; mechanism-specific retain/replace/retire dispositions are recorded
in M8.1.2 prework and regression capture metadata. Native control effects, shared-session
noninterference, actual scratch privacy, correct outcomes and graceful
degradation remain mandatory. M8.1.2 owns the first persistent local-resource compatibility workflow, before
exit. Keep existing required semantic/pinned-engine CI. On resource/native lifecycle,
dependency, OS/runner or compatibility changes and before release/promotion,
run targeted representative native platform coverage (including actual
control effects, bounded transport and cleanup), not just import checks.
Maintain distinct older/current pinned supported releases where runner
availability permits, plus rolling latest OS and resolvable recent compatible
dependencies; confirm actual release/build, architecture, Python and
dependency/engine version from each job. Select a risk-based matrix: native
minimum/current engine and dependency versions, Python 3.11-3.13 current
declared test lanes, representative platform and architecture intersections,
with extra combinations for affected controls. Do not count aliases as
different OS releases or automatically drop prior supported regressions.
Use isolated bounded fixtures and no customer data.

The native-resource-compatibility.yml workflow implements monthly cadence,
manual dispatch, relevant PR/main changes and release tags. Its initial
nine-lane exact proof is recorded in the compatibility matrix; preserve
standard required CI and revalidate the final milestone revision. New releases and runner
image/label retirement, reported compatibility failures, or a relevant
dependency update require reevaluation rather than waiting for the next
schedule. Check scheduled runs are enabled and actually ran; record missed
runs, unavailable platforms and proof gaps, use equivalent environments as
needed. Rolling failures require triage and capture, not silent suppression;
known supported regressions block relevant release/exit. Unsupported or
untested environments are not automatically refused at runtime; prove
required controls independently. A new version without a suitable CI image
must not be listed as verified solely because a synthetic test passed.

Exercise unknown future versions, unavailable/denied/malformed observations,
partially available facts, actual equivalent controls, missing required
controls, and warnings in terminal/captured logs without changing check
status, exit categories, privacy or scope. For each adapter distinguish
client OS/driver, server/warehouse/cluster versions and deployment constraints;
apply only relevant native tests, with documented rationale. M10 readiness,
experimental adapter admission, M29 certification, and subsequent changes
must verify the matrix and unresolved P1-P6 obligations. Record evidence
and regression captures using existing metadata and compatibility matrix;
no parallel tracker.
