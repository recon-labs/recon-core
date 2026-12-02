# Milestone 9 - Evidence preflight (draft)

Status: Detailed investigation in progress; not approved design, gate closure, implementation
or release authorization. Core baseline `334f00f3c4d4db4f5d8251918d0a0b503e43c138`.
M8.3 post-merge CI 10/10 standard and 9/9 native platform passed.

## Scope and non-goals

The [build order](../implementation/mvp-build-order.md#milestone-9-evidence)
owns basic local failure CSV, simple report, artifact references, optional
local evidence modes, bounded/truncated details, and truthful evidence/sampling
scope. Preserve M8.3 required result publication until a separately approved
mode/compatibility decision explicitly changes it. No new check families,
selector or sampling execution, type widening (M9.5), history, state, remote
sinks, result tables, new repository or automatic additional scans by default.
No raw-value export by default; exact allowed fields require design approval.

## Decision inventory (unresolved)

| Area | Current authority | Required design question and proof |
| --- | --- | --- |
| Data policy | ADR 0022, 0028; Gate 3F2/6 | Which classes can be exported, with what explicit consent and precedence? Enumerate canaries for every output, HTML/CSV escaping, formula injection, filenames, native errors, masking and disabled modes. |
| Detail acquisition | ADR 0021/0026/0027; owned bound runner | Can exact, bounded details be obtained from the same admitted binding and comparison without unapproved repeated scans, result drift or changing check meaning? Prove per-family positive, negative and unsupported cases. |
| Resource safety | Gate 4L; R1-R10 | Distinguish scan/intermediate work, output rows/bytes, transport, memory, disk and cleanup. Prove deadlines, cancellation and released resources; unknown never zero. |
| Result/reference compatibility | ADR 0028; artifact versions | The v1 check artifact_refs and sink_refs are closed empty lists today. Determine safe reference shape, schema-version decision and reader compatibility before changing them. |
| Output modes | ADR 0022; Gate 5/5E | Define optional vs required writers, terminal-only implications, disabled local evidence and unsupported future sink-only configuration; retain primary outcomes and exit precedence. |
| Publication lifecycle | Gate 5E; artifact writer | Define safe paths, stale/orphan handling, partial writes, overlap, ordering, current invocation correlation, failure and cleanup. Do not claim multi-file atomicity from single-file replacement. |
| Evidence meaning | Gate 4P; selector/sampling readiness | Report actual validated invocation scope, executed vs blocked/skipped and truncation; distinguish full data, whole compiled scope and unknown scope; no new sampling execution. |
| Diagnostic conformance | ADR 0022/0028 | Reuse safe owner-attested diagnostic projection; preserve distinct events and never embed arbitrary engine or exception text. |

## Existing owners to investigate

- `services/run.py` seals a single invocation before `_run_publication.py`
  finalizes the public command. Evidence acquisition that needs native context
  cannot simply be appended after the seal/release or performed by writers.
- `services/_run_result_projection.py` prepares and validates a closed v1
  structural envelope; check references are currently `list[Never]`.
- `artifacts/run_result_writer.py` owns one reserved snapshot and exclusive
  staging/atomic replacement. It is not a general multi-artifact transaction.
- `services/_bound_runner.py`, `check_engine/key_safety.py`,
  `check_engine/aggregate.py`, `adapters/duckdb/_bound_execution.py` are
  candidate investigation surfaces, not an approved source map.
- Preserve `diagnostics/_run_projection.py` and existing owner-derived
  diagnostic semantics. No duplicate projection or generic raw model dump.

## Carryover and gate work

The regression-capture index routes to six capture ledgers. Initial review
identified `run-result-projection-privacy`, `aggregate-service-output-privacy`,
`aggregate-core-result-privacy`, `aggregate-native-service-group-presence`,
`duckdb-private-bounded-aggregate-transport`, `duckdb-private-typed-numeric-transport`,
`duckdb-owned-project-binding` and `project-binding-check-local-cleanup` as
candidate carryovers. This is not an exhaustive disposition. Expand all
matching rows and trigger surfaces, map exact test nodes and resolve pending
items before approval. Preserve existing artifact, CLI, parser/configuration,
profile privacy and native lifecycle regressions. No capture row or gate is
closed by this preflight.

R1-R10 require applicability review: R1/R8 provenance, R2/R3/R4 native and
host controls, R5 binding/admission, R6 cancellation/cleanup, R7 cumulative
work, R9 truthful advice and R10 bounded native probes. T1-T10 require an
operation-specific applicability decision for evidence, preserving current
strict comparison semantics and M9.5's mandatory retrofit. No unapproved type
conversion or evidence based on guessed identity. Exact variants, test IDs,
BDD and responsibility boundaries remain design work.

## Ordered design work

1. Finish gate/capture/source audit; reconcile status documentation and check
   outstanding carryovers. No runtime changes.
2. Research unresolved evidence acquisition, export privacy, CSV/HTML safety,
   output modes, reference versioning and multi-file lifecycle. Record
   source-specific judgments privately. Research decision: blocked pending
   targeted research and native feasibility proof, not a finalized finding.
3. Prove native feasibility with synthetic fixtures across supported pins and
   platforms. Assess all nine families, status/stop paths, bounded transport,
   workload and truthful cleanup. Decide whether independently testable work
   requires a split; do not invent a new numbered milestone before approval.
4. Resolve design questions; integrate approved Recon-native scope, ADR,
   closed acceptance matrix, BDD, tests, source/responsibility map and gate
   dispositions. Review-fix-revalidate each change. Obtain design approval.
5. Only then implement test-first, with existing regressions intact; perform
   scoped and cumulative review-fix, exact-head CI, and separate merge approval.

Definition of Done for design: every decision has a traceable owner, accepted
scope/non-goal, exact proof/test and compatibility/privacy consequence; all
required feasibility evidence, capture dispositions, matrix and BDD complete;
no actionable in-scope anti-pattern; explicit maintainer approval.

Split decision: pending investigation (possible acquisition versus publication
seam; no new milestone approved). Repository disposition: defer experimental
repository introduction until M10 exit and M10.5-M10.7 prerequisites under ADR
0024. M9 and M9.5 remain Core work.

## Detailed investigation checkpoint (2026-12-02)

Status: candidate design investigation, not approved prework. No runtime,
tests or persistent workflow changes. Initial source/gate inventory and
synthetic native acquisition feasibility are complete for the cases below;
full implementation proof and final gate dispositions are outstanding.

### Gate and carryover applicability

| Gate | M9 obligation | Existing authority / missing proof |
| --- | --- | --- |
| 3F2, 4J, 6 | Safe actionable diagnostics and source/target privacy across CSV, HTML, JSON, CLI and logs | ADR 0016/0022/0028 and owner-attested projection; enumerate actual export classes, untrusted writer failures, secret/code canaries, context-specific escaping and no cross-surface leak. |
| 4I, 4L, 4Q, 8/8C | Admission, operation-specific bound reads, native resource and platform proof | ADR 0021/0025/0026, owned binding and current pins; no new placement, local scope restoration or adapter capability claim. Prove candidate retrieval work, transport and cleanup, not just limited output. |
| 1A, 4P, 4O | Prerequisites and exact/approximate comparison meaning | Preserve current key and SUM semantics; do not interpret blocked checks as mismatches. Gate 4O applies if approximate values/diffs enter evidence. Gate 4P T1-T10 remains scoped and M9.5 mandatory. |
| 5, 5A | Sealed invocation, command outcome, policy/CLI options | ADR 0027/0028. Decide supported settings, validation and failure/optional precedence; no second result aggregation or retrospective stop change. |
| 5E, 1 | Generated artifact paths, compatibility and publication | Closed v1 snapshot and reserved writer; new batch and reference contract, malformed/empty requests, collisions, partial writes, overlap and cleanup must be proved. |
| ADR 0022 sink boundary | Local optional writers, requiredness and write status | No inferred database/external destination or sink implementation. Preserve current required snapshot unless explicit approved mode/compatibility change. |
| Selector readiness | Whole compiled scope versus actual data coverage, truncation | No selectors or sampling execution; keep future selected-scope and sampled claims distinct. |
| 6A/6B/6C, 4M/4K, 5B | Future rich evidence, sinks, sampling, probabilistic evidence and freshness | Preserve boundaries; no implicit advanced export, state, cache, retention, remote sinks, new sample or hash mechanism. Reassess if design crosses them. |

Applicable resource families (candidate proof obligations, not satisfied gates):

| Family | Evidence-specific cases |
| --- | --- |
| R1 | Count and returned rows/bytes, actual vs estimated work, unknown vs zero; independent retrieval, serialization and output facts. |
| R2 | Available host RAM/CPU/disk and uncertainty; no new inferred capacity or fixed physical guarantee. |
| R3 | Reuse actual native control/readback and private scratch; evidence operations cannot bypass verified owned transaction and controls. |
| R4 | Useful disabled/default path unchanged; proposed opt-in bounded policies need calibration, no arbitrary new database-size cap. |
| R5 | Admission, exact lease, operation/shape/type proof, no hidden scan or fallback on blocked/unverified cases. |
| R6 | Shared deadline/cancel observation, actual native return, rollback/release, write/cleanup failure; do not conflate reconciliation with publication. |
| R7 | Per-check and cumulative work, transport and output bounds; repeated scans and concurrent invocations; no global execution lock. |
| R8 | Safe provenance, scope, truncation and reference truth; no raw plan, private path, untrusted diagnostic or invented count. |
| R9 | Explain bounded examples and omissions without implying full equivalence or silently sampling; no automatic optimization. |
| R10 | Synthetic native differential and constrained/scale/fault/platform proof, no universal SLA; initial probe is not sufficient exit coverage. |

Type families: T1/T2/T3/T4/T5 preserve native identity, representation,
same-type guards, exact arithmetic, approximate behavior and collation.
T6 protects composite/null/duplicate/missing/extra and group identities;
T7/T8 keep bound metadata/operation/capability provenance and no implicit
cast or fallback; T9 distinguishes structural, compatibility, execution,
data failure and unavailable evidence; T10 requires pinned truth fixtures
and regression capture. No new type compatibility or normalization in M9;
any evidence-specific encoding/projection must preserve approved meaning.
The known DuckDB 1.0.0 grouped collation correction remains a mandatory M9.5
delivery obligation, not a new M9 capability claim.

All six capture ledgers were enumerated (72 rows: artifacts 2, CLI 2,
diagnostics/privacy 5, check engine 21, adapter runtime 35, parser/compiler 7).
No literal pending carryover status was found in those rows. Covered prior
surfaces are not proof of M9; deferred diagnostics/artifact rows must be
re-evaluated for new evidence. Preserve existing future test-kit deferrals
unless adapter execution expansion triggers their matching surfaces. Existing
configuration/parser/CLI/adapter/engine regressions remain mandatory as
applicable. Representative existing nodes for required carryover:

| Capture ID | Existing test node (representative; keep full ledger mappings) |
| --- | --- |
| run-result-publication-lifecycle | `tests/artifacts/test_run_result_writer.py::test_preflight_invalidates_only_reserved_snapshot` |
| run-result-projection-privacy | `tests/services/test_run_result_projection.py::test_projection_uses_plan_identity_and_structural_counts` |
| yaml-profile-and-source-privacy | `tests/profiles/test_loader.py::test_load_selected_profile_sanitizes_invalid_yaml_diagnostics` |
| aggregate-service-output-privacy | `tests/services/test_run_service_aggregate_admission.py::test_aggregate_factory_diagnostics_do_not_publish_private_data` |
| aggregate-core-result-privacy | `tests/check_engine/test_aggregate_execution.py::test_aggregate_comparison_does_not_publish_numeric_evidence` |
| key-safety-prerequisites-block-dependent-checks | `tests/check_engine/test_engine.py::test_engine_blocks_dependent_check_when_key_safety_prerequisite_fails` |
| duplicate-key-excludes-null-containing-tuples | `tests/adapters/test_duckdb_sql_renderer.py::test_duplicate_key_excludes_null_containing_duplicate_candidates` |
| aggregate-native-service-group-presence | `tests/services/test_run_service_aggregate_admission.py::test_native_grouped_service_distinguishes_absence_from_null` |
| duckdb-private-bounded-grouped-summary | `tests/adapters/test_duckdb_aggregate_runtime_renderer.py::test_runtime_renderer_composite_null_keys_and_alias_collisions` |
| duckdb-private-bounded-aggregate-transport | `tests/adapters/test_duckdb_aggregate_transport.py::test_private_transport_rejects_invalid_envelope_without_leaking_values` |
| duckdb-private-typed-numeric-transport | `tests/adapters/test_duckdb_aggregate_transport.py::test_private_transport_preserves_native_numeric_values` |
| duckdb-owned-project-binding | `tests/adapters/test_duckdb_bound_execution.py::test_lease_rejects_wrong_transport_family` |
| duckdb-bound-count-result-transport | `tests/adapters/test_duckdb_bound_execution.py::test_bound_count_reader_rejects_extra_columns_before_fetch` |
| project-binding-check-local-cleanup | `tests/services/test_run_service_bound_execution.py::test_cleanup_failure_is_check_local_or_stops_native_execution` |
| run-invocation-identity-timing | `tests/services/test_run_service.py::test_run_invocation_retains_identity_on_early_failure` |
| run-loaded-compiled-scope | `tests/services/test_run_service.py::test_invocation_plan_preserves_loaded_order_and_dependencies` |
| run-timeout-cli-contract | `tests/cli/test_main.py::test_run_cli_delivered_sigint_joins_execution_and_restores_handler` |

These are ledger-derived nodes, not newly executed tests. Exact path-trigger
routing and final per-row dispositions must be rechecked against the approved
source map and actual changes; no ledger status changed here. The
documentation-only branch has no runtime routing changes. Do not claim that
the branch-wide capture advisory ran.

### Source ownership and acquisition feasibility

- Key safety renders the existing failure relation, wraps it in
  `count(*) AS failure_count`, validates the one-row integer envelope and
  retains a private count. It does not retain keys. A detail query must reuse
  actual admitted failure semantics (null-row vs duplicate-group units,
  missing/extra prerequisites), not reverse-engineer result text.
- Scalar SUM validates one typed source/target/difference triple and returns
  status without those values. Grouped SUM validates seven partition counts
  and two extrema, then returns status without group identities or values.
  A post-seal report cannot reconstruct these facts. The existing full
  summary must remain authoritative; limited examples cannot decide status.
- `_verified_reader` allows only its exact trusted statement and optional
  matching DESCRIBE, checks lease and operation family, controls native
  execute/fetch, and invalidates on failure. Count and aggregate transport
  are intentionally narrow. Do not turn either into a generic SQL exporter.
- `_ProjectBoundRunner` closes in finally, retains cleanup evidence, and
  replaces a completed result with a safe error if native cleanup fails.
  Candidate detail acquisition must preserve that rule and must not publish
  trustworthy-looking rows after failed/unconfirmed release.
- `RunService` owns sealed invocation/primary outcome and
  `_run_publication.py` owns command finalization. Writers consume approved
  bounded records, not database handles or executable SQL. The v1
  validator requires the exact self-reference and closed per-check empty
  artifact/sink lists. Evidence references require an explicit version/read
  contract and owner validation, not mutation of reserved fields by writers.

Two isolated synthetic acquisition probes used the exact M8.3 product
baseline plus one temporary workflow; no production source changes.
CI 46861320601 at b3dd5c1ecbf8d6e96f6d181f88c00ed497d667f2 passed 6/6,
50 assertions per job. Expanded CI 46861535952 at
864fd0e71df75689fe032f8c1a922db1958dbb59 passed 6/6, 59 assertions per job.
Linux ran all four pins 1.0.0/1.3.2/1.4.5/2.0.1; Windows and macOS ran
1.4.5. The second probe adds explicit present-null group vs absent group,
both-null vs one-null, within/outside tolerance, exact decimal and native
double subtraction. Six key-safety query shapes, scalar/row-count summary,
grouped integer comparison, empty/exact-limit/overflow detail boundaries,
same read-only transaction and reopen were synthetic, not actual Recon
execution. The first probe's group fixture was non-null only; the follow-up
used distinct presence flags. The null-key fixture used a synthetic sentinel
for ordering only; it is not a proposed identity normalization.
Four returned 4096-byte values demonstrate that row caps alone do not bound
bytes. Separate count and limited detail queries vs combined count-window
plus limited detail worked on those fixtures; neither proves bounded scan,
intermediate materialization, optimal performance or production equivalence.
An empty combined result cannot itself supply a count row without an
explicit proof/contract. The temporary branch was restored by commit
a415288a9f1c00246eaba35b8e7aa9696648b2f7 to the exact baseline tree; the
dedicated historical ref remains with zero changed files. No new workflow
on main or the preflight branch.

### Candidate decisions for review (not locked)

| Decision | Proposed direction | Still required before design approval |
| --- | --- | --- |
| D1 export policy | Default-deny raw values/keys/counts; opt-in local controlled failure detail by data class. Safe structural report separately optional. No raw exception, profile, SQL or relation export. | Exact settings, allowed classes and per-check unit/schema, consent, security and retention tradeoffs. |
| D2 acquisition | Prefer existing owner facts for report-only evidence; acquire detailed examples only through the same admitted owned comparison context. Do not rerun after seal or alter check truth. | Differential proof using actual renderer/guard semantics; select a measured bounded strategy, no arbitrary query seam. |
| D3 budgets | Row, encoded byte, cumulative work and disk/transport envelopes independent. No default additional scans; cap examples before export, retain unknown actual work. | Calibrate useful limits and behavior under high cardinality, width, skew, exact numeric/float, spill, stop and low memory. |
| D4 modes | Explicit disabled/optional/required evidence writer status. Preserve M8.3 snapshot and CLI primary precedence until approved mode contract. | Resolve true terminal-only meaning, required vs best-effort error semantics, validation/precedence and future sink-only rejection. |
| D5 references | Closed typed invocation-correlated local references; no path from arbitrary check names, no raw internal model dump, no dangling reference claimed current. | Choose version policy, reader compatibility, exact reference/status fields and migration. |
| D6 lifecycle | Separate acquisition from publication, validate complete batch and use exclusive owned staging; one authoritative result finalization. Do not equate multiple replacements with a transaction. | Prove safe multi-file commit ordering, disabled/failed stale-output disposition, overlap and cleanup without unapproved retained history. |
| D7 coverage | Whole compiled plan, attempted/executed/finalized, full comparison vs detail truncation, unsupported/unknown and actual scope. | Define explicit per-family detail meaning, determinism and coverage for no evidence; no new selector/sample behavior. |
| D8 output safety | One policy and owner-attested diagnostic view; static HTML text/attribute encoding and safe local links; CSV field encoding plus explicit formula-risk policy, not quoting alone. | Adversarial fixtures for transformed values, control characters, formula prefixes, paths/links, filenames and write errors. No spreadsheet immunity claim. |

### Split assessment (proposal)

Recommend a split because acquisition/admission and publication/compatibility
have independent high-risk implementation and proof surfaces, rather than
a docs-only milestone. Proposed M9.1: typed private evidence acquisition and
policy enforcement within current execution (no new public evidence files);
M9.2: local bounded CSV/report publication, typed reference and finalization
contract. Both require shared approved semantics, privacy/resource constraints,
acceptance and phase exit. M9.1 must preserve all nine existing check families
and M8.3 snapshot. M9.2 depends on M9.1 and does not acquire or rerun native
data. This is a recommendation only: the exact split, assignments, BDD, tests,
ADR, public contract and implementation authorization remain to be approved.
M9.5/M10 and future owners unchanged.
