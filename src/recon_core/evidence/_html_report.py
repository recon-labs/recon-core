"""Pure offline report fragments over the allowlisted service projection."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from html import escape
from typing import Literal


@dataclass(frozen=True, slots=True)
class _ReportDetail:
    """Presentation of evidence facts supplied by the publication owner.

    This is not a writer receipt and cannot establish a file's existence.
    """

    status: str
    coverage: str
    exported_records: int | None
    reason: str | None = None
    omissions: tuple[str, ...] = ()
    total_known: bool | None = None


@dataclass(frozen=True, slots=True)
class _ReportCheck:
    ref: int
    name: str
    check_id: str | None
    family: str | None
    status: str
    executed: bool
    explanation: str
    comparison: tuple[str, ...]
    prerequisites: tuple[int, ...]
    blockers: tuple[int, ...]
    missing_prerequisites: int
    diagnostics: tuple[str, ...]
    detail: _ReportDetail


@dataclass(frozen=True, slots=True)
class _ReportContract:
    ref: int
    name: str
    status: str
    checks: tuple[_ReportCheck, ...]
    diagnostics: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _ReportView:
    invocation_id: str
    project_name: str | None
    finished_at: str
    elapsed_ns: int
    invocation_status: str
    primary_exit: str
    primary_code: int
    scope_kind: str
    scope_complete: bool | None
    reconciliation: str | None
    planned: int | None
    finalized: int | None
    executed: int | None
    summary: tuple[tuple[str, int], ...] | None
    policy_mode: str
    report_policy: str
    detail_policy: str
    contracts: tuple[_ReportContract, ...]
    attention_refs: tuple[int, ...]
    diagnostics: tuple[str, ...]
    references: tuple[
        tuple[int, Literal["same_bundle", "default_siblings", "root_relative"]], ...
    ] = ()


_STYLE = """
:root{
color-scheme:light;
--ink:#18232d;
--muted:#52606d;
--line:#dce2e8;
--bg:#f5f7f9;
--paper:#fff;
--pass:#17643b;
--fail:#a9252d;
--warn:#795400;
--link:#175e9c}
*{
box-sizing:border-box}
body{
margin:0;
background:var(--bg);
color:var(--ink);
overflow-wrap:anywhere;
font:15px/1.55 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
main{
max-width:1080px;
margin:auto;
padding:32px 24px 40px}
header{
display:flex;
justify-content:space-between;
align-items:baseline;
gap:12px;
border-bottom:1px solid var(--line);
padding-bottom:12px}
.brand{
font-weight:750;
font-size:22px;
letter-spacing:-.03em}
.muted,small{
color:var(--muted)}
h1{
font-size:30px;
letter-spacing:-.035em;
margin:22px 0 4px}
h2{
font-size:19px;
letter-spacing:-.015em;
margin:0 0 12px}
h3{
font-size:16px;
margin:16px 0 8px}
p{
margin:7px 0 12px}
a{
color:var(--link);
text-underline-offset:3px}
a:focus-visible,summary:focus-visible,.tablewrap:focus-visible{
outline:2px solid var(--link);
outline-offset:3px}
.panel{
background:var(--paper);
border:1px solid var(--line);
border-radius:8px;
padding:20px;
margin:18px 0;
min-width:0}
.status{
font-weight:700;
white-space:nowrap}
.fail,.error{
color:var(--fail)}
.pass{
color:var(--pass)}
.warn{
color:var(--warn)}
.metrics{
display:grid;
grid-template-columns:repeat(4,minmax(0,1fr));
margin:16px 0 12px}
.metric{
padding:3px 16px;
border-left:1px solid var(--line);
min-width:0}
.metric:first-child{
padding-left:0;
border:0}
.metric strong{
display:block;
font-size:26px;
line-height:1.25;
font-variant-numeric:tabular-nums}
.meta{
display:grid;
grid-template-columns:repeat(2,minmax(0,1fr));
gap:10px 20px;
margin:15px 0 0}
.meta dt,.label{
color:var(--muted);
font-size:12px}
.meta dd{
margin:0;
font-size:14px;
overflow-wrap:anywhere}
.tablewrap{
overflow-x:auto}
table{
border-collapse:collapse;
width:100%;
text-align:left}
th{
font-size:12px;
color:var(--muted);
font-weight:650}
th,td{
padding:10px 9px;
border-bottom:1px solid var(--line);
vertical-align:top}
th:first-child,td:first-child{
padding-left:0}
tbody tr:last-child td{
border-bottom:0}
td{
overflow-wrap:anywhere}
.notice{
border-left:3px solid var(--line);
padding-left:12px;
color:var(--muted);
font-size:13px}
.details{
border-top:1px solid var(--line);
padding:12px 0}
.details:last-child{
padding-bottom:0}
summary{
cursor:pointer;
font-weight:600}
.inside{
padding:8px 0 0 18px}
code{
font:12px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;
overflow-wrap:anywhere}
.label{
display:block}
nav{
display:flex;
gap:12px 20px;
flex-wrap:wrap;
margin-top:16px;
font-size:13px}
footer{
font-size:12px;
color:var(--muted);
margin-top:24px;
border-top:1px solid var(--line);
padding-top:12px}
section,details,tr{
scroll-margin-top:12px}
.skip{
position:absolute;
left:12px;
top:-80px;
padding:8px;
background:white}
.skip:focus{
top:10px}
@media(max-width:650px){
main{
padding:18px 14px}
.panel{
padding:14px}
.metrics{
grid-template-columns:repeat(2,minmax(0,1fr));
row-gap:12px}
.metric{
padding-inline:8px}
.metric strong{
font-size:clamp(18px,6vw,26px)}
.metric:nth-child(3){
border:0;
padding-left:0}
.meta{
grid-template-columns:1fr}
h1{
font-size:25px}
header{
flex-wrap:wrap}
table{
min-width:530px}
}
@media print{
body{
background:#fff}
main{
max-width:none;
padding:0}
.panel{
border-radius:0;
break-inside:auto}
nav,.skip{
display:none}
.tablewrap{
overflow:visible}
table{
min-width:0}
tr{
break-inside:avoid}
a{
color:inherit}
h2,h3{
break-after:avoid}
}

"""
_HEAD = (
    '<!doctype html><html lang="en"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    "<title>Recon | Reconciliation report</title><style>" + _STYLE + "</style></head>"
    '<body><a class="skip" href="#overview">Skip to report</a><main>'
    '<header><span class="brand">Recon</span>'
    '<span class="muted">Reconciliation report</span></header>'
)
_NAV = (
    '<nav aria-label="Report sections"><a href="#overview">Overview</a>'
    '<a href="#attention">Needs attention</a><a href="#checks">All checks</a>'
    '<a href="#evidence">Evidence</a><a href="#scope">Scope and limitations</a></nav>'
)
_STATUSES = {
    "pass": "PASS",
    "fail": "FAIL",
    "warn": "WARN",
    "error": "ERROR",
    "blocked": "BLOCKED",
    "skipped": "SKIPPED",
    "not_executable": "NOT EXECUTABLE",
    "no_checks": "No checks",
}
_DETAILS = {
    "disabled": "Details disabled",
    "skipped": "Not collected",
    "unavailable": "Unavailable",
    "failed": "Publication failed",
    "written": "Written",
}
_COVERAGE = {
    "complete": "Complete",
    "truncated": "Truncated",
    "unknown": "Unknown",
    "not_applicable": "Not applicable",
}
_DETAIL_REASONS = {
    "not_executed": "Check did not execute.",
    "not_failed": "Check did not return FAIL.",
    "acquisition_unavailable": "Failure details could not be acquired.",
    "budget_limited": "Evidence was limited by the configured budget.",
    "invalid_detail": "Retained detail could not be validated.",
    "publication_failed": "Failure-detail publication did not complete.",
}


@dataclass(frozen=True, slots=True)
class _TextSlot:
    value: str


@dataclass(frozen=True, slots=True)
class _Fragment:
    parts: tuple[str | _TextSlot, ...]

    def allowance(self) -> int:
        return sum(
            6 * len(part.value.encode("utf-8"))
            if isinstance(part, _TextSlot)
            else len(part.encode("utf-8"))
            for part in self.parts
        )

    def render(self) -> str:
        return "".join(
            escape(part.value) if isinstance(part, _TextSlot) else part for part in self.parts
        )


def _fragment(*parts: str | _TextSlot | _Fragment) -> _Fragment:
    """Flatten only fixed template composition, never recursively walk the view."""
    flat: list[str | _TextSlot] = []
    for part in parts:
        if isinstance(part, _Fragment):
            flat.extend(part.parts)
        else:
            flat.append(part)
    return _Fragment(tuple(flat))


def _text(value: str) -> _TextSlot:
    if type(value) is not str:
        raise ValueError("Invalid report text.")
    return _TextSlot(value)


def _label(value: str | None) -> str:
    return "Unknown" if value is None else escape(value.replace("_", " ").capitalize())


def _count(value: int | None) -> str:
    if value is None:
        return "Unknown"
    if type(value) is not int or value < 0:
        raise ValueError("Invalid report count.")
    return str(value)


def _status(value: str | None) -> str:
    label = "Unknown" if value is None else _STATUSES[value]
    css_class = value if value in ("pass", "fail", "warn", "error") else "neutral"
    return f'<span class="status {css_class}">{label}</span>'


def _section(identifier: str, title: str) -> str:
    return (
        f'<section class="panel" id="{identifier}" aria-labelledby="{identifier}-heading">'
        f'<h2 id="{identifier}-heading">{title}</h2>'
    )


def _table(label: str, columns: tuple[str, ...]) -> str:
    return (
        f'<div class="tablewrap" tabindex="0" role="region" aria-label="{label}">'
        "<table><thead><tr>"
        + "".join(f'<th scope="col">{column}</th>' for column in columns)
        + "</tr></thead><tbody>"
    )


_TABLE_END = "</tbody></table></div>"


def _detail_label(detail: _ReportDetail) -> str:
    status = _DETAILS[detail.status]
    if detail.status == "written":
        return f"{status} · {_COVERAGE[detail.coverage]}"
    return status


def _detail_navigation(invocation_id: str, check: _ReportCheck, reference: str | None) -> str:
    label = _detail_label(check.detail)
    if check.detail.status != "written":
        if reference is not None:
            raise ValueError("Invalid report evidence reference.")
        return label
    if (
        type(invocation_id) is not str
        or re.fullmatch(r"run-[0-9a-f]{32}", invocation_id) is None
        or type(check.ref) is not int
        or check.ref <= 0
    ):
        raise ValueError("Invalid report evidence reference.")
    leaf = f"check-{check.ref}.csv"
    relative = f"evidence/{invocation_id}/{leaf}"
    if reference == "root_relative":
        return f"{label} · <code>target: {relative}</code> (use the configured target root)"
    if reference == "same_bundle":
        href = leaf
    elif reference == "default_siblings":
        href = f"../../../target/{relative}"
    else:
        raise ValueError("Invalid report evidence reference.")
    return f'<a href="{href}">{label} CSV</a>'


def _link(ref: int, name: str) -> _Fragment:
    return _fragment(f'<a href="#check-{ref}">', _text(name), "</a>")


def _metadata(label: str, value: str | _Fragment) -> _Fragment:
    return _fragment(f"<div><dt>{label}</dt><dd>", value, "</dd></div>")


def _diagnostics(records: tuple[str, ...]) -> Iterator[str | _Fragment]:
    if records:
        yield '<ul class="diagnostics">'
        for record in records:
            yield _fragment("<li>", _text(record), "</li>")
        yield "</ul>"


def _check_details(
    check: _ReportCheck, attention: bool, navigation: str
) -> Iterator[str | _Fragment]:
    opened = " open" if attention else ""
    yield _fragment(
        f'<details class="details" id="check-{check.ref}"{opened}>',
        f"<summary>{check.ref} · ",
        _text(check.name),
        f" · {_status(check.status)}</summary>",
        '<div class="inside">',
    )
    yield _fragment(
        "<p>", _text(check.explanation), f" Executed: {'Yes' if check.executed else 'No'}.</p>"
    )
    if check.check_id is not None:
        yield _fragment("<p><code>", _text(check.check_id), "</code></p>")
    yield "<h4>Comparison coverage</h4><ul>"
    for fact in check.comparison:
        yield _fragment("<li>", _text(fact), "</li>")
    yield "</ul>"
    for label, refs in (
        ("Prerequisites", check.prerequisites),
        ("Blocking prerequisites", check.blockers),
    ):
        if refs:
            yield f"<p>{label}: "
            for index, ref in enumerate(refs):
                if index:
                    yield ", "
                yield _link(ref, f"Check {ref}")
            yield ".</p>"
    if check.missing_prerequisites:
        yield f"<p>Unresolved prerequisites: {_count(check.missing_prerequisites)}.</p>"
    detail = check.detail
    yield (
        f"<p>Evidence: {navigation}. "
        f"Detail coverage: {_COVERAGE[detail.coverage]}. "
        f"Exported records: {_count(detail.exported_records)}.</p>"
    )
    if detail.reason is not None:
        yield f"<p>{_DETAIL_REASONS[detail.reason]}</p>"
    if detail.omissions:
        yield "<p>Field omissions: "
        for index, item in enumerate(detail.omissions):
            if index:
                yield ", "
            yield _fragment(_text(item))
        yield ".</p>"
    if detail.status == "written":
        total_label = "Known" if detail.total_known is True else "Unknown or omitted"
        yield f"<p>Total failing units: {total_label}.</p>"
    yield from _diagnostics(check.diagnostics)
    yield "</div></details>"


def _report_metadata_shape(view: _ReportView) -> None:
    """Validate presentation categories and shape, without recomputing owner outcomes."""
    if (
        (view.project_name is not None and type(view.project_name) is not str)
        or type(view.finished_at) is not str
        or type(view.diagnostics) is not tuple
        or any(type(record) is not str for record in view.diagnostics)
        or type(view.invocation_status) is not str
        or view.invocation_status not in ("completed", "failed")
        or type(view.primary_exit) is not str
        or view.primary_exit
        not in (
            "success",
            "check_failure",
            "validation_error",
            "runtime_error",
            "configuration_error",
        )
        or type(view.scope_kind) is not str
        or view.scope_kind not in ("whole_compiled", "unknown")
        or (view.scope_complete is not None and type(view.scope_complete) is not bool)
        or type(view.policy_mode) is not str
        or view.policy_mode != "local_artifacts"
        or type(view.report_policy) is not str
        or view.report_policy not in ("optional", "required")
        or type(view.detail_policy) is not str
        or view.detail_policy not in ("disabled", "optional", "required")
    ):
        raise ValueError("Invalid report metadata.")
    if view.summary is not None:
        if type(view.summary) is not tuple or any(
            type(pair) is not tuple
            or len(pair) != 2
            or type(pair[0]) is not str
            or type(pair[1]) is not int
            or pair[1] < 0
            for pair in view.summary
        ):
            raise ValueError("Invalid report summary.")
        keys = tuple(key for key, _ in view.summary)
        if len(keys) != len(_STATUSES) - 1 or set(keys) != set(_STATUSES) - {"no_checks"}:
            raise ValueError("Invalid report summary.")


def _report_indexes(
    view: _ReportView,
) -> tuple[dict[int, _ReportCheck], frozenset[int], dict[int, str]]:
    """Check renderer graph shape, not the comparison or evidence owner truth."""
    if (
        type(view) is not _ReportView
        or type(view.invocation_id) is not str
        or re.fullmatch(r"run-[0-9a-f]{32}", view.invocation_id) is None
        or type(view.contracts) is not tuple
        or type(view.attention_refs) is not tuple
        or type(view.elapsed_ns) is not int
        or view.elapsed_ns < 0
    ):
        raise ValueError("Invalid report structure.")
    _report_metadata_shape(view)
    by_ref: dict[int, _ReportCheck] = {}
    expected_attention: list[int] = []
    for contract_ref, contract in enumerate(view.contracts, 1):
        if (
            type(contract) is not _ReportContract
            or type(contract.ref) is not int
            or contract.ref != contract_ref
            or type(contract.checks) is not tuple
            or type(contract.diagnostics) is not tuple
            or contract.status not in _STATUSES
        ):
            raise ValueError("Invalid report contract.")
        for check in contract.checks:
            if (
                type(check) is not _ReportCheck
                or type(check.ref) is not int
                or check.ref != len(by_ref) + 1
                or type(check.executed) is not bool
                or check.status not in _STATUSES
                or check.status == "no_checks"
                or type(check.comparison) is not tuple
                or type(check.diagnostics) is not tuple
                or type(check.detail) is not _ReportDetail
                or type(check.detail.omissions) is not tuple
                or type(check.missing_prerequisites) is not int
                or check.missing_prerequisites < 0
            ):
                raise ValueError("Invalid report check.")
            by_ref[check.ref] = check
            if check.status in ("fail", "warn", "error", "blocked", "not_executable"):
                expected_attention.append(check.ref)
    if any(type(ref) is not int for ref in view.attention_refs) or view.attention_refs != tuple(
        expected_attention
    ):
        raise ValueError("Invalid report attention index.")
    for check in by_ref.values():
        for edges in (check.prerequisites, check.blockers):
            if type(edges) is not tuple or any(
                type(ref) is not int or ref not in by_ref for ref in edges
            ):
                raise ValueError("Invalid report dependency references.")
        if not set(check.blockers).issubset(check.prerequisites):
            raise ValueError("Invalid report blocking references.")
    if type(view.references) is not tuple or any(
        type(pair) is not tuple
        or len(pair) != 2
        or type(pair[0]) is not int
        or pair[0] <= 0
        or type(pair[1]) is not str
        or pair[1] not in ("same_bundle", "default_siblings", "root_relative")
        for pair in view.references
    ):
        raise ValueError("Invalid report evidence references.")
    references: dict[int, str] = dict(view.references)
    if len(references) != len(view.references) or set(references) != {
        ref for ref, check in by_ref.items() if check.detail.status == "written"
    }:
        raise ValueError("Invalid report evidence references.")
    return by_ref, frozenset(view.attention_refs), references


def _report_templates(view: _ReportView) -> Iterator[str | _Fragment]:
    """Single fixed template sequence for allowance accounting and actual rendering."""
    by_ref, attention, references = _report_indexes(view)
    counts = dict(view.summary or ())
    yield _HEAD
    yield _fragment("<h1>", _text(view.project_name or "Project not established"), "</h1>")
    yield _fragment('<p class="muted">', _text(view.finished_at), " · UTC</p>")
    yield _NAV
    yield _section("overview", "Run overview")
    yield f'<p>Reconciliation: {_status(view.reconciliation)}</p><div class="metrics">'
    for label, number in (
        ("Planned checks", view.planned),
        ("Passed", counts.get("pass")),
        ("Failed", counts.get("fail")),
        ("Blocked", counts.get("blocked")),
    ):
        yield (
            f'<div class="metric"><span class="label">{label}</span>'
            f"<strong>{_count(number)}</strong></div>"
        )
    yield '</div><p class="muted">'
    yield " · ".join(
        f"{label}: {_count(counts.get(status))}"
        for label, status in (
            ("Errors", "error"),
            ("Warnings", "warn"),
            ("Skipped", "skipped"),
            ("Not executable", "not_executable"),
        )
    )
    yield '</p><dl class="meta">'
    elapsed = (
        f"{view.elapsed_ns // 1_000_000_000}.{view.elapsed_ns % 1_000_000_000 // 1_000_000:03d} s"
    )
    completeness = (
        "Complete record coverage"
        if view.scope_complete is True
        else "Incomplete record coverage"
        if view.scope_complete is False
        else "Unknown completeness"
    )
    for label, value in (
        (
            "Execution",
            f"{_label(view.invocation_status)} · {_count(view.executed)} executed / "
            f"{_count(view.finalized)} finalized",
        ),
        ("Primary exit", f"{_label(view.primary_exit)} ({_count(view.primary_code)})"),
        ("Plan coverage", f"{completeness} · {_label(view.scope_kind)}"),
        (
            "Evidence policy",
            f"{_label(view.policy_mode)} · report {_label(view.report_policy)} · "
            f"failure details {_label(view.detail_policy)}",
        ),
        ("Invocation", _fragment("<code>", _text(view.invocation_id), "</code>")),
        ("Elapsed", elapsed),
    ):
        yield _metadata(label, value)
    yield (
        '</dl><p class="notice">This report describes the sealed primary outcome. '
        "The matching run-results snapshot and terminal output establish the final command "
        "and publication outcome.</p></section>"
    )
    yield _section("attention", "Needs attention")
    if view.attention_refs:
        yield _table("Checks requiring attention", ("Check", "Outcome", "Explanation", "Evidence"))
        for ref in view.attention_refs:
            check = by_ref[ref]
            yield _fragment(
                "<tr><td>",
                _link(ref, check.name),
                f"</td><td>{_status(check.status)}</td><td>",
                _text(check.explanation),
                "</td><td>",
                _detail_navigation(view.invocation_id, check, references.get(ref)),
                "</td></tr>",
            )
        yield _TABLE_END
    elif view.summary is None:
        yield "<p>Attention list unavailable: comparison scope is not confirmed.</p>"
    else:
        yield "<p>No checks require attention in the confirmed records.</p>"
    yield "</section>"
    yield _section("checks", "All checks")
    if not view.contracts:
        yield "<p>No checks.</p>" if view.planned == 0 else "<p>Check records unavailable.</p>"
    for contract in view.contracts:
        yield _fragment("<h3>", _text(contract.name), f" · {_status(contract.status)}</h3>")
        yield _table(
            "Contract check results",
            ("#", "Check", "Outcome", "Executed", "Explanation", "Evidence"),
        )
        for check in contract.checks:
            yield _fragment(
                f'<tr id="row-{check.ref}"><td>{check.ref}</td><td>',
                _link(check.ref, check.name),
                f"</td><td>{_status(check.status)}</td>",
                f"<td>{'Yes' if check.executed else 'No'}</td><td>",
                _text(check.explanation),
                "</td><td>",
                _detail_navigation(view.invocation_id, check, references.get(check.ref)),
                "</td></tr>",
            )
        yield _TABLE_END
        yield from _diagnostics(contract.diagnostics)
        yield "<h4>Check details</h4>"
        for check in contract.checks:
            yield from _check_details(
                check,
                check.ref in attention,
                _detail_navigation(view.invocation_id, check, references.get(check.ref)),
            )
    yield "</section>"
    yield _section("evidence", "Evidence files")
    yield (
        "<p>Failure details are local files and may contain sensitive data. "
        "Review them before sharing.</p>"
    )
    if references:
        yield _table(
            "Evidence references", ("Check", "Detail coverage", "Exported records", "File")
        )
        for ref in references:
            check = by_ref[ref]
            yield _fragment(
                "<tr><td>",
                _link(check.ref, check.name),
                f"</td><td>{_COVERAGE[check.detail.coverage]}</td>",
                f"<td>{_count(check.detail.exported_records)}</td><td>",
                _detail_navigation(view.invocation_id, check, references.get(check.ref)),
                "</td></tr>",
            )
        yield _TABLE_END
    else:
        yield "<p>No verified failure-detail files are represented in this report.</p>"
    yield (
        '<p class="notice">Failure examples may be incomplete even when the admitted '
        "comparison is complete. Field omissions and detail coverage are separate.</p></section>"
    )
    yield _section("scope", "Scope and limitations")
    yield (
        "<p>Check counts describe result records, not source or target data rows. "
        "Blocked checks establish no equivalence. Comparison facts are shown only when "
        "confirmed by execution. This report does not establish authored-contract freshness "
        "or a global snapshot.</p>"
    )
    yield from _diagnostics(view.diagnostics)
    yield _fragment(
        "</section><footer>Recon · Report format 1 · Invocation <code>",
        _text(view.invocation_id),
        "</code></footer></main></body></html>",
    )


def _report_budget(view: _ReportView) -> tuple[int, int]:
    """Charge static bytes and six times each actual escaped text-slot byte count."""
    allowance = occurrences = 0
    for template in _report_templates(view):
        allowance += (
            template.allowance()
            if isinstance(template, _Fragment)
            else len(template.encode("utf-8"))
        )
        occurrences += 1
    return allowance, occurrences


def _report_byte_allowance(view: _ReportView) -> int:
    return _report_budget(view)[0]


def _html_fragments(view: _ReportView) -> Iterator[str]:
    for template in _report_templates(view):
        if isinstance(template, _Fragment):
            fragment = template.render()
            if len(fragment.encode("utf-8")) > template.allowance():
                raise ValueError("Report fragment allowance exceeded.")
            yield fragment
        else:
            yield template


def _report_fragments(view: _ReportView) -> Iterator[bytes]:
    """Preflight a source-derived bound and stream checked UTF-8 fragments."""
    try:
        allowance, occurrences = _report_budget(view)
        for fragment in _html_fragments(view):
            encoded = fragment.encode("utf-8")
            allowance -= len(encoded)
            occurrences -= 1
            if allowance < 0 or occurrences < 0:
                raise ValueError("Report fragment bound exceeded.")
            yield encoded
        if occurrences != 0:
            raise ValueError("Report fragment sequence incomplete.")
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise ValueError("Invalid or unbounded report rendering.") from None
