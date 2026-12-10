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


## Engineering resolutions and maintainer decision checkpoint (2026-12-02)

Status: proposed, not approved design or production implementation. This
section supersedes the earlier combined-count optimization candidate. The
technical investigation is separate from product choices below; no question
is treated as approved simply because a probe passed.

### Additional native evidence

The second isolated validation branch
`audit/m9-renderer-publication-20261202` uses the exact M8.3 product
baseline 334f00f and one temporary workflow. All four maintained DuckDB pins
on Linux, plus 1.4.5 on Windows and macOS, are represented. No actual Recon
run-service integration or production code change is claimed.

| Run | Exact probe commit | Outcome and scope |
| --- | --- | --- |
| 46862746821 | f735f1fd157084213c28d11fe9ca5823a7ad7f2f | 6/6; 696 assertions. Actual renderer SQL, representative key/scalar/grouped results, timing, fixed-path reference counterexample, unique bundles and typed CSV text encoding. |
| 46863026167 | a219c21a2262b93d44ead2ffd9fdc462f70c86e3 | 6/6; 1110 assertions, includes previous cases. Grouped signed-extrema candidates, width suppression and actual M8 writer serialization failure. |
| 46863307066 | fbaa823a5151eb6cc9cf44bc29389d8cb676cf87 | 0/6. Five fixture Path/string construction failures; Windows instead hit DuckDB INTERNAL Error: Attempted to access index 0 within vector of size 0, at the combined count-window/detail statement. This is not a known Core baseline regression or a proven engine root cause. |
| 46863503350 | ea9009fd6d927107f52c68546773db358ff516a4 | 6/6; 1158 assertions after fixture correction. Protected stage/file primitives, rename identity and pre-pointer abrupt exit. A subsequent success does not invalidate the prior native failure. |
| 46868540879 | 4b76a0a1a456914070631e23c723f8904a978250 | 5/6 successful, 1933 log-verified assertions at this checkpoint; probe (macos-15, 1.4.5, 3.12): queued. Reject combined window query; repeat separate key detail on two scales; single materialized classified relation for authoritative grouped summary plus bounded candidates. |

All figures are synthetic feasibility, with overlapping assertions across runs.
The renderer SQL fixture inspected exact rendered CTE text to derive a probe
candidate; string surgery, unrestricted SQL and generic fetchall are not
proposed production techniques. The actual bound lease, result transport,
invocation and writer pipeline still need implementation-time proof.

### Engineering conclusions (proposed constraints, not new public behavior)

E1. Do not introduce the combined count-window key query. It was faster in
the small scale fixture (Linux 1.4.5 200k rows per relation, median 35.7 ms
separate versus 20.3 ms combined, 2 threads and 128 MB managed-memory
setting), but the Windows failure invalidates the compatibility claim.
Preserve the exact existing count and guards. If explicit evidence policy
allows, retrieve bounded examples of the same failure relation in the same
verified transaction. Count remains authoritative; no re-query after release,
automatic fallback on native failure, implicit type cast, or change to
prerequisite/duplicate/null semantics. No additional native query when
detail disabled or check blocked. Measure incremental work, not just timing.

E2. Scalar summaries use the already validated numeric/count facts, not a
second scan. Grouped SUM must not compare two independently evaluated
floating aggregates: the same snapshot does not guarantee the same
floating reduction order. A candidate single statement materializes the
classified relation once and yields the complete existing nine-field
summary plus bounded typed detail candidates. Summary and details must
derive from the same evaluation; core retains the exact tolerance rule and
invalid-numeric precedence. No SQL conversion of authored Decimal
tolerance to DOUBLE (counterexample: native 0.3-0.1 versus
Decimal('0.19999999999999997')). Signed extrema candidates from each sign
partition and bounded prefixes from source-only, target-only and null-
mismatch partitions allow Core to classify at most 5*(N+1) candidates and
detect whether more than N failed groups exist, without a native approximate
tolerance filter. This is a candidate proof for the tested fixtures, not an
approved transport protocol or proof of all types/size/scale. Materialization
can increase intermediate work/spill; it needs workload, native fault and
full supported-pin proof. If no trustworthy evidence can be obtained,
report it unavailable according to the approved policy, not fabricated
or re-evaluated. M9.5 owns the existing collation correction.

E3. Bounded rows do not bound bytes or native work. Suppress over-width and
unsupported values explicitly before crossing native transport, distinguish
omitted from null, preserve exact type/value encoding and never use lossy
normalization as identity. Budget intermediate native work via existing
controls and admission, per-cell/record and total transported bytes, bounded
invocation memory, serialized output and storage. No universal physical
resource promise; unknown remains unknown. Calibrate configurable limits,
no unapproved database-size cap or hidden sampling.

E4. Fixed report paths can make a result reference another run's evidence.
Use exclusive invocation-specific names based on validated IDs/ordinals,
not raw identifiers; publish only complete verified files, then commit the
authoritative JSON reference last. Publication is not a multi-file
transaction or power-loss durability guarantee. A unique directory may
remain unreferenced after abrupt exit; never treat existence as current.
Do not remove another invocation's files or sweep unknown residue.
Retention and path-root policy require maintainer decision below.

E5. Historical representative feasibility (the owner-only persistent-output
policy below was superseded by the approved 2026-12-10 ADR 0029 revision;
private scratch protection remains applicable to internal storage). Reuse narrowly scoped existing filesystem primitives for verified
directory/file identity, redirect rejection and private access protections.
POSIX 0700/0600, Darwin no granting ACL, protected Windows DACL and file
verification were feasible. Extract only appropriate generic primitives
if needed; do not reuse the native session scratch lifecycle as a durable
evidence writer. The probe did not prove race-free no-clobber directory
rename, hostile filesystem security, or complete cross-root batch failure
handling. Use exclusive directory ownership and refuse unverified entries;
test actual failure/overlap/permissions in the approved product design.
M9.2 must instead prove destination-managed permissions for publication
stages/final output and preserve identity, exclusive ownership, protected
internal scratch and safe failure behavior. No persistent ACL management.

E6. Context-specific safe HTML escaping and reversible tagged CSV cells
are the candidate encoding boundary. Quoting alone does not prevent
spreadsheet formula interpretation; no universal spreadsheet-safety
guarantee. Distinguish empty text, null, omitted and exact large numbers.
Never render raw values into HTML, terminal, JSON, diagnostics or logs
merely because local CSV export is opted in. See Q3/Q8 for exact public
policy approval. Keep evidence coverage separate from comparison coverage
and loaded-plan completeness. Do not add a new sample/selector mode.

### Open questions requiring maintainer decisions

| ID | Product/design decision | Recommendation (not approved) |
| --- | --- | --- |
| Q1 | M9 split | M9.1 private acquisition/policy, M9.2 local publication/finalization, then existing mandatory M9.5 and M10. |
| Q2 | Default outputs | Preserve M8.3: local result JSON on by default, HTML and failure CSV explicitly enabled. No extra scan or sensitive file by default. |
| Q3 | Sensitive export | Explicit separate allowlist for keys/group identities, counts, aggregate values and differences. Export only supported typed failure-unit fields to explicitly authorized CSV in operator-protected destinations; structural HTML/JSON/CLI remain value-free. No full rows, relation names, SQL, credentials, raw exceptions or profile values in M9. |
| Q4 | Requiredness | Explicit optional/required/disabled writer policy; optional failures warn, required failures produce runtime error subject to existing validation/configuration precedence. Distinct primary comparison and command outcome; disabled is not failure. Budget/truncation per approved contract is not itself writer failure. |
| Q5 | Terminal-only | Explicit opt-in supported now: no durable run-result or evidence files, no default change. Do not touch prior local snapshots in terminal-only mode; terminal states that no current snapshot was written. Future sink-only/table modes remain unsupported. |
| Q6 | Retention | Explicitly allow immutable per-invocation local evidence bundles when enabled; current JSON references only its invocation. Document manual cleanup and disk growth, no automatic foreign-file sweep, history database or retention service. Prior evidence is never current merely because it exists. |
| Q7 | Compatibility | Bump run-result artifact version to 2 for changed reference/status contract; preserve prior meanings and all other artifact versions, document v1/v2 reader behavior. No silent mutation of closed v1 fields or duplicate result output. |
| Q8 | Format | Versioned exact reversible typed CSV cells with safe literal tag, not lossy spreadsheet formatting; HTML for readable structural summary. Null/omitted/text and exact numeric distinctions explicit; formula canaries mandatory. |
| Q9 | Budgets | Configurable finite per-check and per-run row/byte limits for explicit detail, independent native work controls. Engineer calibrated useful defaults and disclose omissions; user need not choose arbitrary byte figures. No change to primary admission policy. |
| Q10 | Unsupported evidence | Preserve all nine comparison families. If a permitted key/value type or native detail path cannot safely export, report unavailable/omitted with actionable safe explanation, not a fallback or change in reconciliation semantics. Requiredness follows Q4. Do not claim that all comparison-supported types can be exported. |
| Q11 | Configured destinations | Honor existing target-path for JSON and failure bundles, report-path for HTML bundles; relative typed root+path references rather than absolute paths. Validate both roots and complete batch before writing; no inferred remote sink or global lock. Cross-root publication is not atomic; JSON remains authoritative. |

No final default numbers, config syntax, type whitelist or artifact field
schema are locked. Once the user confirms these product choices, complete
measured evidence workload/transport proof and exact acceptance, BDD and
responsibility map before design approval. A high-risk design cannot be
approved solely on this draft.

### Split assignment draft (implementation-bearing, approval pending)

| Work | Owner | Gates and decisions | Required exit proof |
| --- | --- | --- | --- |
| A1 typed policy and preparation | M9.1 config/service | Q2-Q4/Q9/Q10, 3F2/6/4L | strict validation, safe provenance/defaults, disabled no extra execution, budget boundaries, no future sink config |
| A2 failure-unit semantics and admission | M9.1 engine/bound runner | E1/E2, 1A/4I/4P/4Q | exact nine-family existing comparison semantics, blocked/no-scan, lease/type/domain guards, duplicate/null and presence units |
| A3 bounded acquisition and typed candidate validation | M9.1 adapter and engine | E1-E3, R1-R10/T1-T10, 4O/8C | summary authority, same evaluated grouped values, exact tolerance, width/byte/row/cumulative limits, malformed/unsupported, native pins/resource/stop proof |
| A4 private invocation handoff | M9.1 service | 5/6, Q3/Q4/Q10 | seal and cleanup, no untrusted evidence, failure/omission facts, privacy canaries, no new durable files or v1 change |
| B1 local writer policy and batch preflight | M9.2 service/artifacts | Q2/Q4/Q5/Q6/Q9/Q11, 5A/5E/6 | disabled/terminal-only/required/optional, root/identity checks, complete batch, no stale current output |
| B2 format writers | M9.2 evidence/artifacts | Q3/Q8, 3F2/6, E5/E6 | bounded CSV and static HTML, exact typed encoding, injection/secret/path/permissions tests |
| B3 publication and reference contract | M9.2 artifact writer and projection | Q6/Q7/Q11, 1/5/5E, E4 | versioned closed contract, relative validated refs, overlap/fault/abrupt-exit/cleanup, no dangling current links or history mechanism |
| B4 CLI/final outcome and cumulative compatibility | M9.2 finalizer/CLI | Q4/Q5/Q7/Q10, 3F2/5/6 | preserved primary status, final exit, safe diagnostics, exact head platform and standard CI, regression carryover and full review-fix |

D1-D8 remain covered across A/B; no separate documentation milestone.
R/T families and future selector/sink/retention/type owners remain in
place. Exact test nodes, BDD, complete assignment/orphan check, public ADR,
compatibility and roadmap changes will be finalized after the choices.


## Maintainer approval checkpoint (2026-12-02)

The maintainer explicitly accepted all recommended decisions Q1-Q11 above,
including the M9.1/M9.2 split and the proposed simple opt-in to useful
failure evidence with optional finer-grained class restrictions. The
historical question table records the recommendations as originally asked;
this checkpoint supersedes its approval-pending labels. No additional
decision is needed on those accepted directions unless material new evidence
requires reopening. No authority to export full source rows, leak sensitive
values through HTML, or change existing comparison semantics. A single
explicit detail opt-in may authorize the supported relevant failure-unit
classes; granular restrictions must never be broadened implicitly. The
exact config keys, defaults, precedence, supported encodings and budget
numbers remain detailed design work.

Split Decision: Required and maintainer-approved, M9.1 acquisition and
M9.2 publication; M9.5/M10 unchanged. Finalize milestone/build-order/gate
assignments and the full design before implementation. No runtime
implementation approval or merge/release approval is inferred here.

The maintainer additionally requested a clean, practical, simplistic HTML
report and durable design protection against unapproved future changes.
See [HTML report and evidence design contract](milestone-9-report-design.md)
for proposed detailed report design, reference safety, conformance matrix,
BDD and approval/change-control rules. That document is a design candidate
requiring final review; exact report appearance and test nodes are not
implemented or locked yet. The existing Q1-Q11 product direction is approved, with the 2026-12-10
persistent-output permission amendment in ADR 0029 and focused M9.2 prework.
Retain all previous native findings and outstanding proof requirements.

## Accepted report contract and resource calibration (2026-12-02)

The maintainer approved the report design and requested a self-contained,
production-quality report free of project-process wording. Accepted
presentation requirements are in milestone-9-report-design.md; ADR 0029
locks the product direction, and evidence-writers.md describes the accepted
failure-unit, privacy, encoding and lifecycle contract. The reference fixture
under docs/examples/evidence-report uses the real run-ID format, default
root-relative paths and actual synthetic CSV files. No internal workflow,
agent, milestone or preview language appears in the HTML. The fixture is
not generated production output.

Browser review: Chromium 144.0.7559.96 Linux, injected HTML via set_content
because direct file URLs are blocked by the environment administrator.
1280px and 390px viewports had no page-wide horizontal overflow; native
details toggle, keyboard focus, offline rendering and print CSS verified.
Visual top-of-page review at both sizes completed. Static parse of the
final default-root fixture verified all internal anchors and CSV paths.
Direct file navigation, full keyboard/contrast/print review and actual
generated-report conformance remain required. No production browser
runtime dependency introduced.

The original 46868540879 macOS job 143416268839 cancelled before steps;
no logs available. Targeted rerun accepted and macOS job 143425895535
queued at this checkpoint. Prior 5/6 successful lanes are retained; no
claim of six-lane completion.

Calibration branch audit/m9-evidence-budget-20261202 (baseline 334f00f):
run 46872041122 at adcbb3aa0ba14abf95eb31badae115665e651751 tests proposed
100 records/check, 4096 raw bytes/value, 1 MiB encoded/check and 8 MiB
encoded/run, actual renderer summary vs materialized classified candidate,
200k rows/side, low and high cardinality, 20k wide-key rows, 128 MiB/2
threads and 512 MiB/4 threads. Two Linux pins completed with 72 assertions
each. DuckDB 1.0.0 rejected the experiment parameterized SET temp_directory
statement; Linux/Windows 1.4.5 original baseline grouped query hit managed
memory error on wide keys at 128 MiB (not an evidence-specific failure).
No evidence-only OOM claim. The corrected probe 46872336096 at
1c47f73b4a2d2938f44c7327d4d800167f8d11aa uses a trusted synthetic literal
setting and explicitly records baseline wide-key native errors instead of
fabricating evidence; candidate-only native failures remain hard failures.
The correction does not modify Recon source or waive native admission.
Candidate numbers are not locked public defaults. Complete the transport
budget proof, per-run row count, multi-key/typed width and resource
calibration; no final design exit claim from these probes.

No repeat maintainer decision on accepted Q1-Q11 or report design is
needed. Exact config keys/defaults, complete v2 field table/validation,
full R/T/acceptance/BDD and responsibility map remain to be integrated
before production implementation; report contract acceptance does not waive
these gates. No new product questions found in this iteration.

Detailed implementation contract: [local evidence implementation design](milestone-9-implementation-design.md). It fixes candidate config keys, v2 deltas, ownership, concrete test families and workflow outcomes for final review. The numeric defaults remain calibrated candidates; production implementation remains gated by actual resource/transport proof and full review. No repeated product decision is requested.

### Calibration conclusion

Final calibration run [46873015059](https://github.com/recon-labs/recon-core/actions/runs/46873015059)
at f30cf6d818995591c9a9b44cbf6cf4a4857f044e passed six jobs and 652
log-verified assertions, including macOS 26 with DuckDB 1.4.5. All four
pinned versions ran on Linux. Of 60 workload/envelope cases, 53 baseline
comparisons completed and all 53 corresponding candidate checks passed;
seven original baseline wide-key comparisons exhausted managed memory
(1.0.0 four cases at 128/512 MiB, and 1.4.5 one case each on Linux, Windows,
macOS at 128 MiB). No candidate was claimed for a failed baseline, and no
candidate-only error was observed in completed workload pairs. The narrow
40-row/20-group wide-key fixture passed on all six lanes with explicit
width suppression before transport. Intermediate 46872336096 and
46872868880 each had five successful lanes and one 1.0.0 baseline wide-key
OOM failure. This is not a correction of the existing baseline resource
limitation, nor a proof of universal native limits. Preserve those outcomes
and native diagnostics; do not exclude the old pin or change primary
admission to hide the issue. No runtime production code changed.

The calibration supports the candidate defaults of 100 records/check,
1000 records/run, 4096 native value bytes, 1 MiB encoded/check and 8 MiB
encoded/run. Treat these as independently measured export/retention policy
candidates, not native memory ceilings. Multi-key actual bound transport,
all signed/category partition combinations, exact final shape/resource
accounting, stop/release integration, permission/fault and complete
acceptance review remain open before design exit. The previously queued
macOS 15 exact acquisition rerun is a separate lane, not silently satisfied
by a different test run. Dedicated calibration branch restored at
6094f3e4099cf5fc7f9808944de3fa0ea6772a5e, exact M8.3 baseline tree, zero
changed files; historical ref retained. No new production workflow.

## M9.1 focused prework

See [M9.1 private evidence acquisition](milestone-9-1-prework.md) for the focused source/ownership audit, A01-A12 cases, all 72 carryover records, exact private budget and typed transport refinements, new native probe and remaining prerequisites. Follow the existing split. No new product decision or public behavior.

## M9.1 final feasibility and design checkpoint

The [focused acquisition prework](milestone-9-1-prework.md) records
6/6 successful representative feasibility jobs and 3828 overlapping
assertions on expanded run 46875991880, including macos-26-arm64.
The prior cancelled macOS jobs remain cancelled. Calibrated defaults,
exact private policy/transport/encoded-budget rules, BDD, acceptance,
responsibility and all 72 regression carryover dispositions are resolved
for M9.1. Cumulative design review found no remaining in-scope design
blocker. The actual implementation must prove A01-A12 and all applicable
baseline and new regressions on the unchanged required CI matrix.
M9.2 owns configuration exposure, writers and version 2; its own prework
and report conformance remain mandatory. No production capability, gate
closure, merge or release is claimed.
