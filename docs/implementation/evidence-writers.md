# Evidence writers

Evidence explains the outcome of an actual reconciliation invocation.
The local writers publish only approved evidence from the sealed invocation.
Run-results JSON uses artifact version 2; HTML and typed CSV each use version 1.
See [ADR 0029](../decisions/adr-0029-local-evidence-and-reporting.md)
and the [local report contract](../planning/milestone-9-report-design.md).

## Outputs and privacy

Default: versioned local run-results JSON only. Enable an optional or
required HTML report and/or bounded failure details independently.
Terminal-only mode is explicit and produces no durable result or evidence
files. It does not remove earlier files. No external output is implied.
A simple detail opt-in authorizes relevant supported failure-unit classes;
an explicit narrower allowlist restricts keys, counts, aggregate values
and differences independently. Full source/target rows, unrelated columns,
private paths, relation names, SQL, credentials and raw exceptions are
never failure-detail fields. HTML, JSON, CLI and logs are structural,
regardless of CSV authorization. Data belongs to evidence, not state.

## Failure-detail records

Only trusted executed failing checks can supply mismatch evidence. A
blocked, skipped, not-executable, malformed, interrupted or untrustworthy
comparison does not have invented failure rows. The record unit depends
on the check, not the number of source rows scanned.

| Check family | Record unit | Permitted fields after policy |
| --- | --- | --- |
| Source/target null keys | One offending row's grain identity | Positional key components (including actual NULL) |
| Source/target duplicate keys | One non-null duplicate group | Positional keys, occurrence count |
| Missing/extra keys | One distinct missing/extra non-null identity | Positional keys |
| Row count difference | One comparison summary | Source count, target count, signed difference |
| Scalar SUM difference | One comparison summary | Source SUM, target SUM, signed difference |
| Grouped SUM difference | One failing group | Positional group keys, presence/null/tolerance category, source SUM, target SUM, signed difference |

Positional key columns follow the validated authored identity/group order.
A missing side is not a present NULL aggregate; explicit group category
preserves the distinction. Grouped invalid numeric evidence is an error,
not a failure example. Exact total failure units are included in permitted
CSV only when proven by the comparison owner; unknown grouped totals are
not inferred from the number of examples.

CSV encoding version 1 is UTF-8, comma-delimited, standard CSV quoting,
LF record terminators, fixed generated headers. Every emitted record begins
with invocation_id, check_ref, encoding_version, check_type,
total_failure_units (typed integer or explicit omission). The family
fields follow in the order shown above, key_1 through key_N, occurrences,
category, source, target and difference as applicable. Metadata values
are canonical invocation IDs, positive decimal ordinals, fixed version and
check type, not arbitrary authored text. The grouped failure category is
also fixed untagged metadata: source_only, target_only, null_mismatch or
outside_tolerance; valid is not a failure category. No file is published
with zero useful detail records. Sensitive CSV data cells are tagged,
reversible values:
text: followed by JSON string; int: followed by exact signed base-10
integer; decimal: followed by exact finite fixed-point decimal (scale
preserved); float: followed by a finite round-trip native float decimal
representation (signed zero preserved); bool:true or bool:false;
null:; omitted:policy, omitted:width, omitted:unsupported,
omitted:unknown. Additional native key types require a proven exact
encoding before export; comparison support is not removed. No lossy
truncation within a cell, guessed value, generic str/repr conversion,
non-finite numeric output or formula-leading untagged text. The tagged
encoding preserves meaning when decoded; CSV quoting alone does not
protect all spreadsheet consumers. Unsupported fields are explicitly
omitted. If no meaningful authorized detail can be produced, report
unavailable rather than creating misleading records.

Row limits are enforced before publication, independently of per-value,
per-check and per-invocation byte budgets. Account for escaping expansion
and headers in exact serialized UTF-8 bytes. Retained memory and native
transport have independent limits; cap returned rows and width before
transport, not after unbounded fetch. Cumulative evidence budgets follow the
existing prerequisite-aware execution order; published references follow
validated loaded-plan order.
Never claim full coverage from limited examples. Report record coverage
(complete, truncated, unknown, not applicable) and field omissions
separately. Comparison scope and loaded-record completeness remain
independent. No sampling or new execution mode is introduced.

## Local lifecycle and reference paths

Under configured target-path:
```text
run_results.json
evidence/<invocation-id>/check-<check-ref>.csv
```

Under configured report-path:
```text
evidence/<invocation-id>/report.html
```

Paths use only validated invocation IDs and ordinals. Create exclusive
invocation-owned entries; reject redirects, collisions and unsafe
identities. Recon never modifies earlier committed evidence bundles.
This is not an OS-enforced immutability guarantee against external actors.
Published local evidence artifacts use ordinary creation permissions of the configured
destination (including applicable umask/inherited ACLs), not a Recon-owned
permission policy. No permission setting or environment auto-detection.
Do not modify existing permissions, force owner-only modes, or loosen an
environment's restrictions. Internal scratch remains protected; an
output staging entry is authorized export content under destination
permissions and is not current evidence until its invocation commits.
The operator must protect the configured roots, including any in-progress
or unreferenced residue, before enabling sensitive details. A successful
write proves publication, not who may read the bytes. Use a trusted
cooperative filesystem and authorized external sharing; do not infer
remote access or upload from local success. Commit evidence
before the authoritative JSON reference. Distinct configured roots can
fail independently; do not imply a transaction across files. No external
sink, source database mutation, history index or automatic deletion of
other runs. Earlier evidence bundles are not current solely because they
exist; match the invocation ID. Users may remove old bundles locally when
not needed. Do not share sensitive files without review.

The report is the static offline presentation of the trusted outcome and
verified evidence, with clearly labelled limitations. Links use verified
relative paths when safe (including the known default target/report
siblings and a shared verified root). Custom or cross-volume roots that
cannot be represented without disclosing private paths use an explicit
root-relative locator instead. No authored URL, remote link or script.
Report generation does not assert later JSON publication success.

## Ownership

The execution owner acquires authorized evidence before sealing/releasing
the invocation. A shared typed safe projection supplies both the report and
the versioned result. Format writers serialize bounded approved records,
not native sessions, raw result objects or SQL. The publication owner
validates destinations, tracks confirmed writes and cleanup, and finalizes
the command without changing the sealed comparison. A required evidence
failure yields runtime error except existing higher-precedence validation
or configuration errors; optional failure warns. Disabled is not failure.
The terminal displays final command and publication outcome separately.

## Reference example

The [example report](../examples/evidence-report/reports/evidence/run-6f3a8d1b2c4e4796a5d0f3b8e2c79164/report.html)
and corresponding CSV files are a synthetic, non-production design fixture
using the default output roots. They establish the accepted visual and
structural reference, not proof of actual runtime output.

## Future surfaces

Advanced streaming/JSONL, pagination, external sinks, data masking and
normalization policies beyond the authorized fields, automated retention,
state, sampled/selected execution and richer report workflows require their
own compatibility and conformance design. Current evidence remains local
and bounded.
