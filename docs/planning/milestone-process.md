# Milestone Process

## Purpose

This document defines the planning process for milestones, sub-milestones,
roadmap items, and epics. It applies to MVP, post-MVP, and future roadmap work.

Build-order documents can define sequence and capability homes, but this
document is the source of truth for milestone prework, high-risk conformance
matrices, and milestone split rules.

## Ecosystem recommendation checkpoints

For milestone audits, prework, phase exits and next-work recommendations, read
[the repository introduction checkpoints](ecosystem-roadmap.md#repository-introduction-checkpoints).
Review current and next milestone candidates and outstanding deferred candidates.
Report readiness, actual repo existence, prerequisites, gates, regression
carryover, and recommend now, already satisfied, defer with rationale, or
blocked. A recommendation is not permission to create, release, or modify a
repository. Parallel work has its own prework, split decision, acceptance
matrix when high-risk, and approval. Record dispositions so the next audit
can revisit them. Preserve official compatibility and extraction gates even
when early experiments are recommended.

## Lightweight prework

Before implementation starts for any milestone or equivalent roadmap work, a
lightweight prework artifact must be present, current, and consistent with the
roadmap, build-order docs, ADRs, compatibility docs, gates, and current
implementation.

The prework artifact must define:

- scope,
- explicit non-goals or out-of-scope items,
- expected behavior,
- affected docs,
- required tests,
- compatibility, security, and privacy impact,
- Definition of Done.

If this prework is missing, stale, or inconsistent, do the pre-milestone
alignment work before coding. Low-risk classification does not remove this
requirement.

## Mandatory security and permission-management scope approval

Recon is a reconciliation framework, not a security, access-control or
permission-management platform. Preserve necessary reconciliation safety,
explicit export authorization, privacy/data minimization, safe diagnostics,
credential handling, resource isolation, and integrity of owned operations.
These safeguards do not authorize taking over a deployment's security policy.

At every milestone, sub-milestone, equivalent roadmap work item and future
gate preflight, independently check whether a proposed feature, requirement,
default, restriction, external research finding or design change would
introduce or expand security/permission-management responsibilities beyond
Recon's established core obligations. Examples are imposing access policies
on persistent user artifacts, configuring users/groups/ACLs/IAM, access
classification or enforcement engines, automatic deployment/security-policy
detection, managing encryption keys or credentials beyond existing use
boundaries, or a new security policy service. Examples are not exhaustive.
Assess necessity, simpler alternatives, privacy and integrity effects,
deployment compatibility, operating overhead, and responsibility ownership.

If such a decision is identified, or its boundary is materially uncertain,
stop the affected design decision and dependent work before locking scope,
defaults, constraints, acceptance requirements or implementation. Present the
specific issue, alternatives (including environment-managed or no new policy),
tradeoffs and recommendation to the maintainer and obtain explicit confirmation.
Do not silently adopt, reject, defer or label it a routine engineering
decision to avoid asking. Read-only research and authorized independent
feasibility may continue without committing to the disputed design. A generic
continuation instruction, existing related approval or later final
implementation approval is not a substitute for this decision-specific
confirmation. Record the exact approved decision, scope and authority in
the existing prework and private companion before advancing. Material changes
or newly discovered security/permission-management decisions require a new
stop and confirmation.

Every intermediate and final preflight report must explicitly state this
boundary check, any decision awaiting confirmation and its impact, or
that no such decision is outstanding. All other material maintainer-reserved
decisions follow the existing stop/approval protocol; routine engineering
choices within approved scope still require evidence and review. The mandatory
final preflight report and explicit implementation approval remain separate.
This rule does not waive existing privacy/security guarantees, allow unsafe
writes, or reopen unrelated accepted controls.

## Mandatory final preflight report and implementation approval

Every milestone, implementation-bearing sub-milestone and equivalent
roadmap work item, at every risk level, must end its preflight with a
user-facing report and an explicit maintainer implementation-approval
checkpoint. Schedule this as the final prework step, after cumulative
preflight review and correction, before implementation or implementation
test changes. Existing approved ADRs or lightweight prework do not waive
this checkpoint.

Investigate and resolve decisions that can legitimately be settled from
approved requirements and reliable evidence. Do not invent answers, silently
expand scope or assume decisions reserved for the maintainer. For each
unresolved material decision, report the options, practical consequences
and recommended choice. Identify blockers, their impact and the next
action required to remove them.

Report in plain language, as briefly as possible without omitting material
details. Explain technical decisions in terms of practical consequences,
and link to the existing detailed prework instead of reproducing it.
Cover all of the following, grouping related points where useful:

- Objective: what is being built and why.
- Findings: what the investigation established, including feasibility and
  evidence limitations.
- External research: the mandatory concise cumulative research summary
  defined in [Research Before Lock](#research-before-lock).
- Decisions: every material decision and its rationale.
- Implementation: what will be built and how, including the owner boundaries.
- Out of scope: what will deliberately not be built.
- Tests and gates: what will be tested and proven, including exit review.
- Impact: architecture, compatibility, privacy, security and resources.
- Security/permission-management boundary: actual check, decision-specific
  confirmation status, any remaining maintainer decision or none.
- Split Decision and semantic anti-pattern/review-fix status.
- Open questions: whether every material decision is resolved, the count
  and details of any remaining questions, options and recommendations.
- Blockers: explicitly state none or identify each blocking item.
- Readiness: actual preflight and design-review status, and whether
  implementation is ready for approval or remains blocked.

A ready report must explicitly state that preflight, external research and
design review are complete, all required decisions are resolved, open questions
and blockers are zero, and implementation is awaiting approval. Ask:
"Do you approve the proposed design and authorize implementation?"
Stop at this checkpoint. If required proof or decisions remain unresolved,
report the actual incomplete/blocked status, request the needed decisions
or permission to resolve blockers, and do not request or treat premature
implementation approval as sufficient. Re-review and issue the final report
again when readiness is established.

Only explicit maintainer approval of the reported milestone/sub-milestone
design and implementation scope permits implementation. An unambiguous
affirmative reply to that specific approval request is sufficient; general
continuation instructions, past approval of prework, another milestone,
or a different design are not. Record the approved scope, prework revision
or equivalent identity, and approval reference in the existing milestone
planning record before starting implementation. Verify the record when
resuming work. If a material design decision or scope changes after
approval, stop, report the change and its consequences, review the revised
prework and obtain renewed approval before implementing the changed design.
Existing validation-only feasibility authorization and separate Git, PR,
merge and release permissions remain unchanged.

The [security and permission-management scope approval](#mandatory-security-and-permission-management-scope-approval)
check is continuous; do not wait for the final preflight report to raise
an identified reserved decision.

## Mandatory execution resource safety checkpoint

For every milestone audit, prework and phase exit affecting execution, profiling,
movement, writes, caching, concurrent or generated work, evaluate the
[resource-safety assignments](execution-resource-safety-assignments.md), Gate 4L
and the applicable placement, lifecycle and conformance gates. Assign each
applicable R1-R10 family to the owning implementation phase and expand it into
concrete acceptance variants, test nodes, BDD, responsibility map and exit
proof. Record explicit rationale for genuinely non-applicable families. Check
new or moved execution paths and ecosystem introduction checkpoints. A reopened
ADR or unresolved required proof blocks implementation; prior approval does
not authorize coding a superseded design. No phase may exit by merely citing
this assignment or silently deferring an applicable requirement.

## High-risk upgrade

For high-risk milestones and public-surface changes, the lightweight prework is
not enough. Add a dimension-expanded acceptance/conformance matrix before
implementation.

The matrix must list:

- dimensions,
- cases,
- expected behavior,
- test coverage,
- docs or gate impact,
- out-of-scope rationale.

Every required row must map to a new test, an existing test, or an intentional
out-of-scope decision with rationale. Example-only coverage is not sufficient,
and examples do not prove coverage unless relevant dimensions and sibling
variants are enumerated.

## Implementation responsibility map

For high-risk milestones and public-surface changes, the implementation map must
include a responsibility map before coding starts. A source map says which files
may change; the responsibility map says what each module or component may own.

The responsibility map must list:

- module or component,
- allowed responsibilities,
- forbidden responsibilities,
- allowed dependencies or concrete coupling,
- expected helper boundaries,
- refactor triggers before phase exit,
- tests protecting the boundary.

The map should prevent behavior-heavy work from accumulating in one file simply
because the source map named that file. If implementation discovers a module
absorbing responsibilities outside its mapped boundary, pause before phase exit
and either complete a same-scope refactor or record why a broader refactor is
blocked and needs separate confirmation.

## Carryover Gates

Before milestone prework, implementation, or phase exit claims a high-risk or
public compatibility surface complete, check:

```text
docs/compatibility/regression-capture/index.yml
```

Match the work by `primary_milestone`, `applies_to`, and `trigger_surfaces`.
Applicable capture rows must be mapped to current tests, migrated into a future
shared suite, intentionally deferred, or marked not applicable with rationale.
Unresolved `pending` rows are blockers for the matching surface.

For example, profile-backed adapter diagnostic redaction should not only test
value-shaped diagnostic codes such as `RCsuper-secretLEAK` and `RC12LEAK`. The
matrix must also enumerate the sibling dimensions that can leak unsafe config
keys, including delimiter-separated key tokens such as `RC_PASSWORD_LEAK` and
separatorless key tokens such as `RCPASSWORDLEAK`, and must preserve safe adapter
codes that only incidentally contain non-secret config-key substrings, such as
`RC_ADAPTER_CAPABILITY_UNSUPPORTED`.

High-risk surfaces include public YAML behavior, CLI behavior, generated
artifacts, typed plans, adapter APIs, adapter capabilities, SQL rendering,
profiles and secrets, diagnostics and redaction, execution, runner/results,
evidence, failure details, sampling, state, watermarks, CDC, packages, external
integrations, adapter test kits, cross-repo compatibility, source-target mapping,
schema policies, tolerance/null/normalization execution, hashing, timestamps,
query endpoints, and macro-assisted behavior.

## Research Before Lock

Every milestone, implementation-bearing sub-milestone and equivalent
roadmap work item at every risk level requires adaptive external research
before preflight can be complete. This also applies before locking a
future gate. Start from the actual scope, current implementation, existing
approved decisions, risks and opportunities, not only unresolved questions.
Proactively discover useful or problematic features, architecture,
engineering approaches, usability, safety and limitations that may have
been overlooked. A settled Recon decision never waives the overall pass.

Discover sources freely according to the work: open-source or commercial
platforms, libraries, frameworks, tools, databases, cloud services,
technical docs, standards, specifications, research papers, engineering
practices or any other relevant source. Lists and topic associations are
examples, never an exhaustive set, priority mandate or restriction.
Investigate any source for any relevant capability. No fixed quota or
mechanical survey; use proportionate depth and credible evidence. Prefer
primary documentation, source, specifications and reproducible evidence.
Record access date and version/revision where meaningful, distinguish
observed behavior from inference and unverified claims, and verify the
relevance and freshness of reused research. Continue discovery whenever
new findings or questions arise.

Research supports independent design; it does not override approved
requirements. Evaluate every material finding against Recon's mission,
scope, architecture, simplicity, usability, performance, compatibility,
security, privacy, resources and maintainability. Borrow, adapt, avoid,
defer or reject with a reason and concrete action or explicit no-action.
Defer useful out-of-scope ideas to a proposed or established owner, without
silently expanding scope. Do not copy third-party code without compatible
license and required authorization, introduce dependencies by implication,
or silently reopen approved decisions. Material scope/design changes still
require explicit approval.

Every intermediate and final preflight response must report external
research in concise plain language: sources actually investigated, material
findings, dispositions and reasons, design impact (including no change),
remaining research and actual cumulative status. Intermediate reports
summarize new findings and cumulative progress rather than repeating all
earlier details; if none was done this step, explicitly say so and give
the remaining work. Final reports cover all material cumulative findings
and their impact, referencing the detailed private record. Never fabricate
findings or claim completeness without evidence. Use
`research_decision: pending | in-progress | completed | blocked` for the
overall preflight; `not-required` is only an individual decision/step
disposition with rationale, never a preflight-wide exemption. Completion
requires recorded evidence, independent judgments, disposition of material
findings and no unresolved required research. Missing required research
or evidence blocks implementation.

Convert the research into Recon-native decisions before coding:

- scope,
- non-goals,
- gate requirements,
- milestone mapping,
- acceptance/conformance matrix rows,
- tests,
- ADR and docs impact,
- compatibility impact,
- security and privacy impact,
- future integration notes.

Detailed source attribution, source links, comparison tables, named
borrow/adapt/avoid/defer/reject notes, vendor-specific rationale, and
source-specific research summaries belong in the private companion repository.
Public durable docs should state the final Recon decisions in Recon-native
terms.

Private research notes must record a Recon-fit judgment before any finding can
influence public prework, tests, gates, docs, ADRs, compatibility impact,
security/privacy impact, future integration notes, or implementation planning.
Use this decision shape in the companion repository:

```text
decision_area:
current_recon_authority:
unresolved_question_or_opportunity:
research_needed: yes | no
source_and_access_date:
source_version_or_revision_if_applicable:
evidence_limitations:
observed_pattern:
recon_fit_judgment:
outcome: borrow | adapt | avoid | defer | reject
why_this_fits_or_does_not_fit_recon:
resulting_action: scope | non-goal | matrix-row | test | gate | ADR/docs-update | compatibility-impact | security/privacy-impact | implementation-constraint | future-integration-note | no-action
public_docs_impact:
matrix_or_test_impact:
ADR_or_gate_impact:
compatibility_impact:
security_privacy_impact:
future_integration_note:
implementation_constraint:
```

The resulting public prework should contain only the final Recon-native decision
and its effect on scope, non-goals, gates, matrix rows, tests, compatibility,
security/privacy, docs, ADRs, future integration notes, or implementation
constraints.

## Milestone Step Plans

When milestone work is divided into executable steps, design the plan around the
decisions that must be locked, not only around files to edit.

Each step must be small enough to complete in one `do step N` request and must
include:

- objective,
- step type (`prework`, `research`, `docs-alignment`, `implementation`,
  `validation`, or `review`),
- decision questions to resolve,
- research applicability and cumulative `research_decision` status for
  every prework step, including planned discovery, evidence and remaining work,
- expected public docs, private companion docs, code, or test changes,
- required reads with exact files and sections,
- validation,
- dependencies,
- stop conditions,
- commit or companion-update expectations.

Milestone prework step plans must follow this flow:

1. identify every Recon decision area that must be locked,
2. name the current Recon authority for each area,
3. schedule mandatory adaptive external discovery and investigation, including
   settled areas and potential overlooked opportunities, with proportionate
   additional research as findings arise,
4. convert research into Recon-fit judgments and final Recon-native decisions,
5. map those decisions into scope, non-goals, gates, matrix rows, tests, docs,
   ADR impact, compatibility impact, security/privacy impact,
   source/responsibility maps, future integration notes, and implementation
   constraints,
6. validate that no gate, matrix row, BDD/workflow scenario, test requirement,
   docs update, public contract concern, phase-exit requirement, or blocker is
   orphaned,
7. complete the cumulative preflight review-fix cycle, provide the
   [mandatory final preflight report and implementation approval](#mandatory-final-preflight-report-and-implementation-approval),
   and stop for explicit approval before starting implementation.

For every prework step record the cumulative research state:

```text
research_decision: pending | in-progress | completed | blocked
```

An individual step or question may have no additional research needed
(`not-required` with rationale), but this cannot exempt the milestone
from the mandatory pass. Name the private companion research artifact
when evidence exists, explain how findings feed the next public prework,
matrix, test, gate, ADR/docs, compatibility, security/privacy, future
integration note or implementation-map step, and report remaining work
or blockers. Complete and review the research before the final approval
checkpoint.

## Test planning

Tests must be derived from the milestone prework. For high-risk work, tests must
map back to the acceptance/conformance matrix. A milestone is not complete while
required behavior remains untested, undocumented, or inconsistent with the
accepted matrix.

For phased high-risk work, each phase exit should compare completed behavior,
tests, docs, newly discovered requirements, and remaining work against the
matrix before the next phase starts.

High-risk phase exits must also include a design-integrity review against the
responsibility map. The review should report material module growth, new
concrete adapter or infrastructure coupling, service or orchestrator boundary
leaks, duplicated helper logic, test-helper bloat, and whether a same-branch
low-risk refactor is required before the milestone can be considered complete.

## Semantic design integrity

For every milestone and substantive change, assess existing and newly
introduced or reinforced material anti-patterns during audit/preflight,
planning and design, implementation, fixes, cumulative review and exit.
Use actual code, relevant collaborators, documented responsibilities,
architecture, ADRs and tests. Do not choose a locally passing shortcut
that violates boundaries, duplicates policy, hides failures or weakens proof.

Correct necessary authorized in-scope violations, including low-risk
same-scope refactors; block on unsafe prerequisites and propose broader or
public-surface changes for approval. Read-only reviews remain read-only.
Record material out-of-scope findings with evidence, impact, proposed
correction, owner, owning milestone/workstream and rationale in existing
planning artifacts (propose ownership if approval is needed). Revisit
assigned follow-ups at relevant audits/prework; never defer an in-scope
blocker to claim completion. Require no unresolved actionable material
in-scope design violations at exit.

Keep this proportionate and semantic: reuse existing prework, review and
validation, not a new tracker, report, mandatory tool, blanket thresholds
or general detection engine. Add deterministic checks only for concrete,
justified problems through normal design and approval.

## Review fixes and project consistency

Before a fix, identify currently supported behavior from the relevant docs,
ADRs, compatibility records, milestone prework, tests, regression capture,
and implementation. Documented, tested, intentionally implemented, or
in-scope behavior counts as supported even before a stable release.

Classify the fix as a local fix, a same-scope refactor, or a broader refactor
that requires approval. Prefer the smallest design-conformant change, not
the shortest patch that makes a local test pass. Classify capability impact
as preserving, expanding, shrinking, or unclear. A capability-expanding
change needs the applicable design and compatibility gates. If impact is
unclear, resolve the support boundary before editing.

Do not silently remove, reject, disable, or narrow supported behavior to
fix a bug. Present the options to preserve support now, preserve truthful
behavior with a future-gated follow-up, or explicitly approve a scope
reduction. Obtain explicit approval before narrowing support; align docs,
compatibility, changelog, tests, and regression capture if approved.

When a fix exposes a cross-cutting or future milestone requirement, add or
propose the relevant gate, conformance matrix row, test, ADR/docs,
compatibility note, or regression-capture row in the owning workstream.
Deferred work must have an explicit rationale and owner; do not hide
incomplete correctness behind a passing test or unsupported status.

After local validation, perform a second consistency pass across ownership,
dependencies, validation, diagnostics, privacy, public contracts, artifacts,
capabilities, tests, capture metadata, docs, and future gates. Correct
same-scope secondary drift before completion; stop for approval if the
required correction changes broader architecture, public behavior, or
scope. Record the decision and remaining follow-up.

## Mandatory cumulative review-fix loop

Every authorized substantive implementation or change iteration (including
low-risk changes, tests, documentation, metadata and governance) must repeat
the review-fix-revalidate cycle until a fresh review of its cumulative approved
scope finds no actionable defects or material risks, or a genuine blocker is
recorded. Phase and milestone exits require a fresh review of the full
cumulative phase or branch, not just the last change.

Every step plan must explicitly include the loop and semantic anti-pattern
checks in each implementation/change step and a final cumulative exit loop.
Each substantive progress or completion report must include concise evidence-
based anti-pattern and review-fix status, concrete reasons, and any remaining
proof or findings. Do not infer design integrity from passing tests alone.
Test-first and CI-pending checkpoints remain incomplete; do not claim exit
or advance dependent work while required proof or blockers remain.
Review-only requests remain read-only; this process does not grant permission
to edit, commit, push, expand scope, or merge.

Each iteration reviews the full change against its base and relevant unchanged
collaborators, including docs, ADRs, contracts, acceptance dimensions, gates,
tests, regression capture, and responsibility boundaries. Record findings,
classify capability and design impact, and resolve authorized in-scope
defects. Non-trivial behavioral corrections require test-first regression coverage,
the smallest design-conformant correction, and verified passing validation
(GREEN), including nearby supported behavior. Prefer observed RED locally;
when local execution is unavailable, follow the equivalent validation mode
below for when observed RED CI is mandatory.
Non-behavioral corrections require appropriate objective validation.

After GREEN, perform the second consistency pass described above and repeat
the cumulative review on the updated revision. Passing tests, a patch-only
review, or a predetermined number of iterations is not sufficient to exit.
Do not weaken proof, narrow supported behavior without approval, or defer
in-scope correctness to reach completion.

Exit only after a fresh review on the latest validated revision finds no
actionable in-scope findings and the required exit evidence is complete.
If approval, a broader design change, missing gates, unavailable validation,
or another genuine blocker prevents continuation, report the unresolved
finding, blocker, and next action without claiming completion. Record the
reviewed revision, findings, validation, residual risk, and exit decision.
The absence of findings is not a guarantee that all possible bugs are absent.

## Milestone splits

Every milestone or equivalent roadmap work must include a split-or-justify
decision before implementation. High-risk milestones must either be dissolved
into decimal sub-milestones or explicitly justify why the combined scope is safe
as one implementation unit.

A missing gate, ADR, Definition of Done, acceptance/conformance matrix, BDD
scenario, or test plan does not remove this requirement. The split-or-justify
decision must still be recorded before coding, even when the missing artifact
already blocks implementation.

If a milestone is too broad, spans multiple high-risk surfaces, or cannot be
made safe as one implementation unit, dissolve it into decimal sub-milestones
such as `Milestone N.1`, `Milestone N.2`, and `Milestone N.3`.

The original milestone becomes an umbrella or superseded entry, not a direct
implementation target. Each sub-milestone must have its own scope, non-goals,
risk classification, prework, tests, docs/ADR/gate impact, Definition of Done,
and dependency or ordering notes. High-risk sub-milestones also need their own
dimension-expanded conformance matrix.

When a milestone is split, update roadmap, build-order, gate, ADR,
compatibility, and testing references so no orphan implementation plan remains.

Decimal sub-milestones must be implementation-bearing. Do not create a
sub-milestone whose build scope is only design, research, ADRs, matrices,
documentation, gates, or alignment work. Those items are prerequisite prework
assigned to the implementation sub-milestone they unblock. If only prework is
currently safe, record implementation as blocked and name the required prework.

## Split assignment matrix

When a high-risk milestone is split, the split is incomplete without a Split
Assignment Matrix. The matrix must include one row per implementation
sub-milestone and these columns:

- sub-milestone,
- concrete implementation scope,
- non-goals,
- high-risk surfaces touched,
- required gates,
- required ADRs or decisions,
- required docs updates,
- required acceptance/conformance matrix rows,
- required responsibility-map rows,
- required BDD or workflow scenarios,
- required tests,
- public contract impact,
- phase-exit review requirements,
- blockers before coding.

No gate, ADR, docs update, matrix row, responsibility-map row, BDD scenario,
public contract concern, test requirement, or phase-exit requirement may remain
assigned only to the umbrella milestone. If an item applies to multiple
sub-milestones, list it in each affected row. If ownership is unclear, block
implementation instead of guessing.

## Split workflow

Use a stepwise split workflow for high-risk milestones:

1. Audit milestone scope, high-risk surfaces, gates, docs, ADRs, tests, and
   current implementation.
2. Propose implementation-bearing sub-milestones.
3. Build the Split Assignment Matrix, including responsibility-map ownership.
4. Run the orphan check.
5. Update planning/docs after the split and assignments are internally
   consistent.
6. Validate references and report the future implementation plan.
7. Do not code until the assigned prework for the relevant sub-milestone is
   complete and its mandatory final report and explicit implementation
   approval checkpoint are satisfied.

## Mandatory type-compatibility assignment review

For every milestone that introduces or changes metadata, schema checks, key or value comparison, normalization, aggregation, casting, hashing, mapping, persisted identities, adapter support or evidence, read [Gate 4P mandatory type compatibility assignments](type-compatibility-assignments.md). Expand applicable T1-T10 into gate proof, matrix, BDD, tests, owner/source map and exit checklist. Report unassigned obligations and stop before implementation if applicable design or proof is missing. Historical strict MVP behavior is not a permanent compatibility design. Review M9.5 prerequisites before locking reopened M8.1. M9.5 is a mandatory pending implementation milestone and hard M10 exit/release dependency; historical M7.3/M7.4 completion cannot satisfy it.

## Execution scope restoration checkpoint

Apply [Gate 4Q execution scope restoration assignments](execution-scope-assignments.md). M8.1.1 temporary protected local base-table scope is implemented and verified on main (PR #38). Pending M10.8 owns S1-S5 local restoration/expansion, M13.5 S5 remote/S6 cross-context, M18 S7, M29 S8. No silent deferral, permanent scope restriction or unproven capability claim.

At entry and exit check all pending S rows, exact implementation ownership and proof, even if restriction originated in a closed milestone. No owner closure or reassignment without approved disposition.

## Equivalent validation when local execution is unavailable

Local execution is preferred, not a prerequisite when unavailable. Required
validation and milestone gates remain unchanged. Use equivalent repository
revision/diff inspection and CI proof without a separate local-execution
waiver. Pin base/head, inspect complete changed surfaces, review all
applicable gates, acceptance/test ownership, compatibility, privacy,
design integrity and orphaned requirements. Review branch-wide regression
capture decisions using the actual advisory command or an explicitly
documented equivalent inspection of its routing and capture requirements;
never claim an unexecuted command ran.

Prefer existing CI on the exact revision, including required pre-commit,
lint, formatting, typing, tests and supported native-version suites. Verify
actual jobs, commands, results and skips. Write tests before implementation;
when local execution is unavailable, routine changes may use reviewed expected
failure followed by verified GREEN CI without a separate RED CI run. Actual
RED evidence remains mandatory for critical regressions, uncertain
reproduction, material safety/correctness negative proof, and explicit gate
requirements. Record observed versus expected failure and rationale; preserve
all GREEN coverage and cumulative review requirements. When required proof is unavailable
from existing jobs, use narrowly scoped temporary CI validation on an
isolated branch with bounded synthetic fixtures, exact revision/version
and commands, minimum permissions, no secrets or production data, and
verified removal of temporary files. No temporary execution infrastructure
on main or product branches. Respect repository security and branch
protection. Record exact evidence, equivalent checks, missing proof and
cleanup. Missing required proof remains a blocker to readiness or gate
satisfaction, not a reason to weaken tests. Ordinary design, implementation,
merge and release approval requirements are unaffected.

For every adapter admission, version/deployment or execution expansion apply [Gate 4L adapter-specific resource applicability and proof](execution-resource-safety-assignments.md#mandatory-adapter-specific-resource-applicability-and-proof). Before coding resolve R1-R10 dispositions, alternative proof or blocked capability; at exit verify native evidence and regression carryover, not just metadata or common-interface success.
