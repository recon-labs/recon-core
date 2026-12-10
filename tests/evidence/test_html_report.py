"""Generated local report semantics; fixtures are synthetic, not publication receipts."""

from collections.abc import Iterator
from dataclasses import replace
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import pytest
from tests.services.test_run_result_projection import (
    _outcome,
    _passed,
    _plan,
    _planned,
    _result,
)

from recon_core.artifacts._evidence_publication import (
    _CsvReceipt,
    _EvidenceBundle,
    _ReportReceiptContext,
)
from recon_core.artifacts._paths import _inspect_artifact_directory, _inspect_regular_artifact
from recon_core.check_engine.models import CheckStatus
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.evidence import _html_report as report_module
from recon_core.evidence._html_report import _report_fragments, _ReportDetail, _ReportView
from recon_core.services import _run_result_projection as projection
from recon_core.services._run_lifecycle import _InvocationOutcome


class _ReportParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: list[str] = []
        self.ids: list[str] = []
        self.tags: list[str] = []
        self.text: list[str] = []
        self.hrefs: list[str] = []
        self.attributes: list[tuple[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        self.attributes.extend(attrs)
        values = dict(attrs)
        href = values.get("href")
        if href is not None:
            self.hrefs.append(href)
        identifier = values.get("id")
        if identifier is not None:
            self.ids.append(identifier)
            if tag == "section":
                self.sections.append(identifier)

    def handle_data(self, data: str) -> None:
        self.text.append(data)


def _render(
    outcome: _InvocationOutcome,
    details: dict[int, _ReportDetail],
    receipt_context: _ReportReceiptContext | None = None,
) -> tuple[str, _ReportParser]:
    scope = projection._prepare_structural_scope(outcome)
    view = projection._prepare_report_view(outcome, scope, details, receipt_context=receipt_context)
    html = b"".join(_report_fragments(view)).decode("utf-8")
    parser = _ReportParser()
    parser.feed(html)
    return html, parser


@pytest.mark.regression_capture("local-evidence-report-structure")
@pytest.mark.parametrize("scope_kind", ("known_empty", "unknown", "complete"))
def test_report_preserves_trusted_scope_and_outcomes(scope_kind: str) -> None:
    check = _planned("first")
    if scope_kind == "known_empty":
        outcome = _outcome(None, None, known_empty=True)
    elif scope_kind == "unknown":
        outcome = _outcome(None, None)
    else:
        outcome = _outcome(_plan(check), _result(_passed(check)))
    outcome = replace(outcome, evidence_policy=_parse_evidence_policy({"report": "optional"}))
    details = (
        {1: _ReportDetail("disabled", "not_applicable", 0)} if scope_kind == "complete" else {}
    )
    html, parser = _render(outcome, details)
    assert parser.sections == ["overview", "attention", "checks", "evidence", "scope"]
    assert len(parser.ids) == len(set(parser.ids))
    assert ("check-1" in parser.ids) is (scope_kind == "complete")
    assert "Reconciliation report" in html
    assert "final command" in html
    assert "run_results.json" not in html
    assert "script" not in parser.tags
    if scope_kind == "known_empty":
        assert "No checks" in html
    elif scope_kind == "unknown":
        assert "Unknown" in html
        assert "No checks" not in html
    else:
        assert "PASS" in html
        assert "Details disabled" in html


@pytest.mark.regression_capture("local-evidence-report-structure")
@pytest.mark.parametrize(
    ("status", "coverage", "exported", "reason", "expected"),
    (
        ("disabled", "not_applicable", 0, None, "Details disabled"),
        ("skipped", "not_applicable", 0, "not_failed", "Not collected"),
        ("unavailable", "unknown", None, "budget_limited", "Unavailable"),
        ("failed", "unknown", None, "publication_failed", "Publication failed"),
        ("written", "complete", 1, None, "Complete"),
        ("written", "truncated", 1, "budget_limited", "Truncated"),
        ("written", "unknown", 1, None, "Unknown"),
    ),
)
def test_report_distinguishes_evidence_and_comparison_outcomes(
    tmp_path: Path,
    status: str,
    coverage: str,
    exported: int | None,
    reason: str | None,
    expected: str,
) -> None:
    check = _planned("first")
    actual = _passed(check)
    if status not in ("disabled", "skipped"):
        actual = replace(actual, status=CheckStatus.FAIL)
    outcome = _outcome(_plan(check), _result(actual))
    outcome = replace(
        outcome,
        evidence_policy=_parse_evidence_policy(
            {
                "report": "optional",
                "failure-details": "disabled" if status == "disabled" else "optional",
            }
        ),
    )
    # Actual filesystem fixture identities, not a production writer commit.
    context = (
        _receipt_fixture(tmp_path, outcome.run_id, "default")[0] if status == "written" else None
    )
    details = {1: _ReportDetail(status, coverage, exported, reason)}
    html, parser = _render(outcome, details, context)
    assert expected in html
    assert actual.status.value.upper() in html
    assert "Detail coverage" in html
    assert "Exported records" in html
    assert "Comparison coverage" in html
    assert "run_results.json" not in html
    assert "script" not in parser.tags
    assert 'href="check-1.csv"' not in html


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_report_does_not_leak_private_values() -> None:
    check = _planned("first")
    outcome = _outcome(_plan(check), _result(_passed(check)))
    outcome = replace(outcome, evidence_policy=_parse_evidence_policy({"report": "optional"}))
    html, _ = _render(outcome, {1: _ReportDetail("disabled", "not_applicable", 0)})
    assert "private-" not in html
    assert "987654321" not in html
    assert "first" in html
    assert "Comparison facts not confirmed" in html


@pytest.mark.regression_capture("local-evidence-report-structure")
@pytest.mark.parametrize("known", (True, False))
def test_report_distinguishes_total_knowledge_and_field_omissions(
    tmp_path: Path, known: bool
) -> None:
    check = _planned("first")
    outcome = _outcome(_plan(check), _result(replace(_passed(check), status=CheckStatus.FAIL)))
    outcome = replace(
        outcome,
        evidence_policy=_parse_evidence_policy(
            {"report": "required", "failure-details": "required"}
        ),
    )
    html, _ = _render(
        outcome,
        {1: _ReportDetail("written", "complete", 1, omissions=("policy",), total_known=known)},
        _receipt_fixture(tmp_path, outcome.run_id, "default")[0],
    )
    assert "Detail coverage: Complete" in html
    assert "Field omissions: policy" in html
    expected = "Total failing units: Known" if known else "Total failing units: Unknown or omitted"
    assert expected in html
    assert "report Required" in html
    assert "failure details Required" in html


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("variant", ("list", "bool_key", "foreign", "extra", "malformed"))
def test_report_rejects_invalid_detail_mapping_without_echoing_values(variant: str) -> None:
    check = _planned("first")
    outcome = _outcome(_plan(check), _result(_passed(check)))
    outcome = replace(outcome, evidence_policy=_parse_evidence_policy({"report": "optional"}))
    scope = projection._prepare_structural_scope(outcome)
    detail = _ReportDetail("disabled", "not_applicable", 0)
    candidates = {
        "list": [detail, detail],
        "bool_key": {True: detail},
        "foreign": {2: detail},
        "extra": {1: detail, 2: detail},
        "malformed": {1: replace(detail, status="private-malformed-canary")},
    }
    with pytest.raises(ValueError) as exc:
        projection._prepare_report_view(outcome, scope, candidates[variant])
    assert "private-malformed-canary" not in str(exc.value)


def _receipt_fixture(
    tmp_path: Path, invocation_id: str, layout: str
) -> tuple[_ReportReceiptContext, Path, Path]:
    project = tmp_path / "project with spaces"
    project.mkdir()
    target = project / "target"
    report = project / "reports"
    if layout == "same":
        report = target
    elif layout == "custom":
        report = tmp_path / "private-report-ü"
    elif layout == "nested":
        report = target / "private-nested-report"

    def bundle(root: Path) -> _EvidenceBundle:
        directory = root / "evidence" / invocation_id
        directory.mkdir(parents=True, exist_ok=True)
        root_identity = _inspect_artifact_directory(root)
        parent_identity = _inspect_artifact_directory(directory.parent)
        directory_identity = _inspect_artifact_directory(directory)
        assert root_identity is not None
        assert parent_identity is not None
        assert directory_identity is not None
        return _EvidenceBundle(
            root, invocation_id, root_identity, parent_identity, directory_identity
        )

    target_bundle = bundle(target)
    report_bundle = bundle(report)
    csv = target / "evidence" / invocation_id / "check-1.csv"
    payload = b"synthetic,record\nexample,1\n"
    csv.write_bytes(payload)
    identity = _inspect_regular_artifact(csv)
    project_identity = _inspect_artifact_directory(project)
    assert identity is not None and project_identity is not None
    receipt = _CsvReceipt(target_bundle, 1, identity, len(payload), 1)
    context = _ReportReceiptContext(
        report_bundle, target_bundle, project, project_identity, (receipt,)
    )
    return context, csv, report / "evidence" / invocation_id / "report.html"


def _link_outcome() -> _InvocationOutcome:
    check = _planned("first")
    outcome = _outcome(_plan(check), _result(replace(_passed(check), status=CheckStatus.FAIL)))
    return replace(
        outcome,
        evidence_policy=_parse_evidence_policy(
            {"report": "optional", "failure-details": "optional"}
        ),
    )


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("layout", ("same", "default", "custom", "nested"))
def test_report_renders_only_safe_verified_links(tmp_path: Path, layout: str) -> None:
    outcome = _link_outcome()
    context, csv, report = _receipt_fixture(tmp_path, outcome.run_id, layout)
    view = projection._prepare_report_view(
        outcome,
        projection._prepare_structural_scope(outcome),
        {1: _ReportDetail("written", "complete", 1)},
        receipt_context=context,
    )
    html = b"".join(_report_fragments(view)).decode("utf-8")
    parser = _ReportParser()
    parser.feed(html)
    external = [href for href in parser.hrefs if not href.startswith("#")]
    if layout in ("same", "default"):
        expected = (
            "check-1.csv"
            if layout == "same"
            else f"../../../target/evidence/{outcome.run_id}/check-1.csv"
        )
        assert external and set(external) == {expected}
        assert all(urljoin(report.as_uri(), href) == csv.as_uri() for href in external)
    else:
        assert external == []
        assert f"target: evidence/{outcome.run_id}/check-1.csv" in html
        assert "configured target root" in html
    assert str(tmp_path) not in html
    assert "private-report" not in html
    assert "private-nested" not in html
    assert "synthetic,record" not in html
    assert "run_results.json" not in html


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "fault",
    (
        "missing_receipt",
        "duplicate_receipt",
        "foreign",
        "bad_ordinal",
        "bad_version",
        "bad_count",
        "missing_file",
        "replaced_file",
        "changed_size",
        "redirect",
        "hardlink",
        "case_collision",
        "report_replaced",
    ),
)
def test_report_rejects_unverified_receipts(tmp_path: Path, fault: str) -> None:
    outcome = _link_outcome()
    context, csv, report = _receipt_fixture(tmp_path, outcome.run_id, "default")
    receipt = context.csv_receipts[0]
    if fault == "missing_receipt":
        context = replace(context, csv_receipts=())
    elif fault == "duplicate_receipt":
        context = replace(context, csv_receipts=(receipt, receipt))
    elif fault == "foreign":
        context = replace(
            context,
            csv_receipts=(
                replace(receipt, bundle=replace(receipt.bundle, invocation_id="run-" + "f" * 32)),
            ),
        )
    elif fault == "bad_ordinal":
        context = replace(context, csv_receipts=(replace(receipt, check_ref=True),))
    elif fault == "bad_version":
        context = replace(context, csv_receipts=(replace(receipt, artifact_version=2),))
    elif fault == "bad_count":
        context = replace(context, csv_receipts=(replace(receipt, exported_records=2),))
    elif fault == "missing_file":
        csv.unlink()
    elif fault == "replaced_file":
        old = csv.with_name("previous.csv")
        csv.rename(old)
        csv.write_bytes(old.read_bytes())
    elif fault == "changed_size":
        csv.write_bytes(csv.read_bytes() + b"extra")
    elif fault == "redirect":
        old = csv.with_name("previous.csv")
        csv.rename(old)
        try:
            csv.symlink_to(old)
        except OSError:
            pytest.skip("Symlink creation unavailable on this platform")
    elif fault == "hardlink":
        try:
            csv.with_name("duplicate.csv").hardlink_to(csv)
        except OSError:
            pytest.skip("Hardlink creation unavailable on this platform")
    elif fault == "case_collision":
        alias = csv.with_name(csv.name.upper())
        if alias.exists():
            pytest.skip("Case-insensitive filesystem")
        alias.write_bytes(csv.read_bytes())
    else:
        report.parent.rename(report.parent.with_name("previous"))
        report.parent.mkdir()
    with pytest.raises((ValueError, OSError)) as exc:
        projection._prepare_report_view(
            outcome,
            projection._prepare_structural_scope(outcome),
            {1: _ReportDetail("written", "complete", 1)},
            receipt_context=context,
        )
    assert str(tmp_path) not in str(exc.value)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_report_written_requires_receipt() -> None:
    outcome = _link_outcome()
    with pytest.raises((ValueError, OSError)):
        projection._prepare_report_view(
            outcome,
            projection._prepare_structural_scope(outcome),
            {1: _ReportDetail("written", "complete", 1)},
        )


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_report_receipt_verification_scans_bundle_in_batches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checks = tuple(_planned(f"check_{ref}") for ref in range(1, 17))
    outcome = _outcome(
        _plan(*checks),
        _result(*(replace(_passed(check), status=CheckStatus.FAIL) for check in checks)),
    )
    outcome = replace(
        outcome,
        evidence_policy=_parse_evidence_policy(
            {"report": "optional", "failure-details": "optional"}
        ),
    )
    context, csv, _ = _receipt_fixture(tmp_path, outcome.run_id, "default")
    first = context.csv_receipts[0]
    receipts = [first]
    payload = csv.read_bytes()
    for ref in range(2, 17):
        leaf = csv.with_name(f"check-{ref}.csv")
        leaf.write_bytes(payload)
        identity = _inspect_regular_artifact(leaf)
        assert identity is not None
        receipts.append(replace(first, check_ref=ref, identity=identity))
    context = replace(context, csv_receipts=tuple(receipts))
    original = Path.iterdir
    scans: list[Path] = []

    def observe(path: Path) -> Iterator[Path]:
        if path == csv.parent:
            scans.append(path)
        return original(path)

    monkeypatch.setattr(Path, "iterdir", observe)
    view = projection._prepare_report_view(
        outcome,
        projection._prepare_structural_scope(outcome),
        {ref: _ReportDetail("written", "complete", 1) for ref in range(1, 17)},
        receipt_context=context,
    )
    assert tuple(ref for ref, _ in view.references) == tuple(range(1, 17))
    assert len(scans) <= 2


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "references",
    (
        ((True, "default_siblings"),),
        ((1, "https://private-url-canary.invalid"),),
        ((1, '../private-path-canary?x="'),),
        ((1, "default_siblings"), (1, "same_bundle")),
        ((2, "same_bundle"),),
    ),
)
def test_report_rejects_malformed_reference_categories(
    tmp_path: Path, references: tuple[tuple[int, str], ...]
) -> None:
    outcome = _link_outcome()
    context, _, _ = _receipt_fixture(tmp_path, outcome.run_id, "default")
    view = projection._prepare_report_view(
        outcome,
        projection._prepare_structural_scope(outcome),
        {1: _ReportDetail("written", "complete", 1)},
        receipt_context=context,
    )
    with pytest.raises(ValueError) as exc:
        b"".join(_report_fragments(replace(view, references=references)))
    assert "private-" not in str(exc.value)


def _large_report_view(count: int) -> _ReportView:
    checks = tuple(
        _planned(f"check_{ref}_" + "long_identifier_" * 40) for ref in range(1, count + 1)
    )
    # Use actual canonical planned check IDs, not a fabricated string grammar.
    checks = tuple(
        replace(check, prerequisites=tuple(item.check_id for item in checks[max(0, i - 3) : i]))
        for i, check in enumerate(checks)
    )
    outcome = _outcome(
        _plan(*checks),
        _result(*(replace(_passed(check), status=CheckStatus.FAIL) for check in checks)),
    )
    outcome = replace(outcome, evidence_policy=_parse_evidence_policy({"report": "optional"}))
    return projection._prepare_report_view(
        outcome,
        projection._prepare_structural_scope(outcome),
        {ref: _ReportDetail("disabled", "not_applicable", 0) for ref in range(1, count + 1)},
    )


@pytest.mark.regression_capture("local-evidence-report-structure")
def test_report_matches_approved_structure() -> None:
    view = _large_report_view(64)
    html = b"".join(_report_fragments(view)).decode("utf-8")
    parser = _ReportParser()
    parser.feed(html)
    assert parser.sections == ["overview", "attention", "checks", "evidence", "scope"]
    assert len(parser.ids) == len(set(parser.ids))
    assert parser.tags.count("details") == 64
    assert parser.tags.count("summary") == 64
    assert parser.tags.count("tr") == 130
    assert all(href[1:] in parser.ids for href in parser.hrefs if href.startswith("#"))
    assert all(href.startswith("#") for href in parser.hrefs)
    assert "Check 63</a>" in html
    assert view.contracts[0].checks[-1].check_id in html


@pytest.mark.regression_capture("local-evidence-report-structure")
def test_report_is_offline_and_uses_only_projection() -> None:
    view = _large_report_view(1)
    contract = view.contracts[0]
    check = contract.checks[0]
    # Test the pure renderer's escape slots independently of canonical projection.
    canary = '<script src="https://private.invalid">x</script>&\'é'
    view = replace(
        view,
        contracts=(replace(contract, checks=(replace(check, name=canary),)),),
    )
    html = b"".join(_report_fragments(view)).decode("utf-8")
    parser = _ReportParser()
    parser.feed(html)
    assert canary in parser.text
    assert "<script" not in html
    assert not {"script", "iframe", "object", "embed", "img", "link"} & set(parser.tags)
    assert not any(key.startswith("on") or key == "src" for key, _ in parser.attributes)
    assert all(href.startswith("#") for href in parser.hrefs)
    assert "@import" not in html
    assert "url(" not in html


@pytest.mark.regression_capture("local-evidence-report-structure")
@pytest.mark.parametrize("count", (1, 64, 256))
def test_report_fragment_byte_bound(count: int, monkeypatch: pytest.MonkeyPatch) -> None:
    view = _large_report_view(count)
    allowance = report_module._report_byte_allowance(view)
    assert type(allowance) is int and allowance > 0
    fragments = tuple(_report_fragments(view))
    assert 0 < sum(map(len, fragments)) <= allowance
    assert max(map(len, fragments)) < allowance
    assert b"".join(fragments) == b"".join(_report_fragments(view))
    original = report_module._html_fragments

    def oversize(candidate: _ReportView) -> Iterator[str]:
        yield from original(candidate)
        yield "x" * (allowance + 1)

    monkeypatch.setattr(report_module, "_html_fragments", oversize)
    with pytest.raises(ValueError, match="report"):
        b"".join(_report_fragments(view))


@pytest.mark.regression_capture("local-evidence-report-structure")
@pytest.mark.parametrize(
    "fault", ("duplicate_check", "duplicate_attention", "foreign_edge", "bad_utf8")
)
def test_report_rejects_malformed_structure(fault: str) -> None:
    view = _large_report_view(2)
    contract = view.contracts[0]
    check = contract.checks[0]
    if fault == "duplicate_check":
        view = replace(view, contracts=(replace(contract, checks=(check, check)),))
    elif fault == "duplicate_attention":
        view = replace(view, attention_refs=(1, 1, 2))
    elif fault == "foreign_edge":
        view = replace(
            view,
            contracts=(
                replace(
                    contract, checks=(replace(check, prerequisites=(999,)), contract.checks[1])
                ),
            ),
        )
    else:
        view = replace(view, project_name="private-canary-\ud800")
    with pytest.raises(ValueError) as exc:
        b"".join(_report_fragments(view))
    assert "private-canary" not in str(exc.value)


@pytest.mark.regression_capture("local-evidence-report-structure")
@pytest.mark.parametrize("fault", ("missing_fragment", "single_fragment_overrun"))
def test_report_rejects_fragment_faults_within_total_allowance(
    fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    view = _large_report_view(64)
    if fault == "missing_fragment":
        original = report_module._html_fragments

        def missing(candidate: _ReportView) -> Iterator[str]:
            yield from (fragment for i, fragment in enumerate(original(candidate)) if i != 1)

        monkeypatch.setattr(report_module, "_html_fragments", missing)
    else:
        render = report_module._Fragment.render
        changed = False

        def overrun(fragment: report_module._Fragment) -> str:
            nonlocal changed
            if not changed:
                changed = True
                return "x" * (fragment.allowance() + 1)
            return render(fragment)

        monkeypatch.setattr(report_module._Fragment, "render", overrun)
    with pytest.raises(ValueError, match="report"):
        b"".join(_report_fragments(view))


@pytest.mark.regression_capture("local-evidence-report-structure")
@pytest.mark.parametrize("fault", ("diagnostics", "summary", "policy", "project"))
def test_report_rejects_malformed_view_fields(fault: str) -> None:
    view = _large_report_view(2)
    if fault == "diagnostics":
        candidate = replace(view, diagnostics="private-canary")
    elif fault == "summary":
        assert view.summary is not None
        candidate = replace(view, summary=(*view.summary, ("pass", 1)))
    elif fault == "policy":
        candidate = replace(view, report_policy="private-canary")
    else:
        candidate = replace(view, project_name=False)
    with pytest.raises(ValueError) as exc:
        b"".join(_report_fragments(candidate))
    assert "private-canary" not in str(exc.value)


@pytest.mark.regression_capture("local-evidence-report-structure")
def test_report_has_accessible_semantic_structure() -> None:
    view = _large_report_view(3)
    html = b"".join(_report_fragments(view)).decode("utf-8")
    parser = _ReportParser()
    parser.feed(html)
    assert parser.tags.count("main") == 1
    assert parser.tags.count("header") == 1
    assert parser.tags.count("nav") == 1
    assert parser.tags.count("footer") == 1
    assert parser.tags.count("h1") == 1
    assert parser.tags.count("h2") == 5
    assert parser.tags.count("summary") == parser.tags.count("details") == 3
    assert all(
        key != "aria-labelledby" or value in parser.ids
        for key, value in parser.attributes
    )
    assert sum(pair == ("scope", "col") for pair in parser.attributes) == parser.tags.count("th")
    assert ('aria-label', 'Report sections') in parser.attributes
    assert 'href="#overview"' in html
    assert "FAIL" in html
