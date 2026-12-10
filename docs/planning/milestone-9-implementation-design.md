# Local evidence implementation contract

Status: accepted product and report direction. The M9.1 private acquisition
design and representative feasibility review are recorded in its linked
prework. M9.2 still requires its own focused prework before implementation.
See [ADR 0029](../decisions/adr-0029-local-evidence-and-reporting.md),
[report requirements](milestone-9-report-design.md) and
[evidence writer behavior](../implementation/evidence-writers.md).
No new public capability is available before implementation.

## Configuration and resolved policy

Use a single project-level evidence mapping in the existing strict project
config version 1. No contract/connection-level policy, environment variable,
CLI override, public adapter API change or separate sink registry.
The simple enablement is:

```yaml
evidence:
  report: optional
  failure-details: optional
```

Explicit terminal-only:

```yaml
evidence:
  mode: terminal_only
```

Resolved evidence policy defaults (public configuration exposure belongs to M9.2):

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

Absent mapping, absent fields and empty mapping resolve to local_artifacts
and both writers disabled. The default data-class set applies only to an
explicitly enabled failure writer; no class permits export while disabled.
An explicitly supplied list replaces, never unions with, the default.
An empty list with enabled failure details is invalid (use disabled).
Unknown or duplicate classes/keys, non-mapping configuration, YAML null,
non-integer/bool/negative/zero limits, out-of-representable positive values,
overflowed arithmetic and invalid modes fail with safe configuration
diagnostics before native work or output invalidation. Per-check and run
limits can differ; effective allowance is the minimum of relevant remaining
budgets. A terminal_only mode with an enabled writer is invalid; omitted
writer fields resolve disabled. No silently accepted future mode. Explicit
positive limits are export budgets, not new database-admission ceilings.
Authored settings and effective allowance are distinct from actual use.
Resolve once per invocation, with existing project config validation and
safe diagnostics. No public setting that does nothing: private policy and
handoff are implemented/tested first; public config wiring and actual
publication land together on the feature branch before integration.

## Acquisition and retained record shape

Private immutable per-check record belongs to a validated plan ordinal and
existing identity; it contains requested/allowed classes, native evidence
availability, typed failure-unit records, independently proven total units
or unknown, record coverage, field omissions and safe owner reason.
Raw fields never use public CheckResult.to_dict, diagnostic payload or repr.
Policy, identity, width and byte allowances are decided before transport.
No trusted detail attached to a foreign, incomplete, stopped, invalid or
cleanup-uncertain check. An invocation retains only bounded accepted
records; no arbitrary result caches, worker spill-as-evidence, second
comparison engine or generic query exporter. Stop and cleanup propagate
through the existing control/ledger. Detail acquisition must not consume
the same run budget twice or manufacture a successful primary outcome
after a failed fused native statement.

Key safety: authoritative existing count; only executed FAIL and available
budget can trigger a second bounded typed read of the existing failure
relation in the same lease and snapshot. Duplicate groups exclude null
tuples; null detail counts rows; missing/extra count distinct identities.
Keep occurrence count and identity ordering; limit only examples. No
count-window variant and no re-open or post-seal read. Record exact count
only where owner-proven and allowed in CSV.

Row count/scalar SUM: private typed already validated count/value/diff;
capture after primary validation without new native work. Preserve exact
numeric domain, signed difference and actual null distinction.

Grouped SUM: select evidence-capable typed plan before final statement,
only when requested and admissible. Use a single evaluation of the
classified relation, existing ordered type/domain guards and full
nine-field summary; bounded signed extrema and category candidates derive
from the same evaluated values. Preserve invalid-before-presence/null
precedence and Core comparison of exact magnitude or
Decimal(str(abs(native_float_difference))). The signed numeric partitions
and source-only/target-only/null-mismatch partitions are disjoint.
At most N+1 per partition suffices to prove presence of more than N
failing units for bounded examples when all needed fields are available;
never claim exact total from a capped partition. The primary summary is
always authoritative. Validate one and only one summary, exact typed
columns/tag/shape, finite numeric values, category/side/presence consistency,
key ordinals and omission flags, candidate envelope/limit and summary
agreement, including empty input and invalid groups. No SQL string surgery,
native DOUBLE tolerance conversion or independent floating reaggregation.
Materialized work may be heavier than the summary alone. If safe native
proof/admission is unavailable before execution, run the existing summary
and report evidence unavailable. If a native execution/stop failure
invalidates comparison, preserve ERROR/stop semantics; do not retry.
No silent narrowing of comparison support. A supported comparison need
not imply every key type can be safely encoded.

Compute native retrieval bound from remaining private row/transport budget
and maximum permitted shape width, including grouped candidate multiplier,
summary and control flags; if even one useful record cannot be represented,
skip acquisition safely. Use type-specific projection and width suppression
before transport. Do not cast identity or numeric types for convenience.
VARCHAR width uses native byte proof; finite exact numerics and supported
boolean/text domains use verified lossless conversion, not arbitrary str.
Unsupported/wide fields carry explicit omission, not NULL; native null is
distinct. Define per-cell maximum and encoded record accounting independent
of rows. Keep full record atomic under serialized bytes; if byte/row
budget exhausted, do not write partial CSV rows or claim completeness.
Revalidate private shape and actual encoded byte counts at Core boundary.
Count actual native execute/fetch attempts through existing ledger and
native controls; unknown scan/memory/disk/transfer facts remain unknown.
No arbitrary physical cap or safety guarantee from managed memory or LIMIT.

## Publication contract

The [focused M9.2 prework](milestone-9-2-prework.md#p3-design-refinement-and-revised-six-platform-feasibility-conclusion)
refines the exact writer/status/diagnostic, owner-attested report metadata,
root conflict, receipt and revised permission design. Its detailed candidate
remains subject to P4/P5 review and explicit implementation approval.

Existing v1 fields and meanings are defined by ADR 0028. Version 2 retains
every v1 top-level key and check-record key; its exact deltas are below.
No other compiled artifact version changes. Strict closed candidate shape,
canonical identities, positive plan ordinals, null vs known zero and owner
diagnostic validation remain mandatory. No direct serialization of private
payloads. Consumers distinguish unsupported versions, and v1 readers must
not silently interpret v2. The versioned reader contract is documented
before release; no duplicate compatibility output.

| Location | Version 2 type / meaning |
| --- | --- |
| artifact_version | integer 2 |
| artifact_refs (run and check) | typed reference list; run includes self and written same-invocation evidence; check includes only its own written failure CSV; sink_refs stays empty |
| evidence (run) | object with report_policy, failure_details_policy (disabled/optional/required), report_status, report_ref (typed ref or null), detail_status_counts (counts of per-check statuses or null when check records untrusted); data_classes (canonical enabled classes), limits (resolved numeric export policy or null when disabled) |
| evidence (check) | object with status, coverage, exported_records (int/null), omissions (canonical reason list), reason_code (allowlisted code/null), artifact_ref (typed ref/null) |
| command (run) | final exit_category and exit_code, safe publication diagnostics separate from primary invocation diagnostics |
| publication | existing local required written snapshot meaning; self artifact type/path preserved, evidence status is in evidence/command |

Typed reference exact keys: artifact_type (run_results, html_report,
failure_details), artifact_version (2 for run_results, 1 for HTML/CSV),
root (target or report), path (validated relative generated path),
invocation_id (same canonical run ID), check_ref (positive ordinal for
failure CSV; null otherwise). Root and relative path, not absolute
configured paths or URLs, are serialized. Run refs order self, report if
written, then detail refs by validated plan order. No duplicate reference,
missing target, mismatched check/run/version or non-written ref. Per-check
artifact_refs and evidence.artifact_ref must agree exactly; run references
must match all actual committed refs and none else. A report cannot claim
JSON committed before it occurs. Publication failure means no authoritative
new JSON ref, with safe CLI diagnostics and owned cleanup.

Writer/detail status: disabled, skipped, unavailable, written, failed.
Disabled means intentionally off; skipped means not needed or ineligible,
with safe reason. Unavailable means requested applicable evidence could
not be safely obtained. Failed means configured write failed. Written
requires a committed verified artifact. Optional unavailable/failed
produces warning; required unavailable/failed produces runtime command
error except higher precedence config/validation errors. Skipped because
comparison did not fail is not itself a writer failure; interrupted/
untrusted comparison preserves primary error, no invented evidence.
Coverage complete/truncated/unknown/not_applicable; complete refers to
failure-unit coverage, not field availability or data scope; omissions
(policy, width, unsupported, budget, unknown) are a separate closed list.
If no committed records, exported_records null (or known zero only when
owner-proven); do not expose native failure totals or numeric values in
JSON/HTML. When projected scope is untrusted, suppress record refs and
detail counts; no foreign evidence. Final command category computed once
from primary and evidence outcomes before snapshot staging. Successful
snapshot includes primary and command outcomes; if required snapshot
commit itself fails, terminal overrides according to existing precedence
and no new snapshot is falsely reported. Optional writer failures never
invent a pass or change primary reconciliation. Terminal-only produces
the truthful final terminal summary with no new durable files.

Exclusive invocation-owned directories under existing configured roots,
canonical run ID and check ordinal. Same verified root shares ownership;
distinct/overlapping roots require identity/collision proof. No adopting
existing namespace, arbitrary overwrite, global lock or foreign cleanup.
Validate actual destination and namespace/entry identity, exclusively
stage bounded authorized content in the destination and verify identity,
then commit files; final JSON commit is the sole authoritative pointer.
Under the approved revised ADR 0029 contract, M9.2 persistent artifacts
use ordinary deployment-managed creation permissions (effective umask,
ACL inheritance, filesystem rules); no forced owner-only access, permission
mode setting, deployment detection, ACL copying, process-global umask
change or permission management. Internal scratch protections are unchanged.
Publication stages must contain only already authorized output; they may
be readable under the destination's policy before commit and after abrupt
exit. They are not committed references. Do not create private output
stages and assume rename will restore destination permission inheritance.
Keep a single publication authority, use standard exclusive same-directory
staging and preserve all path, ownership, collision, integrity and cleanup
checks. P3 must prove the exact mechanism and absence of unintended
permission changes, including run-result v2; v1 released behavior remains
unchanged. Document operator responsibility and the trusted cooperative
filesystem boundary; no guarantee of confidentiality or hostile concurrent
writer isolation. If evidence publication succeeds then JSON fails,
clean only invocation-owned verified unpublished entries when safe;
otherwise report cleanup uncertainty. Abrupt exit may leave unreferenced
owned files; never present them as current. Prior opted-in immutable
bundles are retained for manual cleanup. No historical index/retention
service or snapshot durability guarantee. Safe relative HTML links
generated only from verified default sibling roots or same-root equivalent
without leaking configured path segments; otherwise show root-relative
locator. Do not link fixed current JSON as invocation-specific history.

## Responsibility and implementation map

| Slice | Owner and allowed dependency | Forbidden / refactor trigger | Planned test module |
| --- | --- | --- | --- |
| A1 | config/private evidence policy; strict parsing at project boundary, shared typed policy/limits | no per-writer policy duplication, no parser bypass; extract pure policy helper if repeated | tests/config/test_evidence_policy.py |
| A2 | check-engine row count/key/aggregate owners, existing typed plans and private bound runner | no writer imports, raw result dump, parallel compare path, changed predicates/tolerance; share existing failure relation/typed classifications | tests/check_engine/test_evidence_semantics.py |
| A3 | DuckDB renderer and private bound transport; typed lease and verified native control | no arbitrary SQL/fetchall, post-close reads, unbounded conversion, new generic adapter API; separate bounded detail reader from summary transport | tests/adapters/test_duckdb_evidence_acquisition.py |
| A4 | existing bound runner/lifecycle/service, immutable bounded private handoff and safe diagnostics | no writer side effects, raw exception payload, altered stop/cleanup/status; separate private records from public CheckResult | tests/services/test_evidence_acquisition.py |
| B1 | service config wiring and artifact destination preflight | no filesystem decisions in engine/formatters, no unsafe default output, no public incomplete config | tests/services/test_evidence_policy_integration.py |
| B2 | format-specific CSV and HTML pure renderers over validated private/public views | no native/query dependencies, raw HTML/URL interpolation, duplicate comparison/policy, UI framework; shared escaping/reference contracts | tests/evidence/test_failure_csv.py, tests/evidence/test_html_report.py |
| B3 | artifact owner for owned batch paths, identity, destination-managed output creation and staging; service projection for v2 refs and validation | no writer-owned status calculation or generic file deletion, no duplicate publication path | tests/artifacts/test_evidence_publication.py, tests/services/test_evidence_projection.py |
| B4 | existing run finalizer, service, CLI terminal reporting | no retroactive stop mutation, hidden exit or separate aggregate truth, no partial feature merge | tests/services/test_run_evidence.py, tests/cli/test_main.py |

The A1-A4 rows retain the original planning context; actual M9.1 test
anchors and acceptance are in [M9.1 acceptance](milestone-9-1-prework.md#implementation-conformance-and-acceptance).
B1-B4 planned exact B01-B22 and RH mappings in the focused M9.2 prework
supersede earlier proposed node names. These are implementation targets,
not existing new tests or validation.
Use actual existing collaborators and small shared helpers; source path
names may be refined without changing ownership. Apply full cumulative
review-fix at every slice. Capture ledger records and routing are assigned
before final design exit, rechecked against actual changed paths at each
implementation phase. Do not create a parallel test registry.

## Required acceptance dimensions and planned exact tests

| Family | Cases and expected outcomes | Planned test node |
| --- | --- | --- |
| Policy / Q2-Q5,Q9,Q10 / Gate 3F2,5A,6 | absent/empty/local/terminal; report-only/detail-only/both, disabled/optional/required, class allowlist and explicit restriction; malformed, duplicate, unknown, null/bool/overflow settings; no extra reads/side effects before validation | tests/config/test_evidence_policy.py::test_policy_validation_and_defaults; tests/services/test_evidence_policy_integration.py::test_public_evidence_policy_and_preflight |
| T1/T2/T5/T7/T8 / A2-A3 | same-type exact native metadata, unknown/unsupported, mismatched type, collation and Unicode, no implicit casts, nested/temporal/binary unsupported encoding leaves comparison capability; actual binding and domain guard, invalid lease/shape blocks transport | tests/adapters/test_duckdb_evidence_acquisition.py::test_typed_evidence_admission_and_unsupported_export |
| T3/T4/T9 / A2-A3 | exact width/decimal scale/high magnitude, finite float and signed zero, tolerance boundary, null vs absent, nonfinite/overflow/invalid result before FAIL, exact summary authoritative, no second aggregation | tests/check_engine/test_evidence_semantics.py::test_scalar_and_grouped_evidence_preserve_numeric_truth; tests/adapters/test_duckdb_evidence_acquisition.py::test_grouped_single_evaluation_and_tolerance |
| T6 / A2 | six key families, composite/null rows, duplicates group not occurrences, missing/extra distinct, prerequisites, empty and malformed result; positional key order | tests/check_engine/test_evidence_semantics.py::test_key_failure_unit_and_prerequisite_semantics |
| R1/R4/R7 / A3-A4 | row cap below/at/above, byte cap header/record/escaping exact boundary, width/cell/multi-key shape, candidate multiplier and per-run exhaustion, disabled no additional calls, actual vs estimated/unknown facts | tests/adapters/test_duckdb_evidence_acquisition.py::test_native_candidate_rows_and_width_are_bounded; tests/services/test_evidence_acquisition.py::test_cumulative_private_budget_and_no_extra_disabled_calls |
| R2/R3/R5 / A3 | known/unknown host facts, constrained/capable native controls, verified/unverified settings and identity, no new admission cap, scope and read-only proof, unsafe required scope denied, optional unavailable degrades only before unsafe work | tests/adapters/test_duckdb_evidence_acquisition.py::test_evidence_respects_owned_admission_and_controls |
| R6 / A4 | cancellation before/during acquisition, deadline, native return/release uncertainty, cleanup faults, no unsafe retries/late evidence; primary comparison/stop precedence | tests/services/test_evidence_acquisition.py::test_stop_cleanup_and_private_handoff |
| R8/R9/T9 / A4/B4 | owner facts, no invented count or scope, actionable safe warning/required error; no raw diagnostic/SQL/path/value, no implied full result or hidden optimization | tests/services/test_evidence_acquisition.py::test_unavailable_evidence_preserves_primary_outcome_and_privacy; tests/cli/test_main.py::test_run_evidence_exit_and_terminal_contract |
| R10/T10 / A3/B4 | supported four pins and platform matrix, synthetic independent truth for all nine families, scale/skew/width under representative resource envelopes, malformed/negative and unsupported cases; captured existing regressions | tests/adapters/test_duckdb_evidence_acquisition.py::test_pinned_native_evidence_conformance |
| Gate 5E / B3 | missing roots, same/different/overlapping roots, safe path and redirects, symlink/hardlink/reparse/case collision, exclusive file creation, ordinary destination permissions and no ACL/umask mutation, group/shared and restrictive root cases, existing private scratch regression preservation, injected faults before/during/after file and JSON commit, concurrent runs and abrupt exit, owned cleanup/uncertain residue | tests/artifacts/test_evidence_publication.py::test_owned_publication_faults_and_cleanup; B14-B18 in focused prework |
| Gate 5/5E / B3 (compiled Gate 1 preserved) | version 2 closed schema, preserved v1 meanings, malformed types/unknown keys/foreign refs, duplicate/reordered/missing refs, publication and final command precedence, untrusted result suppression | tests/services/test_evidence_projection.py::test_v2_closed_schema_and_owner_truth; test_evidence_status_and_reason_truth_table |
| Gate 3F2/6 / B2 | RH01-RH11, typed CSV round trip all supported domains, formula/Unicode/control/quote canaries, class-by-class privacy, HTML structure/links/usability and fixture | report contract RH nodes; tests/evidence/test_failure_csv.py::test_failure_detail_encoding_and_policy |
| End-to-end / B4 | all check outcomes plus no checks/early invalid input, no new artifacts default aside from v2 result, report-only/details-only/both, optional/required writer faults, terminal-only leaves prior snapshot, future sink-only refusal, matching invocation and exit | tests/services/test_run_evidence.py::test_real_native_evidence_preserves_comparison; test_command_precedence_and_publication_diagnostics; tests/cli/test_main.py::test_run_evidence_exit_and_terminal_contract |

T2-T5 widening/conversion/normalization not implemented; existing supported
comparison and current metadata/identity are preserved, evidence-specific
lossless encoding only. T1/T5 unsupported export types are explicitly
omitted, not comparison restrictions. M9.5 retains every existing T1-T10
retrofit and grouped collation correction. All R1-R10 apply to new native
acquisition, bounded transport, write/cleanup and projection; prior R/P/B
regressions retained. No new repo; later selectors, sink conformance,
advanced output and state are not implemented. Existing artifact and
diagnostic carryover are mandatory; adapter, parser, CLI and check-engine
surface matches must be re-evaluated against actual changes.

### Workflow acceptance

Given no evidence settings, run retains original compare path, no extra
evidence queries, required JSON only. Given requested bounded failure
details, trusted failures obtain policy-authorized examples within the
actual verified comparison; blocked, invalid or stopped checks do not
invent evidence. Given cumulative cap exhausted, compare remaining checks
normally and mark evidence limited/unavailable with reason. Given native
detail cannot be safely admitted, preserve comparison and requiredness
policy without retry. Given independent writer fault, retain primary outcome
and finalize exact command category. Given overlapping/abrupt invocations,
only verified matching refs are authoritative, never delete other runs.
Given a malicious or wide value, emit only approved typed bounded evidence
and safe report, no unauthorized cross-surface disclosure. Given explicitly
terminal-only, write no current durable artifacts and preserve prior files.

## Exit

Before starting each implementation sub-milestone, use its focused
prework, exact limits and type/transport proof, gates, capture ledgers,
source ownership, acceptance and reference contract. Record the required
maintainer authorization; accepted report and Q1-Q11 remain authoritative
as amended by the explicitly approved persistent-output permission decision. M9.1 passes private
acquisition/policy and all existing comparison regressions without new
files or schema behavior. M9.2 passes actual config, v2, CSV/report
publication, CLI and full native/standard matrix with exact revisions and
reference fixture review. Keep tests-first RED/GREEN for behavior and
cumulative review-fix, no partial public feature claim or release.

M9.1-specific scope, native transport and budget refinements, source ownership, required acceptance cases, capture dispositions and exit plan are in [M9.1 prework](milestone-9-1-prework.md). The focused prework records the completed representative feasibility and refined private acquisition design. Actual implementation proof remains required. M9.2 retains the approved public report, publication and v2 contract.

The private M9.1 prework defines bounded metadata/finite type handling and exact logical reservation accounting. Cumulative evidence consumption follows actual prerequisite-aware execution; references retain loaded-plan order. The evidence cap never changes primary execution scope, and unproven arbitrary-width grouped candidate transport leaves the original comparison available. These refinements do not reopen the accepted public report or evidence direction.
