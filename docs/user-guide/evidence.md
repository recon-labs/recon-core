# Evidence

## Overview

Evidence explains what Recon checked and what happened. The current local,
same-context DuckDB execution supports a structural JSON snapshot, an optional
offline HTML report and optional bounded CSV failure details for the nine
supported check families. Compiled SQL is inspectable compile output, not proof
that checks executed.

## Configure output

By default, `recon run` publishes only `run_results.json` (artifact version 2)
at the configured target path. To enable both evidence writers, add to
`recon_project.yml`:

```yaml
evidence:
  mode: local_artifacts
  report: optional
  failure-details: optional
  data-classes: [keys, counts, aggregates, differences]
  limits:
    rows-per-check: 100
    rows-per-run: 1000
    bytes-per-check: 1048576
    bytes-per-run: 8388608
    value-bytes: 4096
```

Each writer independently accepts `disabled` (default), `optional` or
`required`. The example shows the default classes and limits explicitly;
omitting them uses these defaults. Enabling failure details authorizes the
applicable supported classes by default. Narrow the list before exporting
sensitive data. Limits must be positive integers no greater than
9223372036854775807. Unknown keys, duplicate classes, invalid values, or
enabled detail export with an empty allowlist are rejected.

For terminal-only execution, set:

```yaml
evidence:
  mode: terminal_only
```

Both writers must be disabled in this mode. No result or evidence artifact is
written, and earlier artifacts are not removed.

## Output paths

With the default target and report roots:

```text
target/manifest.json
target/compiled_contracts/
target/compiled_checks/
target/compiled_sql/
target/run_results.json
target/evidence/<invocation-id>/check-<check-ref>.csv
reports/evidence/<invocation-id>/report.html
```

Manifest and compiled files come from parse/compile. Run results describe the
latest successfully published invocation, with safe structural status counts,
scope, invocation and command outcomes, diagnostics, categorical execution
facts and verified artifact references. JSON v2 preserves primary v1 facts
and adds evidence and command metadata; readers must dispatch by version.
No raw comparison values, failure rows, SQL, profile secrets, private paths or
external sink writes appear in JSON.

HTML provides the overview, attention list, contract/check details, verified
comparison scope, diagnostics and evidence navigation. It is self-contained and
offline, with no external scripts or resources. Open the actual report in a
browser. [Synthetic example](../examples/evidence-report/reports/evidence/run-6f3a8d1b2c4e4796a5d0f3b8e2c79164/report.html)
illustrates the design, not a live invocation.

CSV encoding version 1 contains only authorized bounded detail for executed
failing checks. A row-count or scalar SUM failure has a summary record;
null/duplicate/missing/extra key checks have the relevant key record units;
grouped SUM failures have group records. Data cells use reversible type tags
(e.g. `int:42`, `null:`, `omitted:policy`) rather than untagged spreadsheet
values. See the [writer contract](../implementation/evidence-writers.md) for
exact fields and encoding. No full source/target rows or unrelated columns.

## Reading results

A comparison outcome is separate from evidence publication. A failed check
remains failed even if a writer cannot publish. Optional evidence failure
warns; required evidence failure returns runtime exit 3 unless a validation
or configuration error already takes precedence. Disabled or inapplicable
details are not writer failures. The JSON distinguishes written, skipped,
disabled, unavailable and failed evidence, and separates record coverage from
omitted fields. Truncated examples are not full failure counts. Unknown counts
are not zero. No sampling or new execution mode is introduced.

The authoritative JSON is written after evidence; verify invocation IDs before
using older bundles. Earlier successful bundles are not automatically deleted.
Terminal-only preserves the earlier snapshot too. See
[artifact versions](../compatibility/artifact-versions.md) for reader migration.

## Protect and share evidence

CSV may contain sensitive source/target data. Published files and in-progress
stages follow ordinary permissions of the configured filesystem (including
applicable umask and inherited ACLs). Recon does not manage user/group access
or detect deployment security policy. Protect output directories before
enabling sensitive CSV and review contents before sharing. A successful write
does not prove that every reader is authorized. Treat unreferenced residue as
sensitive; inspect locally and do not remove unverified files. Internal
protected scratch is separate from authorized export staging.

Custom roots can use safe relative report links or explicit root-relative
locators when a link cannot be represented without private paths. Local
publication does not transfer data to another system.

## Future surfaces

Retained history indexes, automated retention, external result/evidence sinks,
result tables, state, sampled/selected execution, advanced masking, JSONL,
streaming and pagination remain future work. Evidence for a sampled or
probabilistic comparison must never imply exact full-data equivalence without
the corresponding execution proof.
