"""Generated local report semantics; fixtures are synthetic, not publication receipts."""

from dataclasses import replace
from html.parser import HTMLParser

import pytest

from recon_core.check_engine.models import CheckStatus
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.evidence._html_report import _ReportDetail, _report_fragments
from recon_core.services._run_lifecycle import _InvocationOutcome
from recon_core.services import _run_result_projection as projection
from tests.services.test_run_result_projection import (
    _outcome,
    _passed,
    _plan,
    _planned,
    _result,
)


class _ReportParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: list[str] = []
        self.ids: list[str] = []
        self.tags: list[str] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        values = dict(attrs)
        identifier = values.get("id")
        if identifier is not None:
            self.ids.append(identifier)
            if tag == "section":
                self.sections.append(identifier)

    def handle_data(self, data: str) -> None:
        self.text.append(data)


def _render(
    outcome: _InvocationOutcome, details: dict[int, _ReportDetail]
) -> tuple[str, _ReportParser]:
    scope = projection._prepare_structural_scope(outcome)
    view = projection._prepare_report_view(outcome, scope, details)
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
    details = {1: _ReportDetail("disabled", "not_applicable", 0)} if scope_kind == "complete" else {}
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
    # Synthetic projected evidence facts only. Actual receipt validation belongs to B09/B3.
    details = {1: _ReportDetail(status, coverage, exported, reason)}
    html, parser = _render(outcome, details)
    assert expected in html
    assert actual.status.value.upper() in html
    assert "Detail coverage" in html
    assert "Exported records" in html
    assert "Comparison coverage" in html
    assert "run_results.json" not in html
    assert "script" not in parser.tags
    assert "href=\"check-1.csv\"" not in html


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
