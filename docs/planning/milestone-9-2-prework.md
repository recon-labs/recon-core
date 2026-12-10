# Milestone 9.2 - Public evidence and publication prework

Status: in progress; implementation not approved. Scope and owner audit
checkpoint, 2026-12-10. Baseline `6f3276ed2d66d079eb4e31f12975d53961e5e0f6`
contains accepted M9.1 private acquisition and the updated milestone process.
The tested M9.1 runtime is `ac50dae37e6cc1c2fcbecccd13d62fb2b20e3b62`
([19-job proof](https://github.com/recon-labs/recon-core/actions/runs/48497204450)).

## Scope and authority

Follow the existing M9.1/M9.2 split. M9.2 integrates public configuration,
bounded typed CSV, static offline HTML report, verified local publication,
run-result v2 and final CLI status. B1-B4 are implementation steps, not
independent public releases or further milestones. The accepted
[ADR 0029](../decisions/adr-0029-local-evidence-and-reporting.md),
[implementation contract](milestone-9-implementation-design.md),
[writer contract](../implementation/evidence-writers.md),
[report contract and RH01-RH11](milestone-9-report-design.md) and
[M9.1 acceptance](milestone-9-1-prework.md#implementation-conformance-and-acceptance)
govern. Q1-Q11 and H1-H12 remain accepted except the explicitly approved
persistent-output permission amendment described below.
The next milestone sequence remains M9.5 then M10.

Non-goals: new comparison semantics, type widening, source/target
scope expansion, new native query paths, full-row exports, external
sinks, history/automatic retention, selectors, sampling, state, advanced
formats, dashboard dependencies, change to accepted report design.
Existing supported comparison and local publication safety remain intact.

## Current owner audit and engineering findings

| Owner / current source | Intended change / boundary |
| --- | --- |
| `config/project_config.py`, `config/_evidence_policy.py` | Strict project-level version-1 mapping. Reuse the immutable parser and existing unique-key YAML loader; no second policy parser or public setting without end-to-end delivery. Safe config diagnostics before output invalidation/native work. |
| `project/context.py`, `project/paths.py`, `services/run.py` | Resolve policy once and use already resolved target/report roots. Preserve private execution-only test seam; public execute uses validated project policy, not test injection. Terminal-only skips all durable publication preparation; existing snapshot unchanged. |
| `services/_run_lifecycle.py`, `services/_evidence_handoff.py` | Seal policy and trusted destination facts independently of optional retained detail. Report-only, disabled detail, missing/untrusted acquisition and early failures cannot be inferred from absence of the private handoff. Preserve sealed comparison/stop/cleanup facts. |
| `evidence/_retention.py`, `evidence/_encoding.py` | Reuse exact canonical header, field and row encoding. The retained record has check ordinal, type, detail and encoded byte count, but no explicit key count; prove validated column shape at the existing retention owner and carry it privately if needed. Never infer authoritative key arity from untrusted row values or invent a second serializer. Recheck exact byte count and complete record budget; no header-only CSV. |
| `services/_run_result_projection.py` | Existing closed v1 shape and owner-fact validation are the baseline. Factor shared structural projection for report/JSON/terminal, not three aggregators. Extend v2 references/command/evidence fields and exact truth validation against the accepted delta; preserve v1 field meanings, not duplicate v1 output. |
| `artifacts/_paths.py`, `artifacts/run_result_writer.py` | Existing no-redirect, single-link, case-collision, identity, staging and atomic replacement primitives. Extend only for verified invocation-owned evidence; no adoption, arbitrary overwrite or global cleanup. Keep authoritative JSON commit last. |
| `adapters/_resource_scratch.py`, `adapters/_windows_scratch_security.py`, `adapters/_darwin_scratch_security.py` | Private native scratch protections remain unchanged. Do not import scratch ACL enforcement into the persistent writer; reuse only appropriate identity/path primitives if needed, without adapter coupling. Verify actual identity and exclusive creation; persistent output permissions follow the deployment. |
| `services/_run_publication.py`, `services/results.py`, `cli/main.py` | One finalizer owns comparison versus publication/command outcomes. Current status counts are populated only when JSON is prepared; terminal-only needs truthful structural counts independent of file writes. Preserve existing config/validation precedence, never backfill HTML with a future JSON or final command claim. |

The current v1 writer establishes safe reserved-path identity and atomic
JSON replace. Its temporary-file creation mode must not inadvertently
become the v2 persistent-output permission policy. Preserve released v1
behavior, private scratch protections and existing filesystem integrity
checks; do not reuse recursive scratch cleanup for persistent bundles.
Successful replace proves publication, not confidentiality.
No source change has been made in this prework checkpoint.

## Decisions carried forward

- Default local v2 JSON only. Report and failure detail independently
  disabled/optional/required. Explicit terminal-only mode writes nothing
  and leaves earlier output unchanged. Invalid modes/classes/limits fail
  as configuration errors. No default opt-in, per-contract/CLI/env override.
- Use existing exact policy: 100 records/check, 1000/invocation,
  4096 raw bytes/value, 1048576 bytes/check, 8388608 bytes/invocation.
  Logical transport and encoded retention remain independent ledgers.
  These are evidence limits, not comparison limits or physical guarantees.
- CSV encoding v1, approved HTML format v1 and v2 run-results only.
  Config and other artifact versions remain unchanged. No raw values
  outside explicitly authorized CSV classes; HTML is structural.
- Use canonical invocation/ordinal filenames under configured roots,
  exclusive invocation bundle ownership, actual written receipts and
  safe relative references or root-relative text. JSON commits last;
  never promise a multi-file transaction. Preserve previous bundles.
- Optional unavailable/failed output warns; required unavailable/failed
  output is runtime error except existing config/validation precedence.
  Skipped/ineligible checks are not invented evidence failures.
  Neither writer changes the authoritative comparison.
- Preserve H1-H12, static reference report and RH01-RH11. Actual
  generated HTML must match approved hierarchy and semantic structure,
  with browser review at exit, no new runtime browser dependency.

## Mandatory adaptive external research

Research status: in progress for the focused M9.2 preflight. P2 verified
prior native/encoding research relevance and began adaptive discovery;
see the P2 checkpoint below. The whole-scope research pass is not yet complete. P1 remains a completed scope/owner audit, not
research completion. Discover relevant external solutions without a fixed
platform list or predefined topic restriction; investigate useful features,
engineering patterns, limitations and risks across the actual M9.2 scope,
including settled decisions and overlooked opportunities. Verify prior
research relevance and freshness; keep source-specific evidence and
borrow/adapt/avoid/defer/reject reasoning in the existing private record.
Report actual research progress in every subsequent preflight response.
No material change to Q1-Q11 or the approved report design without renewed
approval. Missing required research blocks the final approval checkpoint.

## Focused prework sequence

Each step requires source/contract consistency and review-fix before
advancing. Planned tests are targets, not executed proof.

| Step | Objective / expected evidence | Stop condition |
| --- | --- | --- |
| P1 (complete) | Pin M9.1 baseline, accepted decisions, B1-B4 owner seams, existing gate and test authorities; record specific remaining design work. | Unclear scope or conflicting authority. |
| P2 (earlier private-output feasibility complete; revised permission proof pending) | Begin adaptive external discovery across the whole M9.2 scope; inspect prior M8.3/M9 filesystem, identity, ordering and ownership/cleanup feasibility. Preserve historical observations, not the superseded permission policy. Revised destination-managed permission proof, exact root overlap and identity/operation failure cases continue in P3. | Revised publication semantics and required integrity not proven across supported platforms before design lock. |
| P3 | Apply and verify the approved destination-managed permission revision below; lock precise v2 field/value/null/enum/diagnostic table, status/requiredness truth table, projection authority, CSV shape and byte agreement, report bound/metadata accounting and safe link algorithm. Reconcile with M9.1 preservation and accepted report fixture; continue adaptive research of relevant features, usability, formats, architecture and safety, including settled areas and new findings. | Contradiction, unbounded output or unproven privacy/provenance. |
| P4 | Expand B1-B4 and RH01-RH11 into exact positive/negative/native/fault tests, BDD, responsibility map, all 79 capture record/506 reference dispositions and R/T/P/S gates; map actual paths, documentation, compatibility and exit proof. | Orphaned requirement, gate or capture disposition. |
| P5 | Cumulative preflight review-fix; verify required adaptive research is complete and all material findings have dispositions; reconcile docs and companion. Deliver mandatory concise final preflight report, including cumulative research results, actual decisions, questions/blockers and readiness; request explicit maintainer implementation approval only when ready. | Missing decision, proof, report or approval. |

## Initial acceptance and resource routing

| Slice | Required acceptance and ownership |
| --- | --- |
| B1 | Strict configuration parser integration, invalid/duplicate/null/bool/out-of-range inputs, default/empty/terminal/report-only/detail-only/both, no output invalidation before invalid config; preserve no-query default and private evidence handoff. Planned `tests/services/test_evidence_policy_integration.py` plus config owner tests. |
| B2 | Canonical CSV round-trip, policy/width/unsupported/unknown omissions, exact row/byte/header boundaries, all nine families, no formula-leading cells or arbitrary object conversion. HTML RH01-RH08/RH10-RH11, shared truthful structural projection, no script/external resources, actual approved fixture, safe text/links, bounded rendering. Planned `tests/evidence/test_failure_csv.py`, `tests/evidence/test_html_report.py`. |
| B3 | Verified root identities, exclusive directories/files with destination-managed permissions, same/distinct/overlapping/cross-volume roots, redirects/link/case collision, actual destination permission behavior, unchanged private scratch protections and identity proof, staged writes and ownership-only cleanup, foreign/duplicate refs, wrong invocation, malformed v2 candidate, atomic JSON-last, old bundle preservation. Planned `tests/artifacts/test_evidence_publication.py`, `tests/services/test_evidence_projection.py`. |
| B4 | Real RunService/CLI config-to-acquisition-to-output, all statuses and early/empty/unknown scopes, disabled/terminal-only zero new writes, optional/required failures, JSON commit failure, truthful terminal counts and exit category, no post-seal native work; full standard/native matrix and actual browser review. Planned `tests/services/test_run_evidence.py`, `tests/cli/test_run_evidence.py`. |

Apply R1/R4/R7 to bounded output, independent budgets and cumulative
accounting; R2/R3/R5 to preserved native admission plus actual filesystem
availability and verified scope, without new native policy; R6 to
interruption and cleanup; R8/R9 to safe proven facts and no invented
optimization claims; R10 to native/platform and bounded failure proof.
P1-P6 require actual protected-platform behavior and truthful unsupported
conditions. T1-T8 preserve existing domains, typed exact encoding,
identity and placement; T9 distinguishes comparison and writer outcomes;
T10 requires round-trip, independent truth and full conformance.
S1-S8 remain assigned to M10.8/M13.5/M18/M29; no execution expansion.
Gate 1 versioned output, 3F2/6 privacy and diagnostic conformance,
5/5A command and lifecycle, 5E artifact safety, 4L/4P/4Q/8C as assigned,
selector readiness and existing carryover remain mandatory. This is
initial routing, not a completed row-by-row orphan or capture audit.

## Initial P1 readiness checkpoint (historical)

Prior representative filesystem/encoding feasibility
[46863503350](https://github.com/recon-labs/recon-core/actions/runs/46863503350)
was recorded as six successful jobs; it is historical synthetic evidence,
not proof of the exact M9.2 persistent writer. M9.1 final validation does
not prove M9.2. P2 must inspect the actual prior coverage and close remaining
feasibility gaps. A concrete bounded HTML rendering rule and exact v2
receipt/status schema require P3. No new maintainer product decision has
been identified at P1; engineering questions remain open. External
research is in progress under the updated protocol. Do not treat
this as zero open questions or approval readiness.

Split Decision: Already Split / Follow Existing Split.
Anti-pattern check: candidate owner boundaries identified; remaining
filesystem sharing, projection and lifecycle design require review.
Review-fix: P1 source/contract audit checkpoint; cumulative preflight
review and required proof outstanding. No implementation or test changes,
no implementation approval, no merge or release.

## P2 adaptive research and persistent publication feasibility checkpoint

Historical evidence for the earlier owner-only output candidate. Its policy
and related positive/refusal criteria are superseded by the approved
2026-12-10 revision below. Integrity and primitive observations remain
valid within their tested scope; not proof of revised permission behavior.

2026-12-10. Research status: in-progress. Prior M9 native floating-point
evaluation and CSV safety research was rechecked for current relevance.
Initial adaptive discovery also examined artifact version/identity patterns,
detail disclosure and sampling controls, offline report design/accessibility,
portable local file primitives, native permission semantics and multi-file
commit tradeoffs. The resulting Recon decisions below are independent
judgments; source-specific evidence and limitations are retained privately.

- Retain versioned invocation-correlated artifacts, configured roots and
  one shared trustworthy structural outcome. Do not serialize raw command
  arguments, environment, SQL, relation names or arbitrary adapter payloads.
  Preserve planned/blocked/not-executable/unknown records, not only
  executed checks. P3 must verify exact v2 field and receipt validation.
- Retain default-deny, class-scoped failure records and independent
  record/byte/width caps; no full-row debug export, uncapped retrieval,
  secondary detail query or broad cloud/history feature. Keep exact
  M9.1 acquisition and reversible encoding, including unknown/omitted
  distinctions. No universal spreadsheet-security promise.
- Retain self-contained structural HTML and approved reference, actual
  safe relative link checks, semantic headings/table headers, keyboard
  access and non-color-only statuses. Do not introduce external assets,
  script, dashboard or template dependency. P3/P4 retain RH01-RH11,
  bounded rendering and actual browser review.
- Reuse established exclusive creation, identity checks and single-file
  replacement rather than introduce a multi-file journal/transaction.
  The authoritative JSON is last, not a promise of atomic multi-file
  commit or power-loss durability. The persistent writer owns only its
  verified files and directories; do not adopt prior invocation entries.

### Candidate publication protocol (not final approved design)

1. Validate configuration before invalidation; terminal-only performs
   no new durable preparation. Preserve the existing required JSON
   target lifecycle, and independently validate only enabled evidence
   destinations. Classify optional/required writer failure without
   changing sealed comparison; exact timing/status table belongs to P3.
2. Inspect configured root components without silently following
   redirects. Establish real root/evidence-parent identity and safe
   reserved names; compare actual identity before sharing a bundle.
   Same-root shares one invocation namespace. Distinct/nested roots
   may be supported when actual reserved paths and identities do not
   conflict. Reject conflicts, alternate-case names, unsafe redirects
   and unverified identity; do not create a configured root within
   an invocation-owned reserved path. Exact root/path conflict and
   safe link algorithm, including distinct volumes, remain to verify.
3. Exclusively create the canonical invocation directory rather than
   adopt an existing one or rename onto another invocation. On POSIX
   verify owner/mode and on macOS also actual inherited ACL; strip
   grants only on the new empty directory and reverify. On Windows
   use existing protected native DACL creation, verify actual owner,
   grants and object identity. Existing private scratch primitives
   are candidates for a narrowly shared neutral filesystem owner,
   not an import from evidence into adapters or use of scratch cleanup.
   The current Windows base verifier qualifies the selected directory,
   not an independently proven hostile path sandbox. Recheck required
   ancestor/identity assumptions and actual platform effects.
4. Create an exclusive private stage in the owned bundle, verify
   owner/access protection and actual handle/path identity before
   writing even one sensitive byte. Write only bounded approved
   content, verify again while open, close, reverify identity and
   absent reserved destination, rename within the owned namespace and
   verify final file privacy/identity. No overwrite of an observed
   foreign entry, no claim that stat plus rename is an atomic
   compare-and-swap against malicious same-user races. No generic
   external file operation or permission weakening.
5. Keep explicit per-invocation receipts. Publish permitted CSVs,
   then HTML based on verified detail receipts, then validated JSON.
   If final JSON fails, remove only verified unpublished owned files
   and empty owned directories; no recursive cleanup or foreign
   entry deletion. If any identity/access proof is lost, retain
   uncertain residue and safely report. A concurrent invocation's
   snapshot and previous immutable evidence must not be removed by
   the failed invocation. An abrupt exit may leave unreferenced
   residue. No automatic sweep or claim of crash durability.

### Feasibility evidence and outstanding proof

Historical probe 46863503350 at
`ea9009fd6d927107f52c68546773db358ff516a4`: all six job conclusions
verified; exact workflow source reviewed. Windows 2022 191 assertions,
macOS 15 195, Linux 1.4.5 193 verified in logs (counts include native
SQL/format assertions). Historical probe wrote synthetic content before
checking file protection, renamed an owned scratch directory, and
checked abrupt exit; it does not establish the new pre-write and
persistent cleanup contract.

New isolated feasibility
[48503141275](https://github.com/recon-labs/recon-core/actions/runs/48503141275)
at `39b4de2353df68d9440a6a3ad5e80377fcc94e25`, baseline
`bac1888133f8356c66e10556186f718eaa2eee85`, one temporary workflow only.
Four log-verified green lanes: Linux 22.04/Python 3.11.18 and Linux
rolling/Python 3.13.18 each 307 assertions, macOS 26.7.2 arm64/Python
3.12.10 and Windows 2025 build 26100/Python 3.12.10 each 308 assertions.
They verify pre/post-write private file access, inherited ACL handling
where applicable, exclusive canonical directory, same/distinct/nested
roots, final JSON last, previous bundle preservation, identity-replacement
refusal, case/hardlink refusal, known-entry-only cleanup and subprocess
abrupt exit. Windows 2022 build 20348/Python 3.11.9 failed at
existing parent ACL qualification before candidate creation. The root
cause of the specific ACL refusal is not yet proven; no weakening of the
guard. macOS 15 was in progress at the second-run dispatch.

Corrected/expanded isolated probe
[48503409065](https://github.com/recon-labs/recon-core/actions/runs/48503409065)
at `86dad75c879ec61993864efb0c584a09c2c2778d` preserves the original
workspace directory case and inspects synthetic parent permissions if
refused, separately uses the system-temp positive fixture on Windows
consistent with maintained scratch tests, adds actual broad parent
mutation-grant refusal, concurrent invocations and JSON serialization
failure cleanup. Result pending at this checkpoint. No native permission
code was changed. Exact candidate proof across the selected platform
lanes, root conflict/redirect/identity cases, safe path linkage and
bounded report/receipt schema remain outstanding. Production conformance
and the full existing 19-job standard/native matrix remain mandatory
at implementation exit. The temporary workflow is isolated from the
feature branch and main; cleanup must be verified after evidence review.

P2 is in progress, not ready for P3 exit or implementation approval.
No new maintainer decision needed at this checkpoint. Cumulative
external research remains in progress; P3 continues review of exact
config/CSV/HTML/v2 user-facing design, resource limits and any new
findings. Existing Q1-Q11 and H1-H12 remain unchanged. No runtime
source, test, report fixture or public contract implementation changed.


### P2 representative feasibility conclusion

The first new run finished five of six green; macOS 15.8.2 arm64,
Python 3.11.9, image 20261130.0572.1 passed 308 assertions (job
149002213436). The initial Windows 2022 failure remains an observed
refusal, not a passing positive case.

Expanded run [48503409065](https://github.com/recon-labs/recon-core/actions/runs/48503409065)
at `86dad75c879ec61993864efb0c584a09c2c2778d`: six of six jobs
successful, actual log outputs inspected:

| Platform / Python | Job | Assertions |
| --- | --- | ---: |
| Linux 22.04 / 3.11.18 | 149003125227 | 357 |
| Linux rolling (Ubuntu 26 image) / 3.13.18 | 149003125235 | 357 |
| macOS 15.8.2 arm64 / 3.11.9 | 149003124838 | 358 |
| macOS 26.7.2 arm64 / 3.12.10 | 149003125376 | 358 |
| Windows 2022 build 20348 / 3.11.9 | 149003125251 | 363 |
| Windows 2025 build 26100 / 3.12.10 | 149003125246 | 374 |

Total 2167 overlapping assertions, not distinct acceptance cases.
On Windows 2022 the original workspace-root refusal reproduced before
creation; the synthetic directory ACL included inherited ordinary-user
file-creation/write-data permission not in the existing ancestor allowlist.
This explains the reproduced refusal; the initial failure's exact ACL
was not captured. Windows 2025 workspace passed. Both Windows lanes
passed the separate system-temp positive fixture and actual parent
delete-child-grant refusal. Never treat unsafe-root refusal as a failure
of supported OS compatibility. No automatic fallback to system temp
in production and no changing existing user/root ACLs; advise the
user to select a verified configured output root when needed. Do not
change existing v1 target preflight or native comparison support.
If a less restrictive safe permission qualification is proposed,
require explicit scoped evidence and review, not a blanket allowlist
expansion. The synthetic test changed only its own fixture permissions.

All six expanded lanes passed pre/post-write actual file privacy,
exclusive ownership, same/distinct/nested roots, existing JSON commit
last, retention, replacement refusal, case/hardlink safety, owned
entry cleanup, abrupt exit, concurrent pointer integrity and actual
serialization-fault cleanup. Existing M8.3 final exact native/standard
validation covers reserved snapshot redirects, actual Windows junction,
symlink, observed parent replacement and concurrent result ordering;
carry those cases forward, do not claim the new probe executed them.
Candidate evidence-root overlap/alias and reserved namespace-conflict
logic, cross-volume locator safety and complete ancestor/receipt
revalidation must be specified in P3, mapped to B3/RH05/RH09 and
actual platform tests in P4. No universal hostile filesystem race,
power-loss guarantee, universal path permission guarantee or production
implementation proof. Concurrency probe shows a matching successful
pointer, not atomic multi-file commit or combined concurrent-failure
cleanup proof. Those remain actual implementation acceptance cases.

Temporary audit ref cleanup `5c7416415c5ad183cbc97e5fb6e2189d8d7c4997`
restores exact baseline tree
`928b72034fc4584858e141151090b2c78acc41d1`; recursive untruncated
comparison confirmed only the temporary workflow differed, and restored
ref/tree verified. No production CI, source, tests or fixture changed.

P2 representative feasibility checkpoint complete; this supersedes
the earlier pending run status. Research remains in progress, no new
maintainer product question identified. Proceed to P3 detailed
configuration, CSV, report and v2/reference/requiredness design with
the stated remaining cases, then P4 and P5. Not implementation-ready.
Split Decision: Follow Existing Split. Anti-pattern check: reviewed
candidate lifecycle preserves one outcome and one commit authority,
explicit ownership and no recursive cleanup or hidden permission
fallback. Review-fix: one feasibility correction/expansion, final
six selected lanes green; cumulative design review remains P5.


## P2 targeted reopening: deployment portability and evidence access

Historical reassessment, superseded in its owner-only recommendation by
the approved revision below. Keep the evidence and alternatives, not the
rejected policy.

2026-12-10. Maintainer requested investigation of legitimate production
orchestration, container, shared-volume and cloud-storage workflows and
whether the proposed private filesystem policy introduces needless
restrictions. This reopens the specific permission qualification design,
not M9.1 comparison, the accepted data-class policy, report design or
general publication integrity. No revised material policy or runtime
implementation is approved by the request to investigate. P2 representative
primitive proof remains valid for its tested scope. P3 must explicitly
close the reopened qualification and deployment boundary before approval.

### Recommended simple boundary (candidate for final preflight approval)

Distinguish private creation from authorized distribution. The local writer
must protect newly created sensitive evidence at creation/publication,
verify path and owned entry identity, preserve prior output and commit
the authoritative result last. The approved contract does not require
Recon to permanently prohibit the owner or an authorized deployment
operator from sharing completed artifacts. Access after external transfer
is controlled by the receiving system, not the original file mode.
No universal confidentiality or ownership claim across users, hosts,
containers, administrators, mounts or remote systems.

Keep one local publication contract for M9.2. Do not implement a separate
permission subsystem for each deployment, automatic sharing, cloud SDK,
identity mapping, platform detector, public chmod/ACL/umask override,
or an unrestricted security-bypass mode. The existing private-directory
and file protection is the safe default; operators may deliberately copy
or transfer committed, authorized artifacts to a destination with their
own access controls. Do not change existing shared/root ACLs, recursively
alter permissions, or redirect output to a different root.

| Workflow | Candidate supported boundary / limitation |
| --- | --- |
| Local CLI or scheduled single-identity task | Same effective filesystem identity can read generated evidence; no separate Recon credentials. |
| Distributed task runner, ephemeral worker, container | Generate and export in the task that owns the local output, before its workspace disappears. A separate worker or UID is not guaranteed direct access. Transfer only selected verified current invocation references, even on a comparison failure; do not assume a nonzero exit means no snapshot or upload a stale prior invocation. |
| Intentionally shared volume with a common effective identity, or read-only group access on parent | Do not refuse merely because a directory is shared or a path is mounted. Require the actual private-child protection and safe namespace/identity guarantees. A shared effective UID is one trust identity, not tenant isolation. Read-only/traversal grants on ancestors need not be owner-only. Actual mounted filesystems need independently verified capabilities; this is not a support certification. |
| Different identities need shared output | Explicit operator-controlled handoff/copy to an appropriately restricted destination after publication, not a weakened writer. No built-in direct multi-identity shared-write mode at M9.2. Do not claim private source permissions travel with the copy. |
| Remote object storage, artifact services, database sinks | Separate destination security, identity, transport, reference and commit semantics; no local path assumption, direct URI support, automatic upload or compatibility claim. A mounted object store that cannot provide required local operations is not made supported by a permission flag. |

A separate deployment-managed/group-readable writer mode is a possible
future capability, not a requirement established for this release. It
would require a defined authorized readership, actual access proof,
diagnostic and schema policy, and negative mutation/redirect tests on
supported backends. An unrestricted inherited-permissions/umask-only
mode is rejected: it cannot prove sensitive-output protection and does
not solve path replacement. Do not add a global skip-security option or
treat all group/shared access as malicious. This recommendation retains
accepted Q1-Q11 and the private output requirement, without making it a
permanent cross-system permission policy.

### Concrete findings and design implications

A new isolated Linux feasibility experiment (kernel 6.18.64, Python
3.13.5, temporary directories, two distinct unprivileged numeric UIDs
and a common group, no system account changes) passed 13 assertions:
a group-readable setgid parent produced a new directory with mode 02700
when 0700 was requested; normalizing only the new empty owned directory
to 0700 worked. A 0600 file was readable to its creator and inaccessible
to the other UID. An explicitly authorized group-readable copy was
readable to the second UID without changing the original. A non-sticky
group-writable parent allowed the other UID to rename a private child;
a sticky parent under the trusted owner in this fixture refused the
rename. This is representative Linux evidence, not proof of ACL,
remote filesystem, container, orchestrator or cloud service conformance.

The existing exact private scratch mode check would reject the inherited
setgid bit before normalization. For persistent evidence, investigate
normalizing only newly created empty owned directories and verifying
actual mode/identity/ACL before any sensitive content. Do not change
existing scratch behavior or qualification without separate evidence
and regression review. On Windows, the previous synthetic workspace
refusal included broad file-creation rights: distinguish safe
creation/list/traversal from delete/rename/security and reparse-control
rights; do not broaden the allowlist without actual proof. Retain
P2 refusal for unverified cases and provide safe recovery advice.
Qualification must not impose unsupported restrictions merely from
OS labels, path spelling, mount type, or the existence of read grants;
but do not infer safe namespace control from an owner-only child.
Actual root/evidence-parent and full ancestor replacement assumptions
must be specified in P3 and exercised in B3. No permission change to a
pre-existing directory, no process-global umask change, no per-row
permission checks or additional database work.

External distribution is outside Recon's local commit authority.
Consumers must match the invocation and referenced committed files,
preserve the relative layout or resolve root-relative locators explicitly,
and establish their own authorized destination access/retention. Do not
represent a local JSON receipt as proof that a remote upload succeeded.
Document this distinction and safe handoff, including unsuccessful
comparison outcomes, at M9.2 implementation exit. Keep direct external
sinks/remote receipt, credentials, destination access, idempotency,
partial transfer and retention design under existing M25.5 (result
tables), M31 (advanced evidence and external stores), and M32 (external
integrations) owners as applicable; no new milestone, promised service
support or scope expansion.

### Research and remaining proof

Adaptive research is in progress. Investigated deployment execution
identity and task handoff, container volume permissions, remote object
authorization and filesystem semantics, artifact transfer, explicit
file modes, and sensitive-artifact practices. Source-specific facts,
judgments and alternatives are in the private companion record. These
findings support a single capability-based local writer and an explicit
distribution boundary, rather than a universal permission manager.

P3 must settle exact parent/ancestor/owned-entry qualification and safe
permission normalization, diagnostic/optional-required behavior, root
conflicts, final receipts and user-facing handoff guidance. P4 must
map actual read-only shared parent/setgid, different-identity access,
permission/identity loss, dangerous mutation grants, unavailable
metadata/ACL/native operation, abrupt/concurrent failure and unchanged
disabled/terminal-only cases into the existing B3/RH05/RH09, Gate 5E/6,
R6/R8 and P1-P6 proof. Actual cross-platform positive and negative
qualification proof is required; no live orchestration or cloud
deployment was executed in this preflight experiment. If direct shared
publication becomes necessary, report its options and implications
to the maintainer before approval instead of silently implementing it.

Split Decision: Follow Existing Split. Anti-pattern check: clear within
candidate separation of local creation and distribution; no new
dependency or permission manager. Review-fix: targeted design
reassessment and synthetic Linux test complete; exact qualification
and cumulative design review remain pending. No implementation code,
tests, ADR or public feature changes in this checkpoint.

## Approved persistent-output permission policy amendment - 2026-12-10

The maintainer explicitly approved the simpler permission-agnostic approach:
protect internal temporary/scratch storage; let final M9.2 published
artifacts follow the deployment's existing filesystem permissions; sensitive
details remain explicit opt-in; filesystem integrity always enforced.
This supersedes the prior owner-only persistent-output requirement and
the prior recommendation to retain that requirement with external copying.
No new permission configuration or deployment detection. ADR 0029,
the evidence writer contract, umbrella implementation design and research
prework now reflect this amendment. All other Q1-Q11, H1-H12, RH01-RH11,
M9.1 semantics and earlier protected scratch requirements remain intact.
Approval is for the product direction, not implementation authorization.

Recon's responsibility is to authorize and bound content, publish only
verified invocation-owned files, never adopt/overwrite foreign entries,
preserve prior bundles and commit truthful JSON last. The operator chooses
and protects configured roots, including output staging/residue, and
controls authorized access and transfer. No claim that a file is
confidential because it was successfully published, or that output access
is confined to the executing user. No per-platform access-policy engine,
encryption manager, permissions switch, chmod/chown/ACL rewriting,
ACL copying or process umask modification. Preserve ordinary restrictive
settings as well as legitimate shared settings. Permission denied,
unavailable operations, redirects, identity loss, case/hardlink collisions
and unsafe cleanup remain actual failures with existing requiredness and
safe diagnostics. Do not weaken the cooperative filesystem integrity
contract or claim safety against hostile concurrent writers.

Important technical distinction for P3: internal scratch is not intended
for export and stays private. A same-directory staging entry containing
only already authorized, bounded output is part of output publication;
the deployment's permissions apply from creation, and its bytes may
be visible before the authoritative JSON commit. Staging is not a
commit or a secrecy boundary. An internal temporary file with private
mode cannot simply be renamed and assumed to inherit the final path's
permissions. Investigate exclusive ordinary output creation in the
verified destination, flush/close/identity checks, and same-directory
rename/replace; use existing finalization ownership, no redundant full
artifact copy, ACL manager or cross-volume fallback. Exact stage and
v2 JSON changes still need conformance proof and final preflight approval.
Current released v1 writer behavior stays unchanged.

Initial representative local experiment on Linux 6.18.64 x86_64,
Python 3.13.5, temporary synthetic fixture (supervisor UID 0;
no real data, no Core source or test changes) passed 12 assertions.
Ordinary mkdir and exclusive open(0666) under umask 027 produced 0750
directory and 0640 stage/final file, same inode and bytes after rename.
A private mkstemp file remained 0600 after rename. Under 077, ordinary
creation yielded 0700/0600 without widening. Existing-file exclusive
creation refused and retained content. Umask changes were confined to
the isolated experiment process and restored. These are primitive
observations, not actual independent-user, ACL, cross-platform or
product conformance proof. The earlier 6/6 private-output probes do not
prove the revised permission behavior.

Remaining P3 proof: actual Linux/macOS/Windows normal and restrictive
destination creation behavior, group-readable/setgid and inherited ACL
fixtures where supported, unchanged pre-existing directory permissions
and environment policy, expected failures, identity and receipt truth,
no shared-root/cross-volume fallback, no additional export when disabled.
Map all variants in P4 to B3/B4, RH05/RH09, Gate 5E/6, relevant R/P
families and carryover capture records; preserve existing scratch tests
and final 19-job matrix. User-facing docs must explain that enabling CSV
allows sensitive contents into the destination and that the operator
controls access including uncommitted residue and external copies.
Direct external stores/integrations remain future work.

Adaptive research in progress: earlier deployment research and newly
checked conventional output vs internal temporary-file behavior support
the revised boundary; source details in companion. Permanent
security/permission-management scope approval rule applies at all
preflight steps: stop for explicit maintainer confirmation before
locking any new decision that expands Recon into security or permission
management; report the check even when no such question is outstanding.
This specific revision is approved; the remaining routine implementation
design/proof is not a new security policy. Stop if an unresolved material
security-management decision arises. No source/test/CI implementation or
release approval follows from this amendment.


## P3 focused checkpoint: configuration, CSV and revised publication primitives

2026-12-10. P3 in progress. Reviewed actual current configuration loader,
unique-key YAML implementation, private evidence policy and retention
encoder, invocation/handoff, v1 projection/finalizer, resolved paths,
reserved snapshot writer, and H1-H12/RH01-RH11. M9.1 acceptance link
verified. The approved permission amendment remains authoritative.
No implementation or implementation test changes.

### Configuration and CSV design refinement

- Use the existing project config version 1 loader and unique-key safe
  YAML loader. It flattens mappings and rejects repeated keys before the
  private evidence parser runs, including nested/merged duplicates.
  Integrate only the existing five evidence fields (mode, report,
  failure-details, data-classes, limits); absent evidence calls the
  existing absent/default parser path, explicit null is invalid.
  Reuse the typed immutable policy and safe parser errors through existing
  invalid-project-config diagnostics; do not interpolate authored invalid
  values or change the project schema version. Reject unknown fields
  including permissions, sink and environment overrides. Preserve the
  default constructor compatibility of ProjectConfig; a private keyword
  field with immutable default is the candidate. Existing default limits,
  canonical class order, terminal-only validation and all positive-integer
  constraints remain exactly M9.1.
- Resolve the public policy once from trusted config before reserved
  snapshot invalidation or native execution; keep the private test seam
  separate. Seal policy/destination facts even when there is no private
  handoff (report only, disabled details, early failure, untrusted
  collaborators). Terminal-only skips durable publication preparation,
  not the ordinary reads/validation/comparison. Preserve the existing
  required JSON preflight error and prior-snapshot lifecycle; only
  enabled optional writers inspect their destinations. A writer fault
  must not change the sealed reconciliation. Exact timing and status
  precedence across all early failures remains to close in the P3
  outcome table.
- The existing retained record has check ordinal, check type, typed
  detail, encoded bytes and retention reason but no validated key arity.
  Preserve the authoritative arity from the existing handoff's
  _key_count(check) alongside nonempty retained records, not from a raw
  row or an adapter/renderer re-query. Invalid/unavailable empty records
  do not require a CSV header or invented arity. Reuse retention's
  _header, _unit_fields, field validation and _encode_csv_row via one
  pure shared row-encoding seam; no second serializer, independent
  policy projection or cached full encoded duplicate. Canonical
  metadata is invocation_id, check_ref, encoding_version, check_type,
  total_failure_units followed by the existing family fields and
  positional key columns. Preserve exact ASCII tags including escaped
  Unicode JSON strings, signed zero, integer/decimal width proofs, LF,
  UTF-8 and the existing CSV quoting calculation. Preserve actual
  null/omitted distinctions and all authorized-class rules.
- Render only nonempty, confirmed same-invocation retained records
  in trusted ordinal order. Recheck exact record shape, arity,
  cumulative row/byte budget and actual serialized bytes against
  the retained ledger; no writer re-truncation, header-only file,
  re-aggregation or additional data query. Stream complete rows to
  the owned output stage, count actual bytes, and issue no committed
  receipt on mismatch, partial write or invalid record. Any stage
  contains only already policy-authorized output. A failed file
  must not be referenced; owned cleanup follows the publication
  contract. Preserve M9.1 pure encoding and acquisition regressions.
  The final exact status/coverage/omission mapping belongs to the
  next P3 outcome design.

### Revised ordinary output candidate and proof checkpoint

The current v1 writer uses private NamedTemporaryFile creation,
validates the reserved directory and regular single-link stage identity,
then replaces the reserved JSON. Its v1 semantics remain historical
baseline. For the approved v2 output policy use ordinary exclusive
creation within the already verified destination: ordinary mkdir
(0777 requested, subject to the deployment), exclusive os.open with
O_CREAT|O_EXCL|O_WRONLY plus binary mode where required (0666
requested, subject to OS permission inheritance and umask). This is
normal file creation, not explicit chmod/chown or permission assignment
to existing objects. Verify actual stage path/handle identity and
namespace, emit bounded authorized content, flush/close, recheck
identity and reserved name, then same-directory commit. JSON remains
the last authoritative snapshot; existing v1 reserved-path preflight
is reused. A successful replace uses the new file's ordinary creation
permissions; does not preserve an arbitrary old leaf's manually set ACL.
Configure protection on the destination directory if that is required.
No ACL copying, environment detection, global umask change, protected
scratch coupling or cross-volume fallback. Output stages are not
private internal scratch, and may be readable before commit under the
deployment policy. No hostile concurrent filesystem sandbox claim.

Isolated validation-only workflow on branch
`audit/m9-2-managed-output-20261210`, exact product baseline
`cd89fe5ad987b46d2c9562a0aa6f27ac547ddc51`, workflow commit
`f34437416972fb44f05f1b37d51001ee960e843a`,
[run 48513338587](https://github.com/recon-labs/recon-core/actions/runs/48513338587).
At this checkpoint four of six selected jobs completed successfully
with actual logs inspected:

| Platform / Python | Job | Assertions |
| --- | --- | ---: |
| Linux 22.04 / 3.11.18 | 149036935881 | 148 |
| Linux rolling (Ubuntu 26) / 3.13.18 | 149036935526 | 148 |
| Windows 2022 / 3.11.9 | 149036935532 | 143 |
| Windows 2025 / 3.12.10 | 149036935618 | 143 |
| macOS 15 / 3.11 | 149036935627 | pending |
| macOS 26 / 3.12 | 149036935091 | pending |

582 overlapping assertions in the completed lanes. Linux ordinary
umask 027 and 077 yielded 0750/0640 and 0700/0600 respectively.
Setgid directory and group inheritance agreed with ordinary control
creation (observed child directory 02755); no pre-existing parent
permission mutation. Both Windows lanes verified normal, restrictive
and inherited shared ACL equality against ordinary control files,
including actual Everyone read/execute inheritance in the shared
fixture and owner-only file verification in the restrictive fixture.
Every completed lane checked identity before/after stage/commit,
ordinary CSV/HTML/JSON output permissions, JSON replacement, prior
bundle preservation, exclusive existing-file refusal, alternate-case
and hardlink refusal, and unchanged parent permissions. These are
synthetic candidate checks, not actual M9.2 writers or independent
cross-identity access tests. macOS jobs queued at observation;
do not claim platform completion or clean up the audit workflow
until the results are reviewed. Earlier 6/6 owner-only probe does
not substitute for this revised policy. Native scratch regression
coverage and full final platform matrix remain mandatory.

### Remaining P3 design

The current _project_run_scope already owns verified structural scope,
counts and check records, but the finalizer computes counts only after
preparing the JSON. Factor that existing owner into one shared view for
terminal/HTML/JSON, with exact existing v1 semantic validation preserved;
do not create a second aggregator or use a prepared snapshot as a receipt.
Terminal-only receives the same structural truth without a file write.
V2 additions, exact status/null/requiredness and publication diagnostic
table, final receipt revalidation and ref/path conflict algorithm,
bounded HTML metadata/rendering rule and actual representative native
permission results remain P3 work. H6 now states operator-protected
destination CSV instead of the superseded owner-only implication;
no report fixture, hierarchy or semantic change. P4/P5 remain pending.

Adaptive research: in progress. Checked ordinary exclusive file
creation, platform inheritance, existing protected temporary creation,
standard CSV quoting/newline semantics and semantic accessible HTML
tables. Keep established standard library primitives and existing
canonical encoder; avoid custom permission management, another
serializer or a presentation framework. Detailed sources and decisions
are in the existing private record. No new security/permission-management
decision awaiting maintainer confirmation; the approved boundary
was explicitly applied. Split Decision: Follow Existing Split.
Anti-pattern check: no duplicate parser, serializer, outcome aggregator,
scratch dependency or permission manager proposed; receipt/HTML design
review pending. Review-fix: source/contract audit and H6 wording
correction; macOS evidence and cumulative P3/P5 design review pending.
Not implementation-ready. No product source, test, fixture or
permanent workflow changes.
