# Result Model

## Purpose

The result model records what Recon executed and what happened.

Results should be useful for humans, CI, orchestration, dashboards, reports, and future integrations.

The result model is separate from evidence writers, result/evidence sinks, and
state backends. In-memory results describe what happened. Writers and sinks
decide where allowed result or evidence records are published. State powers
future runs and is not evidence by default.

The check engine defines the private in-memory result shape and writes nothing.
The public run service separately projects the sealed invocation into one
allowlisted version 2 `run_results.json` snapshot in local-artifacts mode.
The service finalizes independently enabled HTML and bounded CSV through their
owning writers before committing JSON. The engine writes nothing; external
result/evidence sinks, result tables and state remain future surfaces.

## Run result

First-boundary in-memory model:

```python
@dataclass(frozen=True)
class RunResult:
    run_id: str
    project_name: str
    started_at: str
    finished_at: str
    status: RunStatus
    contract_results: list[ContractResult]
    diagnostics: list[Diagnostic]
    artifact_refs: list[ArtifactRef]
    sink_refs: list[SinkRef]
```

The generated version 2 snapshot is not a serialization of this internal
`RunResult` dataclass. Future artifact or sink phases may add separately
versioned public metadata only through their own compatibility and privacy
contracts.

The run service owns a private invocation outcome around the existing
check-engine result. It allocates a fresh run ID and UTC start label before
project preparation and records the finish label after evaluation, native
cleanup and command-result projection. Elapsed nanoseconds use a monotonic
clock, independently of wall-clock adjustments. A structured early failure
retains its invocation identity, timing, stage and command outcome without
inventing a project name or check results. Unexpected preparation exceptions
are sanitized at the invocation boundary and retain the actual failure stage.
Known configuration and artifact failures keep their existing exit mapping.
If command-result projection fails after check evaluation, the invocation
retains the completed internal results and records the failed projection stage.
A completed check evaluation may produce a reconciliation mismatch; invocation
failure is not itself a data mismatch. The private outcome retains a plan only
after compiled checks and matching contracts have been loaded and validated. It describes whole loaded compiled
scope, ordered contract/check/plan identities and prerequisite references;
empty contracts remain visible. It contains no SQL, path, relation or data
payload. The engine evaluates the original loaded artifacts once. This is not
an authored-source freshness or atomic multi-file snapshot guarantee.
Policy resolution retains the winning authored scope and mode, including an
explicit auto/none reset, without changing normalized policy equality. Native
resource targeting retains the original authored byte/thread request before
capacity adjustment; native sessions retain the already verified setting
readback (not a physical enforcement guarantee). Unknown values remain absent;
no scratch path is included in these facts. The invocation retains each
prepared check's preliminary scan decision and source/target policy provenance,
plus the native runner's actual binding-admission state and safe control facts.
A preliminary allowance is not verified binding, and a verified binding is not
proof of successful comparison or cleanup. Reaching the native runner records
admission through the existing capability gates; otherwise capability admission
is unknown, with typed final non-execution reasons retained by the result model. Native reported byte intervals are
not exact physical consumption. Catalog row advisory evidence retains availability
and threshold outcome, never estimated row totals. Unreached stages remain
unknown. The invocation retains private planned contract/check counts, finalized
result-record counts, executed-result counts and a scope-completeness fact.
An authoritative empty-check diagnostic (an existing compiled-check directory
with no artifacts, or loaded artifacts with no checks) establishes zero
planned checks but does not establish a matching contract plan. A missing
directory, malformed artifacts or unvalidated matching scope remains unknown.
The service verifies returned invocation, project, contract and ordered check
identities against the immutable loaded plan before projecting success. Missing,
extra, duplicated, reordered or foreign results fail the invocation with a safe
engine diagnostic while preserving returned records privately. Finalized and
executed counts describe retained records (including untrusted records if scope
is incomplete), not native attempts or distinct verified planned checks.
Execution means the existing result-model `executed` flag, not an attempted
native call. Scope completeness is independent of comparison status; no result
is invented for an unprepared check. Invocation-wide native attempt accounting
is private lifecycle evidence, distinct from result-record counts. Publication
remains a separate service and writer responsibility.
The optional invocation deadline uses monotonic time shared across preparation
and evaluation. Caller cancellation and deadline expiry latch the first observed
stop, with cancellation winning a simultaneous observation. The invocation
retains completed results and marks unstarted checks with an explicit stop
reason; an interrupted comparison without trustworthy evidence is an error.
Stop requests do not prove native termination. Active interrupt callers return
before session cleanup; cleanup may exceed the deadline. The final seal cannot
be rewritten by a later stop request. No default deadline or automatic retry.
The private outcome is not a serialized or stable result API. The public
command service still returns only the existing four-field `ServiceResult`
dictionary (exit category, exit code, message and safe diagnostics). Existing
diagnostic ownership and CLI rendering remain authoritative; do not serialize
the invocation, plan, resource facts or retained check values into command
output or logs. The separate version 2 snapshot uses a closed field allowlist
and validated privacy-safe projection. Only opted-in, verified local evidence
is published; compiled SQL, state and earlier evidence bundles are preserved. See
[ADR 0027](../decisions/adr-0027-run-lifecycle-result-semantics-and-exit-codes.md)
and [ADR 0028](../decisions/adr-0028-run-result-publication-and-cli-finalization.md).

## Contract result

```python
@dataclass(frozen=True)
class ContractResult:
    contract_name: str
    status: RunStatus
    check_results: list[CheckResult]
    diagnostics: list[Diagnostic]
```

## Check result

```python
@dataclass(frozen=True)
class CheckResult:
    check_id: str
    name: str
    check_type: str
    contract_name: str
    status: CheckStatus
    severity: str
    executed: bool
    reason_code: CheckReason | None
    identity: str | None
    message: str | None
    source_value: Any | None
    target_value: Any | None
    normalized_source_value: Any | None
    normalized_target_value: Any | None
    diff_value: Any | None
    tolerance: Any | None
    nulls: Any | None
    normalization: Any | None
    failure_count: int | None
    blocked_by: list[str]
    artifact_refs: list[ArtifactRef]
    sink_refs: list[SinkRef]
    diagnostics: list[Diagnostic]
```

Future check results may need placement, capability, artifact-reference,
sink-reference, and exact/probabilistic classification fields. Those concepts
are reserved for compatibility but are not stable serialized fields until their
implementing phases write a public schema.

Executable row-count, grain-key safety and explicit sum aggregate checks may
populate bounded private in-memory check results according to the source/target
privacy policy. Row-count checks may use bounded
scalar counts and diffs internally; grain-key safety checks may use bounded
failure counts internally. Aggregate checks consume private bounded scalar
numeric evidence or a fixed-size grouped summary; public check results omit
aggregate values, differences, tolerance, group counts and grouped keys.
Terminal output and diagnostics must not expose raw
keys, raw rows, row counts, diffs, relation names, query text, adapter errors,
database errors, or rendered profile values unless the owning privacy policy
explicitly allows that surface.

## First-boundary metadata reservations

The first check-engine boundary may keep future-compatible metadata in memory so
later execution and writer phases do not need to reshape the result model. That
metadata is explanatory only until the owning execution, runner, evidence, or
sink phase makes it a public schema.

Reserved metadata concepts:

| Concept | Purpose | First-boundary behavior |
| --- | --- | --- |
| execution placement | Records the planned source-side and target-side operation locations. | May be represented as unset, not applicable, executed by an owning execution phase, or blocked; this reservation alone does not authorize source/target queries. |
| comparison placement | Records where source and target operation outputs would be compared. | May explain why no comparison ran; no Python fallback, same-context comparison, or external engine execution is implied. |
| adapter or engine used | Names the adapter, execution context, or engine that actually ran a check. | Empty unless an owning execution phase or in-memory fixture supplies runtime metadata; no profile-backed lifecycle is started by the result-model reservation alone. |
| capability fit | Records required capabilities and capability mismatch reasons. | Capability mismatch may block or mark a result not executable, but it must not trigger fallback behavior. |
| blocked or not-executable reason | Explains why a check did not run. | Must be visible through structured reason fields and diagnostics; a check that did not execute must not look like pass/fail comparison evidence. |
| materialization policy | Records whether data movement, staging, or temporary objects were used. | Always absent, not applicable, or blocked until an explicit materialization phase defines movement, cleanup, and privacy rules. |
| result classification | Distinguishes exact, approximate, probabilistic, inconclusive, truncated, or confirmation-required results. | Exact/probabilistic fields are reserved only; no probabilistic summary or candidate record export is produced. |
| artifact references | Points to generated local outputs. | Empty inside the check-engine result because the engine writes nothing. The public version 2 snapshot has a validated local self-reference and references to actual committed optional HTML/CSV; state and SQL references remain absent. |
| sink references | Points to configured result/evidence destinations. | Empty or not configured; no local, table-backed, source, target, or third-connection sink write occurs. |

These reservations do not create public YAML syntax, extra public JSON fields,
adapter capability promises, or additional artifact-writing behavior. The
version 2 local snapshot defines its field names, status values, versioning,
privacy rules, and compatibility tests separately from this private model.

## Status values

Check statuses:

```text
pass
fail
warn
error
skipped
blocked
not_executable
```

Status meanings:

| Status | Meaning |
| --- | --- |
| `pass` | The check executed and proved the configured comparison condition. |
| `fail` | The check executed and found a reconciliation difference at error severity. |
| `warn` | The check executed and found a reconciliation difference at warning severity. |
| `error` | Recon attempted to prepare or evaluate the check but hit a runtime, artifact, internal, or unsafe-condition problem that prevents a trustworthy result. |
| `skipped` | The check intentionally did not run because explicit user, configuration, or future selector policy said to skip it. |
| `blocked` | The check did not run because a prerequisite check failed, errored, or was unavailable. |
| `not_executable` | The check is compiled but cannot execute with the current engine, capability, placement, materialization, or implemented operation surface. |

Run and contract aggregate statuses:

```text
pass
fail
warn
error
skipped
blocked
not_executable
no_checks
```

Aggregate status rules:

- `pass` requires every required, non-skipped check in scope to execute and pass.
  Skipped checks remain visible in counts/results and must be explained by an
  explicit skip reason.
- `fail` means at least one executed check found an error-severity
  reconciliation difference.
- `warn` means no check failed or errored, and at least one executed check found
  a warning-severity reconciliation difference.
- `error` means a run, contract, artifact, or check-engine problem prevented a
  trustworthy result.
- `blocked` means no higher-priority error or failure exists and at least one
  required check was blocked by prerequisites.
- `not_executable` means no higher-priority error, failure, or blocker exists
  and at least one required compiled check could not execute.
- `skipped` means every check in scope was intentionally skipped by an explicit
  policy. Mixed pass-plus-skipped runs aggregate to `pass` only when every
  non-skipped required check passed and the skipped checks carry explicit skip
  reasons. Selector-driven or policy-driven skip behavior is not part of the
  first check-engine boundary.
- `no_checks` means the run or contract had no compiled checks in scope. It is
  not equivalent to `pass`.

Aggregate status precedence for non-empty scopes is:

```text
error > fail > blocked > not_executable > warn > pass > skipped
```

`no_checks` is used only when there are no compiled checks in scope. For the
first `RunService` boundary, empty compiled-check scope is also a command-level
runtime failure with `RC_RUNTIME_NO_COMPILED_CHECKS`; the aggregate status still
remains `no_checks` so the result cannot look like a successful reconciliation.

A required prerequisite must produce a usable pass or warning outcome to allow
its dependent check to proceed. A skipped prerequisite does not supply that
proof, even though an unrelated skipped check can coexist with a passing run.
Shared prerequisites evaluate at most once per invocation; result presentation
preserves loaded artifact order. Dependency traversal uses an explicit stack
rather than the interpreter call stack; no fixed check-count or depth limit is
introduced. A dependency cycle cannot execute its cyclic
checks, and repeated blocker references appear once in the blocker explanation.
No selector or skip-policy execution is introduced here.

Counts and per-check results should preserve the full mixture when multiple
statuses occur. For example, a run can aggregate to `fail` while still reporting
blocked dependent checks.

## Reason codes

`unsupported` and `not_yet_executable` are not top-level statuses. They are
machine-readable reasons for `not_executable` results.

Current reason codes:

| Reason code | Required status | Meaning |
| --- | --- | --- |
| `prerequisite_failed` | `blocked` | A prerequisite check executed and failed. |
| `prerequisite_error` | `blocked` | A prerequisite check errored before producing a trustworthy result. |
| `prerequisite_missing` | `blocked` | A required prerequisite result is absent. |
| `prerequisite_not_executable` | `blocked` | A prerequisite check did not execute, including a skipped prerequisite, and therefore cannot satisfy the dependency. |
| `unsupported_check_type` | `not_executable` | The compiled check type has no internal handler in the current check engine. |
| `unsupported_typed_operation` | `not_executable` | The compiled check references a validly shaped typed operation the current runtime does not recognize or support. |
| `missing_engine_capability` | `not_executable` | Required engine or adapter capability is unavailable or not declared. |
| `unsupported_execution_placement` | `not_executable` | Required operation or comparison placement is not implemented or allowed. |
| `unsupported_materialization_policy` | `not_executable` | Required data movement, staging, or materialization policy is not implemented or allowed. |
| `scan_estimate_unknown` | `not_executable` | Scan scope or estimate safety is unknown for a scan-heavy execution path. |
| `scan_estimate_unsupported` | `not_executable` | Scan estimation is unavailable, unsupported, malformed, or incompatible. |
| `scan_budget_exceeded` | `not_executable` | A scan-budget preflight says execution would exceed the allowed budget. |
| `unsafe_scan_preflight` | `not_executable` | A proposed scan preflight would itself execute or otherwise be unsafe. |
| `bounded_local_scan_required` | `not_executable` | The check did not pass the internal bounded local/dev relation-backed scan guard. |
| `not_implemented_in_current_phase` | `not_executable` | The check or typed operation is valid and known to Recon but belongs to a later execution phase. |
| `skipped_by_policy` | `skipped` | Explicit user or configuration policy skipped the check. Reserved until skip policy exists. |
| `selected_out` | `skipped` | Future selector behavior excluded the check from the run. Reserved until selectors exist. |
| `run_cancelled` | `not_executable` | An invocation cancellation prevented the check from starting. |
| `run_deadline_exceeded` | `not_executable` | The shared invocation deadline prevented the check from starting. |

Every `blocked`, `not_executable`, or `skipped` result must carry a
`reason_code`, a safe message, and diagnostics. `blocked` results must also
carry `blocked_by`. A non-executed check must use `executed=false`, must leave
source/target values empty, and must not include failure detail, artifact, or
sink references unless a later owning writer phase actually produced them.

Checks that do not execute because the required engine, adapter capability,
execution placement, materialization policy, or result representation is not
available must carry an explicit reason and diagnostic. They must not be
reported as successful comparisons, and they must not be rewritten into another
execution strategy to make the run appear complete.

Known compiled check types or typed operations assigned to a later execution
phase use `not_implemented_in_current_phase` with
`RC_RUNTIME_CHECK_NOT_EXECUTABLE`. Validly shaped but unknown operation types use
`unsupported_typed_operation` with `RC_RUNTIME_UNSUPPORTED_TYPED_OPERATION`.
Malformed operation payloads are invalid compiled artifacts and should be
reported before dispatch.

Future result status work must distinguish reconciliation outcomes from
publication outcomes. A failed required evidence or sink write is not the same
as a failed source-target comparison, and run metadata must make that
distinction visible.

## Invocation stop and cleanup

A cooperative stop retains finalized checks and gives unstarted planned checks
an explicit stop reason. An interrupted attempted comparison without trustworthy
completed evidence is an error without value payload. Native interruption is
not proof of release: the executing and borrowed interrupt calls return before
rollback, close and scratch cleanup. Cleanup failures preserve earlier safe
primary diagnostics and invalidate unconfirmed results. An uncertain release
blocks the affected database and its aliases within the invocation, not an
independent database. Invocation cancellation stops further work across the
whole plan. Abrupt process exit has no returned result or cleanup guarantee;
new invocations do not adopt or sweep abandoned storage.

## Cumulative invocation evidence

The private invocation outcome retains native check attempts, comparison-reader
execute and fetch attempts (including failed calls and generated DESCRIBE), and
peak simultaneous active owned check work. Setup, metadata, rollback and close
calls are not comparison-reader attempts. Refused calls before launch are not
counted. These counters are distinct from planned, finalized and executed check
records; an attempted check can fail without trustworthy comparison evidence.
An injected engine without proven accounting reports unavailable counters.
Actual scanned rows, CPU time, disk bytes, transport bytes and cost are not
measured here and remain unavailable. Per-session settings, capacities and
catalog estimates are not summed as consumption. Each invocation starts fresh;
these observations neither impose a budget nor authorize retries or parallelism.

## Command result separation

Command-level `ServiceResult` and check-level results are separate. The command
result owns CLI exit category, top-level message, and command diagnostics.
`RunResult`, `ContractResult`, and `CheckResult` own reconciliation status,
reason codes, per-check diagnostics, and future artifact/sink references.

The check engine may expose in-memory result objects and testable dictionary
serialization for service plumbing, but it does not expose or write the stable
generated result schema. The public run service owns the version 2 projection,
publication result, and concise final CLI summary. The CLI renders safe command
and publication diagnostics, never the raw detail values or an unsupported sink.

## Severity

Severity affects run outcome.

```text
error
warn
info
```

An error-severity check failure should make the run return non-zero.

## Artifact references

Results should reference generated artifacts instead of embedding large content.

Example:

```json
{
  "artifact_type": "failure_details",
  "path": "target/failures/customer_revenue__row_diff.csv"
}
```

Artifact references point to generated local files. Future sink references point
to configured result/evidence destinations, such as table-backed stores. State
references point to data used by future runs. These references should not be
collapsed into one generic field once they become stable public schema.

## Diagnostics

Diagnostics should be included in results.

They help explain warnings, skips, runtime problems, and validation behavior.

Value-comparison results should include resolved tolerance, null, and
normalization policy when those policies affected the check. If normalization
changed a compared value and evidence policy allows value capture, results or
linked failure details should distinguish raw and normalized values. If a value
became null because of `nulls.treat_as_null`, linked failure details should be
able to identify the sentinel value or regex rule when evidence policy allows
that detail.

## Source and target data privacy

Run results are public artifacts. The version 2 snapshot therefore defines and
validates source/target privacy defaults for every included field and omits
data values and data-derived comparison values.

Raw source/target rows, comparison keys, normalized values, aggregate values,
row counts, relation names, query text, runtime adapter errors, and database
error text should be classified as public, sensitive, or policy-controlled
before they are emitted. By default, run results should prefer summaries,
counts, statuses, diagnostics, and artifact references over embedded raw rows
or raw source/target values. If a policy allows value capture, the result model
must show whether values are raw, normalized, masked, hashed, truncated, or
sampled.

Terminal output, logs, diagnostics, run results, linked failure details,
reports, and adapter test-kit snapshots must share the same privacy rules so a
value suppressed in one public surface is not leaked through another.

Serialized probabilistic summaries, Bloom-filter-like summaries, set sketches,
and intermediate probe outputs are sensitive or policy-controlled until a later
strategy proves safer handling. Results from probabilistic key-diff strategies
must distinguish exact, approximate, probabilistic, inconclusive, truncated, and
confirmation-required outcomes. Candidate missing or extra records must not be
presented as exact failure rows unless exact confirmation is required and
performed.

## JSON artifact

The run-result design is a separate public version 2 projection of the sealed
invocation, not the internal model dictionaries. The historical v1 fields and
privacy rules are defined in
[ADR 0028](../decisions/adr-0028-run-result-publication-and-cli-finalization.md)
and its [schema contract](../planning/milestone-8-3-prework.md). Version 2
implements the approved extension in
[ADR 0029](../decisions/adr-0029-local-evidence-and-reporting.md).
The local-artifacts path commits JSON at the configured target after finalizing
the invocation and verifying any actual evidence publications.

The check engine continues to define check result/status and prerequisite or
blocked-check representation without writing an artifact. The service-layer
projection and artifact writer own `run_results.json`.

Version 2 keeps the primary v1 invocation/scope, reconciliation status,
structural counts, contract/check records, prerequisite ordinals, safe
primary diagnostics, execution/resource facts and publication meanings. It
adds the following closed fields and replaces the old artifact-reference shape:

| Field | Contract |
| --- | --- |
| `artifact_version` | Integer 2. |
| `command` | Final `exit_category`, `exit_code` and publication `diagnostics`, separate from the primary `invocation` outcome. |
| `evidence` | `report_policy`, `failure_details_policy`, `report_status`, nullable `report_ref`, nullable `detail_status_counts`, `data_classes` and nullable `limits`. Policies are disabled, optional or required. |
| Per-check `evidence` | `status`, `coverage`, nullable `exported_records`, `omissions`, nullable `reason_code` and nullable `artifact_ref`. |
| Artifact references | `artifact_type`, `artifact_version`, `root`, `path`, `invocation_id` and nullable `check_ref`. Types: run_results (2), html_report (1), failure_details (1). Roots: target or report. Paths are relative to the indicated configured root. |

Detail statuses are disabled, skipped, unavailable, written or failed.
Disabled/skipped means zero exported records and not_applicable coverage;
unavailable/failed means unknown count and coverage. Written requires a
verified file and positive record count; coverage is complete, truncated or
unknown, independent of field omissions. Omission categories are policy,
width, unsupported, budget and unknown. Reason codes are not_executed,
not_failed, acquisition_unavailable, budget_limited, invalid_detail or
publication_failed, or null. Unknown scope does not fabricate check records
or status counts. Limits, when known, contain rows_per_check, rows_per_run,
bytes_per_check, bytes_per_run and value_bytes. See the
[evidence writer contract](evidence-writers.md) for field classes and bounds.

The run-level references contain the JSON self-reference and only verified
committed evidence for the same invocation; per-check references match the
corresponding written CSV. A report is structural, never a prediction of
final JSON or command success. Source/target identities, raw comparison
values and sink writes are excluded; sink references remain empty.
Consumers dispatch on artifact_version, reject unsupported versions and
correlate invocation_id with the current command. No dual v1/v2 output.

## Avoid large embedded data

The version 2 snapshot excludes failure rows and data-derived failure
counts, including small summaries. Opted-in bounded CSV is a separate
authorized evidence surface. Any later value/detail exposure requires its
own approved privacy and compatibility contract.

Large details belong in separate bounded files, configured sinks, or future
external stores. Large failure-detail export, JSONL, streaming, pagination,
chunking, and moving large failure rows from execution engines to sink tables
belong to advanced evidence/result-store work unless a later split explicitly
changes that boundary.

Production result tables belong to later result-store work. They may target a
source, target, or third configured connection only when explicit destination
configuration, table schema/versioning, privacy policy, sink requiredness,
idempotency, partial-write behavior, and adapter write/sink capabilities are
defined.

## Design principle

The result model should make run outcomes machine-readable without losing human explainability.
