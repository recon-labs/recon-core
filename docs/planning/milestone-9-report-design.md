# Local evidence report

Status: accepted presentation and behavior requirements; implemented renderer visually approved and locked. Production publication and milestone acceptance remain pending.

## Purpose and scope

A small, useful, local evidence report for an invocation, not a dashboard,
web service, interactive analytics application or additional reconciliation
engine. The user should be able to answer in order: what happened, what needs
attention, why, what can be inspected, and what was actually covered.
The report renders a trusted invocation outcome and verified artifact references.
Acquisition, reconciliation, and publication remain separate responsibilities.
See [the local evidence decision](../decisions/adr-0029-local-evidence-and-reporting.md).

## Report requirements

| ID | Requirement |
| --- | --- |
| H1 | One self-contained, static UTF-8 HTML report per opted-in invocation; offline, no scripts, external assets, requests, remote links, JS framework or server. Native HTML details/summary and anchors suffice. |
| H2 | Consistent order: header and invocation identity; overview; needs attention; all contracts/checks; evidence references; scope, limitations and report provenance. Attention includes fail, error, warn, blocked and not-executable; skipped is visible and explained. Passing/known-empty/unknown/early failure states remain useful. |
| H3 | Overview shows safe structural counts, reconciliation status, primary execution/exit, execution state, complete/incomplete/unknown loaded scope, and actual policy mode. Distinguish check-record counts from source/target data counts, executed from planned, and comparison coverage from detail coverage. No invented zero/complete/success. |
| H4 | All trusted contract/check records are reachable in stable loaded-plan order; attention is an index derived from the same facts, not a second source of truth. Canonical identities and ordinals only; each blocked check identifies verified prerequisite references and unresolved prerequisite facts. Never display an untrusted result as valid. |
| H5 | Each check shows safe explanation, status and executed flag; applicable effective policy and identity kind only when owner-proven and policy-allowed. Distinguish grain vs CDC, actual applied tolerance/null/normalization, declared vs executed, unsupported/unknown; no unsupported settings presented as used. Sensitive sentinels, raw column/relation names and values are not included by default. |
| H6 | Show written/disabled/skipped/unavailable/failed evidence status and complete/truncated/unknown/not_applicable detail coverage separately, with actionable safe reason. Warning is diagnostic severity for optional unavailable/failed evidence, not an additional writer status. A row cap does not imply exact failure count, ordering, full dataset equivalence or sampling. Authorized raw keys/counts/values/diffs go only to explicitly enabled CSV in operator-protected destinations under the approved deployment-managed permission contract. |
| H7 | Render a real file link only from verified, invocation-correlated typed root/path references and a validated safe relative href. Never interpret authored names or data as URLs, allow scheme/network/redirect paths, expose absolute private paths, or guess a link. Cross-drive, unsafe traversal or unrepresentable root relation: render a safe root-relative locator as text and explain how to find it. No fake links for missing files. |
| H8 | The HTML is a presentation of the sealed primary outcome and its own known pre-publication evidence facts, generated before the final JSON commit. Never claim final command/JSON publication success or provide a fixed current JSON link as an immutable invocation reference. The authoritative invocation-correlated JSON and terminal result establish final publication/command outcome. No second finalization or HTML rewrite to backfill a future fact. |
| H9 | Restrained single-column reading flow, consistent sections, system font, neutral background, text-labelled pass/fail/warn/error/blocked/skip statuses with color only as a redundant cue, modest borders and spacing. Default open attention; optional per-check details expandable with native controls. No complex charts, ornamental cards, external fonts or custom theme infrastructure. |
| H10 | Semantic landmarks/headings, meaningful labels, table headers/scope, keyboard navigation, visible focus, usable contrast, text wrapping for long identifiers, small-screen layout (table-local horizontal overflow only if needed) and basic readable print view. No status solely communicated by color. |
| H11 | One trusted structural projection shared by report and result publication; report formatter consumes approved bounded data, cannot execute native queries, infer check truth, mutate invocation, open arbitrary paths, reapply policy or emit raw errors. Context-specific HTML text/attribute escaping, validated link encoding, no raw HTML insertion from data; output and metadata budgets apply. |
| H12 | Versioned report contract (HTML report version 1) and versioned CSV detail encoding; v2 run-result artifact holds typed refs and writer/coverage status. Versioned schema and compatible reader behavior are normative; presentation may be refined only within the accepted contract and approval/change rules below. |

## Layout and interaction

Use an uncluttered system-font page with a restrained header, maximum readable
width, section spacing, compact responsive check tables and plain-language
status labels. A top overview gives the safe structural counts; attention
links navigate to the same check records. Contracts remain in loaded order,
with a concise status summary and per-check details. Native details elements
may hide verbose explanations, not the outcome, blocking reason, evidence
availability or required limitation. Evidence lists the actual references
and coverage, with safe navigation where representable. Footer explains
version, invocation and report limitations. Keep visual styling local to
the report; no theme/config abstraction for hypothetical future reports.

[Reference report](../examples/evidence-report/reports/evidence/run-6f3a8d1b2c4e4796a5d0f3b8e2c79164/report.html) (synthetic fixture): nine planned checks, five pass,
two fail, two blocked, seven executed. Source duplicate keys fail; missing
and extra keys are blocked by the relevant prerequisite; independent
grouped SUM fails. Show both mismatches and the blocked checks immediately.
No actual key values or aggregate amounts in HTML. The opt-in CSV carries
permitted typed failure-unit fields: null-key rows, duplicate non-null key
groups and occurrence counts, missing/extra identities, row-count summary,
scalar SUM summary and grouped mismatch examples, according to the
approved privacy class and acquisition contract. Detail coverage must be
truthful even for grouped totals that are not exactly known. No full source
rows. The evidence policy controls which CSV data classes may be included; the HTML remains structural and value-free.

## Required conformance and regression matrix

The test nodes below are required implementation targets, not executed tests.
All relevant baseline regressions remain mandatory. The static reference
fixture is a visual and semantic baseline, not a substitute for generated-output tests.

| ID / invariant | Required variants and oracle | Proposed test node |
| --- | --- | --- |
| RH01 H2-H4 | pass/fail/warn/error/blocked/not-executable/skipped; mixed contracts, known empty, early failure, missing/foreign/duplicate result records; exact cross-surface status/count/ordinal reconciliation | tests/evidence/test_html_report.py::test_report_preserves_trusted_scope_and_outcomes |
| RH02 H2/H4/H5 | all nine families, contract/check ordering, failed prerequisites, multiple/unresolved dependencies, declared vs applied policy, unknown unsupported sampling/CDC | tests/evidence/test_html_report.py::test_attention_and_check_details_share_owner_facts |
| RH03 H3/H6/H8 | complete/truncated/unknown/unavailable; disabled, optional failure, required failure, interrupted, cleanup uncertainty, JSON publication failure; no false final command or current snapshot claim | tests/evidence/test_html_report.py::test_report_distinguishes_evidence_and_comparison_outcomes |
| RH04 H6/H11 | all policy classes, default deny, opt-in CSV only, independent raw row/key/count/aggregate/diff/SQL/profile/exception/path canaries across HTML/JSON/CLI/logs | tests/evidence/test_html_report.py::test_report_does_not_leak_private_values |
| RH05 H7/H11 | text/attribute injection, quote/control characters, noncanonical names, script-like URLs, redirect/absolute/network paths, relative paths with spaces/Unicode, different roots/drives, missing refs, stale/foreign invocation, path traversal | tests/evidence/test_html_report.py::test_report_renders_only_safe_verified_links |
| RH06 H1/H11 | parse generated HTML, no scripts/events/external loads, valid unique IDs and local anchors; bounded output and no native execution/writer-owned comparison | tests/evidence/test_html_report.py::test_report_is_offline_and_uses_only_projection |
| RH07 H9/H10 | semantic hierarchy, headers, accessible labels, status text, native details, keyboard/focus; manual actual-browser desktop and narrow-screen, long names, many checks, empty and error state, print preview | tests/evidence/test_html_report.py::test_report_has_accessible_semantic_structure |
| RH08 H2/H9/H12 | reviewed synthetic representative report fixture, normalized deterministic DOM comparison, intentional canonical sections and structure; do not snapshot volatile IDs/times or freeze incidental whitespace | tests/evidence/test_html_report.py::test_report_matches_approved_structure |
| RH09 H7/H8/H12 | configured target/report roots, verified reference status, v1/v2 readers, wrong invocation, concurrent publication, injected write failure, stale output, abrupt exit and cleanup | existing publication/service suites plus planned M9.2 integration nodes |
| RH10 H6/H11 | reversible CSV typed round trip, null/empty/omitted, Unicode, quotes/newlines, formula prefixes, exact large integer/decimal/native float, width/byte/row caps; no forbidden class | tests/evidence/test_failure_csv.py::test_failure_detail_encoding_and_policy |
| RH11 H11 | ownership/import boundary review against actual source, no adapter/database dependency in presentation, no raw model dump or policy duplication; same-scope extraction only if justified | targeted existing architecture/capture checks and cumulative review |

No browser testing dependency is added to Core runtime; prefer existing
test infrastructure and small deterministic standard-library HTML parsing
where sufficient. The visual fixture is a review aid, not the only oracle.
For actual browser validation, inspect real generated HTML offline on
desktop and narrow viewports (e.g. 1280 and 390 CSS pixels), keyboard use,
contrast, long content, print and no external network activity. Record
browser/OS, fixture, screenshots if useful and limitations. Use the
maintainer-approved design reference; avoid a brittle exact-pixel
cross-platform CI requirement or an unnecessary screenshot framework.
Every required RH row must map to an executed actual test or explicitly
recorded review criterion before M9.2 exit. Native/resource/policy/sink
conformance stays under the full M9 matrix.

### BDD examples

- Given a mixed trusted run with blocked prerequisites, when a report is
  produced, then attention and contract detail show the same status/reason,
  blocked checks are not shown as executed, and the user can find the
  permitted evidence without exposing raw values in HTML.
- Given exact comparison with limited failure examples, when evidence
  is truncated or byte-limited, then report labels the detail coverage
  truthfully, never changes the comparison scope and never invents a count.
- Given a required writer failure, JSON pointer failure, or overlapping
  invocation, when opening a generated report, then it identifies its
  own sealed outcome and only verified references; it cannot claim
  successful final command publication.
- Given malicious text, names, control characters, or unsupported link
  paths, when formatting HTML and CSV, then data remains data, forbidden
  values never escape, safe text fallback replaces unverified links, and
  the approved outcome/requiredness remains truthful.
- Given an explicit terminal-only/disabled writer mode, when run completes,
  then no new report is produced, no old artifact is falsely represented as
  current, and existing comparison behavior is preserved.

## Durable design and future change control

The accepted report and CSV contract must remain consistent with the evidence
ADR, implementation guide, artifact versions, resource/type/scope assignments,
test plan, changelog and regression capture.
The ADR should point to this accepted report contract and required test
IDs, not duplicate competing rules. Use the version-controlled synthetic reference fixture as the design baseline;
compare actual generated output in the owning test suite.
Existing regression capture is the durable carryover mechanism, not a new
design governance service. Before M9.2 exit register concrete capture
records for report structure/semantics, evidence privacy/encoding,
publication/reference correctness and any changed CLI/config surfaces with
exact nodes and relevant existing trigger surfaces. If a new source path
is not routed, update the existing index appropriately with tests.

Future milestones touching evidence/reporting, writers, artifacts,
projection, CLI status, privacy, selectors, sinks, result schemas,
types or resource behavior must read the accepted ADR/report contract,
check impacted H/RH IDs and applicable capture rows, retain existing
assertions and run the relevant existing and new conformance cases.
Cumulative exit must verify ownership, privacy, compatibility, support,
visual usability and docs consistency, not only test success.

Allowed without a new design decision: necessary local bug fixes and
same-scope refactors that restore the accepted contract, preserve
capability, keep proof intact, and undergo normal review-fix/validation.
Material changes to information hierarchy, report usability, field
meaning, output format/version, privacy/defaults, evidence acquisition or
publication semantics, dependencies, required protections, or support
boundary require documented necessity, alternatives, impact, explicit
maintainer approval, updated ADR/contract/fixture/matrix/capture mapping
and compatibility/revalidation before implementation. Do not weaken,
delete, skip, regenerate or alter expected fixtures just to pass CI.
A changed baseline is evidence to review, not automatic permission.
CI cannot prevent a privileged actor from changing tests and approvals
together; existing maintainer review and merge authorization remain
essential. No new mandatory workflow/repository/approval system proposed.

Release acceptance requires measured acquisition and publication proof, the
complete evidence acceptance matrix, actual generated-output tests, relevant
standard/native CI, browser review and cumulative review-fix. The accepted
presentation requirements do not by themselves prove the runtime implementation.


## Maintainer-approved implemented design - 2026-12-10

The maintainer explicitly approved the demonstrated actual HTML report
design on 2026-12-10 and authorized locking it according to the existing
design-change protocol and continuing implementation. This closes the
mandatory interim B2 visual approval checkpoint. The approval is for
report format 1 and the exact demonstrated renderer, not for incomplete
publication behavior, a milestone release, or later material design
changes.

Approved renderer revision: `22932c971fa66f8bc428c94a6a149e5198f431f6`.
Renderer blob: `8afe3ab61b05a370988ed9ad2d43f4ef400d1d78`.
[Actual generated browser verification](https://github.com/recon-labs/recon-core/actions/runs/48614426777)
(job 149395252211, artifact 16437024784). The review fixture ran real
synthetic DuckDB comparisons (nine planned, seven executed, five pass,
two fail, two blocked) and canonical CSV fixture encoding, with
verified filesystem references. Generated report SHA-256:
`66ba0db51787aca73c533362d32118b14db8cedacafbe973665d5e8b96c3a3ef`.
Chromium 159.0.8154.6, Ubuntu 22.04; 1280x960 and 390x844 CSS-pixel
viewports, 18 screenshots including overview, attention, all checks,
expanded details, evidence, long identifiers, empty/error and print
preview. Actual file links resolved; no external HTTP requests; no
document overflow at either width; native keyboard toggling and visible
focus; representative text contrast at least 6.45:1. The initial
overflow was reproduced and corrected before approval. Temporary
screenshots remain outside tracked product paths. The version-controlled
synthetic reference remains the original design reference, not a
substitute for the generated-output and browser proof.

The approved presentation is a restrained light, single-column page
with system fonts, compact overview metrics, neutral bordered sections,
text-labelled statuses with redundant color, section navigation,
attention-first failure and blocker visibility, loaded-order check
tables and native expandable details (attention details open by
default), verified CSV navigation, explicit scope limitations and
provenance. At narrow widths the overview reflows, metadata stacks,
long text wraps, and only tables may scroll horizontally. Preserve
keyboard focus, useful contrast, readable print treatment and offline
operation. Technical diagnostic messages are retained; no raw
comparison values are introduced in HTML.

**Design locked:** H1-H12, RH01-RH11 and the durable change-control
rules above govern the demonstrated design. Retain
`tests/evidence/test_html_report.py::test_report_matches_approved_structure`,
`::test_report_has_accessible_semantic_structure`,
`::test_report_is_offline_and_uses_only_projection`,
`::test_report_renders_only_safe_verified_links` and the remaining
report, owner-fact and privacy regressions; carry forward
`local-evidence-report-structure`,
`local-evidence-receipt-and-namespace-lifecycle` and
`run-result-projection-privacy` capture records. The digest and revision
identify evidence, not a byte-for-byte or pixel-frozen future output
requirement. Necessary contract-preserving fixes remain subject to
review-fix and relevant validation. Material changes to hierarchy,
usability, privacy, format, semantics or dependencies require the
documented necessity, alternatives, impact and explicit maintainer
approval specified above; update affected contract/ADR/reference and
capture mapping only after authorization. No new governance service.

Repeat generated-output browser and integrated receipt/privacy proof
after B3 as required for B4 acceptance. Review CSV writes above are
fixture writes, not production writer commit evidence. Full publication,
integration and supported-platform matrix remain pending. This approval
does not close their deferred carryover gates.

### Contract-preserving mobile readability correction candidate - 2026-12-12

B4 generated-output browser run [48977560158](https://github.com/recon-labs/recon-core/actions/runs/48977560158) and [28 screenshots](https://github.com/recon-labs/recon-core/actions/runs/48977560158/artifacts/16618053123) confirmed the approved layout on actual committed mixed reports, plus synthetic empty/unknown and large reports. Screenshot review found the final letter of Unknown wraps in some 390px metric cells despite zero document overflow. The local fix adjusts only existing narrow-viewport metric padding and font sizing; desktop, hierarchy, color, content, references, semantics, privacy and version remain unchanged. The original approved renderer identity remains historical design evidence. Candidate 7ee1f3222f1552f7efbc77c6d9340a9f32308753, renderer blob 3c13fe570f9863ed2dd22ea266c135b25773acf3; not yet accepted. Repeat RH07 browser proof with all four Unknown metric values fitting on a single line without overflow at 390px and 1280px, and real failing-check keyboard and screenshot inspection. Retain all existing RH tests and approved design-change protocol. No new browser runtime dependency or permanent screenshot workflow. Material redesign still requires explicit approval.

The maintainer confirmed this correction on 2026-12-12. Exact candidate 7ee1f3222f1552f7efbc77c6d9340a9f32308753, renderer blob 3c13fe570f9863ed2dd22ea266c135b25773acf3, [actual browser verification](https://github.com/recon-labs/recon-core/actions/runs/48979310695), job 150648022566, [artifact 16619425782](https://github.com/recon-labs/recon-core/actions/runs/48979310695/artifacts/16619425782): browser and pre-commit GREEN. All four Unknown values fit on one line at both tested widths; all 28 screenshots inspected, including full-size mobile unknown overview and real failing check details. No further actionable visual defect found within this scope. Approved format 1 and design lock remain; this is the validated local readability correction, not a new design. Physical print pagination not verified; print-media review passed. Preserve the repeat browser criterion and original approved historical reference. Full milestone acceptance still requires cumulative validation and final review.
