# Evidence

## Purpose

This document defines evidence in Recon.

Evidence is a first-class output. Recon should not only return pass/fail; it should show what was checked, how it was checked, what assumptions were used, and what differed.

Evidence, run results, result sinks, and state are related but separate:

- local generated artifacts are files under ignored paths such as `target/`,
  `reports/`, and `state/`,
- result and evidence sinks are configured destinations that receive outcome or
  evidence records after execution,
- state powers future runs and is not evidence by default,
- execution placement does not decide sink placement.

The check engine owns in-memory comparison results, not artifact publication.
The public run service publishes structural JSON version 2 at the configured
target path and independently optional or required offline HTML and bounded
typed CSV evidence. The default is JSON only; explicit terminal-only mode
writes no result or evidence artifacts. External sinks and production result
tables remain future work.

## Evidence types

### Terminal summary

Concise CLI output.

### Manifest

Machine-oriented parsed project graph:

```text
target/manifest.json
```

The manifest supports tooling, selectors, docs, compile, run, and CI workflows.

### Compiled contracts

Human-readable resolved contracts:

```text
target/compiled_contracts/customer_revenue.yml
```

### Compiled checks

Human-readable execution plan:

```text
target/compiled_checks/customer_revenue.yml
```

These should show check-pack expansion, metric expansion, columns used, sampling used, tolerances used, schema ignores, CDC mode, and delete behavior.

They should also show declared comparison identity, declared CDC identity, check requirements, generated safety checks, prerequisites, and blocking policy.

### Compiled SQL

Generated SQL should be available for debugging:

```text
target/compiled_sql/
```

### JSON run result

Machine-readable run outcome:

```text
target/run_results.json
```

The current closed artifact version 2 preserves primary version 1 facts and
adds command outcome, evidence status, coverage and verified local references.
It never embeds raw comparison values or failure rows. Version 1 is historical;
readers dispatch by version. See [artifact versions](../compatibility/artifact-versions.md).

### Failure details

Optional bounded failure-unit records at the configured target path:

```text
target/evidence/<invocation-id>/check-<check-ref>.csv
```

CSV encoding version 1 supports summary records for row count and scalar SUM,
key records for null/duplicate/missing/extra keys, and failing-group records
for grouped SUM. Only trusted executed failures and explicitly authorized
applicable data classes are eligible. Typed values, explicit omissions,
record coverage and independent row/byte/width limits preserve meaning without
exporting full source/target rows or unrelated columns. No useful records
means no detail file. See the [writer contract](../implementation/evidence-writers.md)
for exact fields and encoding.

Future tolerance, null and normalization evidence must show the resolved
policy when applicable and authorized. Never imply relative or timestamp
tolerance or string normalization unless the compiled and executed check
actually used it. When `nulls.treat_as_null` converts a sentinel string,
future evidence should explain the rule when policy permits. Row limits and
truncation markers apply before detail or sink publication. Future probabilistic
evidence must distinguish exact, approximate, probabilistic, truncated,
inconclusive and confirmation-required outcomes; suspected differences cannot
become exact failure units without required exact confirmation.

### HTML report

Optional human-readable report at the configured report path:

```text
reports/evidence/<invocation-id>/report.html
```

Report version 1 is offline and structural: overview, attention list,
contract/check details, scope, diagnostics and verified evidence navigation.
It does not embed sensitive comparison values or CSV records. Blocked and
unexecuted checks remain distinct from actual comparison failures. Preserve
prerequisite blockers and explicit comparison identity. Future report extensions
must describe applicable sampling, tolerance, null/normalization, schema and
CDC policies only when actually implemented and executed; distinguish
`grain.keys` from `cdc.keys`.

### Result tables

Production teams may later persist result and evidence records in tables such
as `recon_runs`, `recon_check_results`, and evidence/failure-link tables.
Production result tables are result stores, not state backends by default.

Table-backed result/evidence sinks may target the source connection, target
connection, or a third configured connection only when the destination is
explicitly configured and the adapter declares compatible write/sink
capabilities. Recon must not infer a sink destination from available adapters.

Local HTML reports and local run-result artifacts are separate writers from
table sinks. Local-artifacts and terminal-only modes and independently disabled optional
writers are implemented. Future table-sink modes must be separately explicit
and visible in run metadata.

### Sample keys

When sampling is used, selected keys should be persisted where needed.

Persisted sample keys are state, not evidence by default. Evidence may
reference the persisted key set when policy allows it, but the state object
powers future runs and has separate retention and privacy requirements.

## Evidence levels

Current output is structural JSON, with independently configurable HTML and
failure-detail CSV writers. General summary/detailed/debug levels are future
concepts, not current configuration values.

## Full versus sampled evidence

When a check uses an implemented sampling or window mode, reports must clearly
state whether it ran on full data, deterministic sample, incremental window,
random persisted sample, or previous failure set.

Sampled evidence should never imply full-data equivalence.

CDC evidence must also state when delete propagation is not validated, when CDC keys differ from comparison keys, and which window or ordering assumptions were used.

## Sensitive data

Failure details, run results, reports, terminal output, logs, adapter runtime
errors, and test snapshots can contain sensitive source/target values or private
source/target context.

Before check execution, runner/results, or evidence/reporting surfaces expose
source/target data, Recon must define privacy defaults for raw rows, comparison
keys, normalized values, aggregate values, row counts, relation names, query
text, and runtime error text. Those values should be emitted only when the
policy classifies them as public or explicitly allows controlled export.

Current CSV supports bounded export, explicit data-class authorization and
omission. General masking, hash-only export and sensitive-column policies
remain future design work.

Serialized probabilistic summaries, Bloom filters, set sketches, and
intermediate probe outputs are sensitive or policy-controlled until a later
strategy proves safer handling. They can reveal information about source or
target key sets even when they do not contain raw rows.

Published evidence must not be confused with private execution scratch.
The approved local evidence contract uses the configured destination's
ordinary filesystem permissions for published local output, with no
Recon-managed access policy. Before enabling sensitive failure details,
operators must protect the output destination and subsequent copies.
Authorization to export a data class is not a guarantee that every reader
of a destination is authorized. Existing protected internal storage,
safe path and ownership checks, and bounded, explicit export remain required.
See [ADR 0029](../decisions/adr-0029-local-evidence-and-reporting.md).

## Failure row limits

If failure rows exceed configured limits, evidence should clearly say results were truncated.

Large failure-detail export, JSONL, streaming, pagination, chunking, external
large-result stores, and moving large failure rows from an execution engine to a
sink belong to advanced evidence/result-store work unless a future split
explicitly changes that boundary.

## Exit codes

Recon should return non-zero when error-severity checks fail.

Warnings may be configurable.

## Sequencing recommendation

Current compile behavior produces manifest, compiled checks/contracts, and
compiled SQL where supported. The first check-engine boundary should introduce
in-memory check results only.

Local run results, reports and bounded failure details are implemented under
the separate run-service publication boundary.

Later state work should add local state and persisted sample visibility. Later
result-store work should add production result table writing after state, result
table schemas, sink modes, and adapter write conformance are locked.

## Design principle

Evidence is part of the product, not a log side effect. Evidence should make assumptions, scope, and generated behavior visible.
