# Milestone 9.2 - Public evidence and publication prework

Status: preflight, adaptive external research and detailed design review
complete; implementation approved, B1 entry. Final cumulative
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
| P2 (representative feasibility complete, revised policy validated in P3) | Begin adaptive external discovery across the whole M9.2 scope; inspect prior M8.3/M9 filesystem, identity, ordering and ownership/cleanup feasibility. Preserve historical observations, not the superseded permission policy. Revised destination-managed permission proof, exact root overlap and identity/operation failure cases continue in P3. | Revised publication semantics and required integrity not proven across supported platforms before design lock. |
| P3 (detailed candidate complete) | Apply and verify the approved destination-managed permission revision below; lock precise v2 field/value/null/enum/diagnostic table, status/requiredness truth table, projection authority, CSV shape and byte agreement, report bound/metadata accounting and safe link algorithm. Reconcile with M9.1 preservation and accepted report fixture; continue adaptive research of relevant features, usability, formats, architecture and safety, including settled areas and new findings. | Contradiction, unbounded output or unproven privacy/provenance. |
| P4 (detailed planning complete) | Expand B1-B4 and RH01-RH11 into exact positive/negative/native/fault tests, BDD, responsibility map, all 79 capture record/506 reference dispositions and R/T/P/S gates; map actual paths, documentation, compatibility and exit proof. | Orphaned requirement, gate or capture disposition. |
| P5 (complete; implementation approved) | Cumulative preflight review-fix; verify required adaptive research is complete and all material findings have dispositions; reconcile docs and companion. Deliver mandatory concise final preflight report, including cumulative research results, actual decisions, questions/blockers and readiness; request explicit maintainer implementation approval only when ready. | Missing decision, proof, report or approval. |

## Initial acceptance and resource routing

| Slice | Required acceptance and ownership |
| --- | --- |
| B1 | Strict configuration parser integration, invalid/duplicate/null/bool/out-of-range inputs, default/empty/terminal/report-only/detail-only/both, no output invalidation before invalid config; preserve no-query default and private evidence handoff. Planned `tests/services/test_evidence_policy_integration.py` plus config owner tests. |
| B2 | Canonical CSV round-trip, policy/width/unsupported/unknown omissions, exact row/byte/header boundaries, all nine families, no formula-leading cells or arbitrary object conversion. HTML RH01-RH08/RH10-RH11, shared truthful structural projection, no script/external resources, actual approved fixture, safe text/links, bounded rendering. Planned `tests/evidence/test_failure_csv.py`, `tests/evidence/test_html_report.py`. |
| B3 | Verified root identities, exclusive directories/files with destination-managed permissions, same/distinct/overlapping/cross-volume roots, redirects/link/case collision, actual destination permission behavior, unchanged private scratch protections and identity proof, staged writes and ownership-only cleanup, foreign/duplicate refs, wrong invocation, malformed v2 candidate, atomic JSON-last, old bundle preservation. Planned `tests/artifacts/test_evidence_publication.py`, `tests/services/test_evidence_projection.py`. |
| B4 | Real RunService/CLI config-to-acquisition-to-output, all statuses and early/empty/unknown scopes, disabled/terminal-only zero new writes, optional/required failures, JSON commit failure, truthful terminal counts and exit category, no post-seal native work; full standard/native matrix and actual browser review. Planned `tests/services/test_run_evidence.py`, `tests/cli/test_main.py` (detailed B01-B22 mapping below). |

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


## P3 focused checkpoint: v2, outcome truth, report and reference design

2026-12-10. P3 remains in progress; implementation not approved.
The following is a source-informed candidate refinement of the approved
ADR 0029, Q1-Q11, permission amendment and H1-H12, not a new output
format, policy or feature. Preserve the exact earlier M9.1 acceptance.
Review against actual owner contracts and remaining native feasibility
before P3 closure and P4 test/capture routing.

### Closed v2 shape and authority

Keep every v1 field and nested meaning, including the existing
`_ScopeProjection`, invocation, execution, diagnostics, prerequisite
and native-resource validation. The new candidate has exactly these
top-level keys: artifact_type, artifact_version, recon_version,
generated_at, invocation_id, invocation, project_name, scope,
reconciliation_status, summary, contract_results, diagnostics, execution,
publication, artifact_refs, sink_refs, evidence, command. Contract keys
are unchanged: contract_ref, contract_id, contract_name, status,
check_results, diagnostics. Check keys are check_ref, check_id, name,
check_type, status, severity, executed, reason_code, prerequisite_refs,
blocked_by_refs, missing_prerequisite_count, diagnostics, execution,
artifact_refs, sink_refs, evidence. Preserve every existing nested v1
shape except the deliberately changed artifact_refs lists. In particular
`invocation.exit_category/exit_code` and primary diagnostics still describe
the sealed primary result, not the final command after writer failures.

| New or changed object / key | Exact proposed shape and value rule |
| --- | --- |
| artifact_version | integer 2 (not bool, string, floating 2.0); no v1 compatibility duplicate |
| artifact_refs | list of the exact typed references below; run order self, report if written, CSVs by check ordinal; check only its written CSV or empty; sink_refs always empty |
| evidence.report_policy, failure_details_policy | disabled / optional / required; actual resolved immutable config, not inferred from file presence |
| evidence.report_status | disabled / skipped / unavailable / written / failed; a report receipt required for written |
| evidence.report_ref | typed html_report ref when written, otherwise null |
| evidence.detail_status_counts | object with exactly disabled, skipped, unavailable, written, failed nonnegative integer counts; each trusted check counted once, sum equals finalized record count; all zero for owner-proven empty scope, null for unknown/untrusted scope |
| evidence.data_classes | array of unique canonical enabled class strings in keys, counts, aggregates, differences order; empty when detail writer disabled, actual resolved allowed classes otherwise |
| evidence.limits | null when detail disabled; otherwise exact object rows_per_check, rows_per_run, bytes_per_check, bytes_per_run, value_bytes, each positive strict integer <= existing M9.1 bound |
| check.evidence.status | same closed writer status enum, independent of original check.status |
| check.evidence.coverage | complete / truncated / unknown / not_applicable; refers to committed failure units, never full-data equivalence or proof of every field |
| check.evidence.exported_records | positive strict integer matching actual complete committed CSV records for written; 0 for known disabled/skipped; null for unavailable/failed, no guessed count from a discarded stage |
| check.evidence.omissions | unique canonical subsequence of policy, width, unsupported, budget, unknown; only actual owner-proven omission facts, not inferred from mere truncation or null data |
| check.evidence.reason_code | closed safe reason or null as specified below; separate from comparison reason_code |
| check.evidence.artifact_ref | matching failure_details ref iff written, otherwise null |
| command | exactly exit_category, exit_code, diagnostics; final category/code and list of owner-authored publication-only DiagnosticDict objects; primary diagnostics not copied into this list |
| publication | existing v1 exact mode=local_artifacts, required=true, status=written, artifact_type=run_results, path=run_results.json; valid as a committed snapshot, not an in-memory receipt |

All keys required, no additional keys at any level, strict Python
types at candidate boundary, no NaN/Infinity, no arbitrary model dump
or public raw exception. Maintain the existing exact scope validation
and compare candidate facts against the owner-attested sealed invocation
and actual writer receipt ledger. Type/schema validity alone is not
proof that a file was written or a diagnostic is safe. Reuse existing
strict validation infrastructure; no runtime JSON-schema dependency
or new general-purpose reader. Consumers must branch on artifact_version,
reject unsupported versions and preserve null versus known zero; v1
retains its documented prior contract.

Typed ref exactly artifact_type, artifact_version, root, path,
invocation_id, check_ref. The only valid combinations are:
- run_results / 2 / target / run_results.json / canonical same run ID /
  null;
- html_report / 1 / report / evidence/<same-run-id>/report.html /
  canonical same run ID / null;
- failure_details / 1 / target / evidence/<same-run-id>/check-<ordinal>.csv /
  canonical same run ID / positive check ordinal.
Path generated from validated facts only, canonical forward slashes,
no authored path segment, leading slash, drive, scheme, alternate
spelling, escaped traversal, query or fragment. The check ordinal must
match the projected executed FAIL record and its verified receipt.
Reject duplicate, omitted, reordered, unrelated, mismatched version
or invocation refs. Ref lists, status counts and per-check artifact_ref
must reconcile exactly; no sink claims, absolute paths or encoded
filesystem identities in JSON.

### Status, reason and final command truth table

Proposed check-level mapping within the accepted policy. Resolve once
over trusted projected checks and actual retained/committed facts,
not by rescanning or interpreting raw values.

| Condition (precedence from top to bottom) | Status / coverage / exported_records / reason_code |
| --- | --- |
| Detail policy disabled | disabled / not_applicable / 0 / null |
| Trusted check did not execute (including blocked, stopped before execution, skipped, not executable, execution error without verified result) | skipped / not_applicable / 0 / not_executed |
| Trusted executed check not FAIL (pass, warn, error) | skipped / not_applicable / 0 / not_failed |
| Executed FAIL, missing/untrusted handoff or empty retained record | unavailable / unknown / null / acquisition_unavailable, budget_limited or invalid_detail according to actual retained reason; absent reason uses acquisition_unavailable |
| Executed FAIL, retained units but verified writer/preflight/serialization failure | failed / unknown / null / publication_failed; invalid or malformed evidence at candidate boundary must not yield a receipt |
| Executed FAIL, exact verified committed nonempty CSV | written / retained complete, truncated or unknown / actual positive count / budget_limited only for explicit owner-proven limitation, else null |

This finite reason set is proposed for the new evidence object only:
not_executed, not_failed, acquisition_unavailable, budget_limited,
invalid_detail, publication_failed, or null. Do not infer an exact
reason from absence of a capture. Preserve M9.1 retention reasons
`UNAVAILABLE/BUDGET_LIMITED/INVALID_DETAIL` and coverage. Actual
field omissions in committed rows/total are derived from the existing
typed omission sentinels, never from raw strings that happen to
contain the same words; count budget only when the retention/acquisition
owner established a budget omission. For unavailable evidence without
attested omission details use unknown; for failed writes do not
represent retained values/coverage as committed (omissions unknown
unless otherwise owner-proven). Disabled/skipped omissions empty.
Written may be complete with field omissions; known truncated coverage
does not by itself establish an exact total or a budget reason.
Carry safe reason metadata only where the owner already proves it;
do not invent a new query or broaden acquisition to classify omissions.

Unknown/untrusted run scope has no projected check records, no per-check
evidence statuses or refs, null counts; do not manufacture a failing
check or an unavailable detail event. Known empty scope has zero counts
and no CSV. Confirmed earlier retained records in a trustworthy
interrupted run follow existing M9.1 seal/stop rules; do not invent
late acquisition or drop valid earlier evidence just because the
invocation later stopped. No evidence from unconfirmed cleanup.
If a trusted executed failure lacks detail because of stop/release or
capture uncertainty, it is unavailable rather than a fabricated CSV.

Resolve report independently: disabled if disabled; written only on
actual verified receipt; failed for destination/render/write fault;
unavailable when requested but safe report view cannot be constructed;
skipped only when no publication lifecycle is available (e.g. failed
required snapshot preflight, terminal-only/no policy), never masquerade
as success. In normal local lifecycle with valid config and verified
required snapshot destination, enabled structural report is useful for
early error, known-empty and unknown comparison scope, including safe
diagnostics and no invented check records. Do not require a failed
check for HTML. No report or CSV write after invalid config, no
durable preparation in terminal-only. Optional/required destination
fault does not cancel trustworthy primary comparison. The required
JSON preflight retains existing runtime failure behavior before native
work. Validate enabled output destinations and namespace conflict plan
before creating optional artifact files; store safe per-writer
preflight failure facts, then apply requiredness at the one finalizer.
Do not touch disabled destinations or create an empty CSV bundle.

| Sealed primary category | Optional unavailable/failed only | Any required applicable unavailable/failed or required JSON write failure |
| --- | --- | --- |
| success (0) | success (0), warning | runtime_error (3) |
| check_failure (1) | check_failure (1), warning | runtime_error (3) |
| runtime_error (3) | runtime_error (3), warning | runtime_error (3) |
| validation_error (2) | validation_error (2), warning | validation_error (2) |
| configuration_error (4) | configuration_error (4), warning | configuration_error (4) |

No failed/unavailable writer means preserve original category. Skipped,
disabled, successfully committed truncated or partially field-omitted
CSV are not writer failures. Primary warnings and native errors remain
primary diagnostics, never reclassified into writer warnings. Existing
configuration/validation precedence remains. A required snapshot
preflight/commit failure is not downgradable by optional evidence
policy. No new authoritative snapshot when JSON commit has not occurred;
terminal reports actual outcome. Keep exact existing
RC_RUNTIME_RUN_RESULT_PREFLIGHT_FAILED, RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED,
RC_RUNTIME_RUN_RESULT_CLEANUP_UNCERTAIN semantics. Candidate evidence
publication diagnostic families distinguish report unavailable/failed,
detail unavailable/failed (one per applicable check, stable ordinal
only), and cleanup uncertainty. Use fixed messages/hints with safe
owner-authored DiagnosticDict fields, null path/line/column; severity
warning for optional, error for required; cleanup uncertainty describes
the relevant writer's requiredness without inventing a successful
cleanup. Confirm exact names and existing diagnostic/capture routing
in P4; no raw exceptions, configured paths, values, names from
untrusted input, native query, or diagnostic code taken from data.
Canonical diagnostic order: detail attempts in plan order, report
outcome, then required JSON/cleanup diagnostics in terminal only if
JSON failed. Finalize primary and publication categories once; JSON
candidate includes only facts established before its commit and
terminal adds any final commit failure. No second comparison or
post-publication HTML rewrite.

### Shared structural report and bounded rendering

Use the existing validated structural scope projection independent of
snapshot destination; terminal-only and failed JSON preparation must
not lose owner-proven status counts. Extend one private structural
view with safe publication facts, not a new result model/aggregator.
HTML sees the same primary facts and verified CSV receipts before
its own write and before final JSON, never a future success claim.
H1-H12 hierarchy and RH01-RH11 remain authoritative. No report-only
public raw value, policy payload, or arbitrary CheckResult.message,
identity/tolerance/nulls/normalization object dump. Render fixed
explanations from verified status/type/reason and safe diagnostic
views. The actual current _PlannedCheck stores identity/order and
capabilities only; H5 effective policy/identity explanations need
owner-proven categorical facts from existing admitted plan/execution
owners, not inference from check type or declared config. Unknown
or unapplied facts displayed as such, no numeric comparison values
in structural output. Verify exact provenance of H5 facts for all
nine families before P3 closure; no silent weakening of H5.

Use one bounded deterministic sequence of report fragments over the
already validated view. Define C as actual trusted check count,
K as contract count, E as total referenced prerequisite/blocker
edges, D as safe diagnostic occurrences in the rendered view,
F as actual verified CSV refs (<= C). Render static page skeleton
once; each contract once, each check once in the all-checks table
and once in native details; at most one attention row per check,
one evidence row per committed ref; each dependency and diagnostic
only in fixed template locations. Index by ordinal once, no
per-check full-list scan, repeated arbitrary payload, duplicate
comparison or unbounded recursion. Unknown scope renders the same
fixed sections with no fabricated records.

For each fixed fragment template, count its literal UTF-8 bytes
times the known occurrence count; for each allowed dynamic text or
quoted attribute slot, charge at most six times the UTF-8 byte
length of the actual approved string for each permitted occurrence
(standard escaping of ampersand, angle brackets and quotes).
Generated ASCII ordinals, status labels and hrefs are charged by
their exact byte lengths or the same conservative escape bound.
The finite sum of literal and dynamic allowances is a
projection-derived output bound, not a new comparison or authored
metadata limit. No arbitrary cap on check count or user-visible
identifiers; do not silently truncate check records to fit a
report. Bound metadata use by the existing projected graph and
fixed occurrence counts; no additional raw value store. Use
incremental fragment writing and checked cumulative actual UTF-8
bytes, no whole-document string duplication; fail the report
safely on invalid encoding, arithmetic or bound/IO failure.
P4 must expand the actual renderer fragment/counter test and
exercise large plans, long identifiers, Unicode, injection and
escaping expansion. Exact constant/template accounting will be
verified against actual renderer, not pretend current fixture size
is a universal cap. Runtime browser and template engine dependencies
not justified. Preserve actual-browser exit review and visual
baseline, with native accessible details, text status and tables.

### Reference, namespace and receipt candidate

Reuse existing no-follow component inspection, known directory
identities, single-link regular entries and alternate-case checks.
Do not normalize away an uninspected redirect with resolve();
inspect original path components and actual existing ancestors
before comparing identities, creating directories or constructing
references. Use resolved configured roots, not the spelling of
authored strings or inferred mount/cloud type. Track existing
root/evidence-parent and exclusively created invocation-directory
identities; revalidate at creation, stage verification, commit and
cleanup. No ACL policy checks or mutations on persistent output.
An ordinary OS denied operation is a writer failure, not an
invitation to change permissions.

Same verified root and evidence-parent identity share the single
owned invocation directory. Distinct safe/nested roots use
separate invocation directories. Build both enabled destination
plans before optional writes; reject actual collision of a root,
evidence parent, reserved JSON leaf, invocation namespace or
planned leaf with another reserved file/directory. Never create
a configured root/evidence parent inside another invocation-owned
reserved directory (including prior bundles) or adopt an existing
run directory. Detect casefold collisions and redirects on every
generated reserved component. Distinguish an allowed ordinary
nested configured root from a reserved namespace conflict; no
blanket rejection of absolute/external/custom or shared roots.
Exact preflight ordering for conflict involving mandatory target
and optional report must preserve existing v1 target behavior
and never mutate a prior bundle; review this conflict case before
P3 closure. Disabled destinations remain untouched.

Use exclusively created same-directory stages with deployment
permissions, verify handle/path regular identity before writing,
actual bounded bytes/flush/close, then check namespace and absent
reserved evidence leaf before commit and verify final evidence
identity. Candidate receipts private to the artifact owner:
invocation, type/root/ordinal, generated relative path, actual
verified directory/file identities, byte/record facts and commit
result; never persist filesystem IDs or permissions. No renderer
opening arbitrary paths. Finalizer accepts only matching verified
receipts; revalidate CSVs before report link generation and all
evidence receipts before JSON commit. If a previously committed
leaf or its directory loses proof after report rendering, do not
publish a JSON candidate asserting a coherent batch: fail the
required snapshot safely, retain uncertainty and clean only
verified unpublished entries. No backfill/rewrite of an already
published HTML. Prior bundles and another run's snapshot never
deleted by this invocation's cleanup; no recursive removal.
An observed foreign replacement is not owned. Existing cooperative
stat/rename/replace ordering is not an atomic hostile-race guard.
JSON successful replace is the authoritative commit event;
a subsequent concurrent replacement by another run is not proof
the first commit failed. Do not add a post-replace current-path
identity requirement that would falsely fail successful overlapping
JSON writes. Existing M8.3 replacement order semantics preserved.

HTML href generation is deliberately not arbitrary filesystem
relative-path generation. Only after a verified receipt and
report destination establish (a) same actual invocation directory,
or (b) actual known default sibling target/reports roots under
the same verified project directory, with matching generated
invocation bundle paths and no redirects:
- same directory: check-<ordinal>.csv;
- known default siblings: ../../../target/evidence/<run-id>/check-<ordinal>.csv.
Use canonical ASCII generated segments and validate the resolved
destination matches the receipt's actual identity. Do not output
authored path text or a general relpath, absolute file URL, scheme,
network path, backslash, encoded traversal, query or fragment.
Other custom/distinct/cross-drive roots, including names with
spaces/Unicode, use text "target: evidence/<run-id>/check-<ordinal>.csv"
and configured-root guidance. A safe verified link remains conditional
on files not being subsequently moved/deleted by the operator.
No link when no written verified receipt; fixed current JSON is
never invocation-specific history. Internal anchors use generated
unique ordinals and fixed section names, not authored names.
Context-escape text and attributes; href grammar and receipt
verification separate from escaping.

### Actual feasibility and external research

The original revised-permission run 48513338587 (exact workflow
f34437416972fb44f05f1b37d51001ee960e843a) finished 5/6: macOS
15.8.2 arm64/Python 3.11.9 job 149036935627 passed 197 assertions,
including ordinary umask, inherited directory/file ACL equivalence
to the ordinary control, exact CSV/HTML/JSON bytes and identity,
parent permissions unchanged, same-directory replacement and
case/hardlink refusal. 779 overlapping assertions across five
successful lanes. macOS 26 job 149036935091 concluded cancelled
without a test result; specific cancellation cause not proven.
Requested retry of only that job (successful API response).
Latest attempt shows macOS 26 job 149050316363 queued; other
five conclusions successful (prior log-verified proof retained,
not counted again). No full six-lane claim. Keep temporary audit
branch workflow until exact remaining result and cleanup verified.

Separate local synthetic standard-library experiment, Linux
6.18.64/Python 3.13.5: 21 assertions passed. URI joining checks
for default siblings, same directory and default siblings under
a synthetic Windows-style file URL with encoded spaces/Unicode;
each relative href has no scheme/netloc and resolves to expected
URI. HTML escaping round trip and <=6x UTF-8 expansion checked
for empty, 100k-character identifier, quote/ampersand/bracket,
Unicode, script-like text and line-control strings. This is
arithmetic/URI primitive evidence, not actual report, browser,
filesystem receipt or Windows/macOS conformance. It supports
the proposed fixed grammar and source-derived bound; no new
runtime dependency.

Adaptive research in progress: reviewed closed object/required/null
schema practice, JSON strict serialization, HTML escaping and
native disclosure accessibility, pure versus actual filesystem
paths and relative URI rules. Adopt relevant principles within
existing owners, avoid generic schema dependency, arbitrary URL
resolver or frontend framework. Source-specific evidence and
dispositions retained privately. No new security/permission-
management decision identified; approved permission boundary
applied, core path/integrity checks unchanged.

Remaining before P3 closure: final macOS 26 result and verified
temporary workflow cleanup; exact H5 owner metadata provenance;
conflict preflight ordering, outcome edge-case review and exact
diagnostic names/routing; validate candidate against all accepted
contracts and P4 mapping. P4 expands full capture/BDD/gates and
actual test obligations; P5 cumulative research/design review
and explicit approval remain mandatory. Do not claim readiness.
Split Decision: Follow Existing Split. Anti-pattern check: reviewed
candidate avoids duplicate outcome authority, unsafe URL construction,
permission management, arbitrary comparison cap and renderer-native
coupling; H5 provenance and conflict review pending. Review-fix:
source and contract refinement, no implementation code changed;
cumulative P3 review remains open.


## P3 design refinement and revised six-platform feasibility conclusion

2026-12-10. The following refinements resolve the open design questions
in the preceding P3 checkpoint, within the existing accepted scope.
They supersede conflicting candidate wording in that checkpoint, not
the prior evidence observations or approved Q/H/RH contract. This is
prework only, not implementation or implementation approval.

### H5: owner-proven categorical report facts

Reviewed actual `check_engine/result_metadata.py`, `execution.py`,
`key_safety.py`, `aggregate.py`, `runtime.py`, `engine.py`, models,
`services/_bound_runner.py` and lifecycle. The current identity_label
merely reads authored payload; that label, raw CheckResult metadata,
a loaded plan alone or engine class alone does not prove the policy
was applied. Existing successful bound evaluation is the appropriate
owner boundary. In particular, key-safety shape validation enforces
grain identity and matches contract grain keys; aggregate admission
validates supported SUM shape, no row identity and finite nonnegative
absolute tolerance or default zero. Scalar comparison bypasses numeric
tolerance for NULL cases; grouped comparison bypasses it when no valid
numeric groups exist. Invalid numeric/group result is an error, not
a trustworthy comparison. Do not label every aggregate failure as
outside tolerance. No additional query, policy reevaluation, data
scan or numerical aggregation in presentation.

| Existing executed family | Verified categorical explanation (no actual values or identifiers) |
| --- | --- |
| row_count_diff | Exact row-count comparison; no key identity required, all admitted rows counted, no tolerance or normalization applied. |
| null_source_keys, null_target_keys | Verified grain identity; null-key check on selected side; null identity components are the failure criterion. |
| duplicate_source_keys, duplicate_target_keys | Verified grain identity; duplicate non-null groups, occurrences compared by existing check rule. |
| missing_keys, extra_keys | Verified grain identity; non-null identity existence in the appropriate direction, prerequisite blockers remain visible. |
| sum_diff | Scalar SUM, no row identity, existing NULL comparison semantics. Resolved absolute tolerance or exact default zero; distinguish numeric branch actually evaluated from NULL-only comparison. |
| grouped_aggregate_diff | Grouped SUM, no grain/CDC row identity, grouping applied (no column names); presence/NULL and numeric classifications remain separate. Resolved absolute tolerance or exact default zero; numeric branch applied only with valid numeric groups. |

Carry a small immutable private categorical fact set at the existing
successful comparison owner: identity kind (grain/none), comparison
family, exact/absolute-explicit/absolute-default tolerance mode where
applicable, numeric tolerance evaluated boolean where applicable,
the fixed family-specific null rule, and existing full admitted
scope/no sampling/window/no normalization facts only when proven
by the admitted supported plan. No authored tolerance magnitude,
keys, group column names, data counts, raw policy objects, numeric
operands, results or new public v2 keys. A report-private extension of
the shared structural view carries only these approved facts, not a
separate comparison projection. The categorical facts can be rendered
as fixed safe text using the accepted fixture layout. Unsupported or
unproven facts display unknown, not a guessed policy; nonexecuted
checks show not applied and the existing safe blocker/reason. Report
scope is whole loaded compiled plan where proved, not authored
freshness or global snapshot.

Implementation owner refinement: a private, constructor-excluded,
repr/equality/serialization-excluded immutable attestation on the
existing CheckResult (as with the current owner-authored Diagnostic
pattern) is the preferred minimal carrier. It contains categories
only; no raw data and no public constructor/API change. The successful
row-count, key-safety and aggregate comparison owners attest at
their existing validated result creation. Aggregate owner records
whether the numeric branch was actually evaluated from the already
validated branch, not a second comparison. Explicitly preserve
attestation across the known diagnostic-only replacements in aggregate
execution and bound-runner attribution, never arbitrary replace or
a failed/cleanup-invalidated comparison. Existing project bound runner
and resource facts confirm actual admission, release and the final
returned result identity; only consume attestation associated with
that verified result in the sealed complete scope and trusted default
collaborator boundary. The private report-only metadata does not
depend on the failure-detail capture or enable it; no new data owner,
per-row cost or additional data queries. Prefer existing result metadata
helper and narrow shared projection; P4 map actual mutation/canary and
default/report-only/detail-only tests including injected/foreign result,
malformed identity/tolerance, cleanup failure, blocked/stopped, NULL-only
scalar, zero-valid grouped, explicit/default-zero policy and numeric
branch. Constant categorical bookkeeping per successful check is not
an additional comparison; verify existing performance and signatures.

### Exact destination conflict and preparation decisions

Preserve the required target lifecycle and independent writer policy.
Only configured enabled destinations enter the evidence batch; target
is always required in local mode, report root only inspected when
report is enabled. No new durable activity for terminal-only. No
directory access-policy qualification or ownership/ACL management.

1. After valid resolved local policy, before any reserved snapshot
   invalidation or optional namespace mutation, inspect the mandatory
   target path using the existing no-redirect actual-component checks.
   If report enabled, inspect its configured root path read-only to
   the existing prefix and establish its independent feasibility;
   retain a safe failure fact for an invalid report root instead of
   making an ordinary optional/required writer fault stop comparison.
   Check known mutual reserved namespace conflicts before target mutation.
   No output data or invocation directories created at this step.
2. Walk original absolute paths and existing components before any
   lexical collapse or same-root decision. Keep known actual directory
   identity and observed chain; inspect redirects/reparse points
   before following any existing component. A verified existing '..'
   can be handled after observing its preceding real component.
   A missing suffix with '..' or other unverified alias is not
   sufficient proof of an evidence root relationship. Do not infer
   identity from a drive letter or path string. Existing v1 mandatory
   target preparation stays the authority where there is no verified
   reserved namespace conflict; revalidate actual target after its
   ordinary mkdir/invalidation. Unverified optional alias/relation
   fails the affected evidence writer, not a new general prohibition
   on authored target paths. Existing required target failures retain
   the original preflight diagnostic and stop before native execution.
3. Compare actual root and existing ancestor identities, not just
   spelling; use normalized generated segments below a verified
   existing ancestor for missing planned entries, revalidate when
   created. Same verified root/evidence parent shares one owned
   invocation directory. Distinct ordinary nested roots are valid,
   including a root coinciding with another role's non-invocation
   evidence parent when generated namespaces remain distinct and
   nonconflicting. A read-only directory role alone is not an
   exclusive file or invocation namespace. Casefold checks apply to
   generated reserved entries, not a blanket ban on legitimate
   configured root spelling. Do not scan historical bundles or
   discover arbitrary unrelated roots: recognize reserved namespaces
   within the actual configured roots under consideration.
4. A configured root at/inside the other's reserved JSON leaf or
   canonical evidence/run-<32 hex> bundle (current or prior) is a
   conflict; never create a directory or invalidate a file inside
   such a known foreign reserved bundle. Test actual ancestor identities
   as well as generated canonical prefix relationships. A report root
   conflicting with the mandatory target fails report only, with no
   report-path mutation and normal required JSON/comparison lifecycle.
   A verified mandatory target inside a prior/current reserved report
   bundle cannot be safely prepared: use existing required target
   preflight failure before native execution, leave prior bundle intact.
   This is the existing no-foreign-mutation invariant, not a new
   permission policy. Disabled report root is not inspected to establish
   conflicts; no guarantee of discovering artifacts in an unrelated
   or no-longer-configured root. User must configure intended roots.
5. Verify actual enabled evidence-parent and generated invocation
   namespace after mandatory target preparation; validate all applicable
   file candidates, canonical ordinals/paths, structural shapes,
   duplicate refs, root/parent/leaf conflicts and actual known
   namespace identity before the first evidence output file. Never
   adopt a preexisting invocation directory. A malformed candidate is
   unavailable/invalid_detail (not a write attempt) and cannot yield
   a CSV receipt; invalid shared batch identity or collision fails
   the affected writer batch before any files are written in it.
   Independent valid writer groups may continue under existing
   requiredness. Runtime IO/serialization failures after preflight
   may produce a partial set of successful independently committed
   files, each verified and truthfully described. Do not create
   an empty CSV bundle; only create applicable invocation directories.
6. Revalidate observed root, evidence-parent and invocation-directory
   identity at ownership creation, stage/commit and cleanup. Track
   observed ancestor chain where needed for known alias/conflict proof;
   a changed ancestor or unproven path/leaf is a failure, not ownership.
   Never remove a foreign entry or recursively sweep old bundles.
   The current required JSON replacement order remains cooperative:
   no post-replace current-path identity check that converts a
   successful replacement into a failure merely because another
   invocation committed afterward. If evidence receipts lose proof
   before JSON commit, no coherent new snapshot claim. Prior HTML may
   remain unreferenced on uncertainty; no rewrite. Separate volumes
   use their own same-directory stages/commits, not cross-volume
   rename or copy fallback. Safe href grammar remains same actual
   bundle or verified default siblings; otherwise root-relative text.

The previous proposed check-status table is clarified: a malformed
retained detail that fails owner/shape/policy validation before an
actual write is unavailable/invalid_detail, not a writer failure.
A verified eligible record whose file preflight or write fails is
failed/publication_failed. Budget reason or omission only when
owner-proven: key semantic owner establishes capped truncation when
total exceeds the validated cap and all candidate units retained;
grouped owner establishes capped truncation when failures exceed cap
and enough units retained. Retention's explicit budget_limited reason
is separate from unknown native availability and omitted fields.
Do not infer budget from a merely unknown coverage or missing capture.
Preserve exact M9.1 comparison and retention, carrying categorical
proof of omissions if already available at owner. No new query or
raw count in public structural output. Unknown/untrusted record
scope remains null counts, not a guessed unavailable check. A local
snapshot can only claim written when its required commit occurs;
a skipped report with enabled policy due to no available local
publication lifecycle is terminal-only information, not a successful
local v2 snapshot. Invalid config and pre-context stop have no
resolved policy; do not invent disabled policies. Earlier sealed
primary and valid executed-failure facts preserve existing stop
precedence. No re-acquisition after sealing.

### Exact evidence diagnostic contract

Follow ADR 0016 and existing RC_EVIDENCE_* ownership for report/detail
rendering and writes, existing RC_RUNTIME_* for mandatory snapshot
lifecycle. Fixed allowlisted messages and safe actionable hints;
never interpolate exceptions, paths, data, authored resource names
or arbitrary user text. New diagnostic objects retain the existing
nine-key DiagnosticDict; severity warning for optional, error for
required; path/line/column null. Detail resource_type=failure_details,
resource_name=check-<verified ordinal>; report resource_type=html_report,
resource_name=null. The originating event's policy owns severity,
not comparison severity or writer guess. No warning for disabled,
skipped or successfully limited evidence.

| Code | Fixed safe message | Fixed safe hint |
| --- | --- | --- |
| RC_EVIDENCE_DETAIL_UNAVAILABLE | Requested failure details could not be obtained. | Inspect the check outcome and evidence limits locally. |
| RC_EVIDENCE_DETAIL_PUBLICATION_FAILED | Failure detail publication failed. | Inspect the configured target, evidence destination and available storage locally. |
| RC_EVIDENCE_REPORT_UNAVAILABLE | Requested report could not be prepared from verified outcome facts. | Inspect the invocation diagnostics locally. |
| RC_EVIDENCE_REPORT_PUBLICATION_FAILED | Report publication failed. | Inspect the configured report destination and available storage locally. |
| RC_EVIDENCE_CLEANUP_UNCERTAIN | Evidence file cleanup could not be confirmed. | Inspect the configured evidence destination locally; do not remove unverified files. |

One primary evidence diagnostic per applicable unavailable/failed
check or report, plus cleanup uncertainty when observed. No diagnostic
per raw row or guessed native reason. Preserve primary configuration,
validation, native and stop diagnostics. Order by loaded-plan check
ordinal, then report; cleanup uncertainty adjacent to the originating
writer event where possible. Exact category precedence follows the
earlier table. Mandatory JSON failure and cleanup diagnostics keep
existing RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED and
RC_RUNTIME_RUN_RESULT_CLEANUP_UNCERTAIN; target-preflight failure
retains RC_RUNTIME_RUN_RESULT_PREFLIGHT_FAILED. A batch-level receipt
identity loss that prevents final JSON is required snapshot failure,
not a retroactive rewrite of report/CSV receipt or comparison.
Terminal adds final JSON/cleanup failure facts, never publishes a
snapshot claiming them after failed commit. Map the new diagnostic
codes, fixed wording, resource ordinals, optional/required and
redaction canaries to Gate 3F2/6, R8/R9, existing diagnostics-privacy
capture, B3/B4 and RH03/RH04 at P4. No new diagnostic subsystem.

### Revised feasibility conclusion

Original run 48513338587 retained five log-verified successes (779
assertions). The single-job macOS 26 retry, job 149050316363, also
ended cancelled, with no step/log evidence (log fetch unavailable).
Specific cancellation cause is unknown; no assertion result claimed.
An alternative standard hosted runner label selected for the exact
unchanged probe, Python 3.12, audit workflow-only commit
`862d7dc28fe60c3b1dc8b31b029ac7359679fc8b`, produced
[run 48522116089](https://github.com/recon-labs/recon-core/actions/runs/48522116089),
job 149067284084: success, actual macOS 26.7.2 arm64, Python 3.12.10,
image 20261130.0538.1; 197 assertions. Actual ordinary umask027
0750/0640,077 0700/0600, same group as control, inherited Everyone
directory/file ACL matches control, no prior parent permission change,
verified ordinary CSV/HTML/JSON output bytes/identity and replacement,
exclusive, case/hardlink refusals. Actual runner logs, not the
floating label, establish equivalence. Six of six selected platform
lanes now proven for revised ordinary permission primitives, 976
overlapping assertions, not unique cases. No production writer or
independent-user/remote storage certification.

Cleanup commit `ba3edee2705907bc4b557b71d5832227410cab8e` restores
the exact original audit baseline tree
`f13339fb16d849b0520bc94a781b3fdde03bd7ff`. Untruncated recursive
tree comparison found only the temporary workflow delta; restored
branch/tree verified. Retain history for audit; no permanent workflow.

Two local synthetic Linux temporary-directory checks additionally
passed 19 and 21 assertions respectively (40 observations, not
distinct production test cases). Observed actual same/different root
identity, symlink ancestor before '..' normalization, ordinary nested
root and canonical prior bundle marker, replaced directory identity,
exclusive existing-file refusal preserving contents. Read-only
prototype tested same/distinct roots, benign nested evidence-parent,
current/prior reserved bundle/root conflicts, JSON-leaf conflict,
verified existing '..' and refusal of redirect or missing-prefix
'..', no preflight mutation. Actual separate temporary device under
/dev/shm refused cross-device replace (EXDEV), left source intact,
and committed an independent same-directory stage successfully.
Linux 6.18.64 x86_64, Python 3.13.5. Windows different-drive lexical
case only, no actual cross-drive native test in this probe. Prototype
does not prove full production identity-alias or concurrent fault
algorithm. P4 must route representative native root conflict, alias,
redirect, actual distinct-volume where available, receipt loss,
concurrent failure, ancestor replacement and unchanged old bundle
proof to B3/RH05/RH09 and existing carryover; do not count these
synthetic observations as actual product tests.

### P3 readiness and remaining gates

P3 candidate detailed design is now complete for transition to
P4 acceptance/capture/BDD and responsibility mapping. The exact
approved policy remains unchanged, including environment-managed
output, internal scratch protection, existing primary comparison
and accepted report hierarchy. Review-fix identified and resolved
the earlier metadata provenance gap, overbroad root-role conflict
wording, malformed-detail status ambiguity and missing diagnostic
definitions; platform workaround completed. These are design
decisions within approved scope, not implementation proof.
P4 must fully expand actual test obligations and owner assignments,
including cross-platform integrity and bounded rendering, and
preserve all 79 capture rows/506 test references, existing tests,
R/T/P/S and Gate 3F2/5E/6. P5 cumulative research/review-fix and
explicit implementation authorization remain required. No claim
all possible defects absent or readiness for code. Research in
progress: rechecked actual filesystem identity/path versus lexical
paths, diagnostic categorization and provenance of run metadata;
adopt relevant low-cardinality safe diagnostic and owner-proven
applied-vs-declared principles, reject raw compiled/adapter payloads,
new security policy, arbitrary path resolver and new dependencies.
Source-specific evidence retained privately. No new security/
permission-management decision requiring maintainer confirmation.
Split Decision: Follow Existing Split. Anti-pattern check: clear
within refined design; actual implementation conformance remains
open. Review-fix: P3 source-informed design refinement and
representative feasibility complete; P4/P5 reviews remain.


## P4 acceptance and regression routing checkpoint

2026-12-10. P4 in progress. P3 detailed candidate and revised six-lane
feasibility recorded above; P5 cumulative review and explicit
implementation authorization remain required. The following is a
test-first acceptance plan, not executed implementation tests.
Do not write product code or implementation tests until final approval.

### Existing capture inventory and dispositions

Read the six actual capture ledgers at the pinned P3 closure revision
`28bec4e724e0db7d3741ca12c30fa5df6d0831d2`. All 79 unique records,
506 current_tests references (484 distinct node strings), and 134
gate assignments are retained. All referenced test module paths exist
in the untruncated repository tree. This is an inventory/path audit,
not fresh pytest collection or marker validation. Existing gate statuses:
46 covered, 88 deferred, zero pending. Preserve the exact nodes,
marker IDs, statuses and future rationales. No deferred future feature
becomes covered merely by running local M9.2 tests. At implementation
exit compare actual before/after ledger records and execute capture
validation, orphan/marker and branch-wide advisory checks; do not
silently remove an assertion or reference.

| Ledger | Rows | Test references |
| --- | ---: | ---: |
| adapter-runtime | 38 | 234 |
| check-engine | 23 | 142 |
| diagnostics-privacy | 6 | 59 |
| artifacts | 3 | 29 |
| cli | 2 | 9 |
| parser-compiler | 7 | 33 |
| Total | 79 | 506 |

Each row below is routed to its owning preservation checkpoint(s).
G1-G8 are local acceptance group labels, not new public gates.
Exact node names and gate dispositions remain authoritative in
[the existing capture ledgers](../compatibility/regression-capture/index.yml).
Every row is mandatory baseline preservation, including indirect
and deferred future-owner cases. The groups define the added oracle
where this slice touches the existing invariant; they do not replace
any baseline tests or authorize a gate status change.

| Group | Required preservation and focused extension |
| --- | --- |
| G1 Config/compile/diagnostics | Strict unique-key YAML, safe config diagnostics, existing compile/loader precedence and legacy defaults. Validate the actual evidence setting only in the owning project loader; no new compile behavior or schema. |
| G2 Check admission and scope | All existing typed shapes, grain/key prerequisite, connection, capability, relation, scan and tolerance decisions; same comparison/status/exit before writer effects. No new query, fallback or admission path. |
| G3 Acquisition and encoding | A01-A12 private semantic/native/retention/ownership tests, exact original numeric/key failure oracle, one grouped classification, no widened transport or unauthorized classes; CSV byte/shape ledger and H5 owner proof. |
| G4 Native lifecycle/resources | Existing read-only binding, resource controls, cancellation, native release, scratch security and uncertainty preserved; no persistent writer dependency on scratch ACLs, no retired worker mechanism revived. |
| G5 Snapshot and scope lifecycle | Existing v1 semantic fixtures, trusted scope/counts/timing/primary exit, reserved target behavior, atomic replacement and ownership-only cleanup; explicit v2 delta and no foreign refs. |
| G6 Privacy and diagnostics | Existing raw-secret/value canaries and owner-attested diagnostic redaction preserved across CLI, JSON, HTML, CSV classes and logs; new publication codes and receipt metadata isolated from primary. |
| G7 CLI | Existing command/option/timeout behavior and safe output preserved; terminal summary and final command category reflect actual publication, not altered comparison. |
| G8 Package/capture guard | Existing export surface, marker/orphan checks, routing metadata and branch-wide advisory retained; add only justified exact path routes and concrete new capture nodes. No fake pending node or new framework. |

| Ledger / capture ID | Existing refs | Gate assignments | Owner / preservation group |
| --- | ---: | ---: | --- |
| adapter-runtime / `hidden-bounded-local-fixture-marker-removed` | 3 | 1 | B1/B4 / G2 |
| adapter-runtime / `duckdb-view-external-scan-guard` | 1 | 1 | B1/B4 / G2 |
| adapter-runtime / `duckdb-wal-sidecar-scan-guard` | 1 | 1 | B1/B4 / G2 |
| adapter-runtime / `key-safety-duckdb-relative-path-project-root` | 1 | 1 | B1/B4 / G2 |
| adapter-runtime / `key-safety-duckdb-identifier-case-metadata` | 3 | 1 | B1/B4 / G2 |
| adapter-runtime / `key-safety-duckdb-local-database-filename-suffix` | 1 | 1 | B1/B4 / G2 |
| adapter-runtime / `key-safety-adapter-capability-preflight` | 3 | 1 | B1/B4 / G2 |
| adapter-runtime / `python-package-import-surface-guard` | 5 | 1 | B1-B4 / G8 |
| adapter-runtime / `key-safety-duckdb-metadata-open-failure-adapter-diagnostic` | 2 | 2 | B1/B4 / G2 |
| adapter-runtime / `bounded-scan-docs-no-user-provided-classification` | 1 | 2 | B1/B4 / G2 |
| adapter-runtime / `duckdb-private-bounded-aggregate-transport` | 8 | 3 | B2/B4 / G3 |
| adapter-runtime / `duckdb-private-typed-numeric-transport` | 8 | 3 | B2/B4 / G3 |
| adapter-runtime / `duckdb-private-aggregate-native-domain-guards` | 8 | 2 | B2/B4 / G3 |
| adapter-runtime / `duckdb-private-bounded-grouped-summary` | 7 | 2 | B2/B4 / G3 |
| adapter-runtime / `duckdb-private-aggregate-renderer-separation` | 1 | 2 | B2/B4 / G3 |
| adapter-runtime / `aggregate-native-service-lifecycle` | 6 | 3 | B2/B4 / G3 |
| adapter-runtime / `duckdb-owned-project-binding` | 20 | 2 | B3/B4 / G4 |
| adapter-runtime / `duckdb-private-grouped-join-performance` | 13 | 2 | B2/B4 / G3 |
| adapter-runtime / `local-adaptive-resource-targets` | 26 | 1 | B3/B4 / G4 |
| adapter-runtime / `local-resource-observation-hierarchy` | 8 | 1 | B3/B4 / G4 |
| adapter-runtime / `portable-resource-observation-uncertainty` | 6 | 1 | B3/B4 / G4 |
| adapter-runtime / `duckdb-native-resource-control-readback` | 12 | 1 | B3/B4 / G4 |
| adapter-runtime / `duckdb-native-spill-setting-effect` | 1 | 1 | B3/B4 / G4 |
| adapter-runtime / `duckdb-worker-lossless-result-transport` | 6 | 1 | B3/B4 / G4 |
| adapter-runtime / `duckdb-bound-count-result-transport` | 2 | 1 | B2/B4 / G3 |
| adapter-runtime / `duckdb-worker-control-protocol` | 3 | 1 | B3/B4 / G4 |
| adapter-runtime / `duckdb-worker-process-lifecycle` | 11 | 1 | B3/B4 / G4 |
| adapter-runtime / `duckdb-controlled-owned-session` | 7 | 1 | B3/B4 / G4 |
| adapter-runtime / `duckdb-worker-bound-session-scope` | 5 | 1 | B3/B4 / G4 |
| adapter-runtime / `owned-scratch-two-lease-recovery` | 2 | 1 | B3/B4 / G4 |
| adapter-runtime / `owned-scratch-untrusted-retained` | 4 | 1 | B3/B4 / G4 |
| adapter-runtime / `owned-scratch-discovery` | 3 | 1 | B3/B4 / G4 |
| adapter-runtime / `windows-scratch-private-acl` | 11 | 1 | B3/B4 / G4 |
| adapter-runtime / `scratch-filesystem-scope-evidence` | 2 | 1 | B3/B4 / G4 |
| adapter-runtime / `scratch-namespace-qualification` | 6 | 1 | B3/B4 / G4 |
| adapter-runtime / `owned-bounded-key-evidence` | 10 | 2 | B2/B4 / G3 |
| adapter-runtime / `owned-grouped-evidence-single-evaluation` | 11 | 2 | B2/B4 / G3 |
| adapter-runtime / `owned-evidence-evaluator-integration` | 6 | 2 | B2/B4 / G3 |
| check-engine / `key-safety-shape-blocker-precedence` | 2 | 3 | B2/B4 / G2 |
| check-engine / `duplicate-key-excludes-null-containing-tuples` | 1 | 2 | B2/B4 / G2 |
| check-engine / `key-safety-empty-grain-keys-shape-blocker` | 2 | 3 | B2/B4 / G2 |
| check-engine / `key-safety-invalid-relation-diagnostic-precedence` | 2 | 2 | B2/B4 / G2 |
| check-engine / `key-safety-prerequisites-block-dependent-checks` | 6 | 1 | B2/B4 / G2 |
| check-engine / `aggregate-admission-typed-plan-boundary` | 6 | 3 | B2/B4 / G2 |
| check-engine / `aggregate-admission-tolerance-policy` | 14 | 2 | B2/B4 / G2 |
| check-engine / `aggregate-admission-endpoint-precedence` | 2 | 3 | B2/B4 / G2 |
| check-engine / `aggregate-core-numeric-comparison` | 7 | 1 | B2/B4 / G3 |
| check-engine / `aggregate-core-grouped-summary` | 5 | 1 | B2/B4 / G3 |
| check-engine / `aggregate-core-result-privacy` | 2 | 2 | B2/B4 / G3 |
| check-engine / `aggregate-runtime-scan-preflight` | 6 | 2 | B2/B4 / G2 |
| check-engine / `aggregate-runtime-private-routing` | 7 | 2 | B2/B4 / G2 |
| check-engine / `aggregate-runtime-capability-isolation` | 3 | 2 | B2/B4 / G2 |
| check-engine / `aggregate-native-service-numeric-semantics` | 5 | 2 | B2/B4 / G2 |
| check-engine / `aggregate-native-service-group-presence` | 3 | 3 | B2/B4 / G2 |
| check-engine / `project-binding-check-local-cleanup` | 8 | 3 | B2/B3/B4 / G4 |
| check-engine / `run-invocation-identity-timing` | 21 | 5 | B2-B4 / G5 |
| check-engine / `run-loaded-compiled-scope` | 9 | 4 | B2-B4 / G5 |
| check-engine / `run-aggregate-status-precedence` | 2 | 2 | B2-B4 / G5 |
| check-engine / `run-preparation-and-diagnostic-identity` | 2 | 4 | B2-B4 / G5 |
| check-engine / `private-failure-unit-semantics` | 5 | 2 | B2/B4 / G3 |
| check-engine / `invocation-owned-evidence-handoff` | 22 | 1 | B1/B2/B4 / G3 |
| diagnostics-privacy / `yaml-diagnostic-redaction` | 3 | 1 | B1/B4 / G1 |
| diagnostics-privacy / `yaml-profile-and-source-privacy` | 4 | 1 | B1/B4 / G1 |
| diagnostics-privacy / `aggregate-service-output-privacy` | 4 | 4 | B2-B4 / G6 |
| diagnostics-privacy / `local-resource-config-strict-validation` | 10 | 2 | B1/B4 / G1 |
| diagnostics-privacy / `run-result-projection-privacy` | 32 | 2 | B2-B4 / G6 |
| diagnostics-privacy / `private-evidence-policy-and-encoding` | 6 | 2 | B1/B2/B4 / G3 |
| artifacts / `compiled-artifact-yaml-loader-diagnostics` | 4 | 1 | B3/B4 / G5 |
| artifacts / `run-result-publication-lifecycle` | 22 | 1 | B3/B4 / G5 |
| artifacts / `private-evidence-retention-exhaustion` | 3 | 1 | B2/B3/B4 / G3 |
| cli / `run-timeout-cli-contract` | 6 | 2 | B4 / G7 |
| cli / `compile-command-terminal-contract` | 3 | 1 | B4 / G7 |
| parser-compiler / `yaml-loader-duplicate-key-protection` | 8 | 1 | B1/B4 / G1 |
| parser-compiler / `compile-diagnostic-render-sql-precedence` | 2 | 1 | B1/B4 / G1 |
| parser-compiler / `regression-capture-orphan-marker-guard` | 2 | 1 | B1-B4 / G8 |
| parser-compiler / `regression-capture-decision-advisory-partial-surface-coverage` | 1 | 1 | B1-B4 / G8 |
| parser-compiler / `regression-capture-decision-advisory-scan-budget-surface` | 1 | 1 | B1-B4 / G8 |
| parser-compiler / `regression-capture-decision-advisory-metadata-routing` | 16 | 1 | B1-B4 / G8 |
| parser-compiler / `regression-capture-decision-advisory-branch-wide-mode` | 3 | 1 | B1-B4 / G8 |

### Dimension-expanded acceptance candidate

The nodes below are planned anchors (existing tests remain unchanged
until authorized test-first work); names are not a claim of collection.
Extend existing test modules for existing invariants rather than
duplicating suites. Each new variant uses stable explicit parameter IDs,
independent expected outcomes and isolated synthetic temporary roots.
Retain all original A01-A12, v1 and native regression assertions.
Use actual public service/CLI and real native binding for end-to-end
cases; injected collaborators exercise negative boundaries, not
positive proof of native or platform support.

| ID / owning slice | Required variants and independent oracle | Planned test module / node anchor |
| --- | --- | --- |
| B01 / B1 | Absent, empty, explicit default, each evidence mode and requirement combination; all class subsets, canonical ordering, exact defaults, min/max accepted integer, invalid null/nonmapping/unknown/duplicates (including merged YAML), bool/float/string/zero/negative/overflow, empty enabled classes, forbidden permission/sink override; actual config loader agrees with private parser; safe error never echoes authored canaries. | tests/config/test_project_config.py::test_project_evidence_policy_contract |
| B02 / B1/B4 | Default local JSON only, report-only, detail-only, both and terminal-only through actual project context; no extra native calls when disabled, no disabled root inspection, no new durable path/invalidation for terminal-only, invalid config/early stop preserves old output; immutable policy independently sealed when capture unavailable. Compile/parse existing behavior unchanged except accepted project schema. | tests/services/test_evidence_policy_integration.py::test_public_evidence_policy_and_preflight |
| B03 / B2 | All nine family headers and positional composite keys, trusted arity, exact order/ordinals/encoding version, typed null vs empty/omitted, text formula prefixes/Unicode/quotes/newlines, bool/int/decimal/float signed zero, unsupported/nonfinite/oversize; independent CSV parser and tagged decode oracle, canonical bytes and actual file byte count match retained ledger. No raw keys or column names in header. | tests/evidence/test_failure_csv.py::test_failure_detail_encoding_and_policy |
| B04 / B2 | Below/exact/over header+record and value width, per-check/run row/byte exhaustion, independent logical/encoded budgets, multiple checks in plan order, no partial/header-only file, malformed arity/record/owner/duplicate/byte mismatch, all omitted units, mixed omitted fields and unknown total; no re-truncation, no extra query, no receipt on mismatch. | tests/evidence/test_failure_csv.py::test_csv_retention_agreement_and_limits |
| B05 / B2/B4 | Compare actual owner-attested H5 facts for all nine families, explicit vs default zero tolerance, scalar NULL-only and numeric branches, grouped zero-valid/valid numeric groups, grain vs none/CDC not applied, blocked/not executed/invalid/foreign injected result/cleanup failure and diagnostic-only replacement; fixed categorical text only, no raw policy/values or attestation loss/forgery. Report-only works without detail acquisition. | tests/evidence/test_html_report.py::test_attention_and_check_details_share_owner_facts; tests/services/test_run_evidence.py::test_report_uses_confirmed_execution_metadata |
| B06 / B2 | RH01/RH02 all status combinations, mixed contracts, known empty/unknown/incomplete/foreign/missing/duplicate result, many prerequisite edges and unresolved prerequisites; report counts/status/ordinals/attention and exact structural view agree with JSON/terminal, no invented zero or all-pass. | tests/evidence/test_html_report.py::test_report_preserves_trusted_scope_and_outcomes |
| B07 / B2 | RH03 disabled/skipped/unavailable/failed/written, complete/truncated/unknown/not_applicable, known/unknown total, field omissions independent of coverage, required/optional and early failure; no final JSON or command success in precommit HTML. | tests/evidence/test_html_report.py::test_report_distinguishes_evidence_and_comparison_outcomes |
| B08 / B2/B4 | RH04 synthetic independent canaries in row/key/count/aggregate/difference, SQL, relation/column, profile/env, exception/path/diagnostic metadata; per-class allowlist, opt-in and disabled, no raw data/metadata across structural outputs/CLI/logs; exact allowed CSV only, stage/residue contains only already authorized export. | tests/evidence/test_html_report.py::test_report_does_not_leak_private_values; tests/services/test_run_evidence.py::test_public_evidence_privacy_canaries |
| B09 / B2/B3 | RH05 generated anchors/links only from verified matching receipt; same actual bundle/default siblings link, custom/nested/cross-drive roots text, spaces/Unicode, stale/missing/foreign refs, path/URI/attribute/control injection, bad ordinal or version, redirect and receipt replacement; verify resolved actual destination and DOM href, no arbitrary external/private path. | tests/evidence/test_html_report.py::test_report_renders_only_safe_verified_links |
| B10 / B2 | RH06/RH08 parse actual generated HTML, stable approved section order and normalized representative DOM, unique IDs, local anchors, no scripts/events/external assets/requests, no duplicate full data view; large plans, long canonical IDs, escape expansion and graph edges; exact fragment occurrence and cumulative UTF-8 bound, failed render on malformed/bound fault not silent truncation. | tests/evidence/test_html_report.py::test_report_is_offline_and_uses_only_projection; test_report_matches_approved_structure; test_report_fragment_byte_bound |
| B11 / B2/B4 | RH07 semantic landmarks, headings, labels, status text, table scope, native details; actual generated desktop 1280/narrow 390 CSS px browser check, keyboard/focus, contrast, long content, print, empty and error states, no network; normalized structure, no pixel freeze. | tests/evidence/test_html_report.py::test_report_has_accessible_semantic_structure; recorded actual browser review |
| B12 / B3 | Exact v2 top/nested types and keys, primary v1 field meanings, wrong version/NaN/extra/missing key/wrong bool/int, identity/order/summary/null vs zero, exact limits/classes/status/omission/reason/command fields, typed refs and per-check/run equality, unknown scope no refs; reject foreign or duplicate/missing/reordered receipt; independent literal expected schema and old fixture compatibility. | tests/services/test_evidence_projection.py::test_v2_closed_schema_and_owner_truth |
| B13 / B3 | Status/reason/count/coverage table, disabled/skipped known zero, unavailable/failed null, written positive count, malformed detail unavailable not attempted, owner-proven budget only, applicable failure vs nonfailed/nonexecuted, known empty vs unknown run, required report for early trusted config errors after valid lifecycle; verify every actual combination without changing primary. | tests/services/test_evidence_projection.py::test_evidence_status_and_reason_truth_table |
| B14 / B3 | Same actual root/alias and shared bundle, default and custom distinct roots, benign nested/nonexclusive evidence parent, current/prior canonical reserved-bundle conflicts both directions, reserved JSON file collision, root case spelling vs generated case collisions, real existing '..' vs missing-prefix '..', redirect/junction/hardlink and ancestor/identity replacement; full batch preflight before first evidence file, unchanged older bundles, invalid report independent from mandatory target except actual target conflict. | tests/artifacts/test_evidence_publication.py::test_verified_root_and_namespace_conflicts |
| B15 / B3 | Actual ordinary and restrictive permission inheritance: POSIX umask027/077, group/setgid comparison to ordinary controls, macOS inherited ACL, Windows ordinary/restrictive/shared inherited ACL; assert actual final and stage permissions match control and parent unchanged, no global umask/chmod/chown/ACL policy change; preserve private scratch suites, no privilege-dependent fake pass. | tests/artifacts/test_evidence_publication.py::test_output_uses_destination_permissions |
| B16 / B3 | Exclusive directory/stage creation, known actual handle/path identity, single-link and final absence check; IO failure at mkdir/open/write/short write/flush/close/verify/rename/replace, one-shot and persistent faults, compound cleanup/identity loss, permission denied and disk-full injection; verify old/foreign files and bytes untouched, failed file unreferenced, uncertainty safe; no retries/copy fallback. | tests/artifacts/test_evidence_publication.py::test_owned_publication_faults_and_cleanup |
| B17 / B3/B4 | Receipt revalidation before report and JSON; late replaced/missing CSV or bundle, wrong invocation/path/type/count, final JSON failure, report failure with independent successful CSVs and vice versa; same-directory commits across separately mounted roots where actual supported fixture available, EXDEV negative proof, safe text link. Never infer actual cross-drive capability from lexical test. | tests/artifacts/test_evidence_publication.py::test_receipt_revalidation_and_separate_roots; tests/services/test_run_evidence.py::test_json_last_commit_and_evidence_failures |
| B18 / B3/B4 | Actual subprocess abrupt exit before/after CSV, HTML and JSON replacement; independent concurrent runs using deterministic synchronization points, same target and separate bundle; success/failed overlapping publication and cleanup, actual last-replace result matches one successful invocation, prior bundles preserved; no global lock or hostile-race/power-loss claim. | tests/artifacts/test_evidence_publication.py::test_abrupt_and_overlapping_publication |
| B19 / B4 | Real native service for all nine families, primary pass/fail/error/warn/blocked/not_executable/skipped, actual configuration and requiredness, report-only/detail-only/both/disabled; comparison oracle and existing native query/attempt counts unchanged except already approved bounded M9.1 acquisition; no post-seal data query, no raw metadata leakage. | tests/services/test_run_evidence.py::test_real_native_evidence_preserves_comparison |
| B20 / B4 | Final command table for primary success/check_failure/runtime/validation/configuration and optional/required applicable failures, required JSON preflight/commit/cleanup, no policy on invalid config, known empty/unknown scope, stop before/during/after execution; exact existing primary and publication diagnostic separation, new fixed codes/messages/severity/ordinal/hints, no raw exception. | tests/services/test_run_evidence.py::test_command_precedence_and_publication_diagnostics; tests/cli/test_main.py::test_run_evidence_exit_and_terminal_contract |
| B21 / B4 | Native resource pressure, cancellation/release/uncertainty, retained prior verified check vs late invalid capture, disabled no extra native query, terminal-only truthful status counts without snapshot, old target/report unchanged, v1 invariant migration only approved v2 delta. | tests/services/test_run_evidence.py::test_stop_resource_and_terminal_only_truth |
| B22 / B4 | All actual required platform/pin lanes, capture metadata and branch-wide advisory, public package imports and existing tests unchanged, exact source/test/doc tree review, RH11 responsibility audit and actual browser review; no planned node counted as executed, no unexplained required-native skip. | existing CI and native matrix; scripts/check_regression_capture.py and scripts/check_regression_capture_decisions.py; tests/scripts and tests/docs; exit evidence ledger |

Use explicit stable parameter IDs rather than a separate test-runner
framework. A full cross-product is not necessary where independent
dimensions have exact pairwise/targeted oracles, but every listed
positive/negative/fault boundary must have an actual mapped test and
the primary/requiredness table must be exhaustively covered. Inject
faults at each owned operation and compound cleanup failure; inspect
actual remaining filesystem bytes/identity and references independently.
Actual native/platform tests complement deterministic injections.
No broad skip, xfail, lowered assertion or permission override to
make required lanes pass. Any unexecutable required proof is an
explicit blocker, not a green result.

### Initial implementation responsibility map

Source names below are candidate allowed owners, not authorization to
create every proposed module. Prefer existing ownership and minimal
same-scope extraction; choose exact new file names and verify import
direction during P4 review before P5. Any new path needs capture routing.

| Owner | Allowed / forbidden responsibility |
| --- | --- |
| B1 config/project_config.py, existing config/_evidence_policy.py and project context/paths | Integrate strict immutable policy once, safe diagnostic, existing root resolution. No environment policy manager, adapter dependency, extra config version or writer. |
| B1 services/run.py, _run_lifecycle.py and _evidence_handoff.py | Seal actual policy/destination facts, trusted retained records and private test seam; preserve stop, scope, release and acquisition. No second scheduler, renderer query, raw output or late acquisition. |
| B2 check_engine/result_metadata.py, execution.py, key_safety.py, aggregate.py; models.py and services/_bound_runner.py | Categorical result attestation at existing validated comparison owner; preserve only known diagnostic replacements and confirmed result identity. No raw policy/data, public constructor/API change, extra query or comparison reevaluation. |
| B2 evidence/_retention.py and _encoding.py, narrow pure CSV formatter if necessary | Reuse canonical shape/encoding and bounded ledger; validated arity, one record stream, byte agreement. No policy duplication, native access, path IO, comparison inference or unbounded duplicate payload. |
| B2/B3 services/_run_result_projection.py, pure report formatter under evidence/ | One trusted structural view, report-only categorical facts, exact v2 shape/semantic validation. Formatter uses approved view and fixed link facts only, no arbitrary model dump, filesystem opening, native dependency or re-aggregation. |
| B3 artifacts/_paths.py, run_result_writer.py, narrow invocation-owned publication collaborator under artifacts/ | Actual path identity, exclusive stage, destination-managed permissions, receipts, owned cleanup and commit. Reuse v1 guard meanings; no adapter scratch dependency, ACL/umask mutation, permission platform, foreign cleanup, global lock or cross-volume copy. |
| B4 services/_run_publication.py and results.py, existing CLI rendering | Single finalization and command mapping, safe publication diagnostics, truthful terminal status independent of JSON success; no public CLI permission option, mutation of sealed primary or second finalizer. |
| Tests and existing capture/index/CI owners | Exact B01-B22 and RH01-RH11; extend actual baseline suites, capture concrete reusable cases; no fake test refs or new governance/testing service. |

### Gate and native validation routing

Existing R/T/P/S assignments are not rewritten by P4. Route R1/R4/R7
to B02/B04/B10/B19/B21 (truthful existing facts, exact budgets, no
extra scan/work or arbitrary comparison limit); R2/R3/R5 to B14/B15/
B19/B21 (existing resource/identity/admission and control proof);
R6 to B16-B18/B21; R8/R9 to B05-B13/B20/B21 (owner-proven
facts and safe diagnostics, no new optimization promises);
R10 to B10/B18/B19/B22 (bounded synthetic scale and actual
matrix, no universal performance guarantee).
T1/T2/T5/T7/T8 to B03-B05/B19/B21; T3/T4 to B03/B04/B19;
T6 to B03-B06/B19; T9 to B07/B08/B12/B13/B20; T10 to B22.
No type widening or collation retrofit in M9.2; preserve M9.5.
P1-P4 to B14-B21, actual capability not OS label, unknown or
unavailable operations fail/continue according to existing scope and
writer requiredness; P5/P6 to B15/B18/B22.
S1-S7 remain future execution expansion owners M10.8/M13.5/M18;
B02/B05/B06/B19/B21 preserve current same-context scope and refusal
semantics, no sampling/remote/cross-system support inferred from
output roots. S8/M29 remains shared executable conformance owner.
Gate 1 v2 version and strict shape B12/B13/B22; Gate 3F2 diagnostics
B01/B08/B20; Gate 5E B12-B18/B20/B21; Gate 6 B02-B09/B12/B19-B21.
RH01 B06; RH02 B05/B06; RH03 B07/B13/B20; RH04 B08/B20;
RH05 B09/B14/B17; RH06 B10; RH07 B11; RH08 B10;
RH09 B12-B18/B20/B21; RH10 B03/B04; RH11 B22 and owner audit.
Recheck all actual applicable private gates and exact assignment
dispositions in P4 review, including no orphaned condition.

Current .github/workflows/ci.yml has 3 general, 3 required DuckDB
semantic and 4 pin lanes; native-resource-compatibility.yml has
9 platform/pin lanes. Existing native selection explicitly names
tests/artifacts/test_run_result_writer.py and selects adapters,
check_engine, services and cli directories. It does not automatically
select new tests/artifacts/test_evidence_publication.py or tests/evidence.
During authorized implementation extend the existing native selection
to include the new platform writer and relevant evidence tests,
and ensure semantic/version-pin lanes execute the actual needed
conformance tests (including new pure CSV/report tests where relevant).
No new parallel workflow or dependency. Verify actual collected node
IDs in native and standard logs, not just workflow green. Preserve
older numeric exclusions exactly where the baseline requires them;
do not introduce unrelated skip/deselection. All 19 jobs and actual
browser proof remain exit requirements. Separate-volume actual proof
must report platform/capability limits and not claim universal
mount support. If a required native proof cannot run, record blocker.

### Workflow scenarios and remaining P4 review

- Given default or terminal-only config and prior evidence, when run
  completes, then only the authorized current output is written and
  terminal-only leaves earlier artifacts unchanged.
- Given explicit detail authorization and a failed check, when the
  bounded CSV is committed, then exact authorized failure units,
  coverage and reference agree with comparison without re-query.
- Given enabled report and mixed blocked/failed/passed checks, when
  opened offline, then attention and details show verified owner
  facts, correct prerequisites, useful scope and actual CSV refs,
  without comparison values or future command success.
- Given optional/required writer failure, malformed detail or late
  receipt loss, when finalization completes, then primary outcome
  unchanged, command/diagnostics follow requiredness, no false ref,
  and only verified owned unpublished residue is cleaned.
- Given shared or restrictive deployment permissions and safe
  configured roots, when output is generated, then ordinary creation
  rules apply without Recon managing access. Given unsafe path/foreign
  identity, refusal preserves prior bundles. Existing private scratch
  remains protected.
- Given interrupted or overlapping invocations, when examining
  run_results.json, then it represents a successful actual replacement
  event and its own evidence, never a partial/stale foreign receipt.

P4 checkpoint: inventory dispositions, 22 planned acceptance anchors,
RH/R/T/P/S initial routing, responsibility candidate, CI-selection
gap and workflow scenarios recorded. Remaining: inspect exact gate
and path-routing coverage against actual proposed source/test names,
review cross-milestone ownership and planned compatibility/docs
changes, exact new capture dispositions and cumulative P4 review-fix.
No current_tests/gate statuses modified and no implementation/test/CI
code changed. Adaptive research in progress: investigated explicit
parameterized cases, isolated temporary fixtures and progressive
fault/compound-failure testing, adopted targeted existing test
seams and independent artifact inspection, rejected additional
storage/test framework and power-loss guarantees. Detailed sources
in companion. No new security/permission-management decision
awaiting confirmation. Split Decision: Follow Existing Split.
Anti-pattern check: existing fixtures, owner seams, capture and CI
reused; native selection gap identified and assigned to B22.
Review-fix: P4 inventory and candidate matrix checkpoint; P4
review and P5 final research/design approval remain pending.


## P4 final responsibility, compatibility and carryover review

2026-12-10. Reviewed the P4 acceptance candidate against actual source,
path-surface routing, diagnostic and lifecycle gates, and public
compatibility inventory. This is a pre-implementation design and
acceptance checkpoint only. P5 cumulative research/design review and
explicit implementation authorization remain mandatory.

### Corrections and scope

The earlier inventory requirement to retain statuses is a baseline
preservation requirement, not an instruction to perpetually defer
obligations delivered by this milestone. Preserve all 79 capture IDs,
506 existing test references and their existing assertions and all 134
gate assignments. At implementation exit, re-evaluate the precise
deferred reason against actual proof. Existing covered cases must
remain covered; no removal or weakening of baseline behavior. A
future obligation stays deferred with its remaining scope and owner.
Where an existing test asserts the old public version/shape, update
only the deliberately versioned assertion and add the corresponding
v2 assertion; preserve the v1 meaning and independent old-format
compatibility fixture. Do not require the v2 producer to emit v1
or delete an old test solely because its version assertion fails.

B13's early-report case means a resolved valid project configuration
and established required local publication lifecycle, followed by a
configuration-category failure in later setup or another early
invocation failure. Invalid project configuration or pre-context stop
does not establish a policy/destination; no durable writer or invented
disabled policy. B01/B02/B20 must distinguish these cases. B05/B06
also test no categorical policy fact from untrusted result labels,
unapplied declared config or unknown scope. B03/B04/B12/B13 preserve
the actual existing canonical field and class spelling, strict types,
coverage and omission provenance; never derive a public failure total
from unknown. B17/B18 do not promise universally atomic multi-file
transactions, durability after power loss, or hostile filesystem
isolation. B18 actual successful replacement event remains the
authority even if a later invocation replaces the pointer.

### Exact source and import responsibility

Reuse the existing project context and ProjectPaths (already resolves
configured target/report roots and does not need a new path parser).
They are read/verification dependencies, not planned new owners.
Existing services/results.py exit_code_for and existing CLI rendering
are likewise reuse dependencies; change only if the accepted public
contract cannot be fulfilled by the existing finalizer and test
seams. No new public module exports or API classes.

| Slice / actual relative source path under src/recon_core | Responsibility and allowed direction |
| --- | --- |
| B1 config/project_config.py, config/_evidence_policy.py | Existing strict YAML loader and immutable evidence policy; integrate once; no filesystem writer, execution or environment policy. |
| B1/B4 services/run.py, services/_run_lifecycle.py, services/_evidence_handoff.py | Resolve policy and local publication lifecycle from trusted context; seal policy, actual outcome, validated arity and private handoff. Existing execution and stop authority. No rendering, post-seal native work or second invocation owner. |
| B2 check_engine/result_metadata.py, check_engine/models.py, check_engine/execution.py, check_engine/key_safety.py, check_engine/aggregate.py; services/_bound_runner.py | Small categorical metadata at actual validated comparison; confirm final result identity, binding and release. Reuse existing metadata helper and owner discipline. No raw data/policy, new comparison or public result constructor argument. |
| B2 evidence/_retention.py, evidence/_encoding.py; proposed evidence/_failure_csv.py | One canonical pure encoder/row-shape seam shared by retention and CSV streaming; renderer consumes retained validated facts and checks exact budget agreement. No filesystem opening or adapter access; no second encoder. |
| B2/B3 services/_run_result_projection.py; proposed evidence/_html_report.py | Projection owns shared structural view, schema and provenance; report module owns only minimal immutable renderer input types and deterministic fragment rendering of those facts. Services constructs the input. Renderer imports neither services, adapter/database, check execution nor filesystem publication owners. No extra report-view module unless actual design review proves necessary. |
| B3 artifacts/_paths.py, artifacts/run_result_writer.py; proposed artifacts/_evidence_publication.py | Existing path/identity guards, required snapshot owner, one invocation-owned evidence batch and receipts. Share narrow same-directory staging primitive where necessary, retaining v1 test seams without two live public publication paths. The artifact owner receives validated path/stream facts, not a run engine, native connection or report-policy parser. |
| B4 services/_run_publication.py | Sole finalization order, receipt verification, public outcome and command diagnostics; invokes pure renderer and artifact owners. No duplicated structural aggregation, permission manager, adapter dependency or separate CLI command path. |

The three proposed new private modules are scoped to these owners.
If actual implementation finds a simpler existing seam, record the
equivalent responsibility and updated path/test mapping before
continuing; no additional abstraction by default. Source owners
may depend on lower-level neutral types/helpers, not import the
higher-level service finalizer. No need to create a separate
permission helper, generic filesystem abstraction, schema engine,
browser dependency, adapter bridge, or runtime dependency.
P5 must re-review this map and approved exact design before code.

### Changed-path regression routing

Actual index.yml contains 123 exact path routes and 11 prefix routes.
The actual advisory combines exact and every matching prefix surface.
The following routes need augmentation when the corresponding files
change or are created; use narrow exact entries, union with existing
routes, do not replace unrelated surfaces or broaden the global
prefixes. Names below refer to the existing trigger vocabulary.

| Path(s) | Required additional surfaces beyond current route where missing |
| --- | --- |
| config/project_config.py and tests/config/test_project_config.py | evidence, source_target_privacy |
| config/_evidence_policy.py, evidence/_retention.py, evidence/_encoding.py, services/_evidence_handoff.py | retain existing exact routes; add only actual newly affected surfaces (validated arity/CSV publication remains evidence) |
| services/run.py, services/_run_lifecycle.py | evidence, source_target_privacy, diagnostics, artifact_lifecycle |
| check_engine/result_metadata.py, models.py, execution.py, key_safety.py, aggregate.py; services/_bound_runner.py | source_target_privacy, evidence, diagnostics and execution_result where absent; retain existing typed-plan, runtime and scan routes |
| evidence/_failure_csv.py, evidence/_html_report.py; tests/evidence/test_failure_csv.py, tests/evidence/test_html_report.py | evidence, source_target_privacy, diagnostics; execution_result for report projection tests and formatter |
| services/_run_result_projection.py | evidence, diagnostics, artifact_lifecycle |
| artifacts/_paths.py, artifacts/run_result_writer.py, artifacts/_evidence_publication.py; tests/artifacts/test_evidence_publication.py | evidence, source_target_privacy, diagnostics, run_results |
| services/_run_publication.py | evidence, diagnostics, cli, terminal_output |
| tests/services/test_evidence_policy_integration.py | validation_defaults, diagnostics, source_target_privacy, evidence, run_results, execution_result, artifact_lifecycle |
| tests/services/test_evidence_projection.py | execution_result, run_results, evidence, source_target_privacy, diagnostics, artifact_lifecycle |
| tests/services/test_run_evidence.py | adapter_runtime, scan_safety, execution_result, check_engine, evidence, artifact_lifecycle, source_target_privacy, diagnostics, run_results, exit_codes |
| tests/cli/test_main.py | evidence, source_target_privacy, diagnostics, run_results |

All paths in the table except the proposed new modules/test anchors
exist in the current tree (paths relative to src/recon_core where
appropriate). Existing path resolution, exit-code map and CLI module
are read dependencies; if implementation actually needs to change
project/context.py, project/paths.py, services/results.py or
cli/main.py, explicitly route the corresponding validation,
artifact, diagnostic, evidence and/or exit surfaces before exit.
Existing CI workflows have no current route; their test-selection
change is an explicit B22 validation-only coverage obligation, not
a new runtime contract. If advisory does not identify an actual
changed path, still review its surface independently. Run the
actual metadata validator and branch-wide decision advisory on
the implemented branch. Do not confuse the present manual routing
audit with execution of either script.

### Specific deferred assignments due for M9.2 proof

Existing deferred assignments are not uniformly future milestones.
The following exact current gate/row combinations require current
evidence delivery review. Extend the current row with concrete
marked tests, preserve all old refs and future-owner rationales,
and mark covered only if its entire applicable requirement is
proven. If a broader future part remains, retain deferred with
explicit residual owner, scope and actual local evidence, rather
than mark it falsely closed. Do not alter statuses during prework.

| Gate / exact existing capture IDs | Required M9.2 proof |
| --- | --- |
| diagnostics_privacy_carryover: key-safety-duckdb-metadata-open-failure-adapter-diagnostic; duckdb-private-bounded-aggregate-transport; duckdb-private-typed-numeric-transport; aggregate-native-service-lifecycle | B08/B19/B20: native metadata and transport error/value canaries in all new public surfaces; safe owner diagnostic, comparison and command outcome; permitted CSV only. |
| diagnostics_privacy_carryover: owned-bounded-key-evidence; owned-grouped-evidence-single-evaluation; owned-evidence-evaluator-integration | B03/B04/B08/B19/B21: pretransport suppression, exact bounded same-evaluation facts, no forbidden classes or new queries and actual publication proof. |
| diagnostics_privacy_carryover: aggregate-core-result-privacy; aggregate-native-service-group-presence; project-binding-check-local-cleanup | B05/B08/B19/B21: raw operands, identifiers, cleanup and provenance canaries; actual owner facts and no foreign receipts. |
| check_engine_semantics_carryover: private-failure-unit-semantics | B03/B04/B19/B21 and A03-A12 baseline: existing same-lease failure units and original primary truth, no widened comparison. |
| diagnostics_privacy_carryover: private-failure-unit-semantics; invocation-owned-evidence-handoff | B03-B05/B08/B17/B19/B21: bounded authorized output, verified release and sealed handoff, no raw structural result. |
| diagnostics_privacy_carryover: yaml-diagnostic-redaction; yaml-profile-and-source-privacy; local-resource-config-strict-validation | B01/B02/B08/B20/B21: actual strict config and later setup diagnostics, existing secret/source/profile and resource canaries; no raw exception or authored invalid values. |
| diagnostics_privacy_carryover and parser_compiler_contract_carryover: private-evidence-policy-and-encoding | B01-B04/B08/B19/B20: delivered project policy and public typed encoder/privacy, preserving private tests. |
| artifact_publication_carryover: compiled-artifact-yaml-loader-diagnostics; private-evidence-retention-exhaustion | B02/B04/B12-B18/B20/B21: compiled inputs unchanged, exact retained limits and actual durable publication; later state/sink writer requirement remains future where applicable. |

These are 20 gate assignments across 18 existing records:
16 diagnostics-privacy, one check-engine, one parser/compiler,
two artifact-publication. In addition, preserve the remaining
deferred adapter-testkit and expanded parser/compiler/freshness
responsibilities with their exact future owners. No migration or
closure of M29, M9.5 or future execution scopes in M9.2. Re-run
every applicable covered baseline test; local evidence changes
may add new current_tests but must not erase any old node.

### Proposed new reusable capture memory at implementation exit

Candidate IDs below are planned, not current capture rows. Check
actual existing row ownership/duplicates before adding; extend
an existing record when it already owns the same invariant.
Create only from implemented regression-marked tests and actual
review-found reusable bug classes or high-risk contract gaps.

| Candidate record / ledger | Existing gate(s) / planned acceptance |
| --- | --- |
| public-evidence-config-boundary / diagnostics-privacy | parser_compiler_contract_carryover, diagnostics_privacy_carryover; B01/B02/B20 |
| bounded-failure-csv-publication / artifacts | artifact_publication_carryover, diagnostics_privacy_carryover; B03/B04/B08/B16 |
| report-owner-facts-and-privacy / diagnostics-privacy | diagnostics_privacy_carryover, artifact_publication_carryover, check_engine_semantics_carryover; B05-B10/B19 |
| local-evidence-receipt-and-namespace-lifecycle / artifacts | artifact_publication_carryover; B09/B12/B14/B16-B18 |
| evidence-destination-permission-agnostic / artifacts | artifact_publication_carryover; B15 plus existing scratch guards |
| run-evidence-command-outcome / cli | cli_behavior_carryover, artifact_publication_carryover, diagnostics_privacy_carryover; B07/B13/B17/B19-B21 |

Use actual concrete node IDs and matching marker IDs at exit,
not speculative current_tests, and preserve all existing gates.
Additional reusable regressions found by RED/review-fix must be
captured with exact evidence. Pure prose/plan edits do not create
a new behavior regression; no capture changes in this checkpoint.

### Public compatibility and documentation delivery map

Current public docs truthfully describe implemented v1 and planned
evidence; update actual capability claims only after corresponding
implementation evidence. No advance marketing or release claim.
Keep historical ADR0028/v1 normative history, ADR0029 accepted
amendment and report design. Reuse existing documents, no new
compatibility policy or unnecessary documentation tree.

| Owner / docs (relative paths) | Required delivered change |
| --- | --- |
| B1 docs/implementation/config-models.md; docs/architecture/project-loading-and-config.md; docs/user-guide/project-structure.md; docs/framework/project-structure.md | Exact project version-1 evidence mapping, spelling/defaults/limits, terminal-only compatibility, configured root semantics and safe invalid config; no new permission setting. |
| B2 docs/framework/evidence.md; docs/user-guide/evidence.md; docs/implementation/evidence-writers.md; docs/planning/milestone-9-report-design.md | Actual supported typed CSV fields/classes/tags and bounded coverage, offline report structure, explicit opt-in and destination responsibility including staging/residue, verified local references and manual sharing/retention. Preserve approved fixture design; any material H change requires approval. |
| B3 docs/implementation/result-model.md; docs/architecture/artifact-model.md; docs/compatibility/artifact-versions.md | Exact v2 schema delta, all required fields/status/null/code/ref semantics, safe paths, commit order, reader dispatch and unsupported-version refusal; v1 history, no dual output, config/compiled/adapter versions unchanged. Distinguish local artifact success from external transfer. |
| B4 docs/implementation/errors-and-diagnostics.md; docs/architecture/diagnostics-and-errors.md; docs/implementation/cli-services.md; docs/user-guide/cli.md | Safe fixed writer diagnostics and command precedence; actual terminal output, terminal-only, required vs optional, invalid config vs later setup failure, no comparison outcome change. |
| B4 docs/compatibility/public-contract-inventory.md; docs/compatibility/compatibility-matrix.md; docs/compatibility/change-checklist.md; docs/implementation/testing-plan.md; docs/implementation/mvp-build-order.md | Actual supported output claims and limits, remove stale statements only within delivered scope; preserve existing platform/type/execution/future gates and release readiness. Record B01-B22 and RH actual proof, capture dispositions, exact tested revision. |
| B4 README.md and CHANGELOG.md Unreleased | Concise accurate user-facing capability, example config/workflow and v1-to-v2 consumer migration. Separate evidence reports from still-future history/external sinks. Consolidate existing Unreleased entries per existing rules; no version bump/release or future scope claim. |

Also review adjacent documentation links and the approved synthetic
example files for consistency; preserve reference fixture and do not
freeze incidental whitespace or update golden snapshots to hide
semantic drift. Do not introduce hard milestone labels in durable
user/compatibility/architecture docs. No direct S3/warehouse/other
external sink, additional reader service, new adapter or new
permission control. M25.5 result tables, M31 advanced evidence and
M32 integrations remain future; M10.8/M13.5 connector and placement
evaluation retained, M9.5 mandatory type retrofit remains before M10.

### P4 final review and handoff

Corrected Gate 1 routing: compiled artifact schema/versioning is
preserved, not reopened or incremented. ADR0028/0029 and Gate 5
carryover govern the v2 run snapshot and lifecycle/exit semantics
(B02/B12/B13/B17-B22). Gate 3F2 diagnostics, Gate 5E generated
lifecycle, Gate 6 privacy, Gate 4L R1-R10 and platform P1-P6,
Gate 4P T1-T10, Gate 4Q S1-S8 remain the relevant proof/carryover
authorities. Existing Gate 6A/6B/6C/6D/6E/6F and other future
security/integration policies are not delivered by local evidence
or this preflight. B22 includes actual required test selection in
existing 19 jobs, exact marker/capture/advisory and compatibility
checks, bounded synthetic scale and actual browser review.
P4 review corrected the earlier unqualified deferred-status
preservation language, early configuration failure wording, source
ownership and path routing gaps, missing Gate 5 carryover and
public compatibility delivery mapping. No scope expansion.

Research remains in progress: revalidated existing test variant
collection, closed schema and fault-testing practices; matrix
job status alone is not proof of selected tests. Reuse explicit
case IDs and inspect actual selected results on exact source
revision, retain prior semantics and independent consumer schema
oracle; no new dependency or CI platform. Actual source-specific
record in private companion. No outstanding security/permission-
management decision. Split Decision: Follow Existing Split.
Anti-pattern check: clear within reviewed design (no new owner
outside accepted seams, redundant serializer/query or permission
management). Review-fix: P4 detailed acceptance, regression,
responsibility and compatibility planning reviewed; P5 cumulative
review and research completion are still open. P4 planning complete;
no implementation code/tests/CI/ledger status edits. No test pass
claimed for planned cases. Proceed to P5 final preflight review
only; do not start test-first implementation without separate
explicit approval.


## P5 cumulative review-fix checkpoint

2026-12-10. Revalidated the actual accepted source, Q1-Q11, ADR0022/
0028/0029, H1-H12/RH01-RH11, prior feasibility logs, capture inventory
and Gate 3F2/5/5E/6/4L/4P/4Q. Compared the tested M9.1 revision
ac50dae37e6cc1c2fcbecccd13d62fb2b20e3b62 to the P4 closure using
untruncated recursive trees: only 11 Markdown paths changed or added,
414 to 415 blobs. All source, tests, capture records, CI and reference
fixtures were identical before the present correction. Prior actual
19-job M9.1 success remains baseline proof. Re-read the six actual
revised permission probe logs: 148 + 148 + 143 + 143 + 197 + 197 = 976
overlapping assertions, exact OS/Python versions verified. The original
and alternative macOS workflow step bodies are identical; only the
matrix label changed. Audit branch restored tree verified. No M9.2
implementation pass, actual browser conformance or production deployment
claim follows. Earlier synthetic local observations are retained as
historical limited proof, not rerun here.

### Corrections from first cumulative review

- Align the synthetic grouped check-9.csv category with the accepted
  M9.1 encoder: fixed untagged outside_tolerance, not a tagged text
  value. Only those two category cells change; actual raw keys and
  numeric fields retain the exact existing tags, totals and order.
  The other allowed categories are source_only, target_only and
  null_mismatch. The valid category is not a failure unit. Metadata
  is fixed/validated, not raw authored text. No encoding-version,
  visual HTML, comparison semantics or approved privacy policy change.
  B03/B04/RH10 must compare generated actual bytes to the canonical
  independent fixture oracle and reject untagged raw data values.
- H6 warning means diagnostic severity/presentation of optional
  unavailable/failed evidence, not a sixth writer status. The exact
  five-state closed enum and coverage enum are authoritative; preserve
  accessible visible warning and actionable reason.
- Active B1-B4 umbrella test anchors now align with B01-B22 and the
  existing CLI test module. M9.1 historical planned A rows are not
  actual test names; its acceptance mapping remains authoritative.
  Compiled Gate 1 remains unchanged; Gate 5/5E governs the v2 snapshot.
- Before any eligible evidence file, validate the one shared
  structural projection against the sealed outcome using the existing
  semantic/provenance validation. A correctly suppressed unknown
  scope is valid and may support a structural report; no CSV from
  unknown scope. An unexpected structural validation fault is
  required snapshot failure, with no new evidence file or unsafe
  rendering, no mutation of the primary outcome. No independent
  projection from unvalidated raw data. Retain actual optional/required
  per-writer diagnostics where their independent outcome is established.
- Full-batch preflight distinction for Gate 5E: a missing/unavailable/
  malformed retained detail is classified at the service/retention
  boundary before constructing the writer batch (unavailable/
  invalid_detail where appropriate). A malformed direct writer
  request or a structurally invalid entry in a proposed eligible
  batch must fail that entire affected batch before any file is
  written, even if the invalid entry is later in order. Do not admit
  a malformed subset or re-truncate to make a writer succeed.
  Independently valid writer groups may continue only per the
  approved Q4/Q11 independent requiredness and namespace rules.
  Add explicit B04/B12-B14/B16/B20 negative variants for empty/
  malformed direct requests, late malformed entry and invalid
  projection, preserving old/foreign output; no header-only file.
- If required JSON commit fails or final receipt proof is lost, there
  is no authoritative current evidence bundle. Terminal must distinguish
  the attempted publication outcome from committed current evidence:
  no current snapshot, evidence batch not committed (when applicable),
  actual safe failure and confirmed/uncertain owned cleanup facts.
  Never advertise a current ref or committed exported count for a
  removed/unverified file; no retroactive comparison mutation or
  HTML rewrite. An individual successful local write is not the
  same as a committed invocation. Revalidate exact final v2 candidate
  and verified receipts before JSON replacement. B17/B20/B21 cover
  both successful local writes followed by failed JSON and uncertain
  cleanup. Preserve successful replacement event semantics under overlap.

The corrected scope is unchanged: explicit opt-in CSV, structural
HTML/JSON/terminal, ordinary destination permissions, private scratch
protection, existing comparison and one finalizer; no new security
or permission-management decision requiring confirmation. The synthetic
CSV correction is necessary contract alignment, not a change to the
approved design. External research is in progress through final
post-correction review: primary documentation and standards revalidated
for bounded detail/same evaluation, versioned strict output, exact
encoding, offline/accessibility/escaping, local identity and permission
inheritance, deployment handoff and remote limitations, safe diagnostics,
fault/selection testing. Retain existing future owners and all
material dispositions in the companion. No new dependency or feature.
Split Decision: Already Split / Follow Existing Split.
Anti-pattern check: first cumulative review found the above contract
alignment gaps; corrected within existing owners. Review-fix:
first review and corrections complete; fresh post-correction cumulative
readback and final readiness report remain required. Implementation
and implementation tests are not approved or started.


## Final preflight readiness report - 2026-12-10

### Objective and decisions

Deliver useful local evidence and clear command outcomes for the existing
nine reconciliation check families, without changing comparison truth or
creating a separate data acquisition, security or publication framework.
The accepted Q1-Q11, H1-H12/RH01-RH11, M9.1 implementation and approved
persistent-output permission amendment are authoritative, with the exact
P3/P4 refinements and P5 corrections above.

- Default: required local version-2 run-results JSON only. Explicit
  project-level version-1 evidence mapping enables optional/required
  HTML and/or bounded typed CSV; terminal_only writes no durable output
  and leaves prior output unchanged. Strict existing parser, no new
  per-contract/CLI/environment settings or schema version.
- CSV encoding 1 reuses existing bounded failure-unit acquisition,
  typed classes, exact row/byte/value ledgers and canonical encoding.
  Defaults 100 rows/check, 1000/run, 1 MiB/check, 8 MiB/run and 4096
  raw value bytes. No writer-side query, re-aggregation, new comparison
  limit or unapproved full-row export. Unknown/omitted is not zero.
- HTML report format 1 remains the approved self-contained offline
  hierarchy and structural facts. One trusted validated structural
  view, categorical actually applied policy metadata, safe diagnostics
  and verified reference links or root-relative locators. No data
  values in HTML/JSON/terminal/logs, external assets, script, dashboard
  framework or false future JSON/command success. Bounded fragment
  rendering, actual accessibility and browser validation mandatory.
- Local exclusive owned namespaces, configured roots, actual identity
  and complete eligible-batch preflight, same-directory stages and
  verified receipt revalidation. Ordinary deployment permissions for
  output and its stages, protected internal scratch unchanged; no
  permission mode, ACL/identity management or environment detector.
  Operator protects output and transfer destinations. JSON commits last,
  earlier bundles preserved, cleanup only proven owned entries.
  No universal mount support, hostile-race guarantee, multi-file
  transaction or power-loss durability claim.
- JSON v2 closed schema preserves v1 primary semantics and adds typed
  references, writer statuses/coverage and separate final command
  diagnostics/exit. Optional applicable failure warns; required
  applicable failure or required JSON failure yields runtime error
  except existing validation/configuration precedence. Disabled,
  skipped and valid limited evidence are not failures. No authoritative
  current receipt if required snapshot does not commit.
- Existing M9.1 comparison and native admission/stop/release, type
  domains, private scratch, budgets and all baseline tests remain.
  No new check, selector, sampling, type widening, external sink,
  state/history/retention service, result table, connector, adapter
  API or dependency. M9.5, M10, M10.8/M13.5, M25.5, M29, M31/M32
  retain existing scope and gates.

### Implementation and exit

B1 strict config and invocation policy/lifecycle wiring; B2 canonical
CSV, owner-attested categorical facts and pure static report; B3 exact
v2 projection, verified local batch and receipt owner; B4 sole
finalizer/service/CLI integration, tests and delivery docs. Follow the
P4 final responsibility map and B01-B22/RH01-RH11, with the P5 negative
case refinements. Test-first RED evidence per authorized slice before
implementation, GREEN, cumulative review-fix-revalidate and private
companion sync. Do not expose incomplete public config as a finished
feature or integrate a partial public capability.

Preserve the 79 existing capture records, 506 references, 134 gate
assignments and exact baseline assertions; review the 20 current
deferred assignments across 18 records with actual tests before any
status change. Add concrete marked capture nodes for implemented
reusable regressions, narrow actual changed-path routing and verify
branch-wide advisory. Gate 3F2/5/5E/6/4L/4P/4Q, R1-R10, T1-T10,
P1-P6, S1-S8 and existing future gate dispositions remain applicable.
Run the existing 10 standard and nine native platform/pin jobs with
actual required new evidence tests selected, preserve existing
exclusions only, verify exact actual tested revision, native outcomes
and no unjustified skips. Actual generated report browser review,
bounded scale/fault/overlap cases, docs/README/Unreleased and v1-to-v2
consumer migration required. No implementation acceptance before
these pass and the cumulative implementation review is clean.

### Evidence and final review status

Representative revised ordinary-creation feasibility: six selected
Linux/macOS/Windows platform lanes, 976 overlapping assertions, actual
logs inspected again in P5. Earlier 19/19 M9.1 jobs are baseline
evidence only. Exact recursive tree comparison establishes unchanged
production source, tests, capture metadata and CI relative to that
tested baseline. P5 first cumulative review identified the synthetic
group category discrepancy, warning/status ambiguity, stale test
anchors, structural/batch preflight and final-commit truth gaps.
Corrections applied at `14a735200017348f88c6edf6db4b623d58793a89`.
Fresh post-correction review verified exactly five expected changed
paths (four Markdown files and the synthetic check-9.csv, only two
fixed category cells), no change to HTML fixture, all 22 acceptance
rows and 79 capture rows retained, corrected active test anchors and
explicit preflight/terminal failure rules. No remaining actionable
design inconsistency identified in this reviewed scope. This is
one cumulative correction cycle and fresh design recheck, not proof
of absent future implementation defects.

Adaptive external research: completed for this approved scope.
Material source findings independently revalidated during P5 and
recorded in the private companion: versioned output and applied
scope; bounded detail and single evaluation; tagged CSV and safe
HTML; accessible static report; ordinary filesystem identity and
permission inheritance; external handoff and mount limits; contextual
diagnostics; explicit test selection and compound publication faults.
All material findings have adoption/avoidance/deferral rationale,
concrete existing test/contract impacts and future ownership.
No additional runtime or test dependency justified. No remaining
required research for this local design; future capability research
and actual implementation proof remain distinct. Historical source
records and superseded permission experiments are not current
acceptance claims.

Security/permission-management boundary: checked; the specific
persistent-output amendment is already explicitly approved, no new
decision outstanding. No expansion into access management.
Split Decision: Already Split / Follow Existing Split.
Anti-pattern check: clear within reviewed design, no additional
execution path, serializer, policy engine, global lock, renderer-side
native access or redundant testing platform. Review-fix: complete
for preflight after one correction cycle and fresh recheck.
Open material maintainer decisions: 0. Preflight blockers: 0.
Limitations: validation is representative and synthetic, not actual
M9.2 implementation, browser or live cloud/orchestration conformance.
Local authenticated checkout unavailable, remote repository access
and recorded CI used. All production acceptance tests remain to
implement/run following explicit approval.

Preflight, adaptive external research and design review are complete.
All material design decisions resolved. Implementation awaiting
explicit approval of this exact scope and revision; no implementation,
implementation tests, product PR, merge or release authorized by
prework completion. Record maintainer approval in existing prework
and private companion before starting test-first B1.


## M9.2 implementation authorization and visual review checkpoint - 2026-12-10

The maintainer approved proceeding after the final readiness report and
the explanation of the approved report design, with an additional
explicit requirement to show temporary screenshots of the actual
implemented HTML report for confirmation during implementation.
Approved design revision: Core 52fd02a75f0408290415f1d9bfffe7c03f7ccef5;
companion closure 208c8226f78f4862cfddc89de3bb170e4caa0a26.
The preceding readiness report is historical evidence of the approval
boundary; this entry records the subsequent authorization.
Scope B1-B4, Q1-Q11 as amended, H1-H12 and RH01-RH11, B01-B22,
existing captures/gates, permission-agnostic output and protected
internal scratch unchanged. Preflight/research/design complete.
No open material security/permission-management decision.

New owner-required B2 visual checkpoint: once an actual renderer
produces a representative synthetic report, render that output in a
real browser and present temporary screenshots of desktop (1280 CSS px)
and narrow (390 CSS px) layouts, including overview, attention, check
details and evidence navigation. Include expanded details and
representative failure/blocked states. Identify the exact renderer
revision, fixture and browser/viewport; distinguish rendered product
output from the existing static reference. No generated mockup is
substitute evidence. Use synthetic data only, keep temporary screenshot
files outside tracked product paths. Stop for maintainer confirmation
of visual quality before locking B2 visual design or advancing dependent
report integration. Any revisions to the approved design follow existing
scope/approval and review-fix rules. Repeat visual proof after integration
as required by RH07/RH08; interim approval does not waive actual
conformance or final review. If screenshot capability unavailable,
report blocker, not fabricated preview. No new runtime dependency.

B1 can start independently with observed RED test-first validation,
strict public config integration and sealed invocation policy.
No public partial-feature release, product PR, main merge, tag or
release authorized. Split Decision: Follow Existing Split.
Anti-pattern check: no scope or permission policy expansion.
Review-fix: implementation entry; B1 RED/GREEN and review pending.


## B1 configuration boundary B01 - tested checkpoint - 2026-12-10

Implementation authorization and required B2 maintainer screenshot
checkpoint recorded above. B01 configuration loader integration
completed; B02 service, policy sealing and publication-lifecycle
integration remain open. Do not expose this partial feature as a
completed public capability. Approved scope and permissions unchanged.

TDD: test/capture-only Core commit 07548c048c018d6c97a48dd8b5b2e6f1e400ca46,
tree b53c54189e0e2b90efca0ff3b431199c4d2f3598. Added seven concrete
marked test anchors to the existing config test module: absent/empty/
explicit defaults; nine report/detail combinations; 16 class subsets
and canonical order; terminal-only and min/max limits; invalid
mappings; invalid limits in all five fields; duplicate top/nested/
limit/merged YAML. Preserved the existing node
test_public_configuration_remains_closed and its capture ID, updating
the intentional versioned behavior assertion: documented optional
detail config now succeeds, undocumented permissions remains rejected.
Existing private parser tests and other baseline assertions unchanged.
Observed RED at audit-only commit 4893341283567e03dde9ba838c2812d47f735e57,
run 48545256172, job 149147577812: 86 failed (missing policy field or
public loader rejecting evidence with generic unknown-field diagnostic),
4 duplicate-YAML checks passed, 319 deselected. Installation and test
collection succeeded; failure was the expected behavior, not setup.

Minimal implementation afc26f6224cba36121c56ac7a38a7ec921a3def1:
allow only documented evidence key in project config version 1,
store existing immutable private _EvidencePolicy as keyword-only
defaulted field, use _parse_evidence_policy once at the config boundary
with explicit absent vs null handling, convert safe parser errors
through existing owner-authored project diagnostic. No duplicate
parser, permission option, new dependency or other product owner
change. Existing ProjectConfig constructor/default equality preserved.

First GREEN run 48545588542, job 149148737618, audit commit
dc7f45637a1e3fbf99c4f08a9612ae2d17d2b953: 424 config/project tests
passed, mypy 128 files clean, 73 capture-related tests passed,
metadata validator and targeted advisory clean. Ruff found one
file requiring formatting and four E501 findings in new test
source. No runtime/test-oracle failure. Corrected formatting only
at 991845b8aec6ccea63b0f74ea4c6513d19ff0fb7, tree
5b9daf90d2222b50fdd33c7d95865ace4424736d.
Fresh validation audit commit a75793e9a87cf33b39616e30bdede389ee667961,
[run 48545839692](https://github.com/recon-labs/recon-core/actions/runs/48545839692),
job 149149637990, success. Actual logs: 424 config/project tests
passed; all three changed Python files formatted/lint clean; mypy
128 source files clean; regression capture validation passed;
73 tests/scripts regression capture cases passed; targeted advisory
no missing decisions. Linux Ubuntu22.04/Python3.11 lane, not full
19-job milestone matrix.

Fresh source/metadata review: untruncated recursive tree comparison
against approved entry shows exactly five changed paths: existing
project_config.py, two existing config test modules, diagnostics-
privacy.yml and capture index.yml. Actual six capture ledgers
compared: 79 records, 506 original refs retained, seven additional
refs (513 total), all gate assignments/rationales unchanged.
Existing private-evidence-policy-and-encoding row extended,
narrow evidence/privacy routes added to project config and test.
regression_capture_decision: row-added (existing row extended).
Current public configuration parser carryover proof is partial;
deferred gate status retained until full M9.2 applicable evidence.
One correction/revalidation cycle for style, no remaining actionable
finding in reviewed B01 boundary. Full branch-wide conformance/
advisory and cumulative implementation review remain required.

Local checkout unavailable: direct git ls-remote failed DNS resolution;
standing connector/CI validation fallback used. Audit branch
audit/m9-2-b1-config-red-20261210 cleaned by commit
fae927ea77c11b7aebf334a1f56dfd9211bdde0a, exact tested Core tree
5b9daf90d2222b50fdd33c7d95865ace4424736d restored. Verified only
temporary workflow delta; no permanent CI infrastructure added.

Split Decision: Follow Existing Split.
Anti-pattern check: clear within B01 reviewed boundary; one parser,
no new security policy/permission setting, no scope reduction.
Review-fix: B01 scoped review and revalidation clean; B1 overall
in progress. No new material security-management decision.
Research remains completed for approved preflight; no new research
needed for this bounded integration. B02 next: test public service
policy resolution and sealing before native work and reserved target
invalidation, terminal-only, disabled roots and old artifact
preservation, then smallest passing integration. Report screenshots
remain mandatory at B2 once actual renderer exists, before locking
its visual design. No screenshots of nonexistent runtime output,
no product PR/main merge/release.


## B1 service boundary B02 - validated checkpoint - 2026-12-10

B01 configuration and B02 service integration are complete within their
approved B1 scope. Public invocations resolve the immutable project evidence
policy before result-destination preparation and native execution. The
execution-only private policy seam remains available but cannot override
public configuration. The sealed outcome retains the resolved policy even
without a capture owner, and the configured report root only when enabled.
The configured root is an intent, not a verified artifact receipt.
Terminal-only skips result-destination preparation and preserves prior files.
Invalid configuration and pre-context stop establish neither public policy
nor destination. Existing comparison, acquisition, and v1 output contracts
remain unchanged at this partial checkpoint. No permission-setting,
filesystem access-policy management, or dependency introduced.

Observed test-first RED (audit-only):
- 017db12d0a83971de7bcab57e212231fda0845b9, run 48548639920:
  seven expected failures (missing sealed policy and terminal-only preflight).
- da9dcf36340b7d88880d098663a295c67a9244c3, run 48548881785:
  first GREEN, 162 passed; formatting, lint and mypy clean.
- d336c4b8f7496483e0bc81593e9dac106b2222fe, run 48557647522:
  second RED, six expected failures and two passed, one test lint finding.
  Missing configured report root and public/private policy precedence.
- 975cbdca52690771a61962d42bb011d91238b8c5, run
  [48564235423](https://github.com/recon-labs/recon-core/actions/runs/48564235423),
  job 149214498889: 179 service/acquisition/publication tests passed,
  four changed Python files formatting/lint clean, mypy 128 source files
  clean, regression metadata validation passed, 73 capture-script tests
  passed, scoped capture advisory no missing decisions.

Real configured native coverage includes default, report-only, detail-only,
both, terminal-only; nine family results preserved and no extra verified
read calls when detail is disabled. Existing actual CLI native error,
malformed detail and privacy tests now use project YAML, not injected
policy, with prior assertions retained. The private test seam is isolated.
All six capture ledgers compared against B01: 79 IDs, 134 gate assignments
and all 513 B01 references preserved; four new references (517 total).
Only references extended, no gate status/rationale changed.
regression_capture_decision: row-added (existing rows extended).
Current evidence publication carryover remains partial until B2-B4.

Exact tested seven non-workflow blobs matched by content and SHA on
Core feature commit ac0089a951e1d1a52387758a62b39ab063f366a0, tree 282ab0e1d059a66bb74ff1cd202eba53432d1b42.
The initial direct compare between divergent branches reported cumulative
changes from the merge base; no ref was moved until the separate common-base
diff and byte comparison confirmed all seven paths. Audit cleanup
534f23111d80c8a143d34c67408e3ac531825b28 restores that same tree, removing
only the temporary validation workflow. No permanent CI infrastructure.
Validation uses the standing remote CI fallback, not a local checkout.
This is scoped B1 proof, not the full milestone platform/pin matrix.

Split Decision: Follow Existing Split.
Anti-pattern check: clear in the reviewed B1 boundary; one configuration
authority and existing lifecycle/capture owners; no added security scope.
Review-fix: two scoped B02 correction cycles with final GREEN and cumulative
diff/metadata review; no remaining actionable B1 finding identified.
Research decision: completed approved preflight; no new research required
for this bounded implementation. B2 next: B03/B04 canonical CSV encoding
and retention agreement, B05-B11 owner-attested categorical projection and
actual offline HTML rendering. Stop for mandatory maintainer screenshots
(1280 and 390 CSS px, actual synthetic report) before locking visual design
or proceeding with dependent report integration. B3 owns actual enabled
root identity/conflict checks (including before reserved mutation), receipts
and v2 publication; B4 owns truthful terminal counts and final public
behavior. Full cumulative milestone conformance/review and remaining gates
are pending. No public partial-feature claim, product PR, main merge, tag
or release.


## B2 B03/B04 canonical failure CSV - validated checkpoint - 2026-12-10

The pure CSV formatter and retention agreement are implemented within the
approved B2 scope. Retention carries the verified plan key arity for each
nonempty record and invocation identity; empty records carry no arity.
Existing retention and formatter share the canonical layout and row encoding.
The formatter preflights the entire sealed batch, checks strict ordinal and
invocation ownership, complete row shape, policy, per-check/run row and byte
limits and exact ledger agreement, then streams complete rows without a
second cached encoded payload. Empty records produce no stream. No additional
native query, filesystem access, runtime dependency or permission management.
The service/writer must still validate trusted outcome identity, classify
unavailable detail, exhaust streams, check actual writes, and enforce
full eligible-batch/receipt lifecycle at B3/B4. No durable CSV publication
or user-facing partial feature is claimed.

Observed RED/GREEN and review-fix:
- 6e4d5c96f79b17e1951507635df0c87a7f470bc6, run 48565875427:
  11 expected failures, missing retained arity and formatter.
- 4c4ef718a6f035ad29a46a9d72d7d9da45ba1050, run 48566256837:
  349 tests passed; formatting, three lint findings and one mypy finding.
  Regression capture validation and 73 script tests passed.
- 479ad66ec2e9d695f56d6f7d7f325243902992a1, run 48566814510:
  review RED, one expected AttributeError on malformed detail, 11 deselected.
- e782ed29d9c14d6bbfa0fc09ff913f99b21210be, run
  [48567051068](https://github.com/recon-labs/recon-core/actions/runs/48567051068),
  job 149224597596: 350 tests passed, four Python files formatted and lint
  clean, mypy 129 source files clean, capture validation passed, 73 capture
  script tests passed, advisory no missing decisions. Correction validates
  detail type before field access and rejects malformed arity before column
  allocation. Independent CSV parser/byte oracle and actual test file lengths
  cover all nine families, tagged fields, escaped text, limits, omissions,
  identity, order and malformed records.

Regression capture decision: extend existing private-evidence-retention-
exhaustion row rather than duplicate its invariant. All six ledgers compared
with B1: all 79 records, 134 gate assignments and 517 prior references
preserved; four additional references (521 total), no gate changes.
regression_capture_decision: row-added (existing row extended).
Actual publication carryover remains deferred through B3/B4.
Exact six tested non-workflow blobs verified by content and SHA in core
feature commit cfbff6b26ef0a3169c1b8012affb701eddbf7d20, tree 6b60ab0f41032c2de93468e749790c49fc50384d.
Audit cleanup 4853f27094e09eda7895dba5706130fbd6bb15a4 removes only the
temporary validation workflow and restores the same tree.

Split Decision: Follow Existing Split.
Anti-pattern check: one canonical encoding, existing retention/handoff
authority, pure bounded formatter, no permission/security scope expansion.
Review-fix: initial GREEN behavior with style/type failures, review RED,
corrected final GREEN; final cumulative scoped review found no outstanding
actionable B03/B04 issue. Remote CI fallback used; full milestone matrix
and actual publication remain pending.

Next B05/B06: owner-attested categorical comparison facts; then B07-B11
shared structural view and actual offline HTML rendering. Maintainer
reaffirmed mandatory visual approval: stop and present actual browser
screenshots at 1280 and 390 CSS px, including overview, attention, expanded
details, evidence navigation and failure/blocked states. Do not lock HTML
design or advance dependent integration until explicitly approved.
No HTML screenshot or design approval has occurred. No main merge, PR,
tag or release.


## B2 B05 comparison facts - validated checkpoint - 2026-12-10

The approved H5 categorical facts are attached at existing successful
bound row-count, grain-key and aggregate comparison owners. Aggregate
admission carries the resolved explicit/default tolerance category;
the already validated result branch proves whether numeric tolerance
was evaluated. Diagnostic-only replacements preserve the private
attestation; arbitrary replacements do not. The existing bound runner
confirms exact result and immutable fact identity after verified admission
and completed cleanup, only for trusted report-enabled public runs.
The report-private projection consumes confirmed facts in complete
matched scope. No raw values, tolerance magnitude, authored identifiers,
new public v1 keys, additional native queries or permission management.
Unproven facts are absent; nonexecuted checks do not claim applied policy.

Validation chronology (audit-only):
- 11db95652645498ea5695843bea83798f1f4ab0f, run 48571408072:
  nine expected failures for missing projection.
- d10d2bcfcb263d4933ce1abe1b82446cbf2ae80e, run 48571865446:
  1063 passed, formatting/lint RED, typing/capture clean.
- 55dfbd9a51e63fc8d69280ba2815f50d0665fa00, run 48575088426:
  one expected replaced-proof failure, seven passed, 82 deselected.
- 9af9fc118a0a34a38f1978198899214d738be786, run 48575402359:
  1065 passed, two formatting-related lint findings.
- b6786249882cf2ea6a0c9d5cc8cb9537245ec730, run
  [48576650578](https://github.com/recon-labs/recon-core/actions/runs/48576650578),
  job 149258858437: 1065 passed, 11 changed Python files formatted,
  lint clean, mypy 129 files clean, regression capture validation and
  73 script tests passed, advisory no missing decisions.
All nine native families, report-only no-extra-read, explicit/default
tolerance, numeric/NULL-only, actual cleanup/blocked cases, copied/replaced
proof, foreign run and custom engine exercised. Existing semantic and
privacy assertions preserved. Full milestone B4 and actual HTML RH01/RH02
coverage remain required, including invalid policy/result variants.

All six ledgers compared to B03/B04: 79 records, 134 gate assignments,
521 prior references preserved and three added (524 total).
regression_capture_decision: row-added (existing projection privacy row
extended). No gate closure/change. Exact 12 non-workflow tested blobs
matched by SHA and changed-path inventory in core feature commit
aac492c56a1b84c59f87cdd7391c43a38738f5d1, tree 02d22a489483aee999a95f45c676c0113b90297e.
Audit cleanup c4d4f2051c4ed25e3febee470195f7afd98298f0 removes only
temporary workflow and restores that tree. Remote fallback used; no
local checkout. Review-fix: scoped proof correction and format-only
follow-up validated; no unresolved actionable B05 finding identified
within this checkpoint. Split Decision: Follow Existing Split.
Anti-pattern check: existing comparison and lifecycle owners, no second
comparison or security/permission policy expansion. This is not a
hostile-process isolation mechanism. No full milestone completion claim.

Next B06: existing structural scope projection shared by JSON, report
and terminal, attention as an index of the same safe records, no
renderer-side aggregation. Then B07-B11 actual offline report; stop for
maintainer screenshot approval at 1280 and 390 CSS px before design lock
or dependent integration. No HTML approval yet. No PR, main merge, tag
or release.


## B2 B06 shared structural scope - validated checkpoint - 2026-12-10

Existing structural projection now prepares and validates the common
safe scope independently of output destination. Finalizer reads the
same structural counts and reconciliation status passed into v1 JSON
preparation, including terminal-only and failed JSON preparation/write.
Attention is an ordinal index of the same trusted check records. Known
empty scope retains zero; unavailable/incomplete/foreign/missing or
duplicate results do not fabricate finalized counts or pass. Structural
projection failure suppresses unverified counts and returns safe
diagnostics without writing. Exact supplied structural shape is checked
before envelope composition; existing closed v1 schema and owner-truth
validation preserved. No additional queries, dependencies, comparison
engine or permission-management functionality.

Validation chronology (audit only):
- e7f1e9bdd57f722e6e6ccacdcc9e011263c3b790, run 48578763065,
  job 149266370105: eight expected RED failures, 69 deselected.
- bb303c374fb42230b2234288c46e9ea361deadfa, run 48587713144:
  849 service/CLI tests passed; two format findings, one lint finding.
  Mypy and capture validation clean.
- 7052001e56ff104120bc843060d8a050e78b6475, run 48588254161:
  one expected review RED for silently overwritten unexpected field,
  four passed, 83 deselected.
- 36bf58e8d2108e960e80def784698f17c0007bd9, run
  [48588476935](https://github.com/recon-labs/recon-core/actions/runs/48588476935),
  job 149301456074: 854 passed, 12 warnings, 98.51 seconds; all four
  changed Python files formatted, lint clean, mypy 129 files clean,
  capture validation and 73 capture-script tests passed, advisory clear.
  All service and CLI tests executed. No full milestone/platform
  matrix completion claim.

All six capture ledgers compared against B05: 79 records, 134 gate
assignments, all 524 prior references preserved; six additional
references (530 total, five distinct test nodes), no gate status changes.
Existing regression assertions preserved. Exact seven non-workflow
tested blobs matched by SHA and changed-path inventory in feature
commit 96ba7a14af29ee2d5bfc018771840050329f2744, tree 080468fc7607be1c1346c81b3d1f9f93dcd1fac5.
Audit cleanup 0adebfe2b0899316154668d9bf7517dc56ffeb67 removes only
temporary workflow and restores that tree.

Review-fix: scoped boundary correction, format/lint fix and full
same-scope validation complete; no remaining actionable B06 finding
identified. Split Decision: Follow Existing Split. Anti-pattern check:
existing structural authority and validation reused; no new aggregation
or security/permission policy. Local repository checkout unavailable;
approved remote CI fallback. Actual renderer RH01/RH02 proof and
receipt integration remain pending.

Next B07-B11: actual generated offline HTML with distinct evidence and
comparison outcomes, safe structural explanations and verified links,
bounded fragments, accessibility and visual verification. Use existing
approved report requirements and reference fixture, not the fixture
as a substitute for generated output. Local Chromium/Playwright
capability probe succeeded (Chromium 144.0.7559.96, 390 CSS px, native
details toggled); no runtime dependency. Exact-revision generated
HTML screenshots still required, at 1280 and 390 CSS px, with overview,
attention, expanded details, evidence navigation and failure/blocked
states. Stop for explicit maintainer approval before design lock or
dependent integration. No HTML approval yet. No PR, main merge, tag
or release.

## B2 B11 maintainer approval and design lock - 2026-12-10

The mandatory actual-browser design checkpoint is approved explicitly
by the maintainer. Approved revision 22932c971fa66f8bc428c94a6a149e5198f431f6, renderer blob 8afe3ab61b05a370988ed9ad2d43f4ef400d1d78;
browser run 48614426777, job 149395252211. See
[the approved report design and durable change control](milestone-9-report-design.md#maintainer-approved-implemented-design---2026-12-10)
for evidence, presentation invariants, future approval rules and
remaining integration obligations. No pixel freeze, no new approval
system, no new runtime dependency. The original reference fixture
and all prior capture records and assertions remain unchanged.
B2 cumulative integration validation is required on the exact approved
product blobs; B3 production publication and B4 full conformance
including repeated actual browser proof remain pending.


## B2 approved renderer cumulative validation and integration - 2026-12-10

Explicit maintainer approval recorded in the report design contract.
Cumulative candidate c82069b4e2d62bf499e55875a4c1baa1a9ad23fe,
[run 48616625601](https://github.com/recon-labs/recon-core/actions/runs/48616625601),
job 149403203476: 1127 passed, 1 skipped, 12 warnings, 138.33s
across evidence/artifacts/services/CLI; six Python files formatted,
lint clean, mypy 131 source files clean, capture validation and 73
capture-script tests passed, advisory clear. Nine implementation,
test and capture blobs match actual approved renderer revision
22932c971fa66f8bc428c94a6a149e5198f431f6. Exact eleven non-workflow
candidate blobs including two approval/planning documents and changed
path inventory verified before leased feature integration
757e53c8ec41d448a7c99e2100c72b6efb2668cd, tree 223feb1f3aa3829c97314494eb24145301c744d8.
No change to approved renderer design or behavior. No temporary
workflow, browser script or screenshot files integrated. Five audit
tips cleaned with removal-only commits, retaining review history:
B07/B08 a88e969e00cc521d75fa279b4229d95203b2922f,
B09 6ba5a3b1d67cb06d11b32586901ae85b93091e7a,
B10 a44781b969673e0ed4507c19ade3ad85ea65f2bd,
B11 632fcc66e7c0742fd7017f1783f3510581c27c17,
approved cumulative 8ada8b760a6e686ef688ef05a7bed0b43d5347de
(same clean product tree). All 81 records, 136 gate assignments,
551 test references retained. B2 cumulative scoped review-fix
complete; no remaining actionable finding in reviewed scope.
One skipped test and full platform coverage remain for B4.
No new material decision, runtime dependency, security/permission
management or pixel-freeze governance. Split Decision: Follow Existing
Split. Local checkout unavailable; approved CI fallback.

Next B3 B12-B18: exact v2 snapshot and owner truth, status/requiredness
mapping, verified namespace and destination lifecycle, inherited
permissions, exclusive staged writers, receipt revalidation, JSON-last
commit, abrupt/overlapping invocation proof. B4 repeats actual
integrated browser review and full acceptance/platform/capture proof.
The design approval does not approve later material design changes or
waive production publication gates. No main merge, tag or release.

## B3 B12 initial closed v2 candidate checkpoint - 2026-12-10

B12 remains in progress, not accepted. Core feature baseline
2bc3e11dec55ee915e49f573c5020f95219f0985 remains unchanged.
Isolated audit branch `audit/m9-2-b12-schema-20261210` starts from that
baseline. Initial test-first commit 613e6915cf53d35bfa9683790bc2709a0b5deb02;
[RED run 48620827482](https://github.com/recon-labs/recon-core/actions/runs/48620827482),
job 149418306130: 13 intended failures for absent private v2 projection,
68 existing projection tests passed. Initial implementation
14e13dd620d694b81f2ccab68cc08e01bb628200;
[GREEN run 48634775433](https://github.com/recon-labs/recon-core/actions/runs/48634775433),
job 149468061891: 81 passed. Initial formatting/import ordering review
required correction; mypy passed. Second test-first review found the
terminal-only candidate guard gap (572acaa53714294e92670fe58e509804be210e04,
[RED run 48635188891](https://github.com/recon-labs/recon-core/actions/runs/48635188891),
job 149469507811: 1 intended failure, 94 passed); corrected in
3ee5f9647ed71e0e90ca376dd682faec2b69ea53,
[GREEN run 48635218312](https://github.com/recon-labs/recon-core/actions/runs/48635218312),
job 149469611485: 95 passed, format/lint/type checks passed.

Cumulative isolated checkpoint c2c0d90f5cedcc2e4e62d73622374f48c1e364fd,
[run 48635307886](https://github.com/recon-labs/recon-core/actions/runs/48635307886),
job 149469926650: 173 tests passed (v2/v1 projection, HTML, result
publication), 2 Python files formatted, lint clean, mypy 131 source
files clean, capture validation and 73 capture-script tests passed,
changed-path advisory clear. Three concrete reusable test anchors
added to existing run-result-projection-privacy capture; all 551 prior
references retained (554 total), no gate disposition changed. Temporary
workflow removed at 9544d2213d88da53a0b945ea78d40b3a8ff7e10e; compare
against tested revision shows removal of only the temporary workflow.
Four product/test/capture files changed against baseline; approved HTML
renderer, HTML tests, design contract and receipt owner blobs unchanged.

Private closed v2 TypedDict shape, shared primary field definitions,
strict shape/owner comparison and disabled-evidence projection only.
No live v2 publication, no change to v1 fixture or comparison behavior,
no new dependency or permission management. Terminal-only and missing
policy cannot create v2 candidate. Enabled policy, real receipt-backed
report/CSV references, ordered references and receipt mismatches,
command-owner diagnostic and requiredness truth, exact policy/limits
and coverage mapping remain to be implemented and tested. Do not
advance B13 as a completed B12 handoff or integrate partial candidate
into the feature branch. Continue remaining B12 acceptance, then B13;
B14-B18 publication lifecycle and B4 integration/platform proof remain
mandatory. Local checkout unavailable; standing remote CI fallback.
Split Decision: Follow Existing Split. Anti-pattern check: clear for
reviewed disabled-only slice; shared primary schema, no duplicate
live output route. Review-fix: terminal-only and formatting findings
corrected and validated; B12 cumulative review remains pending.
No main merge, PR, tag, release or material design decision.

## B3 B12 enabled evidence references checkpoint - 2026-12-10

Continued on isolated B12 audit branch from f956ca6e2b98fe5ca02cd228536ad362e7687a12.
Feature baseline 2bc3e11dec55ee915e49f573c5020f95219f0985 unchanged.
Test-first commit 12f50f295ded4eeba4acddd6e203f6b1db87e253:
[RED run 48636206394](https://github.com/recon-labs/recon-core/actions/runs/48636206394),
job 149473130895, 23 intended failures for the missing report receipt
boundary and enabled projection arguments, 153 existing tests passed.
First implementation 6989b358ecfe2d0c69e4cf2179409594736ec3bd and
ca0f28d37a1dab454b219f9103901f3c266ecf74:
[run 48636496174](https://github.com/recon-labs/recon-core/actions/runs/48636496174),
176 tests passed, formatting required correction, mypy passed.

Fresh review found unverified omission/budget metadata accepted despite
valid receipt. Test-first review commits 700a34b9b480e0774e0974e5202279dde998408d
and b80069040a30783da50a354545f402fb6d38a466:
[RED run 48636650455](https://github.com/recon-labs/recon-core/actions/runs/48636650455)
2 intended failures, 177 passed;
[RED run 48636766931](https://github.com/recon-labs/recon-core/actions/runs/48636766931)
3 intended failures, 177 passed. Corrected by deriving typed omission
and budget facts from the validated sealed record in
171831274adfed51b8c5f543430e3bc29c8810b3. Formatting corrections
284797ef5c0797e0e49bc3441d2f6c5f1f28a85c and
e55025de2a15ec69b5f6ec60bfca66b9f9d27e8a; 180 tests passed on
run 48636826345 before final formatting correction. Additional enabled
schema mutation variants in e738797302629e2df97cf305eacc334d55ac7abe:
[GREEN run 48637038215](https://github.com/recon-labs/recon-core/actions/runs/48637038215),
job 149476105571, 188 passed, formatting/lint/type checks passed
(131 source files). Three existing owners reused: sealed retained
records, artifact identity/receipt guard, and shared result projection.
Report-only, CSV-only and combined successful private candidates;
canonical run/report/CSV order and per-check linkage, matching policy,
limits and typed omissions. Synthetic filesystem fixtures are not
production commit receipts. No live v2 publication or new permission
policy. Renderer, HTML tests, design contract, live finalizer and v1
writer blobs match the B2 baseline.

Four new concrete regression anchors (two each in existing artifact
and diagnostic privacy captures), all 554 prior references retained,
558 total; no gate disposition changes. Regression capture metadata
added in 9602ad47b1613255ad657216fbd8954d6960b751,
2d5058fbd1324cd892f135cb264224d633d84db0,
e49aeebfc488f2c40fbab62803c6ec6b6944da01.
Cumulative candidate c4cf2dff7e65a1b6af5da43f529230177794e702,
[run 48637133523](https://github.com/recon-labs/recon-core/actions/runs/48637133523),
job 149476443718, cumulative evidence/artifact/service/CLI tests,
format/lint/type checks, capture validation and changed-path advisory.
Temporary workflow removed at e9188d63853513c7832686b3883e5d54d200451e,
comparison with pinned candidate confirms only workflow removal.
Cumulative run remains in progress at checkpoint; no claim of cumulative GREEN or capture-script success. Inspect pinned run logs before acceptance.

B12 not accepted yet. Failed/unavailable report/detail status and
command-owner diagnostics/requiredness, early/unknown/mixed outcomes,
and cumulative B12/B13 review remain pending. Do not switch live
publication or integrate incomplete candidate into feature branch.
B14-B18 exclusive writer lifecycle, final revalidation and publication,
and B4 actual integration and platform/browser matrix remain mandatory.
Split Decision: Follow Existing Split. Anti-pattern check: clear within
reviewed successful reference slice, reuse existing owners and no
additional permission responsibility. Review-fix: omission/format
findings corrected and targeted GREEN; remaining cumulative acceptance
pending. Local checkout unavailable; approved remote CI fallback.
No main merge, PR, tag, release or new material decision.

## B3 B12/B13 outcome and command truth checkpoint - 2026-12-10

Prior cumulative reference checkpoint c4cf2dff7e65a1b6af5da43f529230177794e702:
[run 48637133523](https://github.com/recon-labs/recon-core/actions/runs/48637133523),
job 149476443718 completed GREEN: 1189 passed, 1 skipped (Windows
junction on Ubuntu), 12 warnings, 148.78s. Format/lint/mypy (131
source files), capture validation, 73 capture-script tests and
changed-path advisory passed. Required Windows/platform proof remains B4.

Continued isolated B12 branch from 1f36808bf58a7eda840ca7ea4e8f087fdba2cfbd.
Test-first commit 14d7fd153a62d892196342751f65d8c51da31cc5:
[RED run 48638216798](https://github.com/recon-labs/recon-core/actions/runs/48638216798),
job 149480287605, 52 expected missing command-owner failures, one
invalid blocked fixture, 208 passed. Initial implementation
b8a601c653c39436dd9ae5b73b0f73d5d7594665 and
3b46fe63ea85395297c49d148eadcf527f7490c9:
run 48638483938, 260 passed, blocked fixture still invalid, format
corrections required. Fresh review found a replaced owner result could
alter the final exit category. Test-first provenance regression commit
1110a2a75889733fd369382e9f7119eff3c25d23,
[RED run 48638764066](https://github.com/recon-labs/recon-core/actions/runs/48638764066):
263 passed, intended category-forgery failure and invalid blocked fixture.
Corrections 0d8e2d13496a23465406ce8abf539b253e66da9f and
0a88f92ac84bd61afb9345e730498487f7414ebb bind the exact command-owner
ServiceResult to the sealed invocation and status sequence, following
existing diagnostic attestation (replacement drops proof).
Blocked fixture corrected without changing model validation; formatting
corrected, four additional anchors recorded in existing capture.

Pinned checkpoint 981c5796ec3e7816147f962a45de381fc6ddfec0:
[GREEN run 48639130167](https://github.com/recon-labs/recon-core/actions/runs/48639130167),
job 149483547686: 265 projection, report and result publication tests
passed; all three changed Python files formatted, lint clean, mypy
131 source files clean, regression capture validation, 73 capture tests
and changed-path advisory passed. 57 new test cases including 40
report failure precedence cases, mixed written/failed, owner-proven
unavailability reasons, 4 command provenance variants. All 558 prior
regression references retained; 562 total, no gate disposition changes.
Temporary workflow removed at 7069c0101927d005deca42056622b6291789da35;
comparison with tested revision confirms only workflow removal.
Approved renderer, HTML regression tests, design contract and v1
writer blobs unchanged. Existing live finalizer function remains
unchanged; new command calculation helper resides in its owner module.
No extra adapter calls, no permission policy, no new public API.

B12/B13 remain pending complete acceptance and cumulative review.
Core feature baseline 2bc3e11dec55ee915e49f573c5020f95219f0985 unchanged.
Continue remaining status dimension coverage and command diagnostic
ordering/combined failure truth (including actual cleanup uncertainty
in writer lifecycle), verify report lifecycle gating and shared detail
fact reuse, cumulative B12/B13 review-fix and full affected validation
before integration. Actual B14-B18 writer fault/receipt publication
and B4 CLI/native/platform/browser conformance remain required.
No partial public v2 publication. Local checkout unavailable; approved
remote CI fallback. Split Decision: Follow Existing Split.
Anti-pattern check: clear within validated private checkpoint; finalizer
owns command decision, projection verifies owner facts, no second live
publication route. Review-fix: replaced owner category and test fixture
findings corrected, targeted GREEN; cumulative acceptance pending.
No new material decision, main merge, PR, tag or release.

## B3 B12/B13 private projection acceptance and integration - 2026-12-10

Continued isolated audit branch from e22d12c83bfb19a4f6e6c4a433e131080ee20316.
Fresh cumulative review found a snapshot candidate without evidence receipts
could bypass verified target lifecycle, and report/JSON detail mapping
needed a shared receipt-backed owner seam. Test-first commit
f3ea87548ae8b15c98280ac6fd865e3f6db36def:
[RED run 48639887089](https://github.com/recon-labs/recon-core/actions/runs/48639887089),
job 149486232953, 11 intended failures (four lifecycle, seven missing
shared mapping), 267 passed including early report-only positive cases.
Fixes 5e5be9c8c377d67d2e91d37b00c38a6799d0015c and
1a12906c2ef86b18dbc421d3af8f7815f32b0784 require verified target even
without evidence receipts, configured absolute report root when enabled,
and reuse exact sealed detail mapping for the report and v2 snapshot.
Shared written facts require actual matching CSV receipts.
[GREEN run 48640171396](https://github.com/recon-labs/recon-core/actions/runs/48640171396),
job 149487256102: 278 passed, format/lint/type checks passed.
Additional acceptance of executed/nonexecuted error, blocked/skipped/
not-executable applicability, valid budget-limited and unknown-total
records, using a canonical multi-record key-family fixture.
[GREEN run 48640503717](https://github.com/recon-labs/recon-core/actions/runs/48640503717),
job 149488452606: 284 passed, formatting/lint/mypy clean.
19 new acceptance cases compared with previous 265-test checkpoint.
Five new concrete regression anchors, all 562 prior references retained
(567 total), no gate disposition changed.

Cumulative candidate 75319cb8296b8240a03692dbe10f6089aa4ab225:
[GREEN run 48640566234](https://github.com/recon-labs/recon-core/actions/runs/48640566234),
job 149488680181: 1265 passed, 1 skipped (Windows junction on Ubuntu),
12 warnings, 152.52s across evidence/artifacts/services/CLI. Four changed
Python files formatted, lint clean, mypy 131 source files clean, regression
capture validation and 73 capture-script tests passed, changed-path
advisory clear. Final reviewed private projection scope has no remaining
actionable in-scope finding. Existing v1 projection/publication tests,
approved HTML renderer, HTML tests, design contract, live v1 writer and
service entrypoint blobs unchanged. All baseline capture references
preserved; 16 new references across B12/B13. Temporary workflow removed
at 3fedf9cfbe3763aabdf2b0208d18c02ad1e3c4b7, removal-only compared with
tested candidate. Clean tree 670816284ecc5155fbbb26b1a841f8ec6e3d960f;
exact tree checked by child commit 618a3830515cb75335ae3a8acb01c20335c4f7a9
(no file difference). Eight non-workflow changed blobs match tested
candidate; leased feature integration f7831350b3fa509eb70b1c6b74b8dae974e9dfef
from prior feature head 2bc3e11dec55ee915e49f573c5020f95219f0985 verified.
Audit branch retained clean for review history.

B12/B13 private schema and outcome implementation accepted and integrated;
this is not live v2 publication, full B3 or milestone acceptance. Future
finalizer must use the shared receipt-verified detail facts for both HTML
and JSON, preserve primary diagnostics and revalidate actual receipts.
B14-B18 still own actual root/namespace preflight, inherited permissions,
exclusive staged writers, cleanup uncertainty, final receipt validation,
JSON-last commit and abrupt/overlap proof. B4 owns sole live finalizer,
CLI/native and full platform/browser acceptance; one Linux-skipped
Windows junction test remains assigned there. No new permission-management
scope or material design decision. Local checkout unavailable; approved
remote CI fallback. Split Decision: Follow Existing Split.
Anti-pattern check: clear within reviewed private scope; existing
structural, evidence retention, artifact and finalizer owners reused.
Review-fix: lifecycle/shared mapping correction cycle completed,
cumulative review of B12/B13 clean; no claim of absent future defects.
No main merge, PR, tag or release.

Next B14: verified output destinations and namespace preflight, following
approved read-only original-component inspection, actual identity comparison,
known mutual reserved namespace conflicts before mandatory target mutation,
independent optional report faults, benign nested roots and no disabled
destination inspection. Test-first against actual filesystem fixtures and
existing v1 target behavior. B15-B18 and B4 remain pending.

## B3 B14 read-only destination observation checkpoint - 2026-12-11

B14 is in progress, not accepted. Isolated audit branch
`audit/m9-2-b14-roots-20261211` starts at integrated B12/B13 feature
baseline b6f3b43b1056f5b15535fcb551496892cd1ecbf4. Feature head unchanged.
First test commit ff9d249b5bd82e73865272e16b647e98c458937a:
[RED run 48736678740](https://github.com/recon-labs/recon-core/actions/runs/48736678740),
job 149818728034: 25 intended missing-preflight failures, 26 existing
tests passed, one Windows junction skip on Linux.
Initial implementation e887e58cda8f6a7aab0b741b959b24c3c21adb7e and
cff75feec1a74349579821db01c7d59063164f09:
run 48736845982, 51 passed, one Windows skip, formatting/lint corrections
required. Actual original path components observed without mutation;
verified parent traversal, existing actual directory identities, planned
missing suffix, traversed ancestor revalidation, reserved bundle and
JSON-leaf conflicts in both roles. Ordinary nested and shared roots
supported, disabled report root never supplied or inspected.

Review found two functional gaps: unknown parent traversal could hide
an already known reserved report bundle prefix, and differently cased
missing configured components could authorize an unproved optional
relationship. Test-first a4fad22fa1f5b65eb45d1006baf81fe1bb160d82:
[RED run 48736933714](https://github.com/recon-labs/recon-core/actions/runs/48736933714),
job 149819541617: two intended failures, 53 passed, one skip.
Corrections c2170c890cd084975b73be4d9c020925ff8a7d22 and
d02b37af3e891855fcafccb7ecfd0e9d744f9904 preserve the actual known
prefix and distinguish unverified case relationships from identity.
Unverified ordinary target alias does not impose new mandatory target
policy; existing v1 writer remains authority where no conflict proved.
Factored component inspection preserves old v1 final identity checks.
Case comparison on missing configured components is only conservative
uncertainty handling, never proof of shared roots.
Run 48737090241: 55 passed, one skip, formatting correction needed.
Broader run 48737274024: 448 passed, one skip, format/mypy/capture/advisory
passed, lint exception naming required correction. Renamed private
exception in 72efc1c723a46da332dfeebf82e494883d4435d4 and
3ac0794f686f4e227ab882a0a95f37822adc4255.

Pinned checkpoint 3ac0794f686f4e227ab882a0a95f37822adc4255:
[GREEN run 48737401005](https://github.com/recon-labs/recon-core/actions/runs/48737401005),
job 149821081775: 448 passed, 1 skipped (Windows junction), 2.98s;
three changed Python files formatted, lint clean, mypy 131 source
files clean, regression capture validation and 73 capture-script tests
passed, changed-path advisory clear. 29 new cases in 11 concrete
anchors added to existing local-evidence-receipt-and-namespace-lifecycle
capture. Prior 567 references retained (578 total), no gate disposition
change. Temporary workflow removed at cd695fd0ee0438e7c821b82062b32d554f3c599b;
comparison with tested candidate confirms workflow-only removal.
No production service or existing v1 writer change, no HTML design
change, no permission-management scope. Local checkout unavailable;
approved remote CI fallback.

Remaining B14: actual enabled evidence-parent and exclusive invocation
namespace planning, complete eligible batch validation before first
file, shared actual-root bundle ownership, canonical generated case
collisions, hardlinks/redirects/actual junction and identity changes,
revalidation across mandatory target preparation, service preflight
handoff before old snapshot invalidation (independent report faults).
Root observations are read-only and revalidated before mutation;
post-mkdir identity transition and writer ownership remain to implement.
Check missing-case relation behavior against actual supported filesystem
semantics during required platform tests. No claim of complete B14,
cumulative acceptance, or hostile-race guarantee. B15-B18 and B4
remain mandatory. Do not integrate partial B14 into feature branch.
Split Decision: Follow Existing Split. Anti-pattern check: clear within
reviewed read-only scope; existing path guard and artifact owner reused.
Review-fix: two functional findings and formatting/lint findings corrected
and revalidated; remaining B14 cumulative review pending. No new material
decision, main merge, PR, tag or release.

## B3 B14 invocation namespace and batch preflight checkpoint - 2026-12-11

Continued isolated B14 branch from a207d05d82b0458b140f1ef5c8c6439440d8edb9;
feature baseline b6f3b43b1056f5b15535fcb551496892cd1ecbf4 remains unchanged.
Test-first commit f638f9665d82096ab574779bf86d69bb9ad44818:
[RED run 48738203322](https://github.com/recon-labs/recon-core/actions/runs/48738203322),
job 149823724837: 26 intended missing-batch-preflight failures,
55 existing filesystem tests passed, one Windows junction skip on Linux.
Initial implementation 6e0c101f363c62e7ed92d7c81d3d15bfe1caeae9:
run 48738365592, 81 passed, one skip, formatting correction required.

Read-only namespace plans reuse the pure retained CSV batch validator,
actual original-component root observations, and generated reserved-name
case-collision guard. Mandatory target preparation precedes namespace
preflight; root observations are checked against the prepared destination.
Same proven root shares a namespace; independent valid groups survive
another group's collision. Reject existing invocation directories or
files regardless of contents, parent collisions, redirects and malformed
late/duplicate/reordered/foreign CSV candidates. Malformed batch is
reported separately from actual file-preflight failure, and no empty
CSV namespace planned. No directory creation, adoption, receipt, stage,
or evidence output file write occurs in this slice.

Fresh review found two defects: earlier namespace could become stale
during later namespace inspection, and an originally unverified target
alias could permit an unrelated prepared target. Test-first review
commit 99587cb8b86ea6261ae4d885a5b214252752f5fc:
[RED run 48738507729](https://github.com/recon-labs/recon-core/actions/runs/48738507729),
job 149824710692, two intended failures, 82 passed, one skip.
Correction 9563a986d30efbc00d17d416a3085c2cdc85a65d binds the original
target path even in the v1 fallback case, and completes all namespace
checks and final revalidation before handoff. Run 48738600325:
84 passed, one skip; formatting and mypy passed, one nested-if lint
finding. Lint corrected at 373232390a5ee9bd263184d0eb3c256c91396282.

Pinned checkpoint 373232390a5ee9bd263184d0eb3c256c91396282:
[GREEN run 48738704321](https://github.com/recon-labs/recon-core/actions/runs/48738704321),
job 149825346059: 477 passed, one skipped (Windows junction on Ubuntu),
2.95s across artifact, HTML and service projection/publication regressions.
Three Python files formatted, lint clean, mypy 131 source files clean,
regression capture validation and all 73 capture tests passed, advisory
clear. 29 new cases, eight new marked anchors in existing artifact
capture; prior 578 references preserved, 586 total, no gate changes.
Temporary workflow removed at c82b9be12ad405ee16cc48462e3a02cac91cea6a;
comparison with tested candidate confirms workflow-only removal.

Remaining B14 before acceptance: service preflight handoff and independent
report fault retention before mandatory snapshot invalidation, check
target/observed prefix changes across the actual preparation boundary,
and review actual directory ownership transition and shared-parent/nested
creation ordering with the approved writer lifecycle. Read-only plans
are not ownership; later exclusive mkdir and stage/commit proof remain
mandatory. Validate actual platform junction and alias behavior in B4.
No public v2 or live evidence writing, no feature integration of partial
B14, approved HTML and existing v1 writer/service unchanged. No new
permission policy or material design decision. Local checkout unavailable;
approved remote CI fallback. Split Decision: Follow Existing Split.
Anti-pattern check: clear within validated read-only batch scope,
reuse path/CSV/receipt owners. Review-fix: two reproduced handoff defects
and formatting/lint findings corrected and revalidated; B14 cumulative
acceptance pending. No main merge, PR, tag or release.

## B3 B14 service preflight and cumulative acceptance - 2026-12-11

Continued isolated B14 branch from 5ebeb66ee98e25768ae804410d9f3b1232e6d5e7.
Test-first service commit 02a466268b709079bba20e29a466011329cb7884:
[RED run 48739486698](https://github.com/recon-labs/recon-core/actions/runs/48739486698),
job 149827926550, 13 intended missing-handoff failures, 104 passed,
one Windows junction skip. Implementation ae81f7cda26be60080970768508c2677ade02f34,
4f2c7edbb2a6f6d77c67c02e30ff0be14a18a52c and
821b2350095cf70f86f87ff5d7c63b54cde4f9ec connects actual run preflight
to existing mandatory target preparation before compiled loading and
retains private observed root/report failure facts in sealed invocation.
Known foreign report-bundle conflict stops mandatory target preparation;
ordinary report-only fault does not stop comparison. Disabled report,
terminal-only and execution-only roles stay uninspected where applicable.
Initial run 48739666637: 117 passed, one skip, style corrections needed.

Fresh review reproduced an observed target replacement at writer entry
could remove a foreign replacement snapshot before post-preparation
proof. Test-first a5452481c40a97dc9f19d2dfcd35317afe521345:
[RED run 48743248789](https://github.com/recon-labs/recon-core/actions/runs/48743248789),
job 149840427306: one intended failure, 117 passed.
Corrections 003380490647715789e887c1d1b00af2e406f1a3,
38f7d409a0b6beecea4ac373b235187a3b2894d7,
d0ba72411f29714228af7c8fa449b85ab7eeb34b and
fda3cd49186b5fe145871d0fec9ae7e5c64f376f reuse shared root transition
proof inside the existing mandatory writer, before mkdir/invalidation
and across later publication; observed ancestor changes rejected without
removing replacement output. GREEN run 48743408209, 118 passed.
Three additional writer tests prove ancestor changes before/after mkdir
and later publication, including unchanged target inode.

Cumulative run 48743603977: 1333 passed, seven failed due to existing
policy regression instrumentation referencing the prior private service
entry point, one Windows skip. No assertions removed; migrated the
instrumentation to actual new entry point and added explicit enabled
report path assertion (6501d331b0611476a99bc7f5226553ff2e133fd6).
Fresh namespace consistency review test commit
4d03adef2a33a4d6c99b29b622425528ee314759:
[RED run 48743872440](https://github.com/recon-labs/recon-core/actions/runs/48743872440),
seven intended failures, 121 passed; actual shared parent relation,
canonical invocation, strict ordered positive ordinals and nonempty
role/root shape enforced in acf8f1d7c3f117dff0fec54e6b792a36e07dfd06.
[GREEN run 48744114180](https://github.com/recon-labs/recon-core/actions/runs/48744114180),
136 passed, format/lint/mypy/capture/advisory and 73 capture tests passed.

Final cumulative candidate bfd8885367996d70452a881d184a1792883004cb:
[GREEN run 48744240244](https://github.com/recon-labs/recon-core/actions/runs/48744240244),
job 149843760433: 1347 passed, one skipped (Windows junction on Ubuntu),
12 warnings, 140.27s, across evidence/artifacts/services/CLI.
Nine changed Python files formatted, lint clean, mypy 131 source files
clean, regression capture validation and 73 capture-script tests passed,
changed-path advisory clear. All 567 B12/B13 references preserved,
28 new B14 anchors, 595 total; 82 additional B14 test cases.
No existing policy assertion removed. Approved HTML renderer, HTML tests,
design contract, v2 projection and live finalizer blobs unchanged.
Temporary workflow removed at f47fcdf645794451a0de186cb3df4687658289d8;
cleanup diff workflow-only. Clean integration tree
26fe04e534527da7c323afaebffd4a0fed593ef5 verified via child commit
58710dfa63c7d24f216c39a1cbc1529f2cb1c833 (workflow-only difference).
Divergent commit comparison uses merge base, not direct tree comparison;
all 12 changed integration blobs individually verified against tested
candidate, inventory exact. Leased feature integration
1c331dcfe5fb85b8af3e98c5f326a51b11376917 from prior feature head
b6f3b43b1056f5b15535fcb551496892cd1ecbf4 verified.

B14 preflight implementation accepted and integrated. Cumulative
review of the bounded preflight scope complete; no claim of hostile
race isolation or complete B3/B4. Actual exclusive directory creation,
shared-parent/nested creation transition, staged file creation and
receipt issuance remain B15/B16 writer responsibilities; B17-B18
final proof and B4 actual platform/CLI/native/browser gates mandatory.
No live v2 evidence publication yet; existing v1 writer behavior
retained with verified destination hardening. Windows junction
and actual platform-specific alias/permission proof remain assigned
to required platform validation. No new permission policy, no material
design decision, no extra native query. Local checkout unavailable;
approved remote CI fallback. Split Decision: Follow Existing Split.
Anti-pattern check: clear within accepted preflight scope; existing
filesystem, service, CSV and receipt owners reused. Review-fix: targeted
and cumulative review findings corrected and revalidated; all affected
gates executed here GREEN. No main merge, PR, tag or release.

Next B15: implement ordinary destination-managed permission inheritance
for persistent evidence output creation, using approved actual normal
directory and exclusive file creation semantics. No chmod/chown/ACL
copying or management, no global umask changes, no weakening private
scratch protections. Actual inherited-mode/ACL comparisons required,
including restrictive and shared destinations. B16 exclusive writer
lifecycle/fault handling follows; do not prematurely activate v2.

## B3 B15 ordinary destination creation primitive checkpoint - 2026-12-11

B15 in progress, not full acceptance. Isolated branch
`audit/m9-2-b15-output-20261211` starts at integrated B14 feature
baseline eadfb02c21cd73559c773979a9ccfcfa912158bd. Test-first
b1a7d22096ddb9b9faebe2470454b7655519ae92:
[RED run 48746099240](https://github.com/recon-labs/recon-core/actions/runs/48746099240)
Linux 9, macOS 10, Windows 9 intended missing-primitive failures.
Implementation f2319e2e4d78c3c9437acef85aa779ac2a7fa89a in existing
artifacts/_paths.py creates ordinary exclusive generated directories
(0777 request) and ordinary exclusive same-directory output stages
(O_CREAT|O_EXCL|O_WRONLY, binary flag where applicable, 0666 request).
Existing parent identity and generated reserved case/name absence
checked before creation. No permission or ACL modification, copying,
deployment detection, umask modification or private scratch coupling
in product. Caller owns the opened descriptor and must prove handle
and path identity, close and handle proven-owned residue in B16.
Initial run 48746199488: all native tests passed; formatting correction.
Actual test fixtures compare ordinary controls, precommit stages and
test-only same-directory replacement for CSV, HTML and JSON. POSIX
027/077, group/setgid and actual macOS inherited ACL; Windows ordinary,
restrictive and shared inherited ACL. Test-only fixture permission
changes, restored test-process umask, parent access unchanged. No
production file creation activated and no claim of full writer commit
or independent-user access proof.

Fresh review found new directory and parent identity could change after
post-mkdir reserved-name inspection. Test-first
7fb09844b10c2501ba4fc2ee7ab34d122fefef7a; initial selector omitted
review cases, corrected at 20a7bbbaa5f3b772b22205683bb62b2e051de4cd.
[RED run 48746483055](https://github.com/recon-labs/recon-core/actions/runs/48746483055):
two intended failures on each native OS, 9 Linux/10 macOS/9 Windows
existing cases passed. Fix 744813d192c5ef5c6f0d37a139a785cabc3b8fbe
rechecks both identities after reserved-name inspection. Run
48746594736: 11 Linux, 12 macOS, 11 Windows tests passed; Linux lint
fixture line length corrected at 0d97dcefdb0790b36c583dc7463e9ccd1411a82e.

Pinned [GREEN run 48746744831](https://github.com/recon-labs/recon-core/actions/runs/48746744831),
candidate 0d97dcefdb0790b36c583dc7463e9ccd1411a82e:
Linux 22.04 job 149852202319 (11 selected permission/creation tests,
520 related artifact/report/projection/service policy tests passed,
one existing Windows junction skipped on Linux); macOS 15 job
149852202692 (12 passed); Windows 2022 job 149852202811 (11 passed).
Formatting, lint, mypy 131 sources, capture validation, 73 capture
tests and changed-path advisory GREEN on Linux. 11 new Linux/Windows
cases, 12 macOS cases; three new capture anchors, 595 prior references
preserved (598 total). Temporary workflow removed at
aaf49e6e86193bce246981b4dd5445315bbff458; removal-only diff.
Existing v1 writer, all three native private scratch modules, approved
HTML renderer and design contract blobs unchanged. No product scope,
permission policy or material design decision changed.

Remaining B15: connect these ordinary creation operations to verified
namespace ownership and staged output lifecycle without duplicating
existing finalizer or v1 writer; preserve shared/nested root creation
identity transition and prove actual product stages and committed
artifacts match ordinary destination controls, including JSON v2 path.
Coordinate B16 fault/cleanup handling, B17 JSON-last and B4 full required
platform/browser/CLI/native gates. Do not prematurely claim live v2 or
full B15 acceptance, or integrate this partial checkpoint into feature.
Existing feature remains eadfb02c21cd73559c773979a9ccfcfa912158bd.
Split Decision: Follow Existing Split. Anti-pattern check: clear within
primitive scope; existing filesystem identity and case guard reused.
Review-fix: two functional identity findings, selector/format/lint
issues corrected and revalidated. Local checkout unavailable; approved
remote CI fallback. No main merge, PR, tag or release.

## B3 B15 verified namespace and actual ordinary output publication - 2026-12-11

Continued isolated B15 at 4bc22885184e696202d891045b74a088da596988,
feature baseline eadfb02c21cd73559c773979a9ccfcfa912158bd. Test-first 256cd0d65d03689424845bc160d95b4e67b49cd9:
RED run 48748227062, Linux 12 intended missing-ownership failures,
11 prior selected tests passed. Implementation d0f1b18cc4dae30931d41190ae62f77968d2e484:
run 48748380612 Linux 23 passed, macOS 25 passed; formatting correction.
Verified exclusive namespace creation preserves actual root roles,
shared physical bundle/alias identity, distinct and ordinary nested
roots; only verified ordinary ancestor identities created by the same
batch may explain missing-prefix transitions. Never adopt foreign
invocation directories. Bind retained records to owner namespace.

Review test a759c0b39f7cd472cc909cee9849fd8d4931f9b8,
RED run 48748580747: Linux two intended failures, 23 passed;
macOS one intended failure and case-sensitive-only case skipped.
Generated evidence parent case conflict from a later authored root
and earlier bundle replacement during later creation fixed at
030a21c9526dc3872a17727d7e12bdc557cd0b84. Run 48748761811 Linux
25 passed, macOS 26 passed and one case-sensitive-only skip.
Retain verified earlier bundles only, independently fail affected roles.

Test-first actual native writer permissions d99a3909812ca640ede6f348da3525183ea46e6f:
RED run 48748963862, Linux three and macOS four intended missing-writer
failures, existing selected tests pass. New narrow shared
artifacts/_output_stage.py owner at 36898995e00197b2b3220a571b7e9120293e3579,
evidence writer 72c9f2caded36a079ed406768ffad3514d4f9a5a, dormant v2
JSON writer 0db47b9cd9f8225b69b456c6f519816f81de22d1. One ordinary
exclusive same-directory stage path for all three persistent outputs,
uses existing pure CSV/HTML encoders, exact retained CSV byte count,
identity checks and atomic replace. V1 implementation source unchanged.
Actual stages (before replace) and committed CSV/HTML/JSON compare with
native ordinary controls in all destination fixtures. JSON permission
test uses synthetic writer-only payload, not complete public v2 schema
acceptance. Actual renderer is unchanged. Initial native run 48749172305:
Linux 28 passed, macOS 30 passed/one skip, Windows 27 passed/one skip;
Linux formatting corrected. No public finalizer activation.

Review found over-limit chunk could be written to an output-visible stage
before byte-count disagreement was raised. RED test 9792da490e14081f8a50af61d1312c952a4abfcc,
run 48749503600 Linux one intended failure, 28 passed; observed excess
stage bytes before cleanup. Corrected before-write guard at
4ae2ad75f95e6c40686a46df5e3653a7a0b0852c. All 595 B14 capture
references retained; 11 added, 606 planned/registered total.

Final candidate fd0e5d5bee46e6806925966da9cfecfc10fad805, run
[48749774873](https://github.com/recon-labs/recon-core/actions/runs/48749774873).
Observed job evidence: [{"name":"ownership (macos-15, 3.11)","job":149862356147,"summary":["31 passed, 1 skipped, 65 deselected in 2.67s"]},{"name":"ownership (ubuntu-22.04, 3.11)","job":149862356501,"summary":["29 passed, 65 deselected in 0.73s","All checks passed!","Success: no issues found in 132 source files","1376 passed, 1 skipped, 12 warnings in 144.21s (0:02:24)","Regression capture validation passed.","73 passed in 1.50s","Regression capture decision advisory: no missing decisions found."]},{"name":"ownership (windows-2022, 3.11)","job":149862356580,"summary":["28 passed, 1 skipped, 65 deselected in 2.31s"]}].
All three selected native jobs and cumulative Linux gates GREEN.
Clean integration tree a6f8df72b3f5fe25a9bdc6aac9da21ae1e562562,
verification child 763a3b44cef5602f47410474a97e9f6c179f922e differs from
tested revision only by temporary workflow removal. All eight changed
integration candidate blobs match tested revision; no old capture
reference removed. Leased feature integration e09cd087133168120f0702e826b11c1cafbf8c65 succeeded; audit workflow removed 8544cdd4ee7dbf413b9fdc2ebf154ec623cce87c. B15 accepted within the planned ordinary creation/permission scope.
Split Decision: narrow new shared stage split within existing artifact
ownership; three writers need one ordinary stage implementation, separate
from path inspection, serialization and evidence role ownership. V1
kept unchanged by approved compatibility requirement. No new permission
management, umask change, ACL modification or material design decision.
Anti-pattern check: reused existing path guard, serializers, receipts
and result writer boundary. Review-fix: three functional findings
reproduced and corrected; prior two B15 primitive findings also fixed.
B16 remains mandatory for comprehensive IO/short write/flush/close/
identity-loss/cleanup uncertainty faults, B17 receipt and JSON-last
truth, B18 overlap/abrupt exit, B4 actual native platform/CLI/browser
acceptance. No hostile concurrent writer guarantee. Local checkout
unavailable; approved remote CI fallback. No main merge, PR, tag or release.

## B3 B16 stage fault and cleanup checkpoint - 2026-12-11

B16 in progress; isolated branch `audit/m9-2-b16-faults-20261211`
from B15 feature head c28fa6e3ef559b8de2fc56a2a4ea3946715f2793.
Verified P5 readiness/implementation approval and prior permission
boundary in public/companion prework; no material change.
Test-first 6317410541ebfdd79dd1a6199a47cbd846adb763:
[RED run 48751870402](https://github.com/recon-labs/recon-core/actions/runs/48751870402),
job 149869372953, three intended failures, 134 passed, one Linux
Windows-junction skip. Seven injected IO points (exclusive open denied,
fdopen, ENOSPC write, short write, flush, stream close, replace) and
four cleanup uncertainty cases (replaced leaf, hardlink, replaced
parent, denied unlink) initially passed. Three failures reproduced
a changed stage before cleanup, changed stage before commit and
late foreign final leaf before commit. Fix f825934247929d2bd249f4ce33854002484782ac:
repeat owned stage/final inspection after final destination check,
without claiming atomic compare-and-delete or hostile race protection.
Formatting correction 7fdef073d59ed940c03b2558953502d6865f6ac6.
[GREEN run 48752028041](https://github.com/recon-labs/recon-core/actions/runs/48752028041),
job 149869905180: 137 passed, one skip, formatting/lint/mypy GREEN.

Fresh review found stream close before releasing handle can leak a
descriptor and a descriptor-close fault can bypass confirmation.
Test-first e8b8ea44f475347dba69cc73be1251b311d6344f:
[RED run 48752199298](https://github.com/recon-labs/recon-core/actions/runs/48752199298),
job 149870493018: two intended failures, 137 passed, one skip.
Fix bd386a5291f130b7062f6443b548c448fbb44b50 retains single descriptor
ownership with closefd=False, closes explicitly once, does not retry an
uncertain close, and preserves cleanup uncertainty. Test style
correction 641158e6353095869978d697e91d17b9c3791bd0.

Pinned cumulative checkpoint fb7fed0bfa7da88309d0acb17b1e60ffeb9f81a1:
[GREEN run 48752394950](https://github.com/recon-labs/recon-core/actions/runs/48752394950),
job 149871146830: 554 passed, one Windows junction skip on Ubuntu,
4.08s across artifacts, HTML, service projection/publication/policy.
Formatting/lint clean, mypy 132 sources, capture validation and
73 capture-script tests passed, advisory clear. 16 new test cases,
six new capture anchors, prior 606 references preserved, 612 total.
regression_capture_decision: row-added (existing capture extended).
Temporary workflow removed at 3c1d78285c8bfd58b81b6da84bbe6cc55133cade,
removal-only comparison. Feature branch unchanged; only shared stage
source, existing artifact tests and capture metadata changed.
Split Decision: Follow Existing Split. Anti-pattern check: existing
stage/path/receipt owners, no permission policy or v1 writer changes.
Review-fix: five functional findings reproduced, fixed and revalidated;
format/lint findings fixed. B16 cumulative acceptance not yet complete.

Remaining B16: actual directory creation failures and verified
invocation-residue cleanup; complete file identity/open/handle failure
matrix and compound cleanup failures (including actual buffered stream
closure semantics, non-retry uncertainty, failure before ownership
proof); keep safe fault facts through owned namespace/CSV/report
publication and command diagnostic handoff. Preserve committed siblings
and prior/foreign bundles, no recursive cleanup. Native Windows/macOS
fault tests, cumulative affected suites and review-fix mandatory.
B17 receipt/JSON-last, B18 abrupt/overlap and B4 full validation remain.
No live v2 activation or integration of partial B16. Local checkout
unavailable; approved remote CI fallback. No merge to main, PR, tag or
release. No material design or permission-management decision changed.

## B3 B16 directory creation failures and verified residue cleanup checkpoint - 2026-12-11

Continued isolated B16 branch at eb078bb939e7b0b78e90bc29f8b2941d801c74b4.
Feature baseline c28fa6e3ef559b8de2fc56a2a4ea3946715f2793 unchanged.
Test-first 1dffd4366f9f19d14e6c2d80acab31525ae2b26b,
[RED run 48804434201](https://github.com/recon-labs/recon-core/actions/runs/48804434201),
job 150050841403: ten intended missing-behavior failures, 139 passed,
one Windows junction skip on Ubuntu. Injected mkdir access denial,
ENOSPC, post-mkdir proof loss, handoff failure and denied cleanup.
Verified empty-owned invocation removal, preservation of nonempty
foreign or committed content, replaced directory and prior bundle.
Implementation 34c0c0b340079ac3e6bbe19e48fe62b48d8bc2c2 and
dc794cf76cc19ab26efbd8813361cceaed84436e distinguishes creation fault
before successful mkdir from uncertainty after mkdir; claims failed
namespace cleanup only with verified parent and owned invocation identity.
Nonrecursive rmdir only; never remove configured roots or reusable
evidence parents. Empty-owned namespace cleanup seam is for use after
all applicable writers fail; retained successes are not rolled back here.
Role-specific safe cleanup-uncertainty facts carried in owned batch;
independent report/CSV groups remain eligible. Actual finalizer wiring
and JSON-failure rollback not implemented here.
GREEN run 48804674716, job 150051698706: 149 passed, one skip,
format/lint/mypy GREEN.

Fresh review reproduced two late parent replacement defects (present
invocation child transplanted to changed parent, false confirmed absence
after parent replacement). Test-first a1b3076e75bbd7712043afcebdfbd74d644bd070,
RED run 48804901865, job 150052489334: two intended failures,
150 passed, one skip; shared-alias role uncertainty sibling passed.
Fix 61e83634b60a94f66fb29e839fd07b8c319fc012 revalidates parent after
reserved-entry inspections before rmdir or confirmed absence; test lint
fix 194ba5cd7404d22b81bd128cf545da326d6a4d4c.
Thirteen additional cases, four new capture anchors; all previous
612 references retained, 616 total. regression_capture_decision:
row-added (existing capture extended).

Pinned checkpoint 61b9630be1db9d4d6bb6c2686aadd3c77a4fb82b,
[run 48805127017](https://github.com/recon-labs/recon-core/actions/runs/48805127017).
Native and cumulative results actually observed: [{"name":"cleanup (windows-2022)","id":150053289195,"status":"completed","conclusion":"success","lines":["29 passed, 94 deselected in 0.86s"]},{"name":"cleanup (macos-15)","id":150053289800,"status":"queued","conclusion":null,"lines":[]},{"name":"cleanup (ubuntu-22.04)","id":150053289860,"status":"completed","conclusion":"success","lines":["29 passed, 94 deselected in 0.37s","567 passed, 1 skipped in 2.97s","All checks passed!","Success: no issues found in 132 source files","Regression capture validation passed.","73 passed in 1.03s","Regression capture decision advisory: no missing decisions found."]}].
Linux cumulative and Windows native checks GREEN; remaining native result not yet confirmed. Temporary branch-filtered workflow retained until all native outcomes are reviewed; do not claim full native acceptance.
B16 remains in progress. Split Decision: Follow Existing Split.
Anti-pattern check: existing filesystem guards, evidence namespace
owner and stage owner retained; no recursive cleanup, retry, copy,
permission changes or extra publication path. Review-fix: two new
functional defects corrected and validated on Linux; test style fixed.
No new material permission or design decision. Local checkout unavailable;
approved remote CI fallback. Existing feature branch and live v1
unchanged; approved HTML untouched. No main merge, PR, tag or release.

Next: complete compound stage/open/handle/cleanup faults and actual
owned publication result aggregation, retain per-role failure and
cleanup uncertainty through the one finalizer's diagnostic handoff,
prove successful sibling/independent publications preserved. Validate
all remaining B16 native and cumulative gates and review-fix before
feature integration; B17 final receipt/JSON-last truth and B18 overlap
remain separate. Do not activate public v2 before B4.

## B3 B16 compound CSV publication and cleanup diagnostic checkpoint - 2026-12-11

Continued isolated B16 from aa644fe4e6cdc0ed545d1b09e1df6f4b2798bae0.
Feature baseline c28fa6e3ef559b8de2fc56a2a4ea3946715f2793 unchanged.
Previously queued macOS 15 directory/stage run 48805127017, job
150053289800, completed GREEN 29 passed. Previous three-platform
stage/directory checkpoint fully verified.

Test-first commits 319b2caa07b0b45bbebc55e7157c499d1d6bfa79 and
75a9b1c68d1a68f69743aa8477f6d1072ca3bb03. RED run 48805900510
macOS job 150056023154 nine intended failures, 29 passed. Independent
RED run 48806055530, Linux job 150056582407, nine artifact failures
(29 passed) and seven intended missing cleanup diagnostic failures.
Missing batch aggregate and absent-stage false confirmation reproduced.
Fix 982d9820530ac7acc6717c767624b2f6720fba1c revalidates destination
during absent-stage cleanup. 5367d32f7a52bb5e6a6f1221c81a0a6fc0690c9d
adds owned CSV batch publication facts (verified receipts, ordered
failed refs and cleanup-uncertain refs), continues independent records
once each, retains successful committed siblings, removes empty
CSV-only invocation bundle after all writes fail where verified, keeps
shared report namespace available. Compound replace/cleanup failures
and unknown handle identity preserve unverified stage residue.
Existing sealed outcome/command owner extended at
69225f0439494d4bdb20b691d8ab384ea468f4aa and
25675799086dfd55bfcc641c508f9907a359ff25: fixed safe
RC_EVIDENCE_CLEANUP_UNCERTAIN diagnostics adjacent to failed role,
required/optional severity and prior primary category preserved.
Reject uncertainty for nonfailed, foreign, duplicate, bool or disabled
role. Strict projection command owner binding and count extended.
No actual public v2 activation, no full report writer aggregation
or finalizer invocation yet. GREEN functionality run 48806228505:
Linux 38 artifact, seven diagnostic and 583 cumulative tests passed,
Windows selected tests GREEN. Formatting/lint/capture corrections
required. Existing capture extended; no removed assertions.

Fresh review expanded existing artifact test at
6967e838bbecdd14af6aa2aa8a58a18d217fd3a6:
one-shot partial write then denied cleanup, sibling preserved (two
new variants), and late parent replacement during second absent-stage
inspection. RED run 48806795529 Linux job 150059225330: one intended
failure, 40 passed, seven diagnostic passed. Corrected final
destination verification at 224db58ad56f4ba4c3582e2f9e7d5f8a8ab3e05e.
Formatting/lint corrections applied, retained existing detail lookup
instead of repeated dictionary construction for cleanup ref validation.
No change to safe wording. 19 additional cases (12 artifact, seven
diagnostic); four new capture anchors, all 616 previous references
preserved, 620 total. regression_capture_decision: row-added.

Pinned checkpoint f0b7d566f5f383ded0f71c9655cf42005e4055e8,
[run 48806997376](https://github.com/recon-labs/recon-core/actions/runs/48806997376).
Observed actual results: [{"name":"cleanup (windows-2022)","id":150059949171,"status":"completed","conclusion":"success","lines":["41 passed, 94 deselected in 1.19s"]},{"name":"cleanup (macos-15)","id":150059949553,"status":"queued","conclusion":null,"lines":[]},{"name":"cleanup (ubuntu-22.04)","id":150059949765,"status":"completed","conclusion":"success","lines":["41 passed, 94 deselected in 0.65s","7 passed, 138 deselected in 0.42s","586 passed, 1 skipped in 4.08s","All checks passed!","Success: no issues found in 132 source files","Regression capture validation passed.","73 passed in 1.57s","Regression capture decision advisory: no missing decisions found."]}].
Linux cumulative, selected Windows and diagnostic gates GREEN; current macOS revision pending. Earlier macOS stage/directory matrix GREEN. Temporary branch-filtered workflow remains for validation; do not claim current matrix complete.
Split Decision: Follow Existing Split. Anti-pattern check: existing
stage, namespace, command/projection ownership retained, no duplicate
writer or diagnostic path; no permission policy, approved HTML or
live v1 change. Review-fix: initial absent-stage false confirmation
and second-inspection residual defect reproduced and corrected,
style issues corrected and validated. Local checkout unavailable;
approved remote CI fallback. No main merge, PR, tag or release.
B16 remains isolated and in progress, not full acceptance.

Next: complete report publication outcome aggregation and actual
writer-to-command diagnostic handoff (including shared CSV/report
failure and cleanup uncertainty and report prepare vs write failure).
Keep successful committed siblings, verify no receipt for failed file,
and review failure after commit but before receipt verification.
B17 final receipt/JSON-last proof and JSON-failure owned rollback,
B18 abrupt/overlap remain separate; no live v2 until approved B4.
Complete native and cumulative gates, review-fix before integration.

## B3 B16 actual writer-to-command handoff and cumulative candidate - 2026-12-11

Continued isolated B16 from ee598c538e68643b7202131a9b3a2d7cd4ab74e5;
feature baseline c28fa6e3ef559b8de2fc56a2a4ea3946715f2793.
Test-first 8cf32ef63d6cdf2b0d6392ed812e854b90124775:
[RED run 48808344032](https://github.com/recon-labs/recon-core/actions/runs/48808344032),
Linux job 150064769389: 16 intended missing-handoff failures,
seven earlier diagnostic tests passed, 41 artifact fault tests passed.
Implementation de2095f9e71ee8a7c746cb00d6624c784d6a5016 adds actual
report result aggregation at existing evidence owner; distinguish
unavailable safe-view preparation from failed destination/render/write,
carry cleanup uncertainty, remove only verified empty bundle without
successful siblings; shared report preserves committed CSVs. Immediate
post-commit receipt proof failure becomes safe publication failure and
uncertainty, never remove unverified final entry. Private service helper
6879066c6303b2a17ffda9934ce8d683e01f198e uses existing trusted retained
records, batch preflight/ownership, CSV writer, report projection/
receipt context, renderer and single command owner. No alternate public
finalizer, JSON commit, post-seal native work or live v2 activation.
b3b939765c5530039dbe69377701e5aad2d6dbc9 extends report cleanup
diagnostic proof to unavailable preparation with observed cleanup
failure, retaining existing approved message/severity and strict
role/status binding. The caller must supply observed project directory
and identity for safe report references; actual context-to-finalizer
handoff remains B17/B4 integration, not fabricated from configured roots.
Initial run 48808661637: 23 diagnostic/handoff tests, 41 artifact
fault tests, 602 related cumulative passed; formatting/capture issues
corrected. No prior assertions removed.

Review expanded actual integration with all CSVs failing, all output
failing, renderer error and replaced committed CSV leaf
(222ef21e99758ffb52706e4d48abbe93a6acd125).
Test-first fe365c5a20b82d7c700ced27eac77218e5245692:
RED run 48809038295 Linux job 150067159314, one intended
lost-receipt-proof failure, 41 existing artifact tests and 31
diagnostic/handoff tests passed. Fix be5218b080e48bfbe5e4f7ff6b36f23e59b68496
rechecks committed reserved leaf after final bundle identity check,
using existing guard for CSV and HTML, reports uncertainty without
deleting replacement. Report-only actual tests 124fedd1df0f3f5e963c503dece4e5a4b482c1bb
cover disabled/optional/required, known empty/unknown scope and
preexisting collision, prior validation category retained.
37 additional cases this slice, 85 total additional Linux B16 cases;
three new capture anchors this slice, 17 total B16 anchors,
all 606 B15 references retained, 623 total. Existing test assertions
in both changed test files preserved (line inventory verified).
regression_capture_decision: row-added (existing captures extended).
Cumulative run 48809376502, Linux job 150068339793:
42 selected artifact fault tests, 43 actual writer/diagnostic tests,
1461 passed, one Windows junction skip on Linux, 12 warnings, 141.04s
across evidence/artifacts/services/CLI. Typing 132 source files,
capture validation, 73 capture tests and advisory GREEN. Formatting
and line-length test issues only; exact style correction
b150f02fa8f7460b25f8290cae970bd81322a181. Windows job 150068339768
42 + 43 passed.

Pinned final candidate b150f02fa8f7460b25f8290cae970bd81322a181,
[run 48810039259](https://github.com/recon-labs/recon-core/actions/runs/48810039259).
Actually observed results: [{"name":"cleanup (ubuntu-22.04)","id":150070662154,"status":"completed","conclusion":"success","lines":["42 passed, 94 deselected in 0.63s","43 passed, 138 deselected in 1.08s","1461 passed, 1 skipped, 12 warnings in 149.04s (0:02:29)","All checks passed!","Success: no issues found in 132 source files","Regression capture validation passed.","73 passed in 1.36s","Regression capture decision advisory: no missing decisions found."],"steps":[{"name":"Native B16 stage and directory fault tests","conclusion":"success"},{"name":"Actual writer and cleanup diagnostic validation","conclusion":"success"},{"name":"Related artifact and projection regression suites","conclusion":"success"},{"name":"Format lint and typing","conclusion":"success"},{"name":"Regression capture and advisory","conclusion":"success"}]},{"name":"cleanup (windows-2022)","id":150070662503,"status":"completed","conclusion":"success","lines":["42 passed, 94 deselected in 1.72s","43 passed, 138 deselected in 3.55s"],"steps":[{"name":"Native B16 stage and directory fault tests","conclusion":"success"},{"name":"Actual writer and cleanup diagnostic validation","conclusion":"success"},{"name":"Related artifact and projection regression suites","conclusion":"skipped"},{"name":"Format lint and typing","conclusion":"skipped"},{"name":"Regression capture and advisory","conclusion":"skipped"}]},{"name":"cleanup (macos-15)","id":150070662828,"status":"queued","conclusion":null,"lines":[]}].
Clean tree 674c82152e1e75c4b5d94512e5b5f16f9d5ecd4a,
verification child e22c28006be4f9807d2f70a9f3752906802d140e compared
to tested revision shows temporary workflow removal only. Candidate
70712e5ff7cb0c2ab1089d2f7bb2c0fd94cef847 parent B15 feature baseline; exact 10 changed blob
hashes individually verified, inventory exact, no CI workflow
change in integration candidate. B16 implementation and review checkpoint not yet accepted: final native matrix/cumulative completion not all confirmed. Candidate prepared but feature branch unchanged; temporary workflow retained. Confirm exact pinned run and remove only temporary workflow before leased integration. Do not reimplement or restart B16.
Approved HTML renderer/tests/design, existing JSON writer, RunService
entrypoint and private Windows/macOS scratch modules byte-identical
to B15. Split Decision: Follow Existing Split. Anti-pattern check:
existing shared stage and artifact ownership, report renderer and
command owner reused; no duplicate execution/finalizer, retries,
recursive cleanup, permission policy, or new material design decision.
Review-fix: latest committed-leaf proof defect reproduced, corrected
and targeted validation passed; all earlier functional findings retained.
No hostile race/power-loss guarantee. Local checkout unavailable;
approved remote CI fallback. No main merge, PR, tag or release.

Next: Complete final pinned B16 CI acceptance, then integrate prepared exact candidate and synchronize acceptance.
B17 must wire actual project context identity through the existing
invocation lifecycle and one finalizer as required, verify receipts
before report and final JSON, handle JSON failure and known-owned
rollback without claiming success or rewriting prior evidence, preserve
cooperative last replace semantics. Review report root binding and
actual independent volume proof within B17. B18 abrupt/overlap and B4
full native/CLI/browser acceptance remain mandatory. Keep v2 dormant
until planned B4.

## B3 B16 final acceptance and B17 handoff - 2026-12-11

Final pinned run [48810039259](https://github.com/recon-labs/recon-core/actions/runs/48810039259) on b150f02fa8f7460b25f8290cae970bd81322a181 is completed/success. Rechecked native jobs and logs: Linux 150070662154 (42 artifact + 43 diagnostic tests; 1461 cumulative passed, 1 platform-specific skip, 12 warnings; format/lint, mypy 132 source files, capture validation, 73 capture tests and advisory GREEN), Windows 150070662503 (42 + 43 passed), macOS 150070662828 (42 + 43 passed). Previous macOS queue blocker resolved. All 623 recorded regression references retained. No new tests or behavior in this acceptance-only iteration.

Reverified all ten changed candidate blobs against the tested revision; exact matches. Tested revision differs from candidate inventory only by the temporary workflow. Audit branch cleanup 8bbf93641229f655cd06cdde9483d1f694741204 removes only .github/workflows/m9-2-b16-directories.yml. Maintainer authorized next action; leased fast-forward from c28fa6e3ef559b8de2fc56a2a4ea3946715f2793 to 70712e5ff7cb0c2ab1089d2f7bb2c0fd94cef847 succeeded. B16 accepted within its approved private publication failure/cleanup scope; live v2 remains dormant. No main merge, PR, tag or release. Local checkout unavailable; approved API/CI validation fallback. Acceptance documentation only after the validated product integration.

Split Decision: Follow Existing Split. Anti-pattern check: clear within the acceptance-only scope; exact reviewed product blobs reused, no new owner, execution path, permission policy or renderer change. Review-fix: clean for this acceptance-only checkpoint; final native proof closes the previous pending gate, earlier functional review fixes remain in the candidate. No new material decision or scope reduction. regression_capture_decision: row-added (existing B16 additions retained; no new capture required for documentation-only acceptance).

Next B17: test-first actual project context and identity handoff through the existing invocation lifecycle and single finalizer; revalidate receipt ownership before report and JSON, prove report root binding and independent-volume behavior, JSON-last publication, failure truth and verified owned rollback. B18 abrupt/overlap and B4 full native/CLI/browser acceptance remain mandatory. Preserve prior evidence, v1 behavior and approved HTML design; no live v2 before B4. Review-fix and cumulative validation required.

## B3 B17 first receipt revalidation slice - 2026-12-11

B16 accepted feature baseline d643579875d3995f6d7dd100b8ed3becb151e054 remains unchanged. Isolated audit branch audit/m9-2-b17-receipts-20261211. Source review identified late reserved-leaf drift after final context verification, in both snapshot receipt verification and report reference generation. Test-first f5473409e7a2b70bc4b0f11067b041db5f8cfcf4; capture registration 337f6e89465e3d3cb79b160703f22e97bf190b39; RED workflow 02a0dd02e426548b1da045d968951d279064280b, run 48827316889, job 150131976433: six intended DID NOT RAISE ValueError failures (missing/replaced CSV or HTML during final destination check, missing/replaced CSV during report final project check), three unchanged-file controls passed; related suite 6 failed/378 passed including controls. Regression capture validation, 73 capture tests, advisory, formatting/lint and mypy GREEN in RED run.

Correction fb83d25c33e136e84fbd0e400dc0405625119d00 in existing artifact receipt owner: move final batch reserved-name scans after final context guards and recheck actual leaf identity/size and CSV receipt binding. Reuse existing receipt verifiers, retain bounded directory scan count (no per-leaf directory scans). Foreign replacements untouched. No finalizer activation or public behavior change. GREEN run https://github.com/recon-labs/recon-core/actions/runs/48827520089 job 150132705335: nine selected tests passed; 384 related projection/artifact/HTML tests passed; formatting/lint/mypy 132 source files passed; regression capture validation, 73 capture tests and decision advisory passed. Exact feature-to-tested-head comparison: only artifact owner, appended test cases, one capture node, isolated temporary workflow changed. Capture reference count 624 (623 B16 + one B17 reference); no baseline assertion removed. Tests use synthetic receipt fixtures over real filesystem entries, not a claim of actual end-to-end publication. Linux-only proof for this slice; native platform/cumulative B17 gates still required. Local checkout unavailable; approved API/CI fallback.

Split Decision: Follow Existing Split. Anti-pattern check: clear within slice; existing receipt checks and batch scan reused, no second finalizer or permission policy. Review-fix: clean for narrow reproduced defect and related GREEN suite; full B17 responsibility and cumulative review pending. No material design decision or scope reduction. regression_capture_decision: row-added (existing artifact receipt record extended).

Next B17: retain actual project identity through sealed invocation lifecycle and validate report-root binding; cover late receipt faults across writer handoff, actual independent-volume behavior where supported, JSON-last commit with verified owned rollback on required JSON failure, then native/cumulative review-fix. Preserve live v1 and approved report design; no public v2 activation until B4. Temporary workflow remains only on isolated audit branch for further B17 validation, remove before integration. No integration, main merge, PR, release or tag yet.

## B3 B17 actual project identity handoff - 2026-12-11

Continued from isolated checkpoint fa325b76388fc9b9ea404208e36774200f6ddd64; accepted feature baseline d643579875d3995f6d7dd100b8ed3becb151e054 unchanged. Test-first 453ef4aadf11fe672a71d53f2b5a790b82778ffb and 04e62de6f00b522aea5a92ab75f5c5f11fad9800, capture eb55ecd368969a6bb745add2f910355eeebfac69. RED revision 92d49f5b93675a48957eb0c9e59094f9d4b6b30c, run 48832149053 job 150149125701: four intended missing sealed project observation failures, eight existing policy cases passed, 384 related cases passed. Implementation aa638911f60a6460e37ddb4383b6a0e8960aed6c, 909dc2e7d31f21da195cf238ba49c6e20d0fac1e, b655dd401cfe59e0b947e7c22355a1821212391d retains observed actual discovered project root before destination preflight in existing invocation and sealed outcome; only observes for enabled report. Unavailable observation is report preparation unavailability, not an execution admission failure. Private actual writer consumes sealed observation, not independent caller-supplied path and identity. Existing writer test fixtures migrated to sealed observation without assertion removal. Initial GREEN 8a3bc661dccc94917be2e923f23545043d4e5bc2 run 48832413427: 12 policy and 384 related cases, nine earlier B17 tests, formatting/lint/typing and capture GREEN.

Review-fix identified late CSV drift during the second project context guard after report reference verification. Six test-first cases 776d51036a7713f0b8b3dc8eb81bde6765cca287, capture 9031c9401d95a3f131f19a65de09c4d99b92be37. RED run 48832705837 job 150151095174: two intended missing/replaced second-guard failures (report incorrectly written), 388 related cases passed. Correction a4ee5e6475bf2c11d31af6f2b8200d2583b3f3d1 and fda85256ae29aada01dfd71b8c6a207fe1e4e22f binds project observation to the existing report receipt context and verifies it before final reserved CSV leaf checks; no extra guard after reference preparation. Actual report writer refuses stale context, preserves independent CSVs and foreign replacement files; no report reference issued after observed receipt loss. No new permission management or change to approved report renderer/design or public v1 result behavior. Final pinned GREEN revision fda85256ae29aada01dfd71b8c6a207fe1e4e22f, run https://github.com/recon-labs/recon-core/actions/runs/48832869982 job 150151683880 completed success: nine earlier B17 selected receipt tests passed; 12 project policy/invocation tests passed (four new); 390 related receipt/artifact/report tests passed (six new review cases); format/lint, mypy 132 source files, capture validation, 73 capture tests and advisory passed. Counts overlap (nine selected in related suite). Two new capture references, 626 total from B16 623 plus B17 three. Ten additional cases this slice, 19 B17 total. Exact comparison from prior checkpoint: four product files, two test files, one capture file, isolated workflow only. Review-fix clean for reproduced ordering defect and tested context slice; cumulative B17 review pending. Split Decision: Follow Existing Split. Anti-pattern check: clear in slice, reused existing artifact observation, invocation and report receipt owners, no second finalizer. No material decision or scope reduction. regression_capture_decision: row-added (existing artifact rows extended).

Next: B17 configured report-root receipt binding across actual root replacement/alias and independent-volume proof, late receipt loss classification across writer handoff, JSON-last commit and verified owned rollback when required JSON fails; full native/cumulative B17 gates and review-fix before integration. Project identity handoff uses actual project loading and actual private report writer; no public v2 activation. Local checkout unavailable, approved API/CI fallback; Linux only for this slice. Temporary workflow remains isolated for continuation, remove before integration. B18/B4 remain required. No main merge, PR, release or tag.

## B3 B17 configured report-root binding and independent volumes - 2026-12-11

Continued from isolated checkpoint 0cb6fdb9126e18a45b495d287eed6aab3c4b940b; accepted feature baseline d643579875d3995f6d7dd100b8ed3becb151e054 unchanged. Test-first 356568e139326b8d4954c0344f556ac11d177bc5 and 778d270cad8c5c28acab99508cca227ad41d7e06, capture 83d67fb361b4e4296a1a0673dc485b7f9d23e0c1. RED revision 58425f1c5294252885598bd885b52a59b88742ab run 48837934099 job 150169666941: three intended DID NOT RAISE ValueError failures for replaced report root, failed plan and missing plan; unchanged-root control and actual independent-volume test passed. Related suite three failed/392 passed. Formatting correction recorded separately. Fix 562b98eb252452ebc746aecf0b412c776453c7aa and 8a70a1a1b16837df042ac9d2b0813efcd15806df binds final report receipt to invocation root plan, verifies observed root extension and actual root identity, requires owner's completed observation for previously missing root. Synthetic fixture supplies observed preflight roots; previous assertions retained. Initial GREEN 037c9eff0dcb1d4af28a42c51b466b143b168d41 run 48838234906 job 150170734996: five selected passed, 395 related passed, 12 policy tests, format/lint/typing and 73 capture tests/advisory GREEN.

Actual Linux volume proof: target and report directories on distinct st_dev (runner temporary filesystem and /dev/shm); actual cross-device os.replace negative control raised EXDEV, left source intact; actual private CSV, HTML and JSON writers committed via same-directory stages in CSV1/CSV2/HTML/JSON order, root-relative text locator not a misleading href, no absolute path disclosure or stage residue. No mocked device identity, no skipped proof in Linux run. No universal mount or Windows/macOS cross-volume support claim; platform without suitable fixture skips this specific proof explicitly. Private JSON writer exercised after candidate validation, not the still-pending single finalizer integration/rollback path. No public v2 activation.

Review-fix identified late bundle replacement retaining original file identities. Six test-first cases 7077e045ad167e8ee17bbd4d8e4d9cc86c8db6fa, capture d4d7b1fa23eb6e099a963cbbce78da171056e8ab. RED run 48838431791 job 150171432230: three intended failures (CSV snapshot, HTML snapshot, report link), 398 passed related; unchanged controls pass. Correction 89902ff897658bfeaccf113e8bc7c17dacf15a3e reorders existing bundle identity guards after final project/destination checks and before final leaf verification, preserving batch scan design. Final pinned GREEN 89902ff897658bfeaccf113e8bc7c17dacf15a3e run https://github.com/recon-labs/recon-core/actions/runs/48838607311 job 150172071880 completed success: nine earlier B17 receipt tests, 12 policy tests, five root/volume tests, 401 related projection/artifact/report tests (includes selected receipt and root/volume cases; no skips), formatting/lint, mypy 132 files, capture validation, 73 capture tests and advisory all passed. Eleven new cases this slice, 30 B17 total. Three new capture references, 629 total (623 B16 plus six B17). Exact comparison to prior checkpoint: artifact owner and projection owner, existing test module, one capture file and isolated workflow only. Split Decision: Follow Existing Split. Anti-pattern check: clear within slice, existing identity and staging owners reused. Review-fix clean for reproduced defects and tested scope, full B17 review pending. No new material design decision, permission policy or approved HTML design change. regression_capture_decision: row-added (existing artifact receipt record extended).

Next B17: late receipt loss classification across writer handoff, required JSON-last commit and verified owned rollback on failure through existing finalizer, native/cumulative validation and review-fix before acceptance. Preserve prior bundles, cooperative last-replace semantics, live v1, no public v2 activation until B4. Local checkout unavailable, approved API/CI fallback. Linux-only validation for this slice. Temporary workflow remains isolated for continuation; remove before integration. No main merge, PR, tag or release.

## B3 B17 JSON-last finalizer and owned rollback - 2026-12-11

Continued from isolated checkpoint 2bbd109bd094d21a6f04a35318be9770fe9b6e82; accepted feature baseline d643579875d3995f6d7dd100b8ed3becb151e054 unchanged. Test-first 49450ad353e658acf7ea06fa6fcff477cc76a313, capture 9516725b3f9db87595f56bf5962228967770b01b. RED revision a47faa11d2a25f7c3d923aa9c097bcebe060d1c7, run 48843744139 job 150190379208: 14 intended missing private finalizer v2 argument failures, 401 existing related tests passed. Initial implementation a5a7039dfd54c1a225929ed6d15f7eed09512d06 and 50468565feb048c4aa9ba6bb8011573216f76e69 connects existing CSV/report/JSON owners through sole finalizer using private artifact_version=2 argument (default 1 unchanged; no config/CLI switch), rolls back verified current unpublished receipts after failure, groups by actual bundle identity and uses existing nonrecursive empty-directory cleanup, preserves prior/foreign files and concurrent JSON. Fixed per-role cleanup uncertainty diagnostics reused; primary category and result untouched. Initial GREEN 48844040722 job 150191431566: 14 selected, 415 related, 12 policy, prior receipt/volume cases, format/lint/mypy, 73 capture tests/advisory passed.

Review-fix found receipt ledger loss before details handoff and stale evidence during JSON staging. Four test-first cases 888d8ae74ac1483af5bf8c0dc69942decfeda10a, capture 86cc76c3cfd77db733a586a40e85a70666f40693, RED run 48844249327 job 150192185827: four intended failures (two left independently verified CSV after handoff failure, two incorrectly committed JSON after stage-time receipt loss), 415 existing passed. Fix 543150d92b46e41acf48c673ce735cfdd78bf4d5, a4ae6ac718321b70c3edc3a5f8d0cc5b7a08be3a, 698c10f2bdc14cae89cdb6d70094c3220a81e8f7 and f673df35a94cf632959044651bced0acf4c658b7: writer retains receipt cleanup responsibility until successful handoff, removes unused verified report-only bundle on failed handoff, preserves uncertainty with sanitized existing diagnostics. Existing stage owner receives optional before_replace callback separate from destination/cleanup verification; v2 writer forwards existing exact candidate validator immediately before final stage/final-path rechecks and replacement. Receipt failure does not block safe JSON stage cleanup. No second comparison, renderer change, permission policy or public activation. Existing v1 writer body unchanged. Final pinned GREEN 484121f72661f173b957cd5163272da5dbd5353f run https://github.com/recon-labs/recon-core/actions/runs/48844659558 job 150193640628 completed success: 18 new JSON-last/rollback cases (14 + four review cases), 419 related projection/artifact/HTML tests, 12 project policy tests, nine earlier receipt cases, five root/volume cases (selected counts overlap related suite), no skips, formatting/lint, mypy 132 source files, capture validation, 73 capture tests and decision advisory passed. 48 total new B17 cases; 631 capture references (623 B16 + eight B17). Exact comparison from prior checkpoint: four existing product files, one existing test module, one capture file, isolated workflow only. No baseline assertions removed.

Split Decision: Follow Existing Split. Anti-pattern check: existing finalizer, receipt and stage owners reused; no second execution or finalizer, no permissions platform. Review-fix: two reproduced boundary defects corrected and related suite GREEN; full cumulative B17 review not yet complete. The private version selection and optional final pre-replace callback are implementation seams, not public policy decisions. regression_capture_decision: row-added (two references in existing artifact record). Local checkout unavailable, approved API/CI fallback; Linux targeted tests only. No material design change. Next: cumulative B17 review and tests for combined writer outcomes and rollback diagnostic ordering/precedence, final guard behavior and bounded scale, full existing v1/service/CLI regression and native Linux/Windows/macOS gates, clean candidate and acceptance only after review-fix. Preserve B18 abrupt/overlap and B4 activation/acceptance gates; feature branch remains B16; temporary workflow only on isolated branch, remove before integration. No main merge, PR, tag or release.

## B3 B17 cumulative review and native gate launch - 2026-12-11

Continued from isolated checkpoint 732b7d48b39f5458e2ed96a5e9719871c06eab7f; accepted feature baseline d643579875d3995f6d7dd100b8ed3becb151e054 unchanged. Cumulative review found lost prior observed CSV failure diagnostics on late detail receipt handoff failure, and incorrectly ordered terminal rollback cleanup diagnostics when required JSON fails after combined writer failures. Test-first d000f7a4e9bc8e8e6e248a5fad73c90a8a0dcd6e, capture 5aa3c69e89354c901032074577bcf164d69ece60; RED revision 16d1d340682112514cf1fe9558c9b4507c967cac, run 48852260365 job 150220557060: four intended failures across shared/distinct roots, two positive committed controls and 419 existing related cases passed (421 total passed). Correction fda43f267979cd833a3c18c8465857c83f74e30b preserves observed failure diagnostics via existing detail status derivation and command owner on handoff failure, never publishes unverified written facts, merges only owner-authored evidence events in verified ordinal order with stable within-role ordering; primary diagnostics retained, JSON diagnostics last. If owner facts are invalid, no further diagnostics are invented; snapshot failure and actual cleanup uncertainty remain. No new diagnostic code, policy, comparison, renderer, or public activation. GREEN run https://github.com/recon-labs/recon-core/actions/runs/48852522765 job 150221499513 completed success: 24 selected JSON-last/rollback/combined tests (six new), 425 related projection/artifact/report tests, 12 project lifecycle tests, nine earlier receipt cases, five root/volume cases (selected cases overlap related suite), format/lint, mypy 132 source files, regression capture validation, 73 capture-script tests and decision advisory passed. 54 total new B17 cases, 632 capture references (623 B16 + nine B17). Exact artifact capture baseline comparison 108 prior references retained, 117 current in artifact record file; none removed. All approved HTML renderer and report-test blobs unchanged, public RunService.execute body and v1 writer body byte-identical to B16.

Native/cumulative validation pinned revision f21015dca8d263231978f5025dfdfa7a353412fe (only workflow changed after targeted GREEN), run https://github.com/recon-labs/recon-core/actions/runs/48852721011. Isolated workflow runs all 54 B17 selected cases on Ubuntu 22.04, Windows 2022 and macOS 15 (actual separate-volume case Linux-only with explicit fixture skip elsewhere), earlier B16 stage/directory and actual writer/cleanup diagnostic tests on each, full evidence/artifacts/services/CLI and capture/lint/type gates on Linux. Observed status at checkpoint: receipts (macos-15) (job 150222201906): queued; receipts (ubuntu-22.04) (job 150222202324): in_progress; receipts (windows-2022) (job 150222202349): completed / success. No claim of completed native/cumulative gate; inspect actual completed logs and exact tree before acceptance. Workflow retained temporarily only on isolated branch. Split Decision: Follow Existing Split. Anti-pattern check: clear within corrected diagnostic scope; existing diagnostic owner and status derivation reused, no second finalizer or security/permissions policy. Review-fix: two reproduced findings corrected and targeted GREEN; cumulative acceptance pending actual native and cumulative gates and final review. regression_capture_decision: row-added (existing artifact receipt record extended). Local checkout unavailable; approved API/CI fallback. No material design decisions or scope reduction. No integration, main merge, PR, tag or release. Next: review completed native/cumulative run, address any failures with test-first review-fix, final exact candidate review, remove temporary workflow and integrate only after required gates pass. B18 and B4 remain required.

## B3 B17 final native acceptance and feature integration - 2026-12-11

B17 accepted within the approved B3 private-publication scope. Pinned native run 48852721011 at f21015dca8d263231978f5025dfdfa7a353412fe: Linux job 150222202324 completed success (54 B17, 42 stage/directory, 43 writer/diagnostic; 1515 cumulative passed, one Linux-inapplicable Windows junction skip, 12 warnings; format/lint/mypy 132 files, regression capture validation, 73 capture-script tests and advisory passed); Windows job 150222202349 completed success (53 B17, one independent-volume fixture skip, 42 stage/directory, 43 writer/diagnostic). Its macOS job remained queued at observation. The doc-only checkpoint d9cae77fcfd958ead46bf27a63a1edd02e3a674b differed solely by six planning-document lines from that pinned revision. Its complete native run https://github.com/recon-labs/recon-core/actions/runs/48852959816 completed success: Linux job 150223058727 repeated 54/54 B17, 42/42 stage/directory, 43/43 writer/diagnostic; 1515 passed, one Windows junction skip, 12 warnings, 146.70s across tests/evidence tests/artifacts tests/services tests/cli; ruff format/check and mypy 132 files clean; python scripts/check_regression_capture.py, pytest -q tests/scripts -k regression_capture (73 passed), changed-path regression advisory clean. Windows job 150223058066 and macOS 15 job 150223058656 each passed 53 B17 plus one explicitly inapplicable independent-volume fixture skip, 42 stage/directory and 43 writer/diagnostic cases. Actual independent-device / EXDEV proof is Linux only, not a cross-drive support claim on other platforms. Selected native counts overlap cumulative counts; not additive. Commands and exact selected expressions are retained in the successful isolated workflow run, including pytest -q -rs for the B17 selection, the native B16 and actual writer selections and full cumulative pytest command.

Final review: no remaining actionable finding in the validated B17 scope following the recorded receipt, handoff, root, bundle, JSON-last, rollback and diagnostic review-fix iterations. 54 additional B17 cases, 632 total regression references; all prior references preserved. Approved HTML renderer and its existing tests, public RunService.execute entrypoint and v1 writer unchanged from accepted B16; private v2 seam remains inactive for users until B4. No new security/permission management behavior. Split Decision: Follow Existing Split. Anti-pattern check: clear within accepted B17 scope, existing owners reused, no duplicate finalizer or execution path. Review-fix: clean within B17 gates; B18 actual abrupt-exit/overlap and B4 live native/CLI/browser validation are still mandatory, not waived. No material design decision or scope reduction. Local checkout unavailable; approved connector/CI fallback, no claim of local validation or unexecuted commands.

Temporary validation workflow deleted at c98871c4f6714b1d360fe86f4470e3c56e9679da. Exact tested-to-clean comparison showed only deletion of the temporary workflow; all 11 permanent changed file blob SHAs matched the fully validated revision. No permanent workflow change. Feature baseline d643579875d3995f6d7dd100b8ed3becb151e054 was unchanged immediately before leased non-force fast-forward to c98871c4f6714b1d360fe86f4470e3c56e9679da; connector update returned success and head rechecked before this documentation checkpoint. Main remains 334f00f3c4d4db4f5d8251918d0a0b503e43c138; no main merge, PR, tag or release. B17 accepted and integrated into feat/m9-evidence, not full milestone acceptance or release readiness. Next: B18 test-first actual subprocess abrupt exits before/after CSV, HTML and JSON replacement, deterministic overlapping invocations and last-replace/owned-cleanup proof; preserve previous bundles, cooperative boundary, no global lock or hostile-race/power-loss guarantee. Follow cumulative review-fix and native validation before B18 acceptance.

## B3 B18 actual abrupt and overlapping publication process proof - 2026-12-11

B18 started from accepted B17 feature head cf1ffad4902e7c3a68f424a2042a7f469807865e on isolated branch audit/m9-2-b18-process-20261211. Test-first proof-only slice: no product change was assumed necessary. Existing test owner tests/artifacts/test_evidence_publication.py now constructs a synthetic sealed comparison via existing invocation, policy and retention owners, uses actual local destination preflight, actual private v2 finalizer and filesystem writers in independent Python subprocesses. A real successful prior invocation is published first and its evidence bytes compared throughout. Actual os._exit(91) immediately before/after real os.replace of each of two CSVs, HTML and required JSON; shared/separate roots plus completed controls, 18 cases. Parent checks exact prefix of committed files, before-replace complete-stage presence, no incomplete authoritative JSON, complete JSON after its replace, correct invocation/ref bindings, prior bytes unchanged. Abrupt termination may leave unreferenced residue; no crash-durability/power-loss/hostile-race claim. Test commit 1b86f5d1b4036fb88fee8cf114cac5a22fb0890d, capture 613100f781a9cfc641767ee279148fefa6b3c3cd; initial run 48856040955 job 150233962643 at 4f246bdfe50d5a63a564569ce72baaeefc509964 proved 18 selected, 455 related passed and 73 capture tests passed; formatting-only failure corrected (no product defect or manufactured RED). Further test-first overlap commit edac03817eaa8b7ec8273d5cfa05806ef1a4a850 adds eight cases: two actual live child processes, each with distinct invocation and verified evidence, both paused at required JSON replacement via external filesystem gates and bounded waits. Both replacement orders, both success or one JSON-replace failure, shared/distinct report roots. Parent verifies actual last successful replacement, prior and successful evidence bytes, failed invocation's own evidence and stage cleanup, no foreign snapshot deletion. Children are always reaped even on test assertion/timeouts. Capture 4b46a0cfe0ed3796e8bd1c74f0cfe77c8bcc95d9. No fake atomicity model, no fixed-sleep ordering, no permission/locking policy or public activation.

Pinned validation revision 84920c7e65a00317e7ff0a5a1fa0a3c9a3d6d5f2, run https://github.com/recon-labs/recon-core/actions/runs/48856392527. Linux job 150235188071 completed success: pytest -q -rs tests/artifacts/test_evidence_publication.py -k 'abrupt_publication_process_exit or overlapping_publication_processes' 26 passed, 136 deselected in 20.44s; related pytest -q tests/artifacts/test_evidence_publication.py tests/services/test_evidence_projection.py tests/services/test_evidence_policy_integration.py tests/evidence/test_html_report.py 463 passed in 23.91s; ruff format --check and ruff check on changed test module passed; mypy src 132 source files clean; python scripts/check_regression_capture.py passed; pytest -q tests/scripts -k regression_capture 73 passed; changed-path advisory passed. Windows job 150235188757 completed success: 26 passed, 136 deselected in 22.29s. macOS 15 job 150235188787 queued at checkpoint; no claim of completed native proof. Two new capture references, 634 cumulative (632 accepted B17 plus two). Exact comparison from accepted B17: only appended tests in existing artifact test owner, two capture references, isolated workflow before this planning checkpoint. Split Decision: Follow Existing Split. Anti-pattern check: clear within this proof-only slice; real finalizer and actual replacements, no new product owner or duplicate execution. Review-fix: initial formatting correction revalidated; no product defect found in exercised Linux/Windows cases; cumulative B18 review and native/cumulative gates pending. regression_capture_decision: row-added (existing artifact receipt record extended). No material design decision or scope reduction. Local checkout unavailable, approved API/CI fallback. Feature remains accepted B17; temporary workflow remains isolated. Next: check actual macOS run and cumulative B18 proof; review harness for synchronization, lifecycle, fault and coverage gaps, resolve findings with test-first RED/GREEN where required; run full cumulative evidence/artifacts/services/CLI regression, preserve all prior captures, remove temporary workflow and integrate only after required gates and final review. B4 live service/native/browser acceptance remains mandatory. No main merge, PR, tag or release.

## B3 B18 cumulative review and expanded overlap proof - 2026-12-11

Continued from isolated checkpoint c8ebf4057da73aa005380391450e6b82290fe964; accepted B17 feature head cf1ffad4902e7c3a68f424a2042a7f469807865e unchanged. The preceding doc-only checkpoint native run https://github.com/recon-labs/recon-core/actions/runs/48856765935 completed success on all platforms: Linux job 150236523966 26/26 process cases, 463 related tests, format/lint/mypy 132 source files, capture validation, 73 capture tests and advisory passed; Windows job 150236523612 and macOS 15 job 150236524356 each 26/26 process cases. Earlier run's queued macOS was superseded by this completed equivalent revision (only planning text differed).

Cumulative review identified two test-proof gaps, not reproduced product defects: overlapping abrupt exits before/after required JSON replacement were not exercised, and final snapshot comparisons used bytes read after replacement rather than independent pre-replacement staged candidates. Test-only correction b29932e3d6fbca2023ea02cadcd17d54ef4d4b9c extends the same regression owner and existing test nodes with eight additional cases: both shared/separate report roots and both release orders, second process actually exits at pre/post JSON replacement. Both closed staged JSON files are read and distinguished by invocation ID before either gate releases; the authoritative JSON must byte-match the last actual replacement. Abrupt-before leaves only its unpublished complete stage and evidence residue; abrupt-after has committed JSON and evidence, despite absent terminal completion. Ordinary failure still rolls back only owned files; earlier and successful evidence remains byte-identical. All existing baseline assertions and original 26 cases retained; stronger comparison replaces post-commit self-oracle. No production change, no manufactured RED for proof-only work. No new permissions, locking policy or crash-durability promise. All 117 pre-B18 artifact capture references retained, 119 current in that file, 634 cumulative references. Existing two B18 capture nodes cover all 34 cases; no new capture reference required (existing row extended). Exact feature-to-candidate diff before checkpoint: appended tests only, two capture refs, planning text and isolated workflow. Approved renderer and live v1 unchanged.

Expanded targeted run 48858606029 Linux job 150243082129 at b29932e3d6fbca2023ea02cadcd17d54ef4d4b9c completed success: pytest -q -rs tests/artifacts/test_evidence_publication.py -k 'abrupt_publication_process_exit or overlapping_publication_processes' 34 passed, 136 deselected in 16.04s; related artifact/projection/policy/HTML suite 471 passed in 17.80s; ruff format/check, mypy src (132 files), python scripts/check_regression_capture.py, pytest -q tests/scripts -k regression_capture (73 passed) and changed-path advisory passed. Workflow-only revision 5841d2aef6d48e5654b65ab98d779983a7e366e0 adds full cumulative pytest -q -rs tests/evidence tests/artifacts tests/services tests/cli on Linux and retains all three native process lanes. Pinned full acceptance run https://github.com/recon-labs/recon-core/actions/runs/48858629054: Windows job 150243163703 log verified 34 passed (no skips); Linux process step GREEN, full cumulative and macOS outstanding at observation. Observed status: process (windows-2022) (job 150243163703): completed / success; process (ubuntu-22.04) (job 150243164214): in_progress; process (macos-15) (job 150243164321): queued. No claim of B18 acceptance until actual completed logs and final exact-tree review. Split Decision: Follow Existing Split. Anti-pattern check: clear within revised test proof, existing actual finalizer and stage owners reused. Review-fix: two test proof gaps addressed, expanded Linux and Windows cases passed; final native/cumulative gate still pending. regression_capture_decision: row-added (existing B18 node extended, no additional reference). Local checkout unavailable, approved connector/CI fallback. No material design decision or scope reduction. Next: verify final macOS and cumulative logs, review any failures, remove temporary workflow, prove all permanent changed blobs match validated revision, integrate only after required gates. B4 activation and full milestone acceptance remain mandatory. No main merge, PR, tag or release.

## B3 B18 final native acceptance and feature integration - 2026-12-11

B18 accepted within approved B3 private-publication scope. Final pinned run https://github.com/recon-labs/recon-core/actions/runs/48858629054 at 5841d2aef6d48e5654b65ab98d779983a7e366e0 completed success on all three platforms: Linux job 150243164214 34/34 subprocess cases, full cumulative 1549 passed, one Windows-junction skip on Linux, 12 warnings, formatting/lint/mypy 132 files, capture validation, 73 capture-script tests and advisory passed; Windows job 150243163703 34/34; macOS 15 job 150243164321 34/34 (19.45s). The doc-only checkpoint 9831cee35921b3b00c11cc6f61c5dcc6505407e3 differed by eight planning lines; complete equivalent run https://github.com/recon-labs/recon-core/actions/runs/48858972875 also passed: Linux job 150244366973 34/34 (22.25s), full pytest -q -rs tests/evidence tests/artifacts tests/services tests/cli 1549 passed, one Windows-junction skip, 12 warnings, 149.38s; ruff format --check and ruff check tests/artifacts/test_evidence_publication.py, mypy src 132 source files, python scripts/check_regression_capture.py, pytest -q tests/scripts -k regression_capture (73 passed), changed-path advisory passed. Windows job 150244367221 34/34 (43.68s), macOS job 150244367487 34/34 (34.32s). Selected native subprocess command pytest -q -rs tests/artifacts/test_evidence_publication.py -k 'abrupt_publication_process_exit or overlapping_publication_processes'. No skips in new native process cases. Actual subprocess proof uses synthetic sealed comparisons and real finalizer/writers, not public activation or power-loss durability. No product defect found in exercised scope; proof-only test additions and strengthened coverage corrected/revalidated. All 634 capture references retained. Final cumulative review found no further actionable issue in B18 validated scope. Split Decision: Follow Existing Split. Anti-pattern check: clear, existing test and production owners reused. Review-fix: clean within B18 scope; B4 mandatory live service/CLI/browser and milestone-wide gates remain. No material design decision or scope reduction. Local checkout unavailable; approved connector/CI fallback.

Temporary workflow removed at 5193db25be021780fc4276687a91a3806298f2de; exact tested-to-clean comparison showed only workflow deletion and all three permanent changed blobs matched the fully validated revision. No product code changes; existing tests unchanged apart from appended proof cases. Leased non-force fast-forward from unchanged B17 feature baseline cf1ffad4902e7c3a68f424a2042a7f469807865e to clean B18 head returned success; head rechecked before this acceptance checkpoint. B3 implementation batches B11-B18 complete; B18 accepted and integrated into feat/m9-evidence. Main unchanged, no main merge, PR, tag or release. Next: B4 B19-B22 sole finalizer activation, live native/service/CLI tests for approved evidence policy modes and all nine comparison families, command precedence, stop/resource/privacy and compatibility proof, browser review against approved report design, standard/native CI and full milestone acceptance. Public JSON v1 behavior remains unchanged until approved v2 activation in B4. No new user-facing policy or permissions management.

## B4 B19 live public activation, test-first checkpoint - 2026-12-11

Started from accepted B3 feature head 53c14bb0bcd2bbb467ce5666f4dab693a97e22c2 on isolated branch audit/m9-2-b19-activation-20261211. Approved B4 scope only; no material design/permission-management decision. Added tests/services/test_run_evidence.py::test_real_native_evidence_preserves_comparison at e8a6a0253e92f7fa70fbef040ea0d97bda31f482 and capture d7468e7d63f8f766575124fe8c83e34ced3df79b, seven actual DuckDB families (row-count and six key-safety), pass/fail and disabled/report-only/detail-only/both, 56 cases. Real public service, actual native database and actual output, compare primary status, scope, execution and artifacts to disabled control. RED pinned 49715faa7aa9669a4a0cee72966254567ed5cbfe run https://github.com/recon-labs/recon-core/actions/runs/48860934340 job 150251329578: all 56 intended failures exactly artifact_version 1 != 2 after primary baseline checks passed; 413 existing policy/private receipt/artifact tests passed; 73 capture tests, lint/mypy 132 files and advisory passed; test formatting failure corrected. Activated public RunService.execute through existing _finalize_run_publication artifact_version=2 at 932a8474098c03031be1ab2c2af6ded1eb097862; historical private v1 seam retained for now, no public selector/second finalizer. Clarified docstring 1e24e677d1d264d24e4c55ce2b7f89bff01fa1e8, format 86d308f14b4019552a1703d47c26f54cabee8d4a, direct policy integration test migration 63fa4020eae7550b51ab53d476771255ec37dd04 to actual published v2 results instead of a second private writer call. First activation candidate 005ef109dd9c380e70652cb19df5c1e04b5da81c run https://github.com/recon-labs/recon-core/actions/runs/48861338770 job 150252751277: 55 native test failures, one passed; 411 related passed, two policy test failures; formatting failed, lint/type and capture 73/advisory passed. Observed native failures in equality oracle for dynamic auto memory adjusted/assignment across independent executions, plus approved bounded native evidence acquisition count difference (1 vs 4); policy failures due test assuming report root must not exist after enabled unavailable report. No product defect established by these failures. Test-only corrections 94d78707560e10ba496e26d41511be5ee3166f1e and ff1b1fb7786df9058845f842eb220e9cbcf3dde4 compare all stable execution facts, check dynamic memory assignment within reported bounds, explicitly require one execute/fetch for disabled/report-only or row-count and four for enabled key-safety (candidate expectation to verify against actual M9.1 owner, not a new budget), unavailable report has no HTML/stage while disabled root remains absent; formatting correction. New validation https://github.com/recon-labs/recon-core/actions/runs/48861923226 job 150254844479 in progress at checkpoint. Do not claim GREEN or classify all defects resolved. Capture refs 635 (634 + one), prior references retained. Split Decision: Follow Existing Split. Anti-pattern check: clear in activation owner, no duplicate execution/finalizer, no permission policy. Review-fix: findings/pending - verify corrected test oracle and actual publication, further fixes as required; full baseline service/CLI v1 invariant migration, aggregate two families, other primary statuses/requiredness, post-seal no native work proof and native/cumulative validation outstanding. Local checkout unavailable, approved remote CI fallback. Feature branch remains accepted B3, main unchanged; no public release or integration before approved B4 gates. Next: inspect actual completed run 48861923226 logs, address remaining test/product failures test-first, verify exact native acquisition budgets, extend aggregate families and real primary/evidence/CSV oracles, then B19 cumulative review and B20-B22. Preserve approved HTML design and all existing comparison/privacy assertions; no public dual output.

## B4 B19 nine-family integration and native-count review - 2026-12-11

Continued from f75b444cf053b9ddae99da1d11bb432812568669; accepted feature remains B3 53c14bb0bcd2bbb467ce5666f4dab693a97e22c2. Corrected activation run 48861923226 job 150254844479: 44 passed, 12 failed because test expected four execute/fetch attempts for passing key-safety with details enabled; actual one, consistent with existing M9.1 positive-failure-only acquisition. Related 413 passed, formatting/lint/type and 73 capture tests/advisory passed. Test-only correction 8e56eb015ccb502bfb48a156d81608b4f72bad24 requires four only for failed key-safety with details enabled, one for passing/disabled/report-only/row-count. Pinned GREEN https://github.com/recon-labs/recon-core/actions/runs/48862373698 job 150256471746: all 56 native cases passed in 8.73s, 413 related passed, formatting/lint/mypy 132 files, capture validation, 73 capture-script tests and advisory passed. No product change beyond prior activation. Extended same captured test with existing M9.1 scalar and grouped aggregate fixture at 682b6c2442f554a1bcc2d33536a95582ace71ecf: 72 cases across nine families; CSV opened via csv.DictReader, actual one exported record, exact invocation/ref/version/check type and total_failure_units int:1. Expanded run 48862602803 job 150257268327: 68 passed, four grouped cases failed because enabled details uses six execute/fetch attempts vs four baseline; 413 related, 73 capture and mypy passed; import sorting failure. Read existing grouped acquisition owner src/recon_core/adapters/duckdb/_grouped_evidence.py (_acquire_grouped reserved type metadata and DESCRIBE projection reads, one fused final comparison), _bound_execution.py and _aggregate_runtime.py. Corrected grouped oracle and imports at 431e2a89dc5914a0544b6976b46a7b5aafcc34df; run 48862984770 job 150258632428: 64 passed, eight scalar failures due mistaken shared four-call baseline, all eight grouped cases passed; 413 related, 73 capture, lint/type passed, format needed. Verified scalar renderer has one aggregate-input type guard, one domain guard, one final comparison; grouped adds group-key type guard, and enabled grouped acquisition adds two bounded metadata reads. Test-only correction acd17574476cf53e6ffacfd1526d7fe500af2c98: scalar three, grouped four or six when details enabled, key safety one or four only on applicable failure, row-count one; require exact execute/fetch counts, all stable execution facts and dynamic memory bound proof. This is no new budget or production query. Pinned rerun https://github.com/recon-labs/recon-core/actions/runs/48863316946; current status [{"id":150259820405,"status":"in_progress","conclusion":null,"steps":[{"name":"Actual native public activation","status":"completed","conclusion":"failure"},{"name":"Cumulative public v2 migration inventory","status":"pending","conclusion":null}]}]. Full cumulative public v2 migration inventory added to isolated workflow 18012b0c7a888da115f583b835711b371a63155d (pytest -q -rs --tb=short tests/evidence tests/artifacts tests/services tests/cli); inventory run 48863093184 and corrected pinned run 48863316946. Existing live v1 expectations must migrate only approved version/evidence/command/reference delta; preserve primary comparisons, privacy, lifecycle assertions and private v1 fixtures. No product defect established by count-oracle failures. No claim expanded GREEN until logs confirm, nor full B19 acceptance. Regression references 635, existing capture node expanded. Split Decision: Follow Existing Split. Anti-pattern check: clear within reviewed owner scope, existing fixtures/guarded readers reused, no duplicate comparison or finalizer. Review-fix: findings/pending - count oracles corrected, actual nine-family and cumulative proof outstanding. Local checkout unavailable; approved remote CI fallback. Both repositories checkpoint sync. No new material decision or scope reduction; no security/permission-management behavior. Next: inspect exact completed 48863316946 native and cumulative logs and fix remaining failures; migrate public v1 assertions and CLI privacy tests to actual v2 with authorized CSV-only sensitive values; add independent comparison/CSV payload and post-seal no-query proof plus other primary statuses and optional/required variants, then cumulative B19 review and B20-B22. Approved HTML renderer unchanged. No feature integration, main merge, PR, tag or release.

## B4 B19 public v2 assertion and CLI privacy migration - 2026-12-11

Continued from isolated checkpoint 03b3327f318929380079d38f8215f31e849a2a5e. Accepted B3 feature remains 53c14bb0bcd2bbb467ce5666f4dab693a97e22c2. Prior pinned run https://github.com/recon-labs/recon-core/actions/runs/48863316946 job 150259820405: nine-family selection 70 passed, two failed on dynamic native memory reported_lower/reported_upper ranges between independent executions (assignments individually valid); 413 related passed, cumulative pytest -q -rs --tb=short tests/evidence tests/artifacts tests/services tests/cli 1571 passed, 50 failed, one Windows junction skip on Linux, 12 warnings, 180.70s; formatting/lint/mypy 132 files, 73 capture-script cases, capture/advisory passed. Cumulative failure inventory concentrated in live historical v1 privacy expectations and public v1 version assertions; two malformed-required cases also asserted old command exit 1 instead of approved 3. No product defect established by those logged failures. Corrected remaining dynamic memory range comparison at 983857ae31e50e1ca04af8ad066ce74fbc02afd5: validate each individual adjusted/assignment and reported bounds, compare all other execution facts and exact native call counts unchanged. Shared public helper migration cf9e10e36496015b2386642dc34d60342ee3d8be changes only run-result assertion to version 2, asserts command exit and no writer diagnostics for disabled evidence, disabled policy and exact typed run snapshot ref; compiled artifacts still v1. Direct public lifecycle assertions migrated 9a4b4052d5c491668230560a471d17f1d8ca5cff. All pre-existing privacy, comparison, resource, cancellation and filesystem assertions outside approved output delta retained.

Live historical CLI privacy capture migrated in place at 1a4b4083b549ebf2f5b511b92c9d6a3c305cf555, keeping node name test_private_evidence_actual_cli_and_committed_v1_privacy for existing two capture references. Same 12 combinations, same native injected malformed and native-error faults, same primary checks and raw-value canaries. Preserve exact primary v1 projection equality for every unchanged top/contract/check field, assert v2 typed refs and actual command/primary separation. Required malformed detail now command exit 3, primary still 1; optional remains 1; native error remains 3. Actual committed CSVs checked against retained record lengths, encoded bytes, invocation/check identity and expected refs, known authorized key/numeric canaries present in respective CSVs, failed check has no CSV, exception/path/relation canaries absent; actual HTML replaces synthetic private-view render with real verified CSV links; all original non-CSV privacy surfaces preserved, prior native database bytes unchanged, report-disabled destination untouched and no stage residue. No renderer/production code changes this iteration. Pinned run https://github.com/recon-labs/recon-core/actions/runs/48864942767 at 8a2452d6c9e76ec9fc838f67023ce3d5e370f9eb job 150265570039 (workflow adds selected live CLI privacy, existing related and full cumulative gates, expanded changed-path checks). Observed status [{"id":150265570039,"status":"in_progress","conclusion":null,"steps":[{"name":"Actual native public activation","status":"completed","conclusion":"success"},{"name":"Public policy and private receipt regressions","status":"completed","conclusion":"success"},{"name":"Live CLI privacy and migrated publication regressions","status":"completed","conclusion":"success"},{"name":"Cumulative public v2 migration inventory","status":"in_progress","conclusion":null},{"name":"Formatting lint and typing","status":"pending","conclusion":null},{"name":"Regression capture and advisory","status":"pending","conclusion":null}]}]. Native and live CLI selected steps succeeded; exact final counts and cumulative/static/capture logs still pending at observation. No full acceptance claim. 635 regression references unchanged, no new test nodes or removal. regression_capture_decision: not-required (existing captured nodes and invariant-preserving compatibility migration, original references retained). Split Decision: Follow Existing Split. Anti-pattern check: clear within reviewed owner scope; no production or report design change, existing fixtures and actual writer reused. Review-fix: pending full cumulative/static/capture evidence and final B19 coverage review. No material decision or scope reduction. Local checkout unavailable, approved remote CI fallback. Next: inspect completed 48864942767 logs, correct any remaining actual compatibility/test/product findings, prove no native reads after seal, independent exact CSV values/primary comparison and additional primary statuses/requiredness; finish B19 before B20-B22. Do not alter accepted feature, main, HTML lock or permissions boundary. No main merge, PR, tag or release.

## B4 B19 dynamic spill readback and independent native oracle checkpoint - 2026-12-11

Resumed from 476e49697cb9738987697999693718071e0e813d; accepted feature stays 53c14bb0bcd2bbb467ce5666f4dab693a97e22c2. Completed prior run https://github.com/recon-labs/recon-core/actions/runs/48864942767 job 150265570039: 72 native, 413 related, 12 live CLI cases passed; cumulative 1618 passed, three failed, one Linux Windows-junction skip, 12 warnings; one changed file required formatting, lint and mypy 132 files passed; capture validation, 73 script tests and advisory passed. Actual failure diffs in report/fail/missing_keys, report/fail/grouped_aggregate_diff, details/fail/null_target_keys show only spill adjusted/assignment bytes differing across independent runs. Existing owners _local_resource_observation.py observes fresh shutil.disk_usage(...).free; _resource_targets.py derives automatic spill from 90% of free capacity (with existing memory-backed scratch adjustment); _native_resource_controls.py verifies each assigned limit against its own native size interval. Existing native readback and zero-spill tests confirm scope. No product defect or resource-policy change established. Test-only 72c369bf61b4e8898c975aefb15ebad2ad03baa1 validates both automatic memory and spill adjusted and assignment types, valid minimum (positive memory, nonnegative spill), equality, and ordered integer readback bounds independently per invocation; all other control, comparison, exact query/fetch, cleanup and privacy assertions preserved. Format-only 36355b5c662b7e80f16be2fde2f404ff8c9da8d6 collapses migrated CLI invocation exit assertion. Runs 48868344761 and 48868394613 both native, policy/receipt and selected CLI steps GREEN; cumulative/static/capture results not yet observed.

Expanded existing captured test node at 1d54d386ccb17a3334dffd236ca9773f535533cf: preserve all original 72 parameter IDs, add 54 optional report/details/both pass/fail cases across nine families (126 planned cases); compare actual private primary CheckResult and attested comparison facts with disabled baseline, key failure count with fixture truth, exact literal CSV row payload incl keys, occurrence counts, grouped category and numeric values, not production encoder-derived; track actual _RunControl.native_call attempts and seal for both invocations, assert both used native calls and no attempt after seal, retain existing exact execute/fetch accounting. Candidate CI https://github.com/recon-labs/recon-core/actions/runs/48868663578 job 150278850541 observed in progress at native step, no expanded GREEN claim. Exact comparison from previous checkpoint shows two test files only (3 commits); no production/report/permission changes. 635 existing capture references preserved; same test node expanded, regression_capture_decision: not-required (existing capture row, no new node). Split Decision: Follow Existing Split. Anti-pattern check: clear within changed test-owner scope, existing resource/command/encoder boundaries unchanged, literal fixture oracle and existing native lifecycle reused; cumulative scope pending. Review-fix: pending expanded actual CI and remaining primary statuses/mixed requiredness plus fresh cumulative semantic review. No material decision, scope reduction or permissions-management expansion. Local checkout missing, standing remote CI fallback. Next: inspect all completed exact candidate runs and fix any failures; complete remaining B19 primary warn/error/blocked/not_executable/skipped cases and policy variants as assigned, then cumulative review-fix acceptance before B20-B22. No feature integration, main merge, PR, tag or release. Temporary workflow remains isolated until validation and cleanup.

Follow-up actual CI observation: expanded run 48868663578 job 150278850541 native selection completed RED, policy/receipt step GREEN, live CLI privacy running. Job log retrieval returned 404 BlobNotFound while job still running; no failure assertion or count available yet. Do not infer root cause or weaken the added assertions. Prior corrected runs 48868344761 and 48868394613 still show native/policy/CLI steps GREEN, cumulative running. Review-fix: findings - inspect completed expanded job logs, classify exact failures and correct at the existing owner, revalidate before further acceptance. No changes to runtime code or acceptance requirements.

## B4 B19 verified spill correction and native finalization observer correction - 2026-12-11

Pinned corrected baseline 36355b5c662b7e80f16be2fde2f404ff8c9da8d6 run https://github.com/recon-labs/recon-core/actions/runs/48868394613 job 150277878646 completed GREEN: 72 native, 413 related, 12 selected live CLI, cumulative 1621 passed/1 Windows-junction Linux skip/12 warnings, formatting/lint/mypy 132 source files, capture validation/73 capture tests/advisory all passed. Expanded candidate 1d54d386ccb17a3334dffd236ca9773f535533cf run 48868663578 job 150278850541 completed RED: all 126 expanded native cases fail the new observer assertion (2 completed outcomes versus zero optional control seals); cumulative 1549 passed/126 failed/1 skip/12 warnings, 413 related, 12 CLI, static and capture/advisory GREEN. Source confirms RunService._execute_invocation constructs _RunControl only when timeout or cancel_event supplied. Default invocation intentionally has no such object. This is a test instrumentation defect, not a production failure. Test-only ba8ed226c60abca91da0403b3f0e52cacb2b5378 observes unconditional _RunInvocation.finish entry (before handoff seal) and actual _OwnedDuckDbSession.open, _VerifiedReadConnection.execute, _ControlledReadCursor.fetchmany/fetchall, checks both invocations have each native operation type and no calls during/after finalization. Preserves ordinary default invocation, exact existing native execute/fetch counters, all 126 planned cases, independent primary and CSV oracles. No timeout or cancellation behavior change. Separately 429e3742c8dc5c31dbd52ed7e6bdac62b1af955f extends existing test_passing_and_blocked_checks_do_not_consume_evidence in place, retaining private proof and adding two actual public mixed-requiredness invocations with blocked check skipped/not_executed, one budget-limited detail, verified CSV/report, unchanged native acquisition and primary exit 1 versus command 1/3, diagnostic severity, privacy and unchanged DB bytes. No new test node. Existing run 48869413244 contains old observer RED and new blocked test; latest combined candidate run https://github.com/recon-labs/recon-core/actions/runs/48869595023 observed in progress. No latest GREEN claim. 635 references preserved, regression_capture_decision: not-required (existing nodes expanded). Split Decision: Follow Existing Split. Anti-pattern check: clear within changed observer/test-owner scope, no duplicate product path, no weakened assertion. Review-fix: pending actual candidate results and remaining primary status coverage, cumulative review. No new material design/security/permission decision. Local checkout unavailable, approved remote validation fallback. Next: inspect 48869595023 exact native and cumulative logs, correct any remaining primary/CSV/blocked oracle findings, complete warn/not_executable/skipped and remaining B19 requirements before B20. Accepted feature 53c14bb0bcd2bbb467ce5666f4dab693a97e22c2 unchanged; no main merge/PR/tag/release. Temporary isolated workflow remains until validation and cleanup.

## B4 B19 expanded native GREEN and remaining status proof - 2026-12-11

Candidate ba8ed226c60abca91da0403b3f0e52cacb2b5378, completed run https://github.com/recon-labs/recon-core/actions/runs/48869595023 job 150282158301: 126/126 native cases GREEN, 413 related, 12 CLI privacy (89 deselected), cumulative 1675 passed/1 Windows-junction Linux skip/12 warnings; lint, mypy 132 files, regression capture validation/73 script tests/advisory GREEN. Overall workflow RED solely one file formatting (generic log message). Confirms corrected default-invocation finalization observer, independent exact CSV fields, existing exact native attempt/fetch counts, primary/facts comparison and 54 optional cases, plus the mixed-requiredness public blocked-check regression in cumulative. No runtime defect found. Older 48869413244 completed RED with superseded observer assertion, 1549 passed/126 failed/1 skip; do not conflate with latest native success.

Remaining status coverage at 95c86e4ebe29ed25ffff1002bb5089a8098c1aa2: extend existing captured test_run_invocation_preserves_outcome_and_private_values with WARN and SKIPPED actual CLI/public finalizer under optional/required report+details; retain all original private/disabled public assertions. WARN/SKIPPED are supported primary result categories but today's native comparison families emit pass/fail or actual error/admission/blocked statuses, not these two; reuse existing OutcomeEngine result seam, no fake native execution claim and no new feature/dispatch semantics. Verify no detail, no publication diagnostic, unchanged successful exit, report truthfully shows unconfirmed comparison for WARN and not executed for SKIPPED, privacy and prior outputs. Extend existing test_preflight_never_opens_session with actual standard-engine native admission shape/query NOT_EXECUTABLE, rendering ERROR, prerequisite BLOCKED, both optional/required modes, existing forbidden open spy, exact primary/command exit 3 and skipped detail/no CSV, report and unchanged DB. Add two current_tests references to existing artifacts.yml run-result-publication-lifecycle with matching marks, retain all prior capture refs; 637 expected total, regression_capture_decision: row-added (two new references to existing row). Isolated workflow now directly selects these and mixed blocked cases, includes both files in formatting/lint/advisory. Candidate run 48870441298 job 150285151190 in progress at native step. Test-only formatting candidate 8aaefd01c489419c985454db613196ad6a240c92 normalizes prior mixed-policy assertion; isolated ruff format --diff retains nonzero on formatting drift and gives actionable diff. Latest run https://github.com/recon-labs/recon-core/actions/runs/48870576589 in progress. No current complete GREEN claim. Compared exact delta since 7fda99c8d2bc3cffa275dbae204943457a08f3df: three test files, capture metadata, isolated workflow only. No production or approved renderer changes. Split Decision: Follow Existing Split. Anti-pattern check: clear in changed test owner scope, reused existing service/adapter seams, no new execution path/permission policy, no weaker assertions. Review-fix: pending latest exact static/cumulative/capture and additional status validation, fresh cumulative review. Local checkout unavailable, approved remote fallback. Next inspect 48870576589, correct actual remaining failures incl formatting, verify 637 references, review complete B19 acceptance and do not begin B20 until clean. Accepted feature remains B3, main unchanged, no PR/main merge/tag/release; isolated workflow retained until final validated cleanup.

## B4 B19 complete primary status proof and cumulative review findings - 2026-12-11

Pinned 8aaefd01c489419c985454db613196ad6a240c92, completed https://github.com/recon-labs/recon-core/actions/runs/48870576589 job 150285633729: native 126/126, related 413, live CLI privacy 12 (89 deselected), remaining primary status/mixed blocked 13 (257 deselected), cumulative 1675 passed/1 Windows-junction Linux skip/12 warnings, mypy 132 files, regression capture validation/73 script tests/advisory GREEN. Workflow RED solely exact formatting and E501 at tests/services/test_evidence_acquisition.py mixed-policy ternary (101 characters); actual ruff diff supplied three-line form. Both WARN/SKIPPED actual CLI publication via existing injected outcome seam and real standard-engine native admission error/not_executable/blocked status proofs passed. No new native support claim. Full B19 behavioral coverage now GREEN on that revision; phase not accepted pending exact final static/review validation.

Cumulative review against accepted B3 53c14bb0bcd2bbb467ce5666f4dab693a97e22c2: 33 commits and 12 paths at prior tested candidate; production behavioral delta is only activation through existing _finalize_run_publication(... artifact_version=2), no extra execution/finalizer or HTML/resource/permission-policy changes. Reviewed all changed code/test patches and owner seams, v1 primary comparisons retained, explicit allowed v2 changes only, actual nine-family and seven status proof, native counters, post-finalization spy, real CLI privacy, stable prior outputs. Findings: (P2 test static conformance) exact ruff line-format error corrected; (P3 test structure) new live test imported _aggregate from another test module, move identical body to existing _run_service_fixtures.py as _aggregate_check_payload, both callers import owner, no new helper module or duplicate logic; (P2 docs contract) stale projection docstring and current public artifact docs still said no live writer/v1/planned evidence; corrected current artifact versions, architecture artifact model, result-model v2 fields/reference/command/privacy and evidence-writer status, preserved historical ADR0028 and no release claim. Refactor 8838fe43c787ff206da640c3f94c2ef848ff59f2; run 48871314462 job 150288251609 native/related/CLI/status steps GREEN at observation, cumulative pending. Follow-up 1c6379584fd513c0d1969c791e9be94e3e4a8628 formats moved helper call sites, updates four existing docs, uses branch-wide advisory against actual accepted B3 base via fetch-depth 0. Exact readback confirms helper body identical except name; 637 capture references counted from six category YAMLs, unchanged since prior candidate. regression_capture_decision: not-required (same captured nodes; no behavior change). Latest https://github.com/recon-labs/recon-core/actions/runs/48871547022 job 150289089852 in progress at native step. Remaining public doc delivery map (configuration, user guides, diagnostics, CLI, inventories, README/Unreleased changelog etc.) must be completed in B4 and validated at B22; no release/integration from this checkpoint. No new security/permission management or material design decision. Split Decision: Follow Existing Split. Anti-pattern check: same-scope test ownership and stale docs corrected; no new runtime behavior beyond original activation. Review-fix: pending revalidation and fresh cumulative review, do not accept B19 or begin B20 yet. Local checkout unavailable, standing remote fallback. Next: inspect exact latest run incl branch-wide advisory, address findings without weakening proof; complete B19 exit review, then B20. Accepted feature/main unchanged, no PR/main merge/tag/release. Temporary workflow isolated until final validated cleanup.

## B4 B19 final fixture-format correction - 2026-12-11

Pinned 1c6379584fd513c0d1969c791e9be94e3e4a8628, completed https://github.com/recon-labs/recon-core/actions/runs/48871547022 job 150289089852: 126 native, 413 related, 12 CLI privacy, 13 remaining status/mixed-policy, 1675 cumulative passed/1 Windows-junction Linux skip/12 warnings, lint GREEN, mypy 132 files GREEN, capture validation/73 script tests and branch-wide advisory against accepted B3 base GREEN. Overall RED solely one blank line missing between top-level fixture functions at tests/services/_run_service_fixtures.py line 405 (exact Ruff diff). Prior 48871314462 also completed with identical behavioral counts, superseded formatting/lint findings. Corrected exact single blank line at c8cda96fe0204385d9fe89f434c1dc09754da360; compared to 1c6379584fd513c0d1969c791e9be94e3e4a8628: only that insertion and prior continuity checkpoint, no executable semantic changes or new tests. Latest run https://github.com/recon-labs/recon-core/actions/runs/48872376326 job 150292007806 observed in progress. Fresh review of this delta confirms exact Ruff correction, no new owner/capability/privacy/report change; 637 refs preserved. regression_capture_decision: not-required (whitespace only). Split Decision: Follow Existing Split. Anti-pattern check: no new actionable finding in latest delta. Review-fix: awaiting exact final validation, then cumulative phase exit review; B19 not accepted and B20 not started. Read-only B20 orientation: existing test_v2_report_failure_preserves_primary_and_command_precedence exercises 40 private projection combinations (five primary categories x two requirements x two failure statuses x empty/unknown); test_required_publication_failure_preserves_primary_exit_precedence and test_publication_cleanup_uncertainty_is_reported_without_private_error still exercise historical v1 finalizer seam, retain these and extend actual v2 finalization. Existing test_combined_writer_failures_keep_ordered_terminal_diagnostics covers six private v2 compound receipt cases; extend live RunService/CLI fault boundary rather than duplicate policy owner. Verify B20 actual configured report/detail unavailable/failure under all applicable primary categories, preserve validation/configuration 2/4, JSON preflight/commit/cleanup and prior bytes, known-empty/unknown, stop timing, diagnostic exact code/message/hint/severity/ref/order and no raw error, command/primary separation. This is read-only inventory, not commencement or gate waiver. No new material decision; local checkout unavailable, standing remote fallback; feature/main unchanged, temporary workflow isolated, no PR/main merge/tag/release. Both repos sync. Next inspect 48872376326 complete result and accept only if required evidence and fresh cumulative review clean.

## B4 B19 acceptance and B20 entry - 2026-12-11

Exact pinned c8cda96fe0204385d9fe89f434c1dc09754da360 run https://github.com/recon-labs/recon-core/actions/runs/48872376326 job 150292007806 completed GREEN: 126 native, 413 related, 12 CLI, 13 status/mixed policy, 1675 cumulative passed/1 Windows-junction Linux skip/12 warnings, all ten changed files formatted, Ruff lint, mypy 132 files, capture validation/73 script tests and branch-wide advisory GREEN. Fresh reviewed delta from pinned revision to 1edb69331dcad3451a2861c3279598743be6c625 is continuity doc only; cumulative reviewed against accepted B3 base. No remaining actionable B19 finding; review-fix complete, B19 accepted on isolated integration branch. B4/B20-B22 still pending, no feature integration or release. B20 authorized scope: extend actual public CLI/service evidence failure precedence and diagnostics using existing owners and test fixtures; existing historical v1 failure proof retained alongside v2. Validation category has no current native producer; existing explicit primary-category finalizer seam exercises 2 without inventing native behavior. First test candidate: real pass/fail, missing/known-empty compiled and profile-setup failure with optional/required report prepare/write fault, exact primary versus command diagnostics, report failure with retained successful CSV, prior bundle and DB preservation; version-parametrize existing required JSON preparation/write and cleanup uncertainty tests. Additional details failure, actual JSON operation fault, invalid config/preflight, stop and mixed policy coverage pending. Split Decision: Follow Existing Split. No new design/permission decisions. No production behavior change in first B20 test candidate. Capture row extended. Review-fix and exact CI pending.

B20 first candidate cf96ea8805d8a15119f132a89098a487d57fdcc6, run https://github.com/recon-labs/recon-core/actions/runs/48873440508 observed {"id":150295758740,"status":"in_progress","steps":[{"name":"Actual native public activation","status":"in_progress","conclusion":null},{"name":"Public policy and private receipt regressions","status":"pending","conclusion":null},{"name":"Live CLI privacy and migrated publication regressions","status":"pending","conclusion":null},{"name":"Remaining primary status publication and blocked mixed policy","status":"pending","conclusion":null},{"name":"B20 required JSON precedence and cleanup","status":"pending","conclusion":null},{"name":"Cumulative public v2 migration inventory","status":"pending","conclusion":null},{"name":"Formatting lint and typing","status":"pending","conclusion":null},{"name":"Regression capture and advisory","status":"pending","conclusion":null}]}. 20 new real configured CLI report cases (five actual primary/scope scenarios x optional/required x preparation/replace failure); 10 additional v2 required JSON projection/write cases across all five exit categories and one v2 cleanup uncertainty case, original v1 cases retained. Capture +1 reference, 638 expected, regression_capture_decision: row-added to run-result-publication-lifecycle; existing two test nodes expanded. Exact cumulative B20 initial diff: two test files, capture map, temporary CI, continuity only. No product changes or approved report design changes. Local source review confirms actual profile-missing fixture, original v1 projection oracle and fault injection at real report boundary, explicit no private error assertion. Need inspect actual logs and correct any test-oracle, style or product findings with observed RED/GREEN; no claim new cases pass yet. B20 remaining actual detail fault, mixed policy, actual required JSON commit/cleanup/early preflight, untrusted config/stop timing, exact safe terminal diagnostics and cumulative review; validation category only existing typed seam, no fabricated native producer. B19 accepted; B20 in progress. No permission/security feature decisions. No local checkout; approved remote CI fallback. No feature/main integration, PR, tag or release. Split Decision: Follow Existing Split. Anti-pattern check: clear within initial change scope, reuse original finalizer/fixtures, no new execution path. Review-fix pending candidate results. Both repositories synchronized.

## B4 B20 first behavioral GREEN and combined writer proof - 2026-12-11

Pinned cf96ea8805d8a15119f132a89098a487d57fdcc6 completed https://github.com/recon-labs/recon-core/actions/runs/48873440508 job 150295758740: 146 native/live report tests (126 baseline + 20 real CLI report-fault), 413 related, 12 CLI privacy, 13 status/mixed policy, 22 JSON precedence/cleanup cases (11 v1 + 11 new v2), cumulative 1706 passed/1 Windows-junction Linux skip/12 warnings, formatting, mypy 132 files, capture validation/73 script tests/branch advisory GREEN. All 31 additional B20 behavior cases passed. Overall workflow RED solely Ruff I001 unnecessary blank line between first-party imports at tests/services/test_run_evidence.py:12-14; removed exact blank line per logged fix. No product defect established.

Expanded approved B17/B20 actual public proof at e688efadcd3c4d4a57407079496dc4fefec13074: real DuckDB row-count and missing-key failing checks, actual RunService.execute, all four optional/required detail/report combinations x six fault variants (24 cases): CSV only, combined CSV/HTML, JSON replace, combined CSV/HTML/JSON, JSON stage cleanup uncertainty, CSV rollback cleanup uncertainty. Inject at existing os.replace and Path.unlink operation boundaries; record exact once-only CSV1/CSV2/HTML/JSON order, staged JSON actual committed sibling files before final commit, primary v1 field oracle and unchanged two failures, exact literal command diagnostics/severity/ordinals/messages/hints, retained successful sibling if JSON commits, rollback verified current receipts if JSON fails, uncertain residue and no false committed snapshot, prior CSV/HTML and database bytes unchanged, no raw error/path. Historical private receipt fault tests unchanged. No additional policy or product path. Capture +1 mapped existing artifact lifecycle row, 639 expected; regression_capture_decision: row-added. CI directly selects 24-case matrix as well as cumulative suite. Initial candidate run 48876359958 job 150306024868 in progress. Follow-up 87fe5bd2ba34d76c34180b6ccd50d6ca6b8ba2df splits two >100-character literal diagnostic strings without changing values; exact source readback no >100-character lines. Latest run https://github.com/recon-labs/recon-core/actions/runs/48876395600 observed {"id":150306138247,"status":"in_progress","steps":[{"name":"Actual native public activation","status":"in_progress","conclusion":null},{"name":"Public policy and private receipt regressions","status":"pending","conclusion":null},{"name":"Live CLI privacy and migrated publication regressions","status":"pending","conclusion":null},{"name":"Remaining primary status publication and blocked mixed policy","status":"pending","conclusion":null},{"name":"B20 real combined CSV report and JSON faults","status":"pending","conclusion":null},{"name":"B20 required JSON precedence and cleanup","status":"pending","conclusion":null},{"name":"Cumulative public v2 migration inventory","status":"pending","conclusion":null},{"name":"Formatting lint and typing","status":"pending","conclusion":null},{"name":"Regression capture and advisory","status":"pending","conclusion":null}]}. No new 24-case GREEN claim. Exact delta since first B20 candidate: one test file, capture, temporary workflow, continuity only. Split Decision: Follow Existing Split. Anti-pattern check: clear in changed scope, existing owner and native fixtures reused; no behavior weakening, no new finalizer or permission policy. Review-fix pending exact expanded validation and cumulative review. Remaining: B20 detail unavailable/writer-fault mixed primary runtime/terminal proof where applicable, invalid config and mandatory preflight exact diagnostic contract, stop timing and full cumulative exit review; preserve existing v1 and private B3 cases. Local checkout unavailable, approved remote CI fallback. B19 accepted; B20 not accepted; B21/B22 not started. Both repositories sync, no feature/main merge, PR, tag or release. Next: inspect 48876395600 exact logs, resolve any findings and complete B20 acceptance dimensions.

## B4 B20 combined-fault GREEN and stop/early failure extension - 2026-12-11

Pinned e688efadcd3c4d4a57407079496dc4fefec13074 completed run https://github.com/recon-labs/recon-core/actions/runs/48876359958 job 150306024868: 170 live native/service cases (126 B19, 20 B20 report faults, 24 combined writer faults); 24/24 dedicated combined matrix, 413 related, 12 CLI privacy, 13 status, 22 required JSON v1/v2 precedence/cleanup, 1730 cumulative passed/1 Windows-junction Linux skip/12 warnings; formatting, mypy 132 files, capture/73 script tests/branch advisory GREEN; workflow RED solely the two previously identified 101/103-character oracle strings. Corrected at 87fe5bd2ba34d76c34180b6ccd50d6ca6b8ba2df. Latest combined candidate run https://github.com/recon-labs/recon-core/actions/runs/48876395600 job 150306138247: {"status":"completed","conclusion":"success","steps":[{"name":"B20 real combined CSV report and JSON faults","status":"completed","conclusion":"success"},{"name":"B20 required JSON precedence and cleanup","status":"completed","conclusion":"success"},{"name":"Cumulative public v2 migration inventory","status":"completed","conclusion":"success"},{"name":"Formatting lint and typing","status":"completed","conclusion":"success"},{"name":"Regression capture and advisory","status":"completed","conclusion":"success"}]}. All 55 additional B20 behavior cases passed. No product defect identified in these cases.

Expanded B20 test-only candidate 93de0a31757ee71031b18cbb8b19e0bc70bdef97: eight real native row-count fail cases crossing optional/required, before/after execution seal, report written/replace fault; event before seal must yield runtime error while preserving completed mismatch, after seal cannot rewrite primary; actual CSV retained; exact separation of stop and writer diagnostics, original v1 primary oracle, immutable database and no private path/error. Extend existing dispatch cancellation test with actual public v2 required report and details, preserving original execution-only assertions (same existing injected dispatch seam, not new native producer). Extend existing untrusted config/preset cancellation test to assert required settings not activated, exact safe diagnostic messages/hints and old snapshot/report/CSV bytes. Extend mandatory target preflight test with both writers required, exact preflight diagnostic and no compiled load or evidence output. Capture +2 refs, 641 expected; regression_capture_decision: row-added to existing lifecycle row. No production changes, permission policy or design changes. New candidate run https://github.com/recon-labs/recon-core/actions/runs/48877337867 observed {"id":150309416393,"status":"in_progress","steps":[{"name":"Actual native public activation","status":"in_progress","conclusion":null},{"name":"Public policy and private receipt regressions","status":"pending","conclusion":null},{"name":"Live CLI privacy and migrated publication regressions","status":"pending","conclusion":null},{"name":"Remaining primary status publication and blocked mixed policy","status":"pending","conclusion":null},{"name":"B20 early failures and stop precedence","status":"pending","conclusion":null},{"name":"B20 real combined CSV report and JSON faults","status":"pending","conclusion":null},{"name":"B20 required JSON precedence and cleanup","status":"pending","conclusion":null},{"name":"Cumulative public v2 migration inventory","status":"pending","conclusion":null},{"name":"Formatting lint and typing","status":"pending","conclusion":null},{"name":"Regression capture and advisory","status":"pending","conclusion":null}]}. Eight new parameter cases (63 total B20) and four existing test nodes/scenarios extended; new case validation not yet complete. No >100-character source lines in changed test files on readback. Review-fix: validate exact new candidate, check cancellation and safe config/preflight oracle against actual logs; correct defects without weakening primary proof. Remaining B20: actual unavailable detail with simultaneous writer fault under mixed policy and runtime outcome where applicable, exact CLI diagnostic terminal coverage and final cumulative review; check stop/timeout coverage against B20/B21 owner split. Split Decision: Follow Existing Split. Anti-pattern check: clear within change scope. Both repos synchronized. Local checkout unavailable, standing remote fallback. B19 accepted; B20 not accepted, B21/B22 pending. No feature/main integration, PR, tag or release. Next: inspect 48877337867 and complete remaining B20 proof.

## B4 B20 early-failure and stop proof, combined CLI diagnostics - 2026-12-12

Pinned 93de0a31757ee71031b18cbb8b19e0bc70bdef97 run https://github.com/recon-labs/recon-core/actions/runs/48877337867 job 150309416393: {"status":"completed","conclusion":"success","steps":[{"name":"B20 early failures and stop precedence","status":"completed","conclusion":"success"},{"name":"B20 real combined CSV report and JSON faults","status":"completed","conclusion":"success"},{"name":"B20 required JSON precedence and cleanup","status":"completed","conclusion":"success"},{"name":"Cumulative public v2 migration inventory","status":"completed","conclusion":"success"},{"name":"Formatting lint and typing","status":"completed","conclusion":"success"},{"name":"Regression capture and advisory","status":"completed","conclusion":"success"}]}. 178 passed in 34.18s; 413 passed in 25.07s; 12 passed, 89 deselected in 14.80s; 13 passed, 257 deselected in 2.59s; 12 passed, 304 deselected in 1.64s; 24 passed, 154 deselected in 4.69s; 22 passed, 23 deselected in 0.36s; 1738 passed, 1 skipped, 12 warnings in 168.41s (0:02:48); 10 files already formatted; All checks passed!; Success: no issues found in 132 source files; Regression capture validation passed.; 73 passed in 1.08s; Regression capture decision advisory: no missing decisions found. All 63 additional B20 parameter cases and extended existing early-failure/dispatch cases passed dedicated gates. New candidate 56f8e1b0ba6d1c110ef6bf669064fa4515aa38f0 extends existing test_private_evidence_actual_cli_and_committed_v1_privacy: preserves all original 12 combinations, adds failed optional/required HTML with both detail requirements across none/malformed/native-error cases (12 additional parameters, 75 total new B20 cases). Actual native retained evidence/driver errors and actual report replace injection, exact literal unavailable-detail and report publication diagnostic dictionaries including ordinal/severity/message/hint, CLI labels/code/hint and detail-before-report and primary-native-before-report ordering, unchanged historical primary oracle, exact CSV references and authorized bytes, no failed report receipt, no raw exception/path in public structural surfaces, DB immutable. Additional ref in existing lifecycle capture row, 642 expected; regression_capture_decision: row-added; original privacy/handoff captures preserved. No production/HTML design changes or permission decision. Latest https://github.com/recon-labs/recon-core/actions/runs/48878149047 observed {"id":150312262324,"status":"in_progress","steps":[{"name":"Actual native public activation","status":"in_progress","conclusion":null},{"name":"Public policy and private receipt regressions","status":"pending","conclusion":null},{"name":"Live CLI privacy and migrated publication regressions","status":"pending","conclusion":null},{"name":"Remaining primary status publication and blocked mixed policy","status":"pending","conclusion":null},{"name":"B20 early failures and stop precedence","status":"pending","conclusion":null},{"name":"B20 real combined CSV report and JSON faults","status":"pending","conclusion":null},{"name":"B20 required JSON precedence and cleanup","status":"pending","conclusion":null},{"name":"Cumulative public v2 migration inventory","status":"pending","conclusion":null},{"name":"Formatting lint and typing","status":"pending","conclusion":null},{"name":"Regression capture and advisory","status":"pending","conclusion":null}]}. New 12 case validation pending; do not count as passed. Scope review: two files changed since continuity checkpoint, existing native CLI test reused, no second harness/finalizer. Remaining B20: inspect exact latest logs, correct any test/product/style findings; fresh cumulative review against B19 accepted c8cda96fe0204385d9fe89f434c1dc09754da360 and full B3 carryover, verify all precedence dimensions including existing validation-category seam (no native producer), and decide whether any additional actual public fault proof necessary before acceptance. B21 owns native resource/stop pressure, terminal-only full proof; no advance until B20 exit gates. Split Decision: Follow Existing Split. Anti-pattern check: clear in changed scope. Review-fix ongoing. Local checkout unavailable; approved remote CI fallback. Both repositories synchronized. No feature integration, PR, main merge, tag or release.

## B4 B20 final behavioral GREEN and cumulative review corrections - 2026-12-12

Pinned 56f8e1b0ba6d1c110ef6bf669064fa4515aa38f0 run https://github.com/recon-labs/recon-core/actions/runs/48878149047 job 150312262324 completed: 178 native/public, 413 related, 24 CLI privacy/mixed writer (12 prior + 12 new), 13 status, 12 early/stop, 24 combined writer, 22 JSON precedence/cleanup, 1750 cumulative passed/1 Windows-junction Linux skip/12 warnings, lint/mypy132/capture73/branch-wide advisory GREEN. All 75 new B20 parameter cases passed. Overall RED solely exact Ruff nested conditional formatting at test_evidence_acquisition.py:1726; applied exact two-line expansion f87f3f330beedcac0f69e3018387e8f273b0f84f, run 48882904808. Cumulative review compared full delta to accepted B19 c8cda96fe0204385d9fe89f434c1dc09754da360: no src changes; reviewed changed test blocks, approved B20/B21 boundary and carryover map, capture additions and temporary workflow. No runtime defect identified. Findings (test coverage P2): early failure additions replaced original default policy setup rather than preserving original fixture variants; parameterize original/default and required settings in both existing nodes (3 additional cases, total 78 B20). (P2 terminal proof) combined writer/cleanup matrix exercised actual public service but not all terminal labels/codes/order; route same 24 cases through existing CliRunner and delegate observer preserving actual service/JSON/filesystem assertions; verify exact command exit, code count/order, severity label/hint and private error suppression. This maps planned CLI terminal contract to existing test_run_evidence.py::test_json_last_commit_and_evidence_failures and actual CLI privacy test instead of duplicating harness in test_main.py. Corrected at 6f2d493c844ad43818c8751a56d9dab64ff023d6. Latest commit workflow lookup [{"id":48883049254,"status":"in_progress","conclusion":null}]; if not returned yet resolve by exact commit SHA next turn. Source readback no >100-character lines. No new test node/capture row needed; 642 refs preserved; regression_capture_decision: not-required (existing mapped nodes expanded). Split Decision: Follow Existing Split. Anti-pattern check: original coverage preservation and actual terminal proof corrected; no new owner, policy, permission decision or HTML design change. Review-fix: pending final validation and fresh cumulative review; do not accept B20 or start B21 yet. Local checkout unavailable, standing remote CI fallback; both repos synchronized. Feature/main unchanged; no PR/main merge/tag/release. Next inspect exact correction workflow, verify 78 additional cases (including preserved original fixtures) and re-review, then accept B20 and start B21 approved resource pressure/terminal truth. No new product behavior changes.

## B4 B20 acceptance and B21 entry - 2026-12-12

Exact pinned 6f2d493c844ad43818c8751a56d9dab64ff023d6 run https://github.com/recon-labs/recon-core/actions/runs/48883049254 job 150329404178 completed GREEN: 178 native, 415 related, 24 CLI privacy, 13 status, 15 early/stop, 24 compound writer/CLI, 22 required JSON precedence, 1753 cumulative passed/1 Windows-junction Linux skip/12 warnings, all ten files formatted, lint/mypy132/capture73/branch-wide advisory GREEN. Preceding formatting-only run 48882904808 also fully GREEN (1750 cumulative). Fresh review exact delta f87f3f330beedcac0f69e3018387e8f273b0f84f to 6f2d493 confirms restored original fixtures, actual CLI delegate and unchanged existing service/filesystem checks; head d2f0f03de697a504e181755c702bd51c817813e2 differs only continuity note. Cumulative B20 review complete, no remaining actionable findings; B20 accepted, 78 new cases. B21 begins under existing authorization: preserve private pressure fixture and add actual optional/required public v2 16/256 MiB pressure variants, exact retained CSV, resource facts and original v1 oracle; real nine-family pass/fail terminal-only comparison with disabled native call trace, previous actual CSV/report and snapshot byte preservation, no evidence acquisition. 22 new cases (4 pressure +18 terminal), +2 capture refs expected 644; remaining release/cancellation/uncertain cleanup/late invalid retention/terminal early and incomplete scope proof pending. Split Decision: Follow Existing Split. No product or design or security/permission changes. Review-fix pending exact CI and further coverage. No feature integration, main merge, PR/tag/release. Local checkout unavailable, standing remote fallback.

B21 first candidate 04da842302ed6f6199e2183ce79b2fb8a59fabbc, workflow lookup [{"id":48885066198,"status":"in_progress","conclusion":null}]. Public actual native pressure cases use existing deterministic resource observation and genuine DuckDB OOM at 16 MiB, successful grouped comparison at 256 MiB, original private cases retained. Requiredness must not promote nonexecuted grouped detail to a requested writer failure; earlier/later actual receipts and bounded truncated examples verified. Terminal-only 18 actual native family/pass-fail cases compare disabled query/fetch trace and sealed primary results, preserve prior actual report/CSV and JSON bytes. Source-only review: no >100-character lines, two existing test modules, capture map, temporary CI and continuity; no executable product change. regression_capture_decision: row-added to existing publication lifecycle record, 644 expected refs. Validation not yet complete; 22 new cases pending. Split Decision: Follow Existing Split. Anti-pattern check: clear within initial scope; Review-fix pending. Both repositories synchronized. B20 accepted, B21 not accepted, B22 pending. Next inspect exact B21 run and extend existing actual cleanup/retention/cancellation tests to public finalization, verify early/partial terminal scope.

## B4 B21 first GREEN and expanded native lifecycle proof - 2026-12-12

Exact pinned 04da842302ed6f6199e2183ce79b2fb8a59fabbc run https://github.com/recon-labs/recon-core/actions/runs/48885066198 job 150336534446 completed GREEN: 196 native/public, 415 related, 24 CLI privacy, 13 status, 24 B21 pressure/terminal (2 original + 22 new), 15 early/stop, 24 combined writer, 22 JSON precedence, 1775 cumulative passed/1 Windows-junction Linux skip/12 warnings; all ten files formatted, lint, mypy132, capture validation/73 script tests and branch advisory GREEN. All 22 initial B21 new cases passed.

Expanded at 4bc44b467d942f8b52cd01bcf16192dd664e73e5: parameterize four existing test nodes with original private / optional public / required public. 44 additional cases (4 stop during cleanup, 2 cancellation before retention commit, 4 uncertain native/scratch release isolating database and continuing independent DB, 34 active key/grouped native stop/deadline/driver/malformed variants). Existing native interruption, cleanup ordering, resource/retention and comparison assertions preserved. Shared local test-only configured public invocation observer and actual receipt assertions use existing RunService owner, v1 primary oracle, verified retained records, exact detail status/counts and per-check refs, real CSV size/rows, report and command status/diagnostic separation, safe privacy and no staging residue. No product changes or new execution path. Preserve private variants; no false claim of native close proof when driver release uncertain. +4 existing lifecycle record refs expected 648; regression_capture_decision: row-added. Dedicated CI selection covers all 66 original+new parameter cases. Follow-up 0065e9bee40b8473f553e4ef4015185e40a8e49d wraps >100-character test privacy oracle only. Latest workflow lookup [{"id":48942172547,"status":"in_progress","conclusion":null}]; exact new candidate validation pending. Source-only review: three files changed since previous checkpoint, common assertion helper used only within existing test module, all preexisting native assertions retained; no source/product/HTML design changes. Split Decision: Follow Existing Split. Anti-pattern check: clear within changed scope; review-fix pending actual new validation. Both repositories synchronized. Local checkout unavailable, approved remote CI fallback. No new design/permission decision; no feature integration/main merge/PR/tag/release. B19/B20 accepted, B21 in progress, B22 pending. Next inspect exact latest run, fix findings, complete actual resource admission, budget exhaustion and terminal early/incomplete scope as applicable, then B21 cumulative review-fix. 22 new passed, 44 pending, 66 new total.

## B4 B21 resource admission and evidence-budget extension - 2026-12-12

Previous expanded lifecycle candidate 0065e9bee40b8473f553e4ef4015185e40a8e49d run https://github.com/recon-labs/recon-core/actions/runs/48942172547 job 150529492518 observed native activation, related policy/receipts, and pressure/terminal steps GREEN, dedicated 66-case lifecycle step in progress. No claim the 44 new lifecycle cases passed yet. Latest resource/budget candidate 77f7df6cbfb1975a85e644e1ba42d6f45d6ce5aa, run https://github.com/recon-labs/recon-core/actions/runs/48942412697 job 150530272746, observed in_progress. Extend three existing private nodes with optional/required configured public variants, preserving original private cases: 10 admission cases (fixed unknown capacity, reduced memory, unknown percentage, zero, view scan rejection), 2 row-run/per-check limit cases and 4 exact encoded cumulative byte budget/one-byte-shortfall cases. 16 additional parameter cases. All original native admission/attempt/readback/release and exact retention assertions preserved. Actual public JSON/HTML, truthful skipped vs unavailable vs written, no CSV on inadmissible checks, exact retained CSV bytes and counts, configured limits, budget reason when proven, original primary v1 oracle, requiredness command mapping and unchanged database; reuse existing test-only observer and shared receipt assertion helper extended for zero eligible receipts and configured limits. No source/production change. +3 refs existing publication lifecycle row, 651 expected; regression_capture_decision: row-added. Dedicated CI selection for 24 original+new resource/budget cases. Exact delta one test file, capture and temporary CI. Source readback no >100-character lines; actual CI/review-fix pending. Total new B21 cases 82 (22 verified, 60 awaiting validation). Split Decision: Follow Existing Split. Anti-pattern check: clear in changed scope, no new runtime owner, security/permission decision or report design change. Local checkout unavailable, approved remote CI fallback. Both repos synchronized. B21 not accepted, B22 not started. No feature integration/main merge/PR/tag/release. Next inspect both exact runs, fix findings, finish terminal-only known-empty/unknown/incomplete and stop scope proof and cumulative B21 review; do not count pending cases as passed.

## B4 B21 lifecycle GREEN and terminal scope extension - 2026-12-12

Pinned 0065e9bee40b8473f553e4ef4015185e40a8e49d run https://github.com/recon-labs/recon-core/actions/runs/48942172547 job 150529492518 completed GREEN: 196 native/public, 415 policy/receipt, 24 CLI privacy, 13 status, 24 pressure/terminal, 66/66 lifecycle (22 original +44 new), 15 early/stop, 24 combined, 22 JSON, 1819 cumulative passed/1 Windows-junction Linux skip/12 warnings, formatting/lint/mypy132/capture73/branch advisory GREEN. Resource/budget 77f7df6cbfb1975a85e644e1ba42d6f45d6ce5aa run https://github.com/recon-labs/recon-core/actions/runs/48942412697 job 150530272746 dedicated resource/budget and lifecycle steps GREEN (all 82 new B21 behavioral cases verified); cumulative/static status {"id":150530272746,"status":"in_progress","conclusion":null,"steps":[{"name":"Cumulative public v2 migration inventory","status":"completed","conclusion":"success","number":15},{"name":"Formatting lint and typing","status":"completed","conclusion":"success","number":16},{"name":"Regression capture and advisory","status":"in_progress","conclusion":null,"number":17}]}. 

Terminal final coverage candidate b17adee0fc850a72ba0933109998fbc7c5dd4d85 run 48943015086: four actual native-prior-artifact terminal-only early cases (known empty, missing compiled, missing profile after plan, preset cancellation), five additional terminal variants of existing native stop boundaries (actual setup/fetch/deadline/cleanup, verified stopped counts and no durable output), all 13 original incomplete/foreign/complete scope variants extended with public terminal-only call through existing injected ScopeEngine seam (no new native producer) preserving existing execution-only assertions and prior artifact bytes. Test-only review found two incorrect oracle assumptions before validation: an empty directory is authoritative known empty, not missing; profile configuration failure occurs after plan construction but before finalized records. Corrected exact missing-directory fixture and profile unknown counts at 9f53c5429b3fce944b0967c48d4f268d0a9f077f. Latest workflow lookup [{"id":48943080321,"status":"in_progress","conclusion":null}]. New 9 parameter cases pending (91 B21 new total, 82 verified), 13 existing cases additionally extended. +3 refs existing lifecycle row, 654 expected; regression_capture_decision: row-added. Existing owners reused, no production change, no design or permission decision, local checkout unavailable (approved remote fallback). Split Decision: Follow Existing Split. Anti-pattern check: scope-oracle findings corrected. Review-fix pending new validation and cumulative review. Both repos synchronized. B19/B20 accepted, B21 not accepted, B22 not started; no integration/main merge/PR/tag/release. Next verify latest candidate, correct findings, cumulative review of B21 vs 6f2d493c844ad43818c8751a56d9dab64ff023d6; consider existing structural projection failure v1/v2 preservation before B21 acceptance; then begin B22.

## B4 B21 full behavioral GREEN and cumulative review corrections - 2026-12-12

Pinned 77f7df6cbfb1975a85e644e1ba42d6f45d6ce5aa run https://github.com/recon-labs/recon-core/actions/runs/48942412697 job 150530272746 completed GREEN: 1835 cumulative passed/1 Windows-junction Linux skip/12 warnings, 24 admission/budget, 66 lifecycle, 24 pressure/terminal, all static and capture/73 script/advisory gates GREEN. Preceding terminal candidate b17adee0fc850a72ba0933109998fbc7c5dd4d85 run 48943015086 reproduced the two already corrected test-oracle issues (missing directory vs empty directory and profile planned-only scope), 1842 passed/2 failed; corrected 9f53c5429b3fce944b0967c48d4f268d0a9f077f run https://github.com/recon-labs/recon-core/actions/runs/48943080321 job 150532448330: 200 native/public, 415 related, 24 CLI privacy, 13 status, 24 pressure/terminal, 27 terminal scope, 24 admission/budget, 66 lifecycle, 15 early/stop, 24 compound, 22 JSON, 1844 cumulative passed/1 Linux skip/12 warnings. All 91 new B21 cases behavior GREEN; lint, mypy132, capture73 and advisory GREEN. Only overall RED was exact Ruff format diff in test_run_service_bound_execution.py (single-line dict comprehension); applied exact correction 16391f688a535cc403dbe2291b6e3d35694bf41e.

Cumulative review against accepted B20 6f2d493c844ad43818c8751a56d9dab64ff023d6 confirmed no production code or approved HTML changes, original private variants retained, actual native calls/pressure/release fixtures and terminal scope owner retained. Review findings: shared lifecycle test helper checked per-check reference consistency and count but not complete literal ordered reference identities or contract-level preserved fields; strengthened exact JSON top shape, original contract field equality, literal JSON/HTML/CSV refs and complete order, CSV invocation identity. Managed-memory public fixture repeated shared observer and receipt checks; reuse existing test helper without lowering prior pressure/status/truncation/privacy or original private assertions. Existing structural projection failure regression only exercised v1 finalizer; preserve both original v1 cases and add two v2 variants across local/terminal, forbid evidence and both JSON writers, existing exact unknown-count and diagnostic/no-write assertions. Corrections at 4c2bd33f7f495efdc9652d7ee4b2b8058cccd7ca, line-length followup 2046ec75c0cbbfd95b129b10877b5eb46dc2ab36; workflow lookup [{"id":48949500125,"status":"in_progress","conclusion":null}]. 93 B21 new cases total (91 passed, 2 new pending; expanded shared assertions require exact fresh validation). 654 refs preserved (existing mapped nodes expanded, regression_capture_decision: not-required). Split Decision: Follow Existing Split. Anti-pattern check: duplication and proof findings corrected. Review-fix ongoing until latest candidate clean and fresh cumulative review. No product defect identified, no new design/permission decision. Both repos synchronized, local checkout unavailable standing remote fallback. B19/B20 accepted; B21 not accepted until latest CI and review; B22 not started, no feature integration/main merge/PR/tag/release. Next inspect latest pinned workflow and correct any formatting/test issues then acceptance; B22 full platform/pin/documentation/owner/import/browser validation.

## B4 B21 final correction recheck and B22 read-only readiness inventory - 2026-12-12

Exact candidate 2046ec75c0cbbfd95b129b10877b5eb46dc2ab36 run https://github.com/recon-labs/recon-core/actions/runs/48949500125 job 150553080708 observed {"status":"in_progress","conclusion":null,"steps":[{"name":"Actual native public activation","status":"completed","conclusion":"success"},{"name":"Public policy and private receipt regressions","status":"completed","conclusion":"success"},{"name":"Live CLI privacy and migrated publication regressions","status":"completed","conclusion":"success"},{"name":"Remaining primary status publication and blocked mixed policy","status":"completed","conclusion":"success"},{"name":"B21 actual managed memory pressure and terminal truth","status":"completed","conclusion":"success"},{"name":"B21 terminal early incomplete and stopped scope","status":"completed","conclusion":"success"},{"name":"B21 actual resource admission and evidence exhaustion","status":"completed","conclusion":"success"},{"name":"B21 actual release retention and active native stop","status":"in_progress","conclusion":null},{"name":"B20 early failures and stop precedence","status":"pending","conclusion":null},{"name":"B20 real combined CSV report and JSON faults","status":"pending","conclusion":null},{"name":"B20 required JSON precedence and cleanup","status":"pending","conclusion":null},{"name":"Cumulative public v2 migration inventory","status":"pending","conclusion":null},{"name":"Formatting lint and typing","status":"pending","conclusion":null},{"name":"Regression capture and advisory","status":"pending","conclusion":null}]}. Fresh review of correction delta 9f53c5429b3fce944b0967c48d4f268d0a9f077f..2046ec75c0cbbfd95b129b10877b5eb46dc2ab36: exact Ruff correction, literal ordered run/HTML/CSV receipts and CSV invocation IDs, contract fields preserved, memory fixture reuse preserves previous assertions, v1/v2 projection failure guards forbid both JSON writers and evidence. No further actionable finding in this delta. B21 acceptance still requires full exact CI GREEN, not merely dedicated steps. No additional executable change this checkpoint. B22 read-only readiness inventory: existing ci.yml 3 standard Python lanes +3 DuckDB semantic lanes +4 pinned versions 1.0.0/1.3.2/1.4.5/2.0.1; native-resource-compatibility.yml 9 Linux/macOS/Windows older/current/rolling lanes. Confirmed actual selection gap already authorized P4 lines 1615-1629: semantic/pin jobs omit tests/evidence and tests/artifacts, native jobs only explicitly include historical test_run_result_writer.py, omit test_evidence_publication.py and tests/evidence. B22 extend existing selections, preserve exact older not-bignum selection and required-native flag, record exact node collection and actual environment for all 19 lanes. Do not add permanent parallel workflow or widen support claims. Existing isolated validation workflow is temporary; remove before integration. Read-only docs inventory confirms stale current claims in README.md (reports/history combined planned), docs/framework/evidence.md (future evidence and v1), docs/user-guide/evidence.md (future paths), docs/implementation/cli-services.md (v1), docs/user-guide/cli.md (future evidence), testing-plan and Unreleased; follow approved delivery map lines 1839-1865 including exact config/limits, diagnostics, compatibility/inventory, project structure, architecture, RH11 and browser review. Preserve historical ADRs and future history/sinks/type milestones. Existing config _evidence_policy.py docstring also stale private-only claim; review in B22 owner audit. No B22 implementation before B21 exit. Split Decision: Follow Existing Split. Anti-pattern check: fresh correction diff clear, B22 existing CI/docs reuse. Review-fix: B21 exact run pending. Both repos synchronized; standing remote fallback, no feature/main integration, PR/tag/release. Next inspect 48949500125, accept B21 only if fully GREEN, then B22 authorized CI/docs changes and actual browser/owner/scale validation.

## B4 B21 final dedicated gates GREEN - 2026-12-12

Exact 2046ec75c0cbbfd95b129b10877b5eb46dc2ab36 workflow https://github.com/recon-labs/recon-core/actions/runs/48949500125 job 150553080708: all dedicated steps 5-15 completed success, including strengthened receipt identities and structural projection v2 cases. Full exact CI still {"status":"in_progress","conclusion":null,"steps":[{"name":"Cumulative public v2 migration inventory","status":"in_progress","conclusion":null},{"name":"Formatting lint and typing","status":"pending","conclusion":null},{"name":"Regression capture and advisory","status":"pending","conclusion":null}]}; final cumulative count not yet observed. Prior completed behavioral proof 1844 passes/91 additional cases; two new projection variants passed dedicated selection, total 93 new B21 cases behavior verified. Read-only B22 documentation inventory refined: public-contract-inventory.md rows for current run result v1, evidence/report and failure-detail planned, compatibility-matrix.md current lifecycle and report rows, user guide CLI current output listing, project config model and evidence defaults all require actual delivered scope update. Existing evidence-writers.md is authoritative implemented format/lifecycle explanation; preserve prior history and future external sinks. No code changes, no B22 implementation before final B21 gate, no new decision. Split Decision: Follow Existing Split. Anti-pattern check: clear in rechecked correction scope. Review-fix exact cumulative/static/capture outstanding. Both repos synchronized; no PR, integration, tag, or release. Next inspect exact run conclusion; if GREEN accept B21 and start B22 existing 19-job workflow selection and public docs. Local checkout unavailable, approved remote CI fallback.

## B4 B21 acceptance and B22 initial implementation - 2026-12-12

Exact 2046ec75c0cbbfd95b129b10877b5eb46dc2ab36 run https://github.com/recon-labs/recon-core/actions/runs/48949500125 job 150553080708 completed GREEN: 1846 cumulative passed/1 Windows junction Linux skip/12 warnings; 200 native/public, 415 related, 24 CLI privacy, 13 status, 24 pressure/terminal, 31 terminal/projection, 24 admission/budget, 66 lifecycle, 15 early/stop, 24 compound, 22 JSON; formatting/lint/mypy132/capture73/advisory GREEN. Fresh correction and owner-boundary review clear; B21 accepted (93 new cases). B22 initial: existing CI and native workflow selections now include actual evidence and both writer suites; verbose test-node/skip reporting, original numeric exclusions unchanged. Temporary isolated audit push trigger on existing two workflows only (remove before integration); 19 existing matrix jobs, not a new permanent workflow. Public user guide evidence/config/CLI, service docs, README and Unreleased aligned to actual v2 and optional bounded local CSV/HTML, no history/sink claim. Remaining approved delivery map docs, full exact 19-lane proof, capture dispositions and RH11/browser/scale review pending. No production behavioral changes, new policy or permission decision. Split Decision: Follow Existing Split. Anti-pattern check: existing workflow/doc owners reused; review-fix ongoing. Local checkout unavailable standing remote fallback. No feature integration/main merge/PR/tag/release.

B22 initial exact candidate 5a39139339f9909f52ab48cabb18ff7d90afbe13, push workflow lookup [{"id":48951805534,"name":"Native resource compatibility","status":"queued","conclusion":null},{"id":48951803974,"name":"CI","status":"in_progress","conclusion":null},{"id":48951803927,"name":"M9.2 B19 live native activation","status":"in_progress","conclusion":null}]. Matrix results pending; do not treat any previously tested revision as proof of B22. Review remaining public delivery map, inspect exact node/skip/OS logs, preserve original tests and current approved report. Temporary audit triggers and historical isolated workflow must be removed before final integration; no permanent extra workflow. Initial docs review still pending; no runtime changes.

## B4 B22 initial matrix RED and test-proof correction candidate - 2026-12-12

Exact initial candidate 5a39139339f9909f52ab48cabb18ff7d90afbe13: standard CI https://github.com/recon-labs/recon-core/actions/runs/48951803974 5/10 GREEN, native https://github.com/recon-labs/recon-core/actions/runs/48951805534 4/9 GREEN, separate cumulative https://github.com/recon-labs/recon-core/actions/runs/48951803927 GREEN (not a substitute for the matrix). All ten failed job logs inspected: three standard Python lanes each failed two exact workflow-command guards (2836 passed); DuckDB 1.0.0 and 1.3.2 standard and older Linux/macOS/Windows native lanes each failed the same 28 aggregate evidence cases (native execution counts 6 vs 3, 8 vs 4, 9 vs 6); Windows current/rolling each failed one path test and Windows older additionally failed the same path test. Prior aggregate admission proof counts actual native statements and excludes DESCRIBE only for the comparison SQL count; adapter _resolve_logical_types binds the same SELECT for older broad DB-API type categories. Native count assertions previously omitted those metadata reads. Windows failure is FileNotFoundError at existing mandatory target writer component inspection for absent/../target, not a report write; no policy or runtime change authorized. A Windows subprocess reader CP1252 warning observed in existing interruption test remains to inspect.

Test-only candidate d51296a6f72e7b4e5a4d9df9a60698c9bbf5b4c2: updated the two CI guard tests to exactly require expanded selections and verbose skip/node flags, preserving original pins, numeric exclusions and hard gates. Live native evidence test records actual verified-reader SQL, distinguishes paired DESCRIBE of the preceding statement from the explicitly planned grouped projection description immediately preceding the projection, verifies fixed non-fallback plan size, exact fetch/execute counters, one open per invocation, expected metadata counts and consistency across evidence modes, and retains all previous comparison/privacy/no-late-read assertions. Windows path proof explicitly expects the inherited missing-component failure, verifies no result/evidence/report is published, then creates the missing directory as fixture setup and exercises the same unverified original root binding through the real writer; foreign rejection and non-Windows positive unchanged. No skips, no new production logic or policy. Changed exactly three existing test files. Existing capture nodes extended; no new reference needed for workflow command maintenance (capture_not_required: CI selection guard only); regression_capture_decision: row-added (existing evidence and namespace node proof extended; capture disposition review pending). No new user decision, Split Decision: Follow Existing Split. Anti-pattern check: clear for initial test-only owner-boundary diff; fresh cumulative review and platform proof pending. Review-fix: pending; no acceptance claim. Local checkout unavailable, standing remote fallback. Exact candidate standard https://github.com/recon-labs/recon-core/actions/runs/48955733330, native https://github.com/recon-labs/recon-core/actions/runs/48955733344, separate cumulative https://github.com/recon-labs/recon-core/actions/runs/48955733374 triggered. Next inspect exact failures/skips/warnings and review-fix, finish delivery docs, RH11/browser/scale, final capture and cleanup. No feature/main merge, PR, tag or release.

## B4 B22 native matrix GREEN; pinned pre-commit correction and compatibility docs - 2026-12-12

Exact d51296a6f72e7b4e5a4d9df9a60698c9bbf5b4c2 standard https://github.com/recon-labs/recon-core/actions/runs/48955733330 7/10 GREEN, native https://github.com/recon-labs/recon-core/actions/runs/48955733344 9/9 GREEN; cumulative https://github.com/recon-labs/recon-core/actions/runs/48955733374 GREEN (1846 passed, one Linux Windows-junction skip, 12 warnings; 73 capture tests, static/capture/advisory passed). All three previous failure groups passed. Each standard no-extra Python 3.11/3.12/3.13 job had 2838 passed/1019 skipped/11 warnings; failed only pre-commit pinned Ruff UP038 at two isinstance tuple expressions in _run_result_projection.py. Ordinary lint/format/mypy passed. All nine native lane logs inspected: Linux each 2925 passed/24 platform skips, macOS each 2926 passed/26 platform skips, Windows each 2939 passed/10 platform skips, 12 warnings each; numeric older 76 passed/10 existing BIGNUM deselections, others 86 passed. Skips cover platform-specific ACL/junction/rename/pipe tests, case-sensitive filesystems and unavailable independent volume fixture; no required-native missing dependency or unexplained evidence skip in these logs. Standard old-pin 1.0.0/1.3.2 also 2925 passed/24 skips and 76 numeric passed/10 deselected. Non-native standard intentionally lacks DuckDB. Prior Windows interruption-test CP1252 reader warning did not recur on any of three Windows correction lanes; test subprocess used locale text decoding and only inspected exit status/stderr on failure.

Exact correction d2441c8b59f6a8f040193c50ffcb5e324e7db416: changed two equivalent isinstance tuple forms to union syntax required by pinned Ruff (Python >=3.11 supported); retained subprocess diagnostic bytes instead of implicit locale text decoding in existing native interruption test, same timeout/returncode/native proof, no product behavior change. Public contract inventory and compatibility matrix updated to implemented v2 JSON, structural HTML v1 and bounded typed CSV v1, explicit opt-in, local ownership/cleanup/terminal-only, historical v1 and future external sink boundaries. No workflow/lint configuration, version, policy, permission, HTML renderer or comparison change. Exact readback confirms four changed files. Remaining delivery map read-only inventory: framework evidence intro, implementation diagnostics current-output statements, project loading/structure evidence mapping, architecture diagnostics, checklist/testing-plan/build-order and final proof ledger still require review/refresh as applicable. Existing capture nodes retained; no additional capture required for syntax-only and subprocess diagnostic transport corrections (regression_capture_decision: not-required); final branch-wide advisory and dispositions pending. Split Decision: Follow Existing Split. Anti-pattern check: clear within correction owner boundaries; Review-fix: pending exact revalidation and cumulative RH11/browser/scale/remaining-doc review. Standard https://github.com/recon-labs/recon-core/actions/runs/48958677405, native https://github.com/recon-labs/recon-core/actions/runs/48958677396, cumulative https://github.com/recon-labs/recon-core/actions/runs/48958677399 triggered; no acceptance before required evidence. Local checkout unavailable, approved remote fallback. No feature/main integration, PR, tag or release. Next finish public delivery docs, inspect exact run results, repeat review-fix and final milestone proof/temporary workflow cleanup.

## B4 B22 delivery documentation alignment and standard matrix GREEN - 2026-12-12

Exact d2441c8b59f6a8f040193c50ffcb5e324e7db416 standard run https://github.com/recon-labs/recon-core/actions/runs/48958677405 completed 10/10 GREEN including all pinned pre-commit hooks; cumulative https://github.com/recon-labs/recon-core/actions/runs/48958677399 GREEN (1846 passed, one platform skip, 12 warnings, regression capture 73 passed and static checks). Native https://github.com/recon-labs/recon-core/actions/runs/48958677396 observed six GREEN Linux/macOS lanes, three Windows running, zero failed. No extrapolation to latest revision or completed matrix. Prior exact native 9/9 already recorded.

Public delivery map update b249ce7909d29afe03056bd0d44142c87ea0e5b3 changes only nine existing docs: architecture project config/diagnostics, framework evidence/project structure, user project structure, implementation diagnostics/testing-plan/build-order, compatibility checklist. Replaces stale v1/planned claims and obsolete output paths with actual versioned JSON/CSV/HTML and default/opt-in/terminal-only configuration; documents fixed writer diagnostic codes, safe precedence, unchanged ownership and future sink/state boundaries. Fresh doc diff review restored explicit future null/tolerance/normalization, probabilistic, prerequisite and CDC identity carryover in framework evidence and removed incidental hard milestone label from evidence writer docs. Approved report design/renderer/fixture unchanged. No production or test changes from d2441c8b; documentation-only difference verified. Delivery doc alignment implemented; final browser/scale, full cumulative review, all-lane exact proof, capture dispositions and cleanup still open. New documentation candidate runs https://github.com/recon-labs/recon-core/actions/runs/48959584464 (standard), https://github.com/recon-labs/recon-core/actions/runs/48959584407 (native), https://github.com/recon-labs/recon-core/actions/runs/48959584377 (cumulative), initially queued/running. Latest follow-up is docs-only; inspect diff and revalidate final docs/tree, do not label milestone accepted. Split Decision: Follow Existing Split. Anti-pattern check: clear within reviewed documentation ownership; no new doc tree, no permission decision or new capability. Review-fix: pending final scope. regression_capture_decision: not-required for docs-only correction; prior captured behavioral references unchanged. Local checkout unavailable, approved remote fallback. Next inspect platform and docs validation, actual browser/scale review and RH11 owner audit, cumulative review-fix and remove temporary CI before integration. No PR, main/feature merge, tag or release.

## B4 B22 full compatibility GREEN and actual browser/scale candidate - 2026-12-12

Exact d2441c8b59f6a8f040193c50ffcb5e324e7db416 correction native https://github.com/recon-labs/recon-core/actions/runs/48958677396 now 9/9 GREEN; standard prior 10/10 GREEN. Exact b249ce7909d29afe03056bd0d44142c87ea0e5b3 delivery-doc candidate standard https://github.com/recon-labs/recon-core/actions/runs/48959584464 10/10 GREEN and native https://github.com/recon-labs/recon-core/actions/runs/48959584407 9/9 GREEN; cumulative https://github.com/recon-labs/recon-core/actions/runs/48959584377 job 150585434441 completed 1846 passed/one platform skip/12 warnings, static/capture73/advisory GREEN. Final docs-only follow-up 5ba04af105f90ec2a394da9598d4f4ddc0a8aaf4 not independently matrix validated yet; code/test blobs unchanged. No unexplained required-native skips in prior complete lane log review; final exact log reconciliation remains part of exit.

RH11 targeted owner audit at d73e0e18d98ac8b3c5601bfbfcc446a96244c77c: approved HTML renderer blob 8afe3ab61b05a370988ed9ad2d43f4ef400d1d78 exactly identical to approved Dec 10 revision. Actual renderer imports only re/Iterator/dataclass/escape/Literal, accepts frozen allowlisted _ReportView and streams bounded fragments; no adapter, filesystem, raw result or policy owner dependency. Existing run service executes then calls single finalizer with artifact_version=2; finalizer calls shared structural projection, trusted evidence records, artifact namespace/CSV writer, receipt-backed report view, command resolution and JSON-last verification/commit. Service projection validates scope, check status/execution, categorical detail status, references and diagnostics; report does not infer comparison or authorization. Artifact owner streams CSV/HTML and owns receipts, namespace and stages. CSV encoder consumes sealed retained records and existing explicit policy, not database calls. Targeted RH11 review found no new responsibility/permission expansion or presentation dependency; full cumulative architecture/anti-pattern and capture review still pending.

Temporary existing isolated workflow only extended with a test-only browser/scale job at d73e0e18d98ac8b3c5601bfbfcc446a96244c77c. Run https://github.com/recon-labs/recon-core/actions/runs/48977560158 job 150642445783 installing browser tooling; no result yet. Actual mixed native RunService publication test produces two reports with real verified CSV, primary exit 1/command exit 3 required detail failure; separate synthetic generated empty/unknown and long 256-check views for browser review, not claimed native. Planned offline Chromium 1280x960/390x844, sections, no overflow/network, actual CSV destinations, keyboard toggle/focus, text contrast, print-media screenshots, bounded streaming scale at 1/64/256/1024 synthetic checks, existing renderer/native budget/pressure tests and branch-wide origin/main advisory/pre-commit. Upload synthetic screenshots only, retention seven days; inspect actual browser outputs before acceptance. No runtime dependency or permanent workflow; temporary job and triggers must be removed and exact candidate tree verified before integration. Standard https://github.com/recon-labs/recon-core/actions/runs/48977560159 and native https://github.com/recon-labs/recon-core/actions/runs/48977560162 also triggered. Split Decision: Follow Existing Split. Anti-pattern check: clear within targeted RH11 ownership review. Review-fix: pending actual browser/scale, final exact validation, full cumulative review and capture reconciliation. No new decision, no design change. Local checkout unavailable, standing remote fallback. No merge/PR/tag/release. Next inspect job outcomes/screenshots, correct validation findings, complete RH mapping and exit review, then cleanup temporary workflow/triggers and validate exact final tree.

## B4 B22 actual browser/scale proof and narrow metric readability correction - 2026-12-12

Exact d73e0e18d98ac8b3c5601bfbfcc446a96244c77c browser job 150642445783 https://github.com/recon-labs/recon-core/actions/runs/48977560158 passed actual mixed native publication fixture, browser and synthetic scale, and 81 existing structural/budget/native pressure tests. Chromium 160.0.8195.19 Linux x86_64 Ubuntu 22.04; desktop 1280x960 and mobile 390x844, five generated cases per viewport (two actual committed reports with verified CSV, synthetic known-empty/unknown/256 long-check), ordered sections, no document overflow, keyboard/focus, actual local CSV destination identity, zero external HTTP requests, minimum calculated text contrast 6.0117:1, print-media screenshots (not physical printer pagination proof). Synthetic streaming scale 1/64/256/1024: emitted bytes 10555/231957/909917/3624421; calculated bounds 25015/1133672/4522377/18085726; max fragment 3769 bytes each; 47/1112/4376/17432 fragments; measured generation including projection and file write .002/.017/.064/.252 seconds on this runner, not native reconciliation throughput or universal guarantee. Branch-wide origin/main capture advisory clean. Cumulative job 150642445994 1846 passed, one platform skip, 12 warnings; static/capture 73 passed/advisory GREEN. Native https://github.com/recon-labs/recon-core/actions/runs/48977560162 9/9 GREEN; standard https://github.com/recon-labs/recon-core/actions/runs/48977560159 7/10, three non-native Python test suites passed 2838 each and failed only trailing whitespace hook on temporary browser YAML. Browser job likewise RED only that final hook. Artifact https://github.com/recon-labs/recon-core/actions/runs/48977560158/artifacts/16618053123 downloaded and all 28 screenshots visually reviewed via desktop/mobile contact sheets. Desktop, status hierarchy, attention, details, evidence, print-media and mobile table scrolling match approved design. Finding: unknown count wraps final letter in right mobile metric cells; automated document overflow alone did not detect it. No privacy or hierarchy change identified. Print-media screenshots do not substitute physical print preview/pagination, and only synthetic fixtures used for scale.

Correction 084c5ad8bb0b1a8f26624566df86aa2d11d9539f adjusts existing mobile-only metric horizontal padding and responsive font sizing, preserves desktop CSS, structure, status semantics, offline behavior, version 1 and original design reference; removes single trailing-whitespace line and adds actual-browser single-line width assertion for all four Unknown metrics and expanded real failed check screenshot. Immediate diff review found wrong indentation in inserted temporary validation block; corrected at 7ee1f3222f1552f7efbc77c6d9340a9f32308753, verified case-loop indent and no trailing whitespace. Renderer blob 3c13fe570f9863ed2dd22ea266c135b25773acf3; original approved blob remains historical reference. design-integrity decision: local-fix, necessary readability defect, not material redesign. No new product/security/permission decision. Existing report capture record remains; temporary browser criterion is documented in report design contract, no new permanent browser test dependency or workflow; regression_capture_decision: not-required (existing report structure capture remains, actual browser proof carried forward). Fresh exact run lookup [{"id":48979310722,"name":"Native resource compatibility","status":"queued","conclusion":null},{"id":48979310702,"name":"CI","status":"queued","conclusion":null},{"id":48979310695,"name":"M9.2 B19 live native activation","status":"queued","conclusion":null}]. No acceptance until actual correction proof and screenshot inspection, final cumulative review/capture reconciliation and clean final-tree checks. Split Decision: Follow Existing Split. Anti-pattern check: clear in local correction scope. Review-fix: findings corrected, revalidation pending. No merge, PR, tag or release. Both repos synchronized; local checkout unavailable, remote CI fallback.

## B4 B22 confirmed mobile correction and capture carryover review - 2026-12-12

Maintainer explicitly confirmed the narrow-screen readability correction and authorized continuing ("confirmed. go", 2026-12-12). Exact candidate 7ee1f3222f1552f7efbc77c6d9340a9f32308753, renderer blob 3c13fe570f9863ed2dd22ea266c135b25773acf3, browser job 150648022566 [run 48979310695](https://github.com/recon-labs/recon-core/actions/runs/48979310695) fully GREEN including pinned pre-commit and branch-wide origin/main advisory. Real publication fixture passed; 81 structural/native budget/pressure cases passed. Chromium 160.0.8195.19 Ubuntu 22.04 Linux x86_64, 1280x960 and 390x844, both five-case viewport groups passed, zero external requests, contrast 6.0117:1. New exact single-line width assertion for all four Unknown metrics passed. [28 updated screenshots](https://github.com/recon-labs/recon-core/actions/runs/48979310695/artifacts/16619425782) downloaded and visually inspected as desktop/mobile contact sheets and full-size unknown-390 overview; all four Unknown labels readable on one line and actual failed check expanded with visible focus, preserved evidence links and approved structure. No further actionable visual defect found within checked viewports. Print media inspected, not physical pagination proof. Synthetic scale 1/64/256/1024: bytes 10632/232034/909994/3624498; bounds 25092/1133749/4522454/18085803; max fragment 3846 each; 47/1112/4376/17432 fragments; .001/.015/.056/.220 seconds on this runner, not a universal performance or native throughput claim. Approved design lock now records validated correction, historical original retained.

Read all nine previous exact native jobs (run 48977560162) and their actual selected nodes/skip summaries: each Linux lane 2925 passed/24 skipped, macOS 2926/26, Windows 2939/10; 12 warnings each. Older numeric lanes 76 passed/10 existing BIGNUM deselections, current/rolling 86 passed. No recurrence of unhandled subprocess decode warning; platform skips explicitly ACL/junction, open-file replacement, named pipes, case-sensitive collisions and independent-volume fixture unavailable on macOS/Windows (actual Linux proof). No missing required native dependency or unexplained skip. Corrected candidate standard/native and cumulative jobs still running at this observation; do not infer their final results.

Capture review: all six actual capture ledgers contain 81 records, 654 current test references, 136 gate assignments. Compared to P5 baseline 79/506/134, counts increased; exact preservation audit and gate dispositions still require explicit reconciliation, not merely count comparison. Current artifacts ledger retains deferred local report/receipt/retention assignments although proof now exists; final status changes must use exact corrected candidate and existing mapped test/owner proof. Specific P4 review of 20 due assignments across 18 records started: config policy/encoding, retained transport exhaustion, same-lease failure semantics and invocation handoff have concrete existing public service and encoding proofs; shared privacy cases use actual CLI/native canaries and run-result diagnostic owner tests, but match each exact obligation before closing. Compiled artifact immutability has later state/sink residual; expanded adapter testkit, parser/compiler, scope and state/sink obligations remain future and cannot be marked covered by local evidence. Current covered v1 projection privacy rationale needs version-aware refresh preserving historical v1 oracle. B22 correction workflow-only failures did not add reusable behavior capture; earlier B22 test correction entry stating row-added was imprecise because existing nodes were extended and no row was added in that iteration. Keep existing node names and assertions. No blanket gate closure. Split Decision: Follow Existing Split. Anti-pattern check: clear within reviewed browser and lane coverage, cumulative capture/ownership review pending. Design-integrity decision: local-fix, explicitly confirmed, browser review clean. Review-fix: corrected browser scope clean; final matrix and gate ledger review outstanding. No additional product or security/permission decision, no merge/PR/tag/release. Remote validation fallback; local checkout unavailable. Next finish exact capture dispositions and corrected matrix, then remove temporary validation workflow and isolated push triggers and validate final tree before integration.

## B4 B22 exact baseline capture preservation and residual privacy proof - 2026-12-12

Compared all six actual capture ledgers, exact approved P5 revision 52fd02a75f0408290415f1d9bfffe7c03f7ccef5 against 07803daac2920a94e1c0f44cc67f73240aa8acfb: 79/506/134 -> 81/654/136. Every original capture ID and file, each original per-record test reference and gate assignment, and all original gate statuses preserved (zero missing or changed). New records local-evidence-report-structure and local-evidence-receipt-and-namespace-lifecycle. Actual 22 due assignments (20 P4 baseline + two new report/receipt) reviewed against exact source and current mapped proof; older key metadata dependency/open, native aggregate lifecycle, grouped presence/null/type/large union tests were still private-only, and per-class native test checked sealed typed values and structural preview but not actual committed CSV for each restricted class. These are real proof gaps, not established production defects; no premature status closure. Cross-record proof for bounded key/grouped/evaluator, aggregate transport and result privacy, cleanup, failure-unit semantics, handoff, budget/encoding, configuration and report/receipt already exists in B19-B22 mapped nodes but needs exact final linkage. Compiled loader gate retains future state/sink residual; future adapter testkit and expanded parser/compiler requirements remain deferred. YAML/profile/local-resource diagnostic gates require exact current public-path review, not blanket closure.

Targeted candidate d96ba0943a1d1b6a8d6527ae5b0a576a754375a4 preserves all old private variants and existing capture markers/nodes, adds report-only variants to two metadata fault tests, three grouped presence tests (2 absence/null, 8 incompatible type, 1 high-cardinality), scalar/grouped lifecycle (12 pass/setup/query/result/connect/close), 25 additional variants total. Existing test fixture helper enables required report with details disabled, asserts actual committed JSON v2/HTML with matching invocation and exit categories, safe diagnostic messages/codes and no private fields or paths, no CSV/state/other writes. Original check/transport/factory/lifecycle assertions retained. Run https://github.com/recon-labs/recon-core/actions/runs/48980658453 job 150652491451 exact targeted step completed success, full job running; log retrieval while job running returned 404, no unobserved exact test count claimed as executed. Diff review corrected three overlong lines and duplicate report assertion at d94e2afeb41c4637ef204c5c50972dffa50c7af6, new runs 48980745357/48980745408/48980745362 queued. Further actual per-class export proof at a734a0b3b0d880d4a98cc596941ace438b93448d: extend existing marked native class authorization test through actual finalizer with same sealed outcome (four configured cases; preserve private and renderer assertions), verify exact eligible file set, per-row typed field authorization/omissions, byte count, primary/command results, real HTML/JSON privacy, database bytes unchanged. No new product code, test dependency, governance, scope or public decision. Existing capture node extensions, no invented refs, regression_capture_decision: not-required for new row, existing captured behavior extended; final capture rationale/status review pending exact proof. Candidate runs [{"id":48980878970,"name":"CI","status":"queued","conclusion":null},{"id":48980879001,"name":"Native resource compatibility","status":"queued","conclusion":null}].

Previous exact corrected candidate 7ee1f3222f1552f7efbc77c6d9340a9f32308753 standard run 48979310702 10/10 GREEN; browser and cumulative 48979310695 both GREEN; native 48979310722 observed 7/9 GREEN, remaining windows-older/windows-rolling running. No evidence of failure. Earlier 9/9 native proof preserved. Do not remove temporary validation until required exact current proof, finish per-gate mapping and appropriate disposition, then clean final tree and integrate only on accepted branch. Split Decision: Follow Existing Split. Anti-pattern check: existing test/fixture/capture owners reused, no product change or permission expansion. Review-fix: findings in coverage, targeted correction revalidation pending. Local checkout unavailable; remote fallback. Both repos synchronized. No PR, main/feature merge, tag or release.

## B4 B22 confirmed corrected renderer matrix GREEN and gate reconciliation checkpoint - 2026-12-12

Exact corrected renderer candidate 7ee1f3222f1552f7efbc77c6d9340a9f32308753 has standard 10/10 GREEN (48979310702), native 9/9 GREEN (48979310722, all final Windows lanes completed), cumulative/native and actual browser both GREEN (48979310695). Subsequent test-only extensions require their own exact validation; do not conflate these revisions. Earlier privacy variant run 48980658453 and corrected test-only run 48980745357 both completed their targeted metadata/group/lifecycle steps successfully. Earlier browser job 150652491671 passed browser/scale but failed pinned lint/format on four overlong lines in tests; three corrected in d94e2af, remaining long signature and call layout corrected in 37ea9912262433303bd8ddbbc63f3c3dd66800e1. Latest per-class export candidate a734a0b3b0d880d4a98cc596941ace438b93448d returned only queued standard/native runs 48980878970/48980879001, no isolated run visible; not yet proven. New candidate retains isolated per-class step even after preceding failure. Existing pending test-only jobs' completed logs not yet available; no exact executed count beyond observed selection success claimed.

Gate reconciliation at 37ea9912262433303bd8ddbbc63f3c3dd66800e1: 12 of 22 due assignments now marked covered based on actual prior proof, subject to final current-revision metadata and full validation: metadata-open privacy; bounded aggregate transport privacy; typed numeric transport privacy; aggregate lifecycle privacy; aggregate result privacy; grouped presence privacy; binding cleanup privacy; private failure-unit semantics; private retention/exhaustion publication; local report structure; receipt/namespace lifecycle; public evidence parser/config contract. Ten existing test references linked with matching capture markers across actual native comparison, privacy, cleanup, budget and mixed report tests. No new behavior or tests added in this commit beyond metadata markers and formatting. Updated historical v1 projection rationale to explicitly retain v1 oracle and actual v2 local output. Compiled-loader lifecycle stays deferred for future state/external sinks, with current local publication covered separately. Nine due assignments remain for final exact review: owned-bounded-key, owned-grouped-evidence, owned-evidence-evaluator, private-failure-unit diagnostics, invocation handoff diagnostics, YAML diagnostic redaction, YAML profile/source privacy, local-resource strict diagnostics, private evidence policy/encoding diagnostics. Do not close class-sensitive records before actual restricted CSV proof and remaining config/privacy records before exact owner-path review. Other adapter testkit and future parser/compiler gates unchanged. Exact inventory against approved P5 revision 52fd02a75f0408290415f1d9bfffe7c03f7ccef5: 81 records/664 references/136 assignments, all original 79/506/134 retained, zero missing; ten original deferred assignments intentionally covered and two added local assignments covered, no original covered gate weakened. regression_capture_decision: row-added (existing capture rows extended with concrete marked nodes and status rationale; no new capture IDs). Split Decision: Follow Existing Split. Anti-pattern check: existing capture/test owners reused. Review-fix: findings corrected in scoped proof and formatting, fresh full verification pending. No production or approved design changes. No new product/permission decisions. Candidate runs https://github.com/recon-labs/recon-core/actions/runs/48981397123 (isolated), https://github.com/recon-labs/recon-core/actions/runs/48981396840 (standard), https://github.com/recon-labs/recon-core/actions/runs/48981396850 (native) initially queued. Both repositories synchronized; remote fallback, local checkout unavailable. Next complete exact per-class and remaining config/privacy gate proof, validate all current gates, remove temporary workflows/triggers and verify clean integration tree. No feature/main integration, PR, release or tag yet.

## B4 B22 remaining configuration/privacy proof and restricted CSV test correction - 2026-12-12

Exact earlier privacy extension d96ba0943a1d1b6a8d6527ae5b0a576a756375a4 isolated native job 150652491451 (run 48980658453) completed GREEN: targeted original plus new 50 passed/237 deselected, 200 native public, 415 policy/receipt, 24 CLI privacy, 13 status, 24 pressure, 31 budget, 24 stop/release, 66 active native stop, 15 early, 24 combined, 22 required JSON, cumulative 1871 passed/1 platform skip/12 warnings; selected Ruff, mypy 132, capture73 and branch-wide advisory GREEN. Overall temporary workflow remained RED from separate pinned pre-commit formatting job; latest formatting corrections already in 37ea991. Corrected test-only run 48980745357 browser passed behavioral proof, pinned Ruff found remaining two long lines now fixed in 37ea991. No approved renderer changes since confirmed matrix GREEN.

Latest nine gate review: added 8 targeted actual configuration cases (four invalid project syntax/duplicate/resource type/overflow preserve byte-identical prior output and CLI/service safety, four invalid profile YAML syntax/duplicate/unhashable/resource settings with required HTML and committed JSON plus CLI privacy). Candidate 3bb92a0492ac7c5fc0c419326fa74cb5201621a3 adds two tests in existing diagnostic owner, five exact marked references in three existing records, temporary targeted step. No production code, new dependency, design or permission management change. Exact runs 48981803727 standard, 48981803759 native, 48981803768 isolated queued at observation. Do not mark YAML or resource diagnostic gates covered until exact current test proof. Six remaining class/retention/privacy assignments likewise await per-class actual output proof.

Observed per-class test extension a734a0b3b0d880d4a98cc596941ace438b93448d native Linux-current and macOS-rolling/older RED, four new configured variants each failing first at incorrect assertion that optional command diagnostics are empty. Actual restricted classes leave known failed checks without eligible detail (e.g. keys-only check-1 and check-8) and approved policy reports safe RC_EVIDENCE_DETAIL_UNAVAILABLE warning per unavailable check, preserving primary and command exit 1. Verified exact earlier approved mapped lifecycle assertion and actual diagnostic dictionaries; correction a8aa249967d9785f392600a4f3331df6d76ed561 asserts full fixed warning dictionaries in check order from independently known eligible set, reuses existing lifecycle helper for full primary-field/receipt/coverage/command proof, preserves actual CSV field class authorization and omission assertions. No waiver or production change. Current exact CI lookup [{"id":48981888819,"name":"CI","status":"queued","conclusion":null},{"id":48981888825,"name":"Native resource compatibility","status":"queued","conclusion":null},{"id":48981888736,"name":"M9.2 B19 live native activation","status":"queued","conclusion":null}]; further test execution required to reach CSV assertions and verify full configured scope. 37ea991 isolated queued at last observation; multiple remote runs waiting for runner capacity. No new product decisions. Split Decision: Follow Existing Split. Anti-pattern check: existing capture, diagnostic test and publication proof helper reused. Review-fix: coverage and test expectation findings corrected; exact fresh proof pending. regression_capture_decision: row-added (five refs in existing records; existing class authorization test extended without new ID). Current inventory 81 records/669 refs/136 assignments; 12 due assignments covered, nine awaiting proof, one future state/sink deferred, all baseline refs retained. Both repos synchronized after this checkpoint. Local checkout unavailable, approved remote fallback. No feature/main merge, PR, release or tag. Next verify corrected per-class and config tests and metadata/formatting, reconcile nine assignments, final exact matrix and clean temporary workflow removal. Do not claim B4 complete before acceptance.

## B4 B22 residual validation and final-tree preparation checkpoint - 2026-12-12

Exact d94e2afeb41c4637ef204c5c50972dffa50c7af6 isolated native job 150652767680 (run 48980745357) now completed GREEN independently of the prior d96ba094: targeted 50 passed/237 deselected, 200 native public, 415 policy/receipt, 24 CLI privacy, 13 status, 24 pressure, 31 budget, 24 stop/release, 66 active native stop, 15 early, 24 combined, 22 required JSON, cumulative 1871 passed/1 platform skip/12 warnings; selected static, mypy 132, capture73 and advisory GREEN. Separate pinned pre-commit job for this historical revision remained RED for the two already corrected long lines. Current exact corrected warning candidate a8aa249967d9785f392600a4f3331df6d76ed561 isolated 48981888736, standard 48981888819 and native 48981888825 still queued at observation; earlier superseded runs occupy runners. Do not claim restricted CSV or configuration tests passed, do not rerun or push new executable changes without a concrete finding. Remote connector has no workflow cancellation action. No additional redundant CI requested.

Exact cumulative path comparison 7ee1f3222f1552f7efbc77c6d9340a9f32308753 (approved corrected renderer, full 19/19 and browser GREEN) -> 094bbdd7fbc55148ef97fca4f58976c6f9831109: 13 changed paths, solely temporary workflow, capture YAML, continuity/report lock docs, and existing tests/fixtures; zero src paths, dependency, design, or schema changes. Feature B18 baseline -> same head: 47 paths, only four product files (run activation, publication owner, projection syntax, confirmed renderer local fix). Reviewed exact restricted CSV schema and test expectations against actual _HEADER/field classification and existing lifecycle helper; header, eligibility, typed omission and optional-warning assertions match current contract. Final gate dispositions still conditional on exact current test proof. Three config/privacy rows now map directly to two new tests (malformed project: no trusted destination, preserve prior bytes; trusted project + malformed profile: safe actual HTML/JSON and CLI). Six remaining class/privacy rows map to existing actual sealed class publication, native comparison, grouped fault and CLI privacy tests; link matching markers only after validated. Existing cross-adapter, state/sink and future expanded configuration obligations remain untouched. Exact cleanup specification verified against current workflow contents: remove only .github/workflows/m9-2-b19-activation.yml and the single temporary audit branch push entry in each existing ci.yml and native-resource-compatibility.yml, retain all expanded permanent selections, exclusions, triggers, pins and required-native assertions. No early deletion while current proof pending. Final clean tree must receive exact validation or explicit limitation with acceptance withheld. Split Decision: Follow Existing Split. Anti-pattern check: clear within reviewed path and ownership scope. Review-fix: pending final exact results; no newly established code defect. No new decision, no product changes, no integration, PR/tag/release. Local checkout unavailable; runner capacity currently blocks remaining proof. Both repos synchronized. Next inspect exact latest targeted results before closing remaining nine gates and removing temporary CI.

## B4 B22 remaining nine local gate dispositions - 2026-12-12

Exact a8aa249967d9785f392600a4f3331df6ed561 corrected warning and configuration candidate, native run 48981888825 job 150656446640 macos-current GREEN: 2959 passed/26 platform skips/12 warnings. Read actual log: all 8 independent data-class cases including all 4 actual restricted CSV variants PASSED, all 4 malformed project/no-publication and all 4 malformed profile/publication cases PASSED; no unhandled thread/UnicodeDecodeError warning. This is direct evidence for remaining gate obligations; current full matrix, isolated and pinned pre-commit still pending. Nine residual diagnostics_privacy_carryover assignments marked covered with explicit owner-specific rationale: owned-bounded-key, owned-grouped-evidence, owned-evidence-evaluator, private-failure-unit semantics, invocation handoff, YAML diagnostic redaction, YAML profile/source privacy, local-resource strict validation, private evidence policy/encoding. Added 10 cross-record references with exact matching markers to existing verified test functions; no change to test logic, production, approved renderer or policy. All 22 due assignments now dispositioned: 21 covered and 1 intentionally deferred (compiled-loader immutability retained for future state/external sinks, local publication separately covered). Other future adapter testkit and expanded parser/compiler assignments remain unchanged. Exact original records/refs preservation verified before this metadata-only candidate; recheck after final capture validation. regression_capture_decision: row-added (existing records extended, no new capture IDs). Split Decision: Follow Existing Split. Anti-pattern check: clear within scoped owner/link review. Review-fix: corrected test expectation and configuration coverage proven on exact macOS-current native lane; full final validation pending. Do not equate gate dispositions with final milestone acceptance. Current CI run 48981888825 has one green lane and others queued/running; standard 48981888819 and isolated 48981888736 queued at observation. No new CI run for this metadata-only checkpoint; preserve required final capture/precommit and clean tree proof. No product/permission decision, no PR/merge/tag/release. Remote fallback, local checkout unavailable. Both repositories synchronized. Next full latest matrix, capture metadata and final clean validation before integration.

## B4 B22 final implementation conformance and acceptance - 2026-12-12

Implementation acceptance applies to the clean, exact validated candidate
`4e7d60ff776b755199eba34ef04212ed1045ec47` (tree
`55e17c5a257ca970f06f8bdaa7de945df71e5f37`), not main integration or release.
The cumulative B01-B22 implementation and report review records above remain
the behavioral and review-fix evidence. The approved renderer, public v2
contract, permission boundary, resource controls and primary semantics are
unchanged since the corresponding accepted corrections. The final post-browser
changes contain only tests, capture metadata, planning and CI cleanup; no
production source changes. All original capture IDs, references and assignments
remain: 79/506/134 -> 81/679/136. All 22 due assignments are dispositioned:
21 covered, one intentionally deferred to future state/external sinks.

Exact corrected behavioral candidate a8aa249967d9785f392600a4f3331df6d76ed561:
[standard 10/10](https://github.com/recon-labs/recon-core/actions/runs/48981888819),
[native 9/9](https://github.com/recon-labs/recon-core/actions/runs/48981888825),
[extended 2/2](https://github.com/recon-labs/recon-core/actions/runs/48981888736)
GREEN, including 1879 cumulative tests, actual browser and bounded scale proof.
Final clean candidate:
[standard 10/10](https://github.com/recon-labs/recon-core/actions/runs/48987036226)
and [native 9/9](https://github.com/recon-labs/recon-core/actions/runs/48987036266)
GREEN with explicit checkout SHA verification. General Python 3.11/3.12/3.13:
2848 passed each; required native semantic Python lanes: 3044 passed each.
Native OS lanes: Linux 2958 passed/24 platform skips, macOS 2959/26,
Windows 2972/10, plus 76 numeric-domain tests for older pins (10 existing
BIGNUM deselections) or 86 for current/rolling. Existing dependency deprecation
warnings remain; no unhandled subprocess decode warning observed. All three
standard Python lanes passed Ruff format/lint, mypy (132 source files),
regression capture validation, 73 capture tests, branch-wide advisory against
origin/main with no missing decisions, and all-file pre-commit with a clean
worktree. No added dependency, expanded scope or new permission decision.

Temporary activation workflow and audit triggers removed; only the two
permanent expanded workflows remain. The separate exact-checkout proof branch
was restored to the identical clean tree at 65241485862b016c45f5456bc7d3b3f53dbb15e2;
its historical ref remains because deletion is unavailable through the connector.
The final cumulative exit recheck builds on the recorded B01-B22 review-fix
cycles, verifies the post-review delta, actual CI logs and cleanup identity;
no new actionable finding in that reviewed scope. Split Decision: Follow
Existing Split. Anti-pattern check: clear within reviewed ownership and exit
delta. Review-fix: clean within reviewed scope. Local checkout unavailable;
standing remote validation fallback used. B4/B22 and M9.2 implementation
conformance accepted on the isolated candidate. This acceptance record and
build-order status are documentation-only successors to the tested revision;
verify final integration tree and required CI before merging. No feature/main
integration, PR, tag or release claimed. M9.5 remains the mandatory next
preflight after M9 integration; existing future obligations remain unchanged.

## Reopened cumulative M9 review-fix exit - 2026-12-12

This superseding review checkpoint covers the cumulative M9.1/M9.2 feature
against main `334f00f3c4d4db4f5d8251918d0a0b503e43c138`, beginning with
integrated feature `3e5c62c9e4fc630b1ecc3cac5b8b1a22e7cd5a4a`. The
maintainer requested additional branch-wide review before PR. The previous
acceptance remains historical evidence, not proof of this correction.

### Findings and resolution

- P2: the shared retained-detail validator admitted contradictory scalar
  cardinality and truncated coverage despite matching encoded byte counts.
  Seven test-first cases reproduced actual RED in
  [48998728360](https://github.com/recon-labs/recon-core/actions/runs/48998728360).
  The existing retention owner now rejects these shapes. No additional
  comparison query, policy, writer, permission or public API is introduced.
  The corrected candidate then exposed two older synthetic projection
  fixtures that forged scalar coverage. The existing coverage assertions
  now use genuine multi-unit key failure records; two new negative receipt
  variants reject forged scalar coverage. All original valid coverage and
  primary outcome assertions remain. Test formatting was also corrected.
- P3: stale feature integration status and stale local evidence, writer,
  diagnostic and sink-mode descriptions corrected in five current Markdown
  documents, without changing future-gate obligations.

The exact runtime, test and capture candidate
`e0f8f99916a0ade6756d4c6aa6cbbd45a8d1ef7f` (tree
`3ea164ebcebbab1652c92fbc882bb02a5524fd0a`) passed all 20 jobs:
[standard 10/10](https://github.com/recon-labs/recon-core/actions/runs/49001392729),
[native 9/9](https://github.com/recon-labs/recon-core/actions/runs/49001392714),
[extended 1/1](https://github.com/recon-labs/recon-core/actions/runs/49001392720).
Each lane explicitly verified the tested checkout. General Python lanes:
2857 passed each, 1042 optional-native skips, 11 warnings. Required native
semantic lanes: 3053 passed each, 24 skips, 12 warnings. Native base suites
per OS: Linux 2967/24 platform skips, macOS 2968/26, Windows 2981/10,
plus 76 older-pin or 86 current/rolling numeric cases. Existing older-pin
10 numeric deselections and dependency warnings retained; no unhandled
subprocess decoding warning observed in the native/semantic logs.
Targeted 29 passed; cumulative evidence/artifact/service/CLI 1888 passed,
1 skip, 12 warnings. Ruff format (390 files), lint, mypy (132 source files),
capture metadata, 73 capture tests, advisory against origin/main with
no missing decisions, all-file pre-commit and clean worktree passed.

### Final cumulative review and local-success blindness second pass

Active objective: correct failure-unit truth without narrowing supported
comparison or evidence behavior. The cumulative review across the reopened
iterations inventoried all 104 original changed paths, examined affected
execution, admission, capture, retention, projection, writer and diagnostic
owners and relevant unchanged collaborators, reviewed acceptance dimensions,
test assertions and fixtures, and compared all 12 modified existing test
files against main. No existing test function removed; the only removed
assertion lines in that comparison were historical v1 version checks replaced
by v2 assertions. These checks supplement actual CI and prior milestone
conformance, not an exhaustive independent line-by-line audit.

The final second pass inspected the exact correction and its callers:
one existing pure validator shared by retention and CSV preflight; no new
imports, execution or infrastructure coupling, policy duplication, hidden
fallback or changed public result shape; malformed handoff is unavailable,
not a rewritten primary comparison. Confirmed valid scalar, multi-unit key,
budget and omitted-total siblings, late malformed batch rejection, receipt
and command behavior, and the original native controls. Rechecked the
approved responsibility map, A01-A12/B01-B22 conformance and prior browser
proof; renderer, design and permission behavior unchanged. Compared all
six capture ledgers: 79/506/134 -> 81/681/136, no lost IDs, references or
assignments, no covered gate weakened. The 22 M9.2 obligations remain
21 covered and one intentionally deferred to state/external sinks.
Permanent workflow selections preserve existing lanes and numeric split.
No changelog expansion required for defensive correction within unreleased
feature. Design integrity: local-fix. Regression capture: existing rows
extended by two references.

The documentation successor d223087f20ae3e74442721e08be6677aa27196ba differs
from the exact fully tested revision only in four Markdown files. Recursive
tree comparison and readback confirm identical source/test/capture/workflow
blobs; all four docs preserve link destinations, valid line endings and
future scope. No new runtime proof inferred from these docs edits. This exit
record and build-order clarification are also documentation-only. Verify
final exact PR revision with permanent CI before merge. Original report
browser/scale proof remains applicable because renderer and layout unchanged;
physical print pagination was not verified. Local checkout unavailable;
approved remote fallback used. No claim that every possible defect is absent.

Split Decision: Follow Existing Split. Anti-pattern check: no further
actionable finding in the cumulative reviewed scope after correction.
Review-fix: reopened cumulative review and explicit second pass completed
within documented scope, with actual RED/GREEN evidence; implementation
correction accepted on the isolated review branch, not yet integrated.
Final PR review, exact integration CI and main merge approval remain
separate. No new product/security/permission decision, PR, merge, tag or
release. M9.5 remains mandatory after M9 main integration.

## Final cumulative review and corrected feature integration - 2026-12-14

This checkpoint supersedes the earlier reopened review exit above. The
cumulative M9.1/M9.2 scope was reviewed against main
`334f00f3c4d4db4f5d8251918d0a0b503e43c138`. Four additional P2 findings
were reproduced and corrected in the existing private comparison and
retention owners:

| Finding | Actual negative / valid sibling cases | RED proof |
| --- | --- | --- |
| Contradictory key failure identity | 12 / 4 | [49268936813](https://github.com/recon-labs/recon-core/actions/runs/49268936813) |
| Contradictory grouped category operands | 28 / 7 | [49271246193](https://github.com/recon-labs/recon-core/actions/runs/49271246193) |
| Contradictory signed numeric failure facts | 26 / 9 | [49273682422](https://github.com/recon-labs/recon-core/actions/runs/49273682422) |
| Repeated fully visible distinct failure-unit identity | 16 / 9 | [49279962506](https://github.com/recon-labs/recon-core/actions/runs/49279962506) |

These are defensive evidence-validation corrections, not changes to the
primary reconciliation semantics or the native grouping engine. Preserve
legitimate repeated null-key rows, authorized omissions, numeric domains,
exact signed differences and bounded retention. No new query, public
schema, runtime dependency, permission policy or report design change.

The exact final corrected revision
`606a7cde723451c2384eec7a2e1d537147fe8b7a` (tree
`14833270f96ed9d25967c2a46efe919d024068d8`) passed
[all 20 compatibility jobs](https://github.com/recon-labs/recon-core/actions/runs/49285128138),
each verifying the actual checkout. General Python 3.11/3.12/3.13:
2970 passed each, 1042 optional-native skips, 11 warnings. Required
DuckDB semantics: 3166 passed each, 24 platform skips, 12 warnings.
Native platform lanes: Linux 3080/24, macOS 3081/26, Windows 3094/10,
plus 76 older-pin or 86 current/rolling numeric tests; existing 10
older-pin BIGNUM deselections retained. Actual platform permission,
abrupt-exit, overlap, privacy and independent-volume tests were checked;
independent-volume proof is Linux-specific. The
[separate exact proof](https://github.com/recon-labs/recon-core/actions/runs/49284775130)
passed 816 targeted and 1991 cumulative tests (one Windows junction
skip). The full matrix extended job independently passed 194 targeted
and 1991 cumulative tests. Ruff format/lint, mypy (132 files), capture
validator, 73 capture tests, branch-wide capture advisory with no missing
decisions, all-file pre-commit and clean worktree passed.

The local-success blindness second pass was followed by a distinct
fresh cumulative review on the validated revision. Complete recursive
tree comparison confirmed 105 changed paths, 37 additions and no deleted
tracked files. The review covered affected native execution, binding,
policy, acquisition, retention, projection, publication, diagnostics,
tests, compatibility and acceptance dimensions and relevant unchanged
collaborators. No further actionable in-scope finding was identified.
All 22 M9-specific regression obligations remain dispositioned (21 covered,
one explicitly deferred to future state/external sinks). The six capture
ledgers contain 81 records, 693 test references and 136 assignments, with
original IDs, references and covered gates preserved. The approved renderer
blob `3c13fe570f9863ed2dd22ea266c135b25773acf3` is unchanged, so the
previous actual browser and scale proof remains applicable. Physical print
pagination was not verified. Local checkout was unavailable; the approved
remote validation fallback supplied actual execution evidence. This is
a scoped branch-wide review, not an exhaustive proof of all possible defects.

Split Decision: Follow Existing Split. Design integrity:
same-scope-refactor. Anti-pattern check: no remaining actionable violation
within the approved reviewed scope. Review-fix: closed with actual
RED/GREEN, second-pass and fresh cumulative review evidence.

With maintainer approval, the corrected revision was integrated into
`feat/m9-evidence` by guarded fast-forward from
`82f5308d1e2c2d4892039c744e8c21bbe1d24da5` (31 ahead, zero behind).
Readback confirmed the exact validated tree. Dedicated temporary validation
branches were restored to their respective clean trees; no temporary
workflow remains in the feature. This acceptance record and build-order
status clarification are documentation-only. Final PR-triggered permanent
CI and review of the exact PR head, separate PR and main merge approval,
and mandatory M9.5 remain outstanding. No release or tag is authorized.

## Reopened independent review and final corrected feature acceptance - 2026-12-14

This checkpoint supersedes the earlier feature acceptance above. The subsequent
review reproduced four more defensive evidence-boundary contradictions, without
changing primary native comparison semantics:

| Finding | Actual negative cases | RED proof |
| --- | ---: | --- |
| Unsupported non-NULL identity/operand omission treated as potential NULL | 16 | [Prior exact matrix and regression evidence](https://github.com/recon-labs/recon-core/actions/runs/49303504253) |
| Mixed visible numeric domains when another operand is omitted | 8 | [49311879835](https://github.com/recon-labs/recon-core/actions/runs/49311879835) |
| Partial row counts implying a negative omitted count | 4 | [49317573954](https://github.com/recon-labs/recon-core/actions/runs/49317573954/job/151751671890) |
| Policy omission contradicting authorized data classes | 12 | [49317573954](https://github.com/recon-labs/recon-core/actions/runs/49317573954/job/151751671890) |

The first RED was an actual isolated local semantic probe; the linked matrix
is its repository GREEN evidence, not a failing run. The remaining 24
negative cases have actual remote RED logs. Existing valid omission and
repeated-row cases are preserved; one legacy policy-omitted identity fixture
now explicitly uses a counts-only policy. Earlier candidate formatting and
fixture failures were corrected, not waived. Shared semantic and retention
owners enforce the existing contract. No new query, public schema, runtime
dependency, authorization rule, or report design change.

Exact validated implementation revision
`30c93b0c0fe1ea742eb3d08758eddbf16540e7e7`, tree
`1c50c02d908a1d85e8a7f323d2ad2ac886f831b3`, passed
[20/20 required compatibility jobs](https://github.com/recon-labs/recon-core/actions/runs/49318988822).
Actual [targeted exit job](https://github.com/recon-labs/recon-core/actions/runs/49318988822/job/151756686598):
248 targeted and 2043 cumulative passed (one platform skip, 12 warnings),
390 files formatted, Ruff lint, mypy 132 source files, 73 capture tooling
cases, branch-wide capture advisory with no missing decisions, all-file
pre-commit and clean tree. General Python 3.11: 3024 passed, 1042 optional
native skips, 11 warnings. Current native lanes: Linux 3134/24, Windows
3148/10, macOS 3135/26 (passed/platform skips), plus 86 numeric cases each.
Older macOS 3135/26 plus 76 numeric cases and the existing 10 BIGNUM
deselections. The required pinned/native and platform tests are all GREEN.

The cumulative scope is 105 changed paths, 37 added and no deleted files
against main `334f00f3c4d4db4f5d8251918d0a0b503e43c138`. The eight
correction commits affect exactly six paths relative to the previous feature
head: two private validators, two tests and two capture records. No existing
test functions or capture references removed from these files. Six capture
ledgers now contain 81 records, 695 references and 136 assignments; 22 M9
obligations remain dispositioned (21 covered, one future state/sink
residual deferred). The approved renderer blob
`3c13fe570f9863ed2dd22ea266c135b25773acf3` is unchanged. Prior browser
and scale proof remains applicable; physical print pagination is unverified.

The fresh cumulative review, including the local-success blindness second
pass, covered the cumulative diff and reviewed native acquisition and
comparison, policy, budgets, retention, ownership and lifecycle, projection,
publication and receipt integrity, tests, compatibility, design and capture
obligations. No further actionable in-scope finding was identified. This is
scoped acceptance, not proof of the absence of all possible defects. Local
full checkout unavailable; approved remote fallback supplied actual CI.
Split Decision: Follow Existing Split. Design integrity: same-scope-refactor.
Anti-pattern check: no remaining actionable violation in reviewed scope.
Review-fix: closed with actual RED/GREEN and fresh cumulative review.

With maintainer authorization, `feat/m9-evidence` was fast-forwarded from
`577c98e7ef1657e859b5ef8899238993a426824b` to the exact validated revision
(eight ahead, zero behind), with identical tree verified. Seven dedicated
completed validation branches in this reopened correction series were
restored to their exact pre-workflow product trees with history retained.
No temporary workflow in the feature tree. This ledger and build-order
clarification are documentation-only. Final PR-triggered permanent CI,
review of the exact PR head, separate PR and main merge approval, and
mandatory M9.5 remain outstanding. No release or tag authorized.
