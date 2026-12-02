# Milestone 9 - Evidence preflight (draft)

Status: Initial investigation; not approved design, gate closure, implementation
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
