# Milestone 9.1: private evidence acquisition

## Scope and readiness

Risk: high (native execution, sensitive data, resource safety, internal result
handoff). Split Decision: Already Split / Follow Existing Split. The approved
M9.1/M9.2 division remains appropriate: all A1-A4 work implements one private
acquisition lifecycle; A3 depends on the policy and exact comparison semantics,
and A4 seals and releases it. No additional implementation milestone is needed.
Use the [local evidence decision](../decisions/adr-0029-local-evidence-and-reporting.md),
[implementation design](milestone-9-implementation-design.md) and
[report contract](milestone-9-report-design.md). Product direction and report
requirements are accepted; this focused prework refines the private implementation
contract. The M9.1 feasibility and cumulative design review are recorded below.
The resulting implementation contract is ready for the authorized test-first
sequence; implementation conformance is not yet established. No public capability or runtime implementation is
claimed here.

Baseline: Core main 334f00f3c4d4db4f5d8251918d0a0b503e43c138, M8.3 verified
10/10 standard and 9/9 native jobs. Existing execution uses one admitted
read-only transaction and lease per check. Existing public run-results v1,
ServiceResult, CheckResult serialization, CLI, config schema and compiled
artifacts remain unchanged throughout M9.1. Private policy may be injected
through the existing private invocation seam only; do not expose a setting
that silently has no writer behavior. M9.2 wires public config and publishes
actual evidence/v2. No new durable evidence files or change to the existing
required v1 snapshot, no public adapter API, no new
check, type widening, SQL endpoint, selectors, external sink, state or
report implementation. No new repo. M9.5 preserves its mandatory type
compatibility and collation correction; M10 remains release readiness.

## Source and ownership review

The current `_ProjectBoundRunner` creates a single owned session, binds the
actual check/relations and invokes the engine evaluator with `_SessionReader`.
`_OwnedDuckDbSession._verified_reader` checks exact lease/scope/statement,
records controlled execute/fetch, and invalidates on native failure.
`_read_bound_count_result` accepts only one integer summary row;
`_read_bound_aggregate` accepts the fixed private numeric summary.
Do not widen either reader to arbitrary result sets. Existing check-engine
functions classify count/aggregate results and enforce the typed guards;
the service closes the session before accepting a trustworthy result.

| Slice | Exact owning source paths or candidate private module | Responsibilities / constraints |
| --- | --- | --- |
| A1 | new `src/recon_core/config/_evidence_policy.py`; private evidence budget/model module under `src/recon_core/evidence/` | Typed writer policy, authorized classes and finite row/value/byte budgets, strict pure mapping validation and reservation arithmetic; no project config public wiring, filesystem or native engine dependency. |
| A2 | `src/recon_core/check_engine/execution.py`, `key_safety.py`, `aggregate.py`, `_evidence.py`, the private `_bound_protocol.py` seam and neutral `src/recon_core/evidence/_models.py` | Capture only existing validated row-count/aggregate values and exact failure units. Maintain original comparisons, plan validation and prerequisites. Shared candidate/value types have no adapter-to-check-engine dependency. No writer dependency, no duplicate status computation or new public CheckResult fields. |
| A3 | `src/recon_core/adapters/_project_binding.py`, `_aggregate_runtime.py`, `duckdb/renderer_operations.py`, `duckdb/_aggregate_runtime.py`, `duckdb/_bound_execution.py`; candidate private DuckDB evidence reader/renderer module | Extend the existing private binding/controlled reader seam using typed plans and bounded metadata/result shape. Share operation and group-classification rendering helpers. No raw public query, unbounded fetch, separate connection, arbitrary casts, SQL text surgery or change to original count/scalar reader. |
| A4 | `src/recon_core/services/_bound_runner.py`, `_run_lifecycle.py`, `run.py` | One invocation-owned budget and private evidence handoff; verify check ID/ordinal and plan scope, retain only after trusted execution and confirmed closure, discard on invalid/foreign/stop/cleanup failure; no public projection changes. |
| Shared | Existing `diagnostics/_run_projection.py` and owner-specific safe diagnostic helpers; `docs/compatibility/regression-capture/index.yml` and affected ledgers/tests | Safe allowlisted explanations, regression routing, exact node coverage. Extract narrowly scoped helpers when repeated responsibilities appear; no new generic exporter or duplicated policy. |

Existing collaborators `config/project_config.py`, compiler/loader,
`check_engine/models.py`, public adapter classes, result writer/projection,
CLI and artifact versions are preservation boundaries in this slice, not
new feature owners. Public config validation and publication changes
belong to M9.2. Prefer current package/module conventions; if a private
module location changes, update actual source routing and responsibility
map before validation. A material public API/scope/ownership change
requires the normal decision process.

## Design decisions and exact private contract

### A1 - Policy and budgets

Use the approved project evidence direction and calibrated defaults in the
implementation design. Resolve a single immutable private policy:
mode, report and failure-detail requiredness, canonical authorized class
set, rows-per-check/run, bytes-per-check/run and value-bytes. Defaults:
disabled writers, 100 records/check, 1000/run, 4096 raw UTF-8 bytes/value,
1048576 bytes/check and 8388608 bytes/run. Values must be real positive
integers (not bools), from 1 through 2^63-1 inclusive. This is the existing
resource-policy signed integer representation range, not a database limit.
Reject invalid inputs and never coerce. Compute products and sums with
exact integer arithmetic; prove each actual LIMIT/fetch bound representable
by the native driver and host before issuing a statement. An infeasible
reservation admits no evidence request, not a smaller primary comparison. No new primary
database admission cap. Explicit restrictions replace defaults; disabled
or terminal-only means no evidence query or private value retention. Report
only means no native detail. Use pure strict validation before any evidence
preparation. Public config remains closed until M9.2.

Separate three measurements: actual retained record count; logical candidate
transport reservation/consumption (including discarded candidate records,
shape/field overhead and verification sentinel); exact encoded CSV byte
reservation/retention including generated headers and complete rows.
Use configured check/run byte limits as independent ceilings for the
transport and encoded ledgers, not their sum or an assertion about Python
heap, physical memory, network or native scan size. Use a shared pure
typed field encoding/size calculation so acquisition and the later CSV
writer cannot disagree. Transport reservations include all authorized and
comparison-only columns and exact finite-width type allowances, not just
the eventual exported fields. Every native query, including metadata,
uses existing deadline/control/accounting. No new native physical quota.

Before querying, use the remaining per-check/run row allowance and
conservative maximum logical payload size W of the exact validated native
record shape. Account for the additional summary/control envelope H.
For p disjoint partitions (p=5 for grouped; p=1 for bounded key examples),
a conservative candidate cap is
`K = max(0, min(row_allowance, floor((available_transport_bytes-H)/(p*W))-1))`
with integer checked arithmetic and available clamped to nonnegative.
Reserve at most H + p*(K+1)*W, including sentinel capacity; actual key
LIMIT may further use proven failure count. If K=0 or the typed shape
cannot fit, run the unchanged primary comparison and mark applicable
detail unavailable/limited; do not shrink primary scope. The cap is a
maximum, not a promise of 100 examples for every wide composite identity.
Fixed-width types have conservative finite native payload bounds; strings
are suppressed natively above the value cap. Prove the exact final
per-field structural/tag/encoding overhead during A1/A3 validation.
No relying on a row cap alone. Charge validated candidate transport even
if all candidates are discarded or comparison passes; release only
demonstrably unused reservation, never reset budget for another check
because zero records were exported. Uncertain/malformed transport
discards evidence and cannot grant more budget. Retained record and encoded
byte counts are committed only once for accepted complete records, in
actual execution order, with final references ordered by trusted loaded
plan. No recharging the same retained rows during publication. An
independently invalidated or stopped session follows existing error
semantics; no implicit retry or fallback.

### A2 - Preserve failure-unit truth

Row count uses `execution._parse_row_count_result` and actual validated
source/target/difference; evidence additionally rejects negative counts as
untrustworthy private data. Do not change the existing comparison path or
invent missing values. Scalar SUM retains validated typed operands and
difference from the same authoritative result; no second native call.
Use the established exact Fraction arithmetic and
`Decimal(str(abs(native_difference)))` tolerance semantics. Policy-
suppressed fields remain usable by the existing comparison internally,
but are not retained/exported as authorized evidence.

Key safety preserves the current count over the exact renderer failure
relation. On verified FAIL, if requested and within budget, a second
bounded read of that relation may return examples before session close,
without changing its predicates, group/identity semantics or count.
A legitimate grain key can be named row_count or otherwise collide with
a generated alias. Bind the failure relation's projected columns by
position to internal fixed names (including duplicate occurrence count),
never infer a field from ambiguous output labels. Do not sort all key
failures unnecessarily; examples need not have a guaranteed deterministic
row order. Identity component order remains authored/validated order.

Grouped SUM uses the same exact native evaluated classified relation for
summary and candidate details, not a second independent floating
reduction. Preserve the actual domain guards and invalid numeric precedence.
When a matched group has different native representatives that compare
equal, use the actual source representative if present, otherwise target;
do not claim it is both physical representations. No implicit
normalization or collation repair in M9.1. Native data comparison remains
the existing operation, not a new approximate tolerance rule.

Five disjoint candidate partitions: source-only, target-only,
one-present-NULL mismatch, valid negative signed differences ascending,
valid positive signed differences descending. No candidate for both-null
or valid zero difference. Use at most K+1 from each; no required sorting of
the three structural partitions. The valid signed partitions are monotone
in absolute native difference under the existing Core magnitude rule.
Core compares the native numeric candidate with the authored tolerance.
When all needed values/partition facts are trustworthy, if at most K
failures exist, all are represented; if more than K exist, at least K+1
failing candidates exist across partitions. Equal-extrema ties need no
identity normalization or deterministic tie ordering. The mathematical
property concerns group units, not total rows scanned, physical resource
use or universal native optimizer behavior. Exact total count may be
known from uncapped proof or an authoritative count; do not invent one
from a capped candidate list. If record byte budget prevents retaining
some otherwise proven failures, mark truncated; if omitted/unsupported
facts prevent proving coverage, mark unknown. Field omission and record
coverage remain independent. Invalid summary means no evidence. The
enabled grouped plan may have a different native evaluation order than an
independent run, so do not promise bitwise identical floats between
separate invocations. Within this invocation the summary and examples
must derive from the same materialized values; no tolerance widening.

### A3 - Exact lease and typed native transport

Use a narrowly scoped private evidence plan/result protocol, not
`QueryResult` with arbitrary rows. Verified metadata proof for each
positional key: actual bound relation/operation/ordinal, exact native
type and modifiers, approved width/encoding, exact expected transport
columns/types/flags. Metadata is obtained non-executingly through the
same lease (the exact approved DESCRIBE/projection statements only);
no sample-based inference, DDL or untrusted SQL. The existing strict
numeric and group-key type guards remain authoritative. Allow finite
integer/decimal/bool/text and finite float values only where the exact
native representation and lossless bounded transport are proven for
that pin/domain. Unsupported or unknown key domains, arbitrary-width
numbers without proven bound, nonfinite key values, binary/nested/temporal
or extension values without an approved lossless encoder are omitted,
not cast to string/DOUBLE, normalized or treated as NULL. This restricts
export only, never existing comparison support. Native NULL, withheld
policy, too-wide value, unsupported type and unavailable value are
distinct closed states. The approved tagged CSV representation belongs
to M9.2 but its shared pure byte-size/typed-value contract must be used
here. Width suppression is before Python transport. A policy-withheld
key is not fetched; comparison-only numeric fields may be needed to
classify and validate a group but must be discarded before private
authorized retention. No raw relation/column names in the detail payload.

Native evidence plan/reader must be private and bind to the exact
existing session/lease and approved check operation. Enforce exact
column names/ordinals, typed metadata, one summary tag/row where
applicable, row arity, per-field type/finite range/width, omission
states, side/presence/category consistency and row/candidate cap before
accepting values. Use bounded fetchmany and a verification sentinel;
a SQL LIMIT is necessary but not sufficient to trust a malformed
collaborator. A driver that violates requested shape/limits is invalid
evidence, not a physical memory guarantee. Keep _verified_reader exact
statement authority and interruption spans, extend only the specific
typed detail/metadata operations. Never use generic fetchall for new
detail transport. Do not widen the original one-row summary transport.
Lease and actual file identity rechecked before and after acquisition.
Metadata or evidence inability established before unsafe work allows
the original comparison plus unavailable detail. A native failure that
invalidates the owned comparison context or unconfirmed close follows
existing error/stop/cleanup precedence; no automatic retry. A fused
grouped statement that fails before a trustworthy summary has no
primary comparison result. Independent evidence publication requiredness
is a later M9.2 responsibility, not an excuse to relabel a native error
as a warning. Keep native resource facts owner-attested.

### A4 - Invocation handoff and cleanup

A per-check private pending evidence builder/reservation belongs to the
actual evaluator's check and lease. Engine retains only the approved
typed fields from a successful validated failing comparison. Commit
pending records to the invocation only after the existing session owner
has confirmed release and cleanup; discard on failed/uncertain closure,
stopped/foreign/untrusted scope or mismatched check ID. No public
`CheckResult.to_dict()` dump or arbitrary objects, no public report writer
callback. Share current run ID and plan ordinals, existing invocation
control, diagnostic owner and resource ledger; do not create a second
invocation/scheduler. Freeze immutable private evidence at the existing
seal boundary and validate actual loaded-plan membership, unique check
ownership and final trusted result. Safe evidence unavailable/limited
reason must not leak raw data, SQL, profile settings, private names,
paths, or native exceptions. M9.1 leaves current public result/status
meaning and v1 output intact. Report/CSV, final evidence-writer
requiredness and v2 projection are M9.2.

## Required acceptance and test-first sequence

Test identifiers are required implementation targets, not existing or
passing tests. Preserve current ledger nodes and extend the new tests to
cover the enumerated sibling variants; do not replace existing assertions.

| ID | Slice / gate families | Dimension-expanded required cases | Required planned test node |
| --- | --- | --- | --- |
| A01 | A1 / 3F2,6,R4,R7 | absent/disabled/report-only, explicit optional/required detail, all/narrow classes, invalid duplicate/unknown/null/bool/zero/overflow, exact default and override, no public config extension | tests/config/test_evidence_policy.py::test_policy_validation_and_defaults |
| A02 | A1/A3 / R1,R4,R7,R10 | 0/1/boundary rows, tiny/equal/overflow bytes, 1/multiple/wide key fields, p=1/5, metadata/sentinel/summary overhead, worst-case escapes, no candidate if K=0, separate ledgers, charged discarded candidates and cumulative exhaustion | tests/config/test_evidence_policy.py::test_budget_reservations_and_cumulative_accounting |
| A03 | A2 / T1-T3,T6,T8,T9,1A,4P | six key families, both sides, composite NULL, duplicate NULL exclusion, exact duplicate groups not row count, missing/extra direction/distinctness, empty/zero/one/multiple failures, blocking and metadata precedence | tests/check_engine/test_evidence_semantics.py::test_key_failure_unit_and_prerequisite_semantics |
| A04 | A2 / T3,T4,T9,4O | exact row counts and signed difference, negative/malformed count, integer extrema, decimal scale and low ambient precision, finite float signed zero, both NULL vs one NULL, invalid nonfinite/overflow, tolerance below/equal/above, no extra native query | tests/check_engine/test_evidence_semantics.py::test_scalar_and_grouped_evidence_preserve_numeric_truth |
| A05 | A2/A3 / T3-T6,T10,R5 | grouped empty/present NULL/missing sides/both NULL, invalid-before-category, all sign/structural partition combinations, capped/tied extrema, exact tolerance boundary and summary equality within same evaluation; no independent approximate rerun or new collation semantics | tests/adapters/test_duckdb_evidence_acquisition.py::test_grouped_single_evaluation_and_tolerance |
| A06 | A3 / T1,T2,T5,T7,T8,4I,4P,4Q | actual typed metadata and bind provenance, mismatched/unknown/unsupported type, string Unicode/byte cap, exact numeric modifiers, bool/null, float finite/nonfinite, binary/nested/temporal omitted, positional alias collisions, no unauthorized raw transport or implicit cast | tests/adapters/test_duckdb_evidence_acquisition.py::test_typed_evidence_admission_and_unsupported_export |
| A07 | A3 / R1,R7,T10,8C | exact SQL projection, cap+sentinel, malformed/missing/duplicate columns, wrong tag/domain/category/row arity, over-cap rows, over-width, malformed omission, invalid foreign query/lease, no generic fetchall, reject corrupted summary/candidate, verify same binding | tests/adapters/test_duckdb_evidence_acquisition.py::test_native_candidate_rows_and_width_are_bounded |
| A08 | A3 / R2,R3,R5,R10,4L,4Q,P1-P6 | same-context read-only base-table only; valid/invalid/replaced binding, resource policy/control readback and unknown host facts, constrained/capable workload, native OOM preserved, no extra query when off/blocked, no silent version exclusion or data admission cap | tests/adapters/test_duckdb_evidence_acquisition.py::test_evidence_respects_owned_admission_and_controls |
| A09 | A4 / R6,R7,5 | before/during metadata/execute/fetch stop, timeout, cancellation and native return, confirmed/uncertain close, scratch fault, same-db blocking and unrelated continuation, no late retention; actual execute/fetch and reservation counts | tests/services/test_evidence_acquisition.py::test_stop_cleanup_and_private_handoff |
| A10 | A4 / R1,R7,R8,T9,5,6 | full invocation order, budget exhausted then next primary still executes, enabled/disabled/blocked/passing checks, duplicate/foreign/out-of-plan evidence, sealed immutable private result and no v1 change or durable output | tests/services/test_evidence_acquisition.py::test_cumulative_private_budget_and_no_extra_disabled_calls |
| A11 | A4 / R8,R9,T9,3F2,6 | optional detail unavailable vs native primary error, safe actionable code/message/hint, no unauthorized raw canaries in repr/diagnostics/JSON/terminal/logs, untrusted result suppressed, requiredness ownership preserved | tests/services/test_evidence_acquisition.py::test_unavailable_evidence_preserves_primary_outcome_and_privacy |
| A12 | A1-A4 / R10,T10,4L,4P | four native pins and existing nine platform lanes; independent truth oracle, low/high cardinality, composite/wide/oversized values, constrained/capable managed targets, existing regressions, no universal performance or physical quota claim | tests/adapters/test_duckdb_evidence_acquisition.py::test_pinned_native_evidence_conformance |

BDD mapping: (A01,A02,A10) Given no evidence or exhausted budget, when
a primary check runs, then its normal comparison and current artifacts
remain unchanged. (A03-A07) Given a trusted failing check and authorized
evidence, when bounded candidates are acquired, then each retained unit
belongs to that actual comparison, with exact typed values/explicit
omissions and truthful coverage. (A08,A09) Given unsafe scope, invalidated
lease, native error, stop or uncertain cleanup, then no late/foreign
evidence is accepted and existing primary error/stop/admission behavior
holds. (A10,A11) Given multi-check invocation and sensitive canaries,
then private retention is bounded, no values reach existing public
surfaces, and a sealed result cannot be mutated. (A12) Given each supported
native environment, then actual scoped execution and its failure behavior
are independently verified, with explicit remaining future type/scope
limitations. Report rendering and writer/publication cases RH01-RH11,
B1-B4 and version 2 remain required M9.2 work, not silently closed here.

Each A slice: derive and observe RED for the intended behavior, implement
smallest design-conformant correction, GREEN, refactor as needed, rerun
targeted and neighboring existing cases, review against source ownership,
regression mapping, actual controls and privacy. After each change run
cumulative review-fix and revalidate; no dependent slice advanced past
failed required proof. Final exit: all assigned tests and applicable
capture nodes, exact-head standard 10-job and native 9-job CI,
native actual implementation conformance, cumulative full review,
no new public config/result/output capability and docs/companion alignment.
No claims of absolute absence of bugs. No implementation until required
prework proof, orphan review and maintainer design authorization.

## Carryover inventory and dispositions

All six current ledger files were inspected on the baseline, 72 records,
zero literal pending statuses. Table counts refer to each record's
`current_tests` list, whose exact nodes remain authoritative in the linked
[regression capture index](../compatibility/regression-capture/index.yml).
A preserved existing test is not evidence of new M9.1 behavior; run it
on the actual implementation and add the corresponding A01-A12 variants.
Prior covered/deferred statuses retain their owning gate; do not convert
deferred adapter test-kit/expanded parser work to completed. Historical
worker/corrected scratch mechanism captures retain their current
disposition, not a requirement to reintroduce retired mechanisms.
All planned new source paths must be matched against the actual
branch-wide routing script; add narrow exact routing for the new evidence
reader/policy/test modules if existing prefix routes are incomplete,
and record capture decisions before implementation exit. This is an
inventory and assigned preservation plan, not an executed branch-wide
capture check.

| Ledger / capture ID | Owner | Existing nodes | Required disposition |
| --- | --- | ---: | --- |
| artifacts / `compiled-artifact-yaml-loader-diagnostics` | A4 guard; B3 owner | 4 | Retain existing loader/publication tests; M9.1 creates no evidence files or version changes; publication-specific variants belong to M9.2. |
| artifacts / `run-result-publication-lifecycle` | A4 guard; B3 owner | 22 | Retain existing loader/publication tests; M9.1 creates no evidence files or version changes; publication-specific variants belong to M9.2. |
| cli / `run-timeout-cli-contract` | A4 guard; B4 owner | 6 | Retain current command/timeout/output tests; no new CLI behavior in M9.1; final evidence behavior belongs to M9.2. |
| cli / `compile-command-terminal-contract` | A4 guard; B4 owner | 3 | Retain current command/timeout/output tests; no new CLI behavior in M9.1; final evidence behavior belongs to M9.2. |
| diagnostics-privacy / `yaml-diagnostic-redaction` | A1/A4; B2 | 3 | Preserve loader and cross-surface safe diagnostics; no raw value or new public YAML behavior. |
| diagnostics-privacy / `yaml-profile-and-source-privacy` | A1/A4; B2 | 4 | Preserve loader and cross-surface safe diagnostics; no raw value or new public YAML behavior. |
| diagnostics-privacy / `aggregate-service-output-privacy` | A1/A4; B2 | 4 | Preserve loader and cross-surface safe diagnostics; no raw value or new public YAML behavior. |
| diagnostics-privacy / `local-resource-config-strict-validation` | A1/A3; B1 | 10 | Retain strict resource policy and safe errors; independent private evidence policy, public parser wiring in M9.2. |
| diagnostics-privacy / `run-result-projection-privacy` | A4; B2/B3 | 32 | Retain v1 structural projection with no new values; exercise private detail canaries, then v2/report privacy in M9.2. |
| check-engine / `key-safety-shape-blocker-precedence` | A2/A3 | 2 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `duplicate-key-excludes-null-containing-tuples` | A2/A3 | 1 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `key-safety-empty-grain-keys-shape-blocker` | A2/A3 | 2 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `key-safety-invalid-relation-diagnostic-precedence` | A2/A3 | 2 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `key-safety-prerequisites-block-dependent-checks` | A2/A3 | 6 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-admission-typed-plan-boundary` | A2/A3 | 6 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-admission-tolerance-policy` | A2/A3 | 14 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-admission-endpoint-precedence` | A2/A3 | 2 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-core-numeric-comparison` | A2/A3 | 7 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-core-grouped-summary` | A2/A3 | 5 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-core-result-privacy` | A2/A3 | 2 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-runtime-scan-preflight` | A2/A3 | 6 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-runtime-private-routing` | A2/A3 | 7 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-runtime-capability-isolation` | A2/A3 | 3 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-native-service-numeric-semantics` | A2/A3 | 5 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `aggregate-native-service-group-presence` | A2/A3 | 3 | Retain exact existing comparison, admission, blocker and result-privacy assertions; evidence must not change truth. |
| check-engine / `project-binding-check-local-cleanup` | A4; B4 carryover | 8 | Retain invocation, identity, scope, status and cleanup proof; reject foreign or stopped evidence. |
| check-engine / `run-invocation-identity-timing` | A4; B4 carryover | 21 | Retain invocation, identity, scope, status and cleanup proof; reject foreign or stopped evidence. |
| check-engine / `run-loaded-compiled-scope` | A4; B4 carryover | 9 | Retain invocation, identity, scope, status and cleanup proof; reject foreign or stopped evidence. |
| check-engine / `run-aggregate-status-precedence` | A4; B4 carryover | 2 | Retain invocation, identity, scope, status and cleanup proof; reject foreign or stopped evidence. |
| check-engine / `run-preparation-and-diagnostic-identity` | A4; B4 carryover | 2 | Retain invocation, identity, scope, status and cleanup proof; reject foreign or stopped evidence. |
| adapter-runtime / `hidden-bounded-local-fixture-marker-removed` | A2/A3 | 3 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `duckdb-view-external-scan-guard` | A2/A3 | 1 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `duckdb-wal-sidecar-scan-guard` | A2/A3 | 1 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `key-safety-duckdb-relative-path-project-root` | A2/A3 | 1 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `key-safety-duckdb-identifier-case-metadata` | A2/A3 | 3 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `key-safety-duckdb-local-database-filename-suffix` | A2/A3 | 1 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `key-safety-adapter-capability-preflight` | A2/A3 | 3 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `python-package-import-surface-guard` | A2/A3 | 5 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `key-safety-duckdb-metadata-open-failure-adapter-diagnostic` | A2/A3 | 2 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `bounded-scan-docs-no-user-provided-classification` | A2/A3 | 1 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `duckdb-private-bounded-aggregate-transport` | A2/A3 | 8 | Retain private summary/typed rendering and numeric tests; extend bounded detail with exact shapes and original comparison oracle. |
| adapter-runtime / `duckdb-private-typed-numeric-transport` | A2/A3 | 8 | Retain private summary/typed rendering and numeric tests; extend bounded detail with exact shapes and original comparison oracle. |
| adapter-runtime / `duckdb-private-aggregate-native-domain-guards` | A2/A3 | 8 | Retain private summary/typed rendering and numeric tests; extend bounded detail with exact shapes and original comparison oracle. |
| adapter-runtime / `duckdb-private-bounded-grouped-summary` | A2/A3 | 7 | Retain private summary/typed rendering and numeric tests; extend bounded detail with exact shapes and original comparison oracle. |
| adapter-runtime / `duckdb-private-aggregate-renderer-separation` | A2/A3 | 1 | Retain private summary/typed rendering and numeric tests; extend bounded detail with exact shapes and original comparison oracle. |
| adapter-runtime / `aggregate-native-service-lifecycle` | A2/A3 | 6 | Retain private summary/typed rendering and numeric tests; extend bounded detail with exact shapes and original comparison oracle. |
| adapter-runtime / `duckdb-owned-project-binding` | A2/A3 | 20 | Preserve binding, scope refusal, capabilities, read-only and adapter diagnostic behavior. |
| adapter-runtime / `duckdb-private-grouped-join-performance` | A2/A3 | 13 | Retain private summary/typed rendering and numeric tests; extend bounded detail with exact shapes and original comparison oracle. |
| adapter-runtime / `local-adaptive-resource-targets` | A3/A4 | 26 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| adapter-runtime / `local-resource-observation-hierarchy` | A3/A4 | 8 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| adapter-runtime / `portable-resource-observation-uncertainty` | A3/A4 | 6 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| adapter-runtime / `duckdb-native-resource-control-readback` | A3/A4 | 12 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| adapter-runtime / `duckdb-native-spill-setting-effect` | A3/A4 | 1 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| adapter-runtime / `duckdb-worker-lossless-result-transport` | A3/A4 | 6 | Existing lifecycle/scratch/capture proof retained; do not revive historical worker or recovery mechanisms. Native acquisition must not bypass current controls. |
| adapter-runtime / `duckdb-bound-count-result-transport` | A2/A3 | 2 | Retain private summary/typed rendering and numeric tests; extend bounded detail with exact shapes and original comparison oracle. |
| adapter-runtime / `duckdb-worker-control-protocol` | A3/A4 | 3 | Existing lifecycle/scratch/capture proof retained; do not revive historical worker or recovery mechanisms. Native acquisition must not bypass current controls. |
| adapter-runtime / `duckdb-worker-process-lifecycle` | A3/A4 | 11 | Existing lifecycle/scratch/capture proof retained; do not revive historical worker or recovery mechanisms. Native acquisition must not bypass current controls. |
| adapter-runtime / `duckdb-controlled-owned-session` | A3/A4 | 7 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| adapter-runtime / `duckdb-worker-bound-session-scope` | A3/A4 | 5 | Existing lifecycle/scratch/capture proof retained; do not revive historical worker or recovery mechanisms. Native acquisition must not bypass current controls. |
| adapter-runtime / `owned-scratch-two-lease-recovery` | A3/A4 | 2 | Existing lifecycle/scratch/capture proof retained; do not revive historical worker or recovery mechanisms. Native acquisition must not bypass current controls. |
| adapter-runtime / `owned-scratch-untrusted-retained` | A3/A4 | 4 | Existing lifecycle/scratch/capture proof retained; do not revive historical worker or recovery mechanisms. Native acquisition must not bypass current controls. |
| adapter-runtime / `owned-scratch-discovery` | A3/A4 | 3 | Existing lifecycle/scratch/capture proof retained; do not revive historical worker or recovery mechanisms. Native acquisition must not bypass current controls. |
| adapter-runtime / `windows-scratch-private-acl` | A3/A4 | 11 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| adapter-runtime / `scratch-filesystem-scope-evidence` | A3/A4 | 2 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| adapter-runtime / `scratch-namespace-qualification` | A3/A4 | 6 | Preserve native controls, private scratch, release, platform and uncertainty proof. |
| parser-compiler / `yaml-loader-duplicate-key-protection` | A1/A2 guard; B1 owner | 8 | Preserve existing YAML/typed-plan/diagnostic precedence; public schema addition only with delivered M9.2. |
| parser-compiler / `compile-diagnostic-render-sql-precedence` | A1/A2 guard; B1 owner | 2 | Preserve existing YAML/typed-plan/diagnostic precedence; public schema addition only with delivered M9.2. |
| parser-compiler / `regression-capture-orphan-marker-guard` | A1-A4; B1-B4 | 2 | Retain capture routing, orphan and branch-wide decision guards; re-evaluate actual changed paths. |
| parser-compiler / `regression-capture-decision-advisory-partial-surface-coverage` | A1-A4; B1-B4 | 1 | Retain capture routing, orphan and branch-wide decision guards; re-evaluate actual changed paths. |
| parser-compiler / `regression-capture-decision-advisory-scan-budget-surface` | A1-A4; B1-B4 | 1 | Retain capture routing, orphan and branch-wide decision guards; re-evaluate actual changed paths. |
| parser-compiler / `regression-capture-decision-advisory-metadata-routing` | A1-A4; B1-B4 | 16 | Retain capture routing, orphan and branch-wide decision guards; re-evaluate actual changed paths. |
| parser-compiler / `regression-capture-decision-advisory-branch-wide-mode` | A1-A4; B1-B4 | 3 | Retain capture routing, orphan and branch-wide decision guards; re-evaluate actual changed paths. |

## Cross-milestone assignment and orphan review

R1/R4/R7 A01,A02,A07,A10; R2/R3/R5 A06,A08; R6 A09; R8/R9
A10,A11; R10 A12. T1/T2/T5/T7/T8 A06,A07; T3/T4 A04,A05;
T6 A03,A05; T9 A04,A09-A11; T10 A12. Gate 4P lossless cross-type
widening and grouped collation correction remain M9.5. Gate 4Q preserves
local base-table scope; S1-S8 future owners remain as assigned. Gate 3F2
diagnostics and 6 privacy apply A1-A4 and B2/B4; 1/1A typed shapes and
metadata A2/A3 and B1/B3; 4I/4J/4L/4O/4P/4Q/8/8C A2-A4 and
relevant B3/B4 projection/compatibility; 5 lifecycle A4/B3/B4; 5A/5E
publication B1/B3; ADR 0022 sink boundary and selection scope B1/B3/B4
with private scope preservation A4. No global gate closed. P1-P6 remain
required native/platform criteria. B1-B4 own the approved output
contract, RH01-RH11, version 2, public config, actual CSV/HTML and
final command/report validation. No separate documentation milestone.
Roadmap/build order, ADR 0029, compatibility and R/T assignments
are already updated; update testing-plan and exact capture routing
with the assigned tests and actual paths. The 72-record table, A01-A12,
A/B mapping and BDD above close the inventory-level assignment check.
Actual implementation-path routing and final cumulative orphan review
are not yet complete.

## Feasibility evidence and remaining prerequisites

Earlier M9 probes establish filesystem/privacy and native renderer
candidate feasibility; final calibration run 46873015059 passed all six
lanes and 652 assertions (53 completed baseline/candidate pairs,
seven explicitly retained original baseline resource errors). Defaults
remain export ceilings, not a promised number of examples or physical
native bounds. The original combined count-window candidate is rejected.
The exact earlier macOS 15 acquisition run 46868540879 and its targeted
rerun both cancelled before test execution; no pass inferred.

New isolated [transport experiment](https://github.com/recon-labs/recon-core/actions/runs/46874575152)
at f6ef50d9bf431f10e9459ab79c22df45f6347f9a, exact M8.3 baseline plus
one temporary workflow, repeats the corrected earlier renderer/publication
fixtures and adds actual composite native keys including row_count and
other alias collisions, positional alias projection, independent keys/counts
policy suppression, 6000-byte Unicode suppression before fetch, Decimal
and HUGEINT boundary, signed zero, boolean, bounded fetch and multi-key
budget reservation examples. 5/6 jobs passed with 2903 log-verified
assertions at checkpoint; probe (macos-26, 1.4.5, 3.12) queued. Native fixture
uses direct read-only DuckDB connection and existing renderer SQL, not
the actual new owned detail transport. Metadata assertions cover shape,
not complete native modifier mapping. It is not proof of every type,
native plan or full actual implementation. Local deterministic model
test: 10,000 generated mixed partition/tolerance/tie scenarios and 240
integer reservation boundary cases passed, independent of DuckDB.
This proves the modeled candidate/upper-bound property only. The actual
typed transport shape, exact W/H field/metadata accounting, strict
admission and lifecycle integration must be verified in actual A1-A4
tests; distinguish pre-implementation feasibility from implementation exit.

### Bounded native metadata and logical byte accounting

Use the existing renderer's `column_type_expression(..., metadata_only=True)`
for actual verified relation columns. Map only recognized native type
tokens to a bounded metadata result; do not move arbitrary native type
descriptions or inferred sample values into Python. Fixed approved
scalar type names and valid DECIMAL(p,s) grammar fit at most 16 UTF-8
bytes per metadata token. Validate precision 1..38 and scale 0..precision
at the Core boundary; unknown/unsupported types have a distinct state.
The exact evidence plan also verifies the types of the projected native
columns against this metadata and the existing numeric domain guards;
older broad DB-API categories are not sufficient evidence. Reuse the
current private numeric normalizer where appropriate, not an independent
generic conversion.

The expanded native probe at 2ff1faabe2715add2ca029f39f5e39d5be2be4a0
([run 46875991880](https://github.com/recon-labs/recon-core/actions/runs/46875991880))
repeats the composite/alias and prior grouped/native fixtures, and
adds bounded non-executing metadata, signed and unsigned integer
examples, DECIMAL(38,38), finite float signed zero, native NULL,
boolean, VARCHAR, explicit DATE/list omission and native NaN/Infinity
suppression. At review, Linux four pins each passed 638 assertions
and Windows passed 636 (3188 total, overlapping previous probes);
macOS-latest job 143442175049 subsequently passed 640 assertions
on the actual macos-26-arm64 image. The exact expanded run finished
6/6 with 3828 log-verified assertions, superseding the incomplete
preceding run (macOS-26 job 143437275028 cancelled) for the same
fixture scope. The earlier macOS-15 acquisition run and rerun also
cancelled before steps. Those cancelled jobs are not recorded as
passes. The existing nine-lane native implementation CI, including
macOS-15/DuckDB 1.0.0, is neither changed nor waived.

Initial native evidence domains are proven finite signed integer
widths through HUGEINT, unsigned through UBIGINT, bounded DECIMAL,
BOOLEAN, VARCHAR, finite FLOAT/DOUBLE. UHUGEINT is admitted for
evidence only when the actual pinned transport and value-bound case is
verified; the present experiment did not directly retrieve a UHUGEINT
value. Unproven/unknown types are omitted, not normalized. Arbitrary
native BIGNUM/VARINT keys are not fetched as detail unless an exact
finite bound is established before transport. A grouped candidate
whose comparison-required native arithmetic fields have unproven
arbitrary width uses the unchanged original summary and reports
detail unavailable. No change to BIGNUM comparison support or
existing version-specific numeric tests. For already validated
scalar arbitrary-width integers, retain only when exact bounded
canonical value encoding is proven within the evidence budget;
use safe integer magnitude bounds before potentially large conversion,
no global integer-string limit change or lossy conversion.
Nonfinite FLOAT/DOUBLE keys are omitted explicitly rather than
exported as finite or NULL. Primary aggregate invalid-number
precedence remains unchanged.

For the new evidence transport ledger, define a conservative logical
charge, not a binary protocol or a claim of physical wire/heap size:
each field costs 9 logical bytes (state/tag and length allowance) plus
its bounded payload, each row costs an additional 9 logical bytes.
Payload allowances are 40 bytes for finite native integers through
128 bits, 41 for DECIMAL with precision at most 38 including sign,
decimal point and leading zero, 32 for finite binary32/64 round-trip
representation, 5 for boolean, configured value-bytes for bounded
VARCHAR and 16 for recognized metadata tokens. NULL or omitted
payload is zero but its structural charge remains. Flags, fixed
category tokens, ordinal and summary fields are charged as their
actual declared closed field types/maximum widths. Charge each
declared field even when its value is suppressed. No raw variable
metadata/default/name field is carried. Derive W by summing those
allowances for the exact projected candidate row, including
comparison-only fields, unused union positions and flags; H is the
bounded new metadata/summary/control row charges for the actual
plan, including their unused positions. Reserve metadata separately
before querying it, and subtract its already charged cost from
subsequent available bytes/H to avoid double charging. The additional
verification sentinel is included in p*(K+1) or separately charged
when the exact SQL envelope uses an extra overall row. No query may
request more than the reserved shape and cardinality. If this
arithmetic cannot be verified, do not issue the optional detail
query. Release only proven unused reservations. Retained encoded
bytes are exact UTF-8 CSV bytes, including headers, tag syntax,
quotes, escaped controls, delimiters and complete record terminators.
Use a shared pure canonical field encoder/size check with the later
format writer. Fixed-width numeric values must also meet the
authorized export value-width limit before retention. Never use
generic str/repr for unknown types. For integer/decimal types, the
width and exact value proof remain separate from business tolerance.

Actual native transport logical shape and overhead are not physical
resource ceilings. The probe's bounded metadata and mathematical
reservation examples validate these candidate mechanisms, not the
final production protocol. A01-A12 must verify exact native expected
shape, every field's charge and encoded representation, all grouped
partitions, multi-check accumulation and lifecycle in implementation.
The design review fixes the accounting definition; it does not
pre-claim actual implementation proof.

### Detailed split assignment

| Sub-milestone | Scope, non-goals and high-risk surfaces | Gates and decisions | Docs and acceptance/BDD | Ownership and tests | Public impact, exit and blockers |
| --- | --- | --- | --- | --- | --- |
| M9.1 | A1-A4 private policy, typed acquisition, budget, sealed handoff. No writer, config exposure, v2, new check or type/scope widening. Native execution, private result and privacy/resource high risk. | ADR 0022/0026/0027/0028/0029, approved Q1-Q11, 1A/3F2/4I/4J/4L/4O/4P/4Q/5/6/8/8C, R1-R10/T1-T10/P1-P6 scoped. | This prework A01-A12, corresponding BDD and shared implementation design; current source, capture, R/T/scope, build-order and testing-plan docs. | A1-A4 source/ownership rows, exact test targets and 72 carryover rows above. | Preserve existing public behavior; full actual standard/native matrix, no new durable files, cumulative review-fix. Before coding: accepted detailed design and scoped implementation authorization; actual conformance remains required for exit. |
| M9.2 | B1-B4 public evidence configuration, typed CSV/static HTML, v2 projection/references, local/terminal-only publication and command outcome. No native re-query, external sinks, state, advanced exports, type/scope expansion. Public schema, artifact and privacy/lifecycle high risk. | ADR 0022/0027/0028/0029, approved Q1-Q11/H1-H12, 1/3F2/4J/4L/4O/4P/5/5A/5E/6/8, selection/sink boundary, scoped R/T/P. | Implementation design B1-B4, report RH01-RH11/BDD, approved reference fixture, version/CLI/config/diagnostic/compatibility docs and applicable carryover. | B1-B4 responsibility and planned exact tests in implementation design; future focused M9.2 prework expands variants and final path routing. | Actual new config and v2/CSV/HTML/CLI contract, full standard/native and generated report review. Before coding: verified M9.1, M9.2 detailed prework, actual publication/link/privacy proof and approval. |

Cumulative budget consumption follows actual existing prerequisite-aware
execution order, not a newly introduced reordering of checks. Published
references remain in trusted loaded-plan order. Test a forward dependency
whose execution precedes its loaded-plan position, and multiple independent
checks after budget exhaustion. This preserves scheduling and resolves
ambiguous wording in the umbrella evidence writer description.

The existing index prefix routes adapter/check-engine/evidence paths but
does not by itself cover every new privacy, native detail and policy
surface. Before the corresponding test-first slice, add exact routes for
the actual new policy/budget/model/reader files and tests (A1 private
policy and tests: validation_defaults, diagnostics, source_target_privacy,
evidence; A2 evidence semantics tests: check_engine, typed_check_plan,
execution_result, prerequisite_blocking, source_target_privacy; A3 new
reader/renderer and tests: adapter_runtime, sql_rendering, scan_safety,
execution_result, diagnostics, source_target_privacy; A4 service test
and handoff paths: adapter_runtime, scan_safety, execution_result,
diagnostics, source_target_privacy, evidence). Retain existing exact
and prefix routes. Actual branch-wide capture script or equivalent
inspection must identify and satisfy the affected gate/record decisions
on the implementation revision; do not create placeholder captures
asserting unimplemented behavior or claim a script was executed now.

### Final design review and implementation baseline

The representative native feasibility matrix has completed successfully on
the exact expanded probe revision. This is sufficient feasibility evidence
for the scoped private mechanism, not evidence of the actual new bound
reader. M9.1 conformance remains the full actual implementation matrix.

The final review preserves the following exact policy/accounting rules:

- An absent evidence mapping is represented by absence at its caller, not
  by passing YAML null. An explicitly supplied mapping must be a mapping;
  nested null, unknown and duplicate YAML keys fail before public use.
  The existing unique-key YAML loader owns duplicate-key detection.
  Duplicate data-class items fail in the pure parser. Canonical class
  order is keys, counts, aggregates, differences, independent of authored
  list order. Use enum values and immutable validated policy; disabled
  modes never authorize retention. Empty class list is valid only when
  failure details are disabled. Keep valid explicit limits even when
  disabled; do not expose public settings in M9.1.
- The calibrated limits are 100 records/check, 1000 records/invocation,
  4096 raw value bytes, 1048576 logical transport bytes and independently
  1048576 encoded bytes/check, 8388608 of each/invocation. These finite
  defaults control evidence, not comparison admission, native memory or
  total scanned data. Exact overrides use the integer range above.
- Use one private budget owner per invocation; a single active check
  allocation under existing serial scheduling. Separate remaining rows,
  logical transport and encoded bytes. A check's remaining allowance is
  the minimum of its remaining per-check and invocation allowances for
  each ledger. Metadata reservations are separate from candidate
  reservations. Charge the actual approved logical shape for every
  returned row (including discarded candidates). Settle only once;
  charge the whole reservation on uncertain consumption. Release only
  demonstrably unused capacity. Failed or discarded evidence never
  refunds already consumed native transport. Retention is committed
  once after trusted release; if a whole record cannot fit either
  retained limit it cannot be partially retained. No retained budget
  charge for discarded private rows. Header bytes are counted once for
  each nonempty retained check CSV; no header-only artifact.
- For the candidate cap formula above, H includes only *remaining*
  summary/control/verification overhead not charged through a separate
  reservation. K+1 per partition is the candidate truncation witness,
  not permission to fetch an uncharged extra row. If the reader requests
  an additional overall malformed-result sentinel, charge its maximum
  shape separately in H before computing K. Use exact arithmetic and
  actual finite driver limits, no overflow, double charging or unchecked
  multiplication. Malformed collaborator returns invalidate the detail
  and retain the full reservation; no physical allocation guarantee.
- Shared canonical CSV field encoding is UTF-8 with JSON string
  escaping (ensure_ascii=True, compact separators), exact integer and
  fixed-point Decimal, finite native float round-trip repr only for the
  proven float type, boolean and closed omission states. Size before
  retention includes the actual UTF-8 CSV quoting/escaping, headers
  and LF. Value-width bounds are checked on the canonical raw scalar
  payload (UTF-8 text before JSON escaping, canonical numeric/boolean
  payload before tag); serialized bytes are charged independently.
  Formula-leading authored text always has a fixed text: prefix.
  No raw generic str/repr conversion or global integer digit-limit
  change. Counts permission includes exact total failure units,
  occurrence counts and source/target row counts; signed differences
  require differences permission, aggregate operands require aggregates.
  Keys permission governs every positional key including group keys.
  Policy-denied unit fields must not be retained just to populate a file.
  When no meaningful authorized unit evidence can be retained, report
  unavailable rather than generating synthetic units.
- M9.1 remains private-only; the existing public v1 snapshot behavior
  is preserved, including its established privacy and lifecycle. The
  no-new-files constraint concerns new evidence output only. M9.2 owns
  the configuration exposure, writers, exact artifact v2 and final
  publication status.

Final review checked the actual baseline policy, numeric, renderer, bound
reader and owner cleanup seams; R1-R10, T1-T10 and S1-S8 ownership;
A01-A12, B1-B4 and RH01-RH11 separation; all 72 capture rows and their
443 current-test references; compatibility, diagnostics and privacy;
the public build order, testing plan and reference report. No new
product decision, gate reassignment, capability narrowing or new
dependency is needed. M9.5 and M10 remain required. No orphaned
inventory-level obligation identified; actual-path capture routing
and new regression entries must be added/reviewed with the corresponding
implementation changes. No claim of executed new tests or closed gates.
The preflight is ready for M9.1 A1 test-first work under the normal
implementation and git authorization rules; no runtime change or
release follows from this checkpoint.

## Implementation conformance and acceptance

M9.1 private acquisition is accepted on 2026-12-10 at implementation
revision [ac50dae](https://github.com/recon-labs/recon-core/commit/ac50dae37e6cc1c2fcbecccd13d62fb2b20e3b62).
The exact tested product tree is `912bcc41508510c765e7a714f76a6886f1c8d6ad`;
the subsequent acceptance documentation does not change execution or tests.
This is feature-branch acceptance, not a merge, release or public capability.

### Actual implementation and correction refinements

- A1: immutable private policy, closed data classes, exact finite defaults
  and overrides, separate per-check/invocation logical transport and
  encoded retention ledgers, bounded reservations and conservative
  uncertain-consumption charging. Canonical encoding checks complete rows
  including header and escaping before retention.
- A2: existing primary comparison and validated numeric semantics remain
  authoritative. Evidence uses authorized positional keys, counts and
  numeric fields, exact failure-unit semantics and truthful coverage.
- A3: acquisition uses the existing admitted native session and transaction,
  exact check/binding identity, typed metadata, fixed shapes and bounded
  count/sentinel and byte reservations. The grouped comparison and
  candidates share one materialized classification. All five signed and
  structural partitions prove their exact capped cardinality; missing
  candidates invalidate detail without changing independently established
  primary comparison truth. Direct DESCRIBE of the exact rendered grouped
  query binds metadata without executing data, verifies the generated
  metadata shape and types, and charges a separate bounded reservation
  including its sentinel. The correction preserves existing native memory
  limits; native failures are not retried or silently downgraded.
- A4: the existing serial invocation owns private acquisition, stop and
  cleanup; confirmed release and actual check/plan/result identity are
  required before immutable private retention. Untrusted collaborators,
  foreign or duplicate capture, uncertain cleanup and late retention are
  rejected. No new scheduler, adapter, dependency, writer or public API.

### Actual A01-A12 test mapping

The historical design table remains the planned mapping; current test
functions and the regression-capture ledgers are authoritative.

| Case | Actual test module and anchor |
| --- | --- |
| A01 | `tests/config/test_evidence_policy.py::test_policy_validation_and_defaults` |
| A02 | `tests/config/test_evidence_policy.py::test_budget_reservations_and_cumulative_accounting` |
| A03 | `tests/check_engine/test_evidence_semantics.py::test_key_failure_unit_and_prerequisite_semantics` |
| A04 | `tests/check_engine/test_evidence_semantics.py::test_scalar_and_grouped_evidence_preserve_numeric_truth` |
| A05 | `tests/adapters/test_duckdb_grouped_evidence.py::test_grouped_single_evaluation_and_tolerance` |
| A06 | `tests/adapters/test_duckdb_evidence_acquisition.py::test_unsupported_key_types_and_nonfinite_values_are_omitted_before_fetch`, typed key, policy suppression and metadata-description siblings |
| A07 | `tests/adapters/test_duckdb_evidence_acquisition.py::test_native_candidate_rows_and_width_are_bounded` |
| A08 | `tests/adapters/test_duckdb_evidence_acquisition.py::test_evidence_respects_owned_admission_and_controls`, actual managed pressure service siblings |
| A09 | `tests/services/test_evidence_acquisition.py::test_stop_cleanup_and_private_handoff`, active native and cleanup fault siblings |
| A10 | `tests/services/test_evidence_acquisition.py::test_cumulative_private_budget_and_no_extra_disabled_calls`, independent authorization and actual invocation budget siblings |
| A11 | `tests/services/test_evidence_acquisition.py::test_unavailable_evidence_preserves_primary_outcome_and_privacy`, CLI/committed v1 privacy and untrusted collaborator siblings |
| A12 | `tests/adapters/test_duckdb_evidence_acquisition.py::test_pinned_native_evidence_conformance` and `tests/adapters/test_duckdb_grouped_evidence.py::test_pinned_grouped_evidence_against_independent_truth` |

A01/A02 are ordinary parametrized tests with corresponding
regression-marked sibling coverage. The correction adds grouped missing
signed-candidate, non-executing metadata, malformed metadata, exact
transport-byte boundary and actual invocation outcome proof. All 72
baseline capture records and their 443 references remain unchanged;
79 records and 506 references are present, including 63 new references.
Existing tests and gate assignments are preserved.

### Actual validation

[Final cumulative CI](https://github.com/recon-labs/recon-core/actions/runs/48497204450)
tested the exact implementation via audit revision
`39936b9f5fd5d5dee025e6571e281af3515b7c9c`; its only extra path was
the temporary validation workflow. All 19 jobs completed successfully:
10 standard and nine native platform jobs. The standard matrix includes
Python 3.11-3.13 tests and semantics plus four DuckDB compatibility pins
(1.0.0, 1.3.2, 1.4.5 and 2.0.1). Ruff, formatting, mypy, pre-commit,
regression-capture validation and branch-wide capture advisory passed.
General lanes each ran 2208 tests successfully (717 skips, 11 warnings);
required-native semantics lanes each passed 2085 (23 skips, 12 warnings);
pin lanes each passed 1999 (23 skips, 12 warnings) plus numeric proof.

| Native OS | Older (DuckDB 1.0.0) | Current (1.4.5) | Rolling (2.0.1) |
| --- | --- | --- | --- |
| Linux x86_64 | 2025 + 76 | 2025 + 86 | 2025 + 86 |
| macOS arm64 | 2026 + 76 | 2026 + 86 | 2026 + 86 |
| Windows AMD64 | 2042 + 76 | 2042 + 86 | 2042 + 86 |

Counts are native suite plus separately run numeric suite; native
platform skips per lane are 24 Linux, 23 macOS and seven Windows.
Each native suite reported 12 warnings. Older pins retain the existing
10 numeric deselections for unsupported BIGNUM; no new version
exclusion or unexpected native skip was introduced. Native logs
establish the actual environments and dependencies, including
psutil 7.2.2, and all three Windows jobs were inspected after completion.
The original and corrected temporary workflow branches were restored
to their respective exact product trees; the historical validation
runs remain pinned to their executed revisions.

The cumulative review-fix loop found no remaining actionable defect
within the approved scope after the final corrections. Native cancellation
proof at fetch entry and simulated identity loss retain their stated
limits; the local filesystem trust boundary, existing type domains and
same-context DuckDB scope remain unchanged. Logical budgets are not
physical memory, disk, scan or latency guarantees. This acceptance is
not proof of absence of every possible defect.

M9.1 introduces no public evidence settings or additional durable evidence
files. The existing v1 run result, terminal behavior and privacy remain
unchanged. The public README and changelog require no private-only feature
claim. M9.2 focused prework, including public configuration, version 2,
writers and locked report design conformance, is next; implementation
requires separate approval. M9.5 and M10 remain mandatory.
