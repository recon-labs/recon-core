# ADR 0029: Local evidence and reporting

## Status

Accepted product direction and report contract. M9.1 representative native
resource and transport feasibility and its detailed acceptance map are
recorded in [M9.1 prework](../planning/milestone-9-1-prework.md).
Actual implementation conformance and scoped authorization remain required;
M9.2 has its own focused prework. Current released behavior is unchanged
until the corresponding implementation is validated. The persistent-output
permission policy was revised on 2026-12-10 with explicit approval; the
revised contract below supersedes the earlier owner-only publication
requirement without changing the private internal scratch contract.

## Context

A reconciliation outcome should explain why a comparison failed without
exporting unrelated data or changing the comparison itself. Reports should
be useful offline, optional, and safe to share only after reviewing their
contents. Machine-readable results and human-readable evidence have distinct
responsibilities.

## Decision

Recon retains the existing required local run-results snapshot by default.
HTML and failure-detail CSV are disabled by default. Explicitly enabling
failure detail permits supported failure-unit fields, with optional
granular restriction of keys, counts, aggregate values and differences.
No full source/target rows, unrelated columns, relation names, SQL,
credentials, rendered profiles, or raw exceptions are exported. Authorization
of CSV values does not authorize their inclusion in HTML, JSON, terminal
or logs. A structural HTML report can be enabled independently.

Writer policy is disabled, optional or required. Optional unavailable/failed
evidence produces safe actionable warnings; required unavailable/failed
evidence produces a runtime-error command outcome subject to existing
validation/configuration precedence. The sealed reconciliation outcome
remains independent. Authorized truncation and explicit field omissions
within the agreed contract do not by themselves change check status.
A native execution failure before trustworthy comparison is a native error,
not a writer warning; no hidden retry or fallback.

Explicit terminal-only mode produces no new durable run-result or evidence
files and does not invalidate previously written local artifacts. The
terminal states that no current local snapshot was written. Local output
and comparison placement are independent. External/table sinks remain
unsupported and must not be inferred or silently treated as local mode.

Failure details derive from the actual admitted comparison context, not a
writer-side query. The full comparison remains authoritative. The existing
key count and typed scalar comparison are retained. Bounded key examples
may use an additional verified read of the same failure relation in the
same transaction, after a failing comparison; no count-window optimization.
Scalar/row-count detail uses the already validated facts. Grouped evidence
must use the same evaluated group classifications and numeric differences
as its authoritative summary, including native floating-point semantics.
Do not independently re-aggregate and call the results evidence for an
earlier floating comparison. Preserve existing type guards, prerequisites,
null and duplicate semantics, resource controls, stop and cleanup.
A detail request that cannot be safely admitted leaves the original
comparison available and reports evidence unavailable; no unapproved
capability reduction or new data-admission limit.

Each invocation retains a bounded set of typed private records. Row limits,
transport width and bytes, retained records, encoded bytes, cumulative
storage and native workload are independent controls. A limit on returned
examples is not a limit on scanned data, intermediate native work or
physical memory. Actual unknowns remain unknown. Limits and supported
encodings are specified in the [implementation contract](../implementation/evidence-writers.md);
the calibrated defaults and bounded private transport contract are in
[M9.1 prework](../planning/milestone-9-1-prework.md). Actual native
transport and lifecycle conformance remain implementation requirements.

Local output roots are the configured target-path and report-path.
Failure CSV files use target-path/evidence/<invocation-id>/check-<ordinal>.csv.
HTML uses report-path/evidence/<invocation-id>/report.html. Use the existing
canonical run ID format and validated check ordinals. Do not form filenames
from raw authored check names. Create exclusive invocation-owned directories
and files, verify path and actual object identity, and write only bounded
validated content. Published M9.2 artifacts use the deployment's ordinary
filesystem creation permissions, including inherited ACLs and umask where
applicable. Recon does not impose owner-only access, rewrite ACLs, change
ownership or process umask, detect deployment security policy, or expose a
permission-mode setting. The operator must configure an appropriately
protected output directory before enabling sensitive CSV export and control
subsequent sharing. No guarantee of confidentiality from output permissions
or of isolation from authorized or privileged external actors. Internal
temporary/scratch storage remains protected under its existing contract;
publication stages containing only authorized output are part of the
configured destination, not a private scratch or a committed reference.
Preserve the existing cooperative filesystem integrity boundary; refuse
unverified paths, redirects, collisions and unsafe object identity, without
admitting an external file or disabling existing guards. The authoritative run-results JSON references committed
same-invocation files only and is published last. No claim of multi-file
atomicity or power-loss durability. On failures clean only verified owned
entries; unknown residue is not current evidence. Earlier opted-in bundles
remain available until the user removes them. No automatic history store,
retention service, or cross-invocation sweeping.

The closed run-results reference and writer-outcome contract changes to
version 2. Existing execution meanings and primary outcome remain stable.
Final command and evidence-write outcomes are separate from primary
comparison. HTML report format 1 and typed CSV encoding 1 have independent
version semantics. Existing compiled/manifest versions remain unchanged.

The [local evidence report contract](../planning/milestone-9-report-design.md)
defines presentation, semantic consistency, accessibility, safe links,
security and the reference fixture. The report is static, self-contained,
offline, responsive and uses native HTML details/navigation. No scripts,
external assets, dashboard framework or private project-process wording.
The report describes the sealed comparison and already verified evidence,
not a future JSON write or final command result.

## Ownership and compatibility

Acquisition and policy validation precede durable publication. Check
semantics remain with the engine; the adapter owns native query mechanics;
the service owns invocation and final status; writers own encoding,
verified paths and publication. Neither reports nor writers rerun checks.
The acquisition phase does not publish new files or silently accept public
evidence settings without delivering their contract; the publication phase
exposes the complete feature. Existing compatibility, privacy, resource,
type and scope obligations remain applicable.

Material changes to information hierarchy, evidence semantics, data classes,
format/versions, defaults, lifecycle, permissions or supported behavior
require a justified design decision, explicit approval and updated
compatibility, acceptance, regression capture and conformance tests.
Necessary local corrections and same-scope refactors preserve the contract
and proof. The approved reference is not a license to regenerate expected
outputs merely to make a changed implementation pass.

## Non-goals

No new check families, type widening, selector/sampling execution,
external stores, result tables, state, advanced export formats, global
locks, raw full-row export, dashboard infrastructure, or deployment permission
management. Direct external storage access/authorization remains a future
separate contract. No release or
implementation-completion claim follows from this decision.
