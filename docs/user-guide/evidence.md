# Evidence

## Overview

Evidence is the output that explains what Recon checked and what happened.

Evidence should show:

- source and target,
- checks run,
- sampling scope,
- tolerances,
- null/normalization rules,
- schema ignores,
- CDC mode,
- check status, including `pass`, `fail`, `warn`, `error`, `skipped`,
  `blocked`, and `not_executable` outcomes,
- failure details where configured.

Current implementation writes manifest and compiled YAML artifacts, optional
compiled SQL for supported adapter-backed checks, and a versioned local
`run_results.json` after a public run. Failure details, reports, evidence rows,
retained history, result tables, external sinks, and state outputs are planned
but not implemented yet.

Compiled SQL is not proof that checks ran. It is compile output that can be
inspected before execution.

## Current Machine-Readable Artifacts

```text
target/manifest.json
target/run_results.json
```

The manifest is useful for automation, CI, orchestration, and future
integrations.

## Current Human-Readable Artifacts

```text
target/compiled_contracts/
target/compiled_checks/
target/compiled_sql/       # when recon compile --render-sql succeeds
```

Compiled artifacts explain what Recon will run. Compiled SQL is generated from
the rendered typed check plans; it is inspectable compile output, not evidence
that a check has executed.

## Run Results And Planned Evidence

The current run snapshot and future evidence generation use:

```text
target/run_results.json
target/failures/        # future
reports/                # future
```

The run-result snapshot explains the safe structural outcome of the latest
published invocation. Future reports and failure details will provide richer
evidence under separate privacy and retention policies.

`run_results.json` is the first versioned machine-readable run artifact and is
written at the configured target path. It contains allowlisted invocation,
scope, status, diagnostic, and categorical execution metadata; it excludes raw
comparison values, failure rows, relations, SQL, profiles, host paths, and sink
writes. Basic local evidence, reports, bounded failure details, retained history,
result/evidence sinks, result tables, and state remain future work.

## Local Artifacts, Sinks, And State

Recon keeps local artifacts, result/evidence sinks, and state separate:

- local artifacts are generated files under ignored paths such as `target/` and
  `reports/`,
- result/evidence sinks are configured destinations for outcome or evidence
  records after execution,
- state powers future runs, such as watermarks, previous failures, and
  persisted sample keys.

Future sink modes may allow terminal-only output, local artifacts, table sinks,
both local and table output, or disabled optional writers. Non-local sinks must
be explicitly configured. Recon must not infer that source, target, or a third
connection should receive result tables just because that connection exists.

Local HTML reports are optional evidence writers in future policy terms. A
table-backed evidence or result sink does not automatically mean a local HTML
report was written, and a local HTML report does not imply table-backed
persistence.

## Failure details

Future failure details may be written under:

```text
target/failures/
```

Failure details may include sensitive source/target data. Future run results,
reports, terminal output, logs, adapter runtime errors, and test snapshots may
also expose source/target values or private source/target context if privacy
defaults are not defined.

Before those surfaces are implemented, Recon must define when raw rows,
comparison keys, normalized values, aggregate values, row counts, relation
names, query text, and runtime error text are public, sensitive, or
policy-controlled. Use row limits, disabling failure export, and
masking/redaction when available.

Failure detail output should be bounded and optional by default. Large failure
detail export, JSONL, streaming, pagination, chunking, and external large-result
stores are future advanced evidence work.

Future probabilistic key-diff strategies, such as Bloom-filter-like summaries
or other set sketches, require careful evidence wording. Candidate missing or
extra records from probabilistic strategies must not be presented as exact
failure details unless exact confirmation is required and performed.
Serialized summaries and intermediate probe outputs are sensitive or
policy-controlled until a later strategy proves safer handling.

For the planned local evidence feature, published files (and in-progress
output stages) will follow the existing permissions of the configured
filesystem. Recon will not manage user/group access or detect a deployment's
security policy. Protect output directories before enabling sensitive CSV,
review contents before sharing, and manage access to any transferred files
in the destination system. Protected internal scratch and safe publication
are separate concerns. This is planned behavior, not a currently available
permission setting or a remote sink integration.

## Full versus sampled evidence

Reports must say whether a check ran on:

- full data,
- deterministic sample,
- incremental window,
- persisted random sample,
- previous failure set.

Sampled results should not be presented as full-data equivalence.

## Truncation

If failure rows exceed the configured limit, the report should say so clearly.

## Evidence principle

Evidence should make the comparison trustworthy by showing assumptions, scope, and generated behavior.
