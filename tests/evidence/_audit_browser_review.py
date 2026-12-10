"""Temporary actual browser review fixture. Never a runtime dependency."""
import hashlib
import json
import os
import tempfile
from dataclasses import replace
from pathlib import Path

from playwright.sync_api import sync_playwright

from recon_core.artifacts._evidence_publication import (
    _CsvReceipt, _EvidenceBundle, _ReportReceiptContext,
)
from recon_core.artifacts._paths import _inspect_artifact_directory, _inspect_regular_artifact
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.evidence._failure_csv import _failure_csv_chunks, _prepare_failure_csv_batch
from recon_core.evidence._html_report import _report_fragments, _ReportDetail
from recon_core.services import RunService
from recon_core.services._run_result_projection import _prepare_report_view, _prepare_structural_scope
from tests.evidence.test_html_report import _large_report_view
from tests.services.test_evidence_acquisition import _aggregate
from tests.services.test_run_result_projection import _outcome
from tests.services._run_service_fixtures import (
    _all_key_safety_checks, _compiled_check_payload, _duckdb_module,
    _write_duckdb_key_safety_tables, row_count_plan, write_duckdb_key_safety_run_inputs,
)

output = Path("visual-review").absolute()
output.mkdir(exist_ok=True)
project = output / "synthetic-example"
project.mkdir()
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    database = work / "warehouse.duckdb"
    columns = ("customer_id integer", "month varchar", "revenue bigint")
    _write_duckdb_key_safety_tables(
        _duckdb_module(), database,
        source_rows=((1, "Jan", 20), (1, "Jan", 10), (2, "Feb", 20), (3, "Mar", 50)),
        target_rows=((1, "Jan", 30), (2, "Feb", 21), (3, "Mar", 48), (4, "Apr", 1)),
        source_column_definitions=columns, target_column_definitions=columns,
    )
    checks = [_compiled_check_payload(operations=row_count_plan()),
              *_all_key_safety_checks(keys=("customer_id", "month")),
              _aggregate(grouped=False), _aggregate(grouped=True)]
    for check in checks:
        if check["type"] in ("missing_keys", "extra_keys"):
            check["prerequisites"] = [checks[3]["id"]]
    write_duckdb_key_safety_run_inputs(work, database, checks=checks)
    config = work / "recon_project.yml"
    config.write_text(config.read_text(encoding="utf-8") +
        "evidence: {report: optional, failure-details: optional, limits: {rows-per-check: 1}}\n",
        encoding="utf-8")
    outcome = RunService(start_path=work)._execute_invocation(publication_required=True)
    scope = _prepare_structural_scope(outcome)
    print("Representative scope:", scope["summary"], flush=True)
    assert scope["summary"] == {"pass": 5, "fail": 2, "warn": 0, "error": 0,
                               "skipped": 0, "blocked": 2, "not_executable": 0}
    assert outcome.evidence is not None
    sealed = outcome.evidence
    def bundle(root):
        directory = root / "evidence" / outcome.run_id
        directory.mkdir(parents=True)
        return _EvidenceBundle(root, outcome.run_id, _inspect_artifact_directory(root),
            _inspect_artifact_directory(directory.parent), _inspect_artifact_directory(directory))
    target = bundle(project / "target")
    reports = bundle(project / "reports")
    receipts = []
    details = {}
    for record in _prepare_failure_csv_batch(sealed):
        path = target.directory / f"check-{record.check_ref}.csv"
        with path.open("xb") as stream:
            for chunk in _failure_csv_chunks(sealed, record):
                stream.write(chunk)
        assert path.stat().st_size == record.encoded_bytes
        receipts.append(_CsvReceipt(target, record.check_ref, _inspect_regular_artifact(path),
            record.encoded_bytes, len(record.detail.units)))
        details[record.check_ref] = _ReportDetail(
            "written", record.detail.coverage.value, len(record.detail.units),
            "budget_limited" if record.reason is not None else None,
            total_known=type(record.detail.total_units) is int,
        )
    assert [r.check_ref for r in receipts] == [4, 9]
    for contract in scope["contract_results"]:
        for check in contract["check_results"]:
            ref = check["check_ref"]
            if ref not in details:
                assert check["status"] != "fail"
                details[ref] = _ReportDetail("skipped", "not_applicable", 0,
                    "not_failed" if check["executed"] else "not_executed")
    context = _ReportReceiptContext(reports, target, project,
        _inspect_artifact_directory(project), tuple(receipts))
    view = _prepare_report_view(outcome, scope, details, receipt_context=context)
    report = reports.directory / "report.html"
    report.write_bytes(b"".join(_report_fragments(view)))
    assert "qa.source_customers" not in report.read_text()
    assert str(work) not in report.read_text()
    assert "customer_id" not in report.read_text()

for name, empty in (("empty", True), ("error", False)):
    o = replace(_outcome(None, None, known_empty=empty),
                evidence_policy=_parse_evidence_policy({"report": "optional"}))
    v = _prepare_report_view(o, _prepare_structural_scope(o), {})
    (output / f"{name}.html").write_bytes(b"".join(_report_fragments(v)))
(output / "long.html").write_bytes(b"".join(_report_fragments(_large_report_view(8))))
manifest = {
    "revision": os.environ["GITHUB_SHA"], "report": str(report.relative_to(output)),
    "html_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
    "summary": scope["summary"], "screenshots": [], "checks": {},
    "fixture": "Native synthetic DuckDB comparisons; actual canonical CSV fixture bytes, not production writer receipts",
}
failures = []
with sync_playwright() as p:
    browser = p.chromium.launch()
    manifest["browser"] = browser.version
    for width, height, label in ((1280, 960, "desktop"), (390, 844, "mobile")):
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        remote = []
        page.on("request", lambda request: remote.append(request.url) if request.url.startswith(("http:", "https:")) else None)
        page.goto(report.as_uri())
        page.screenshot(path=output / f"{label}-overview.png")
        for anchor, name in (("#attention", "attention"), ("#check-4", "details"),
                             ("#evidence", "evidence")):
            page.locator(anchor).evaluate("(el) => el.scrollIntoView({block:'start'})")
            page.screenshot(path=output / f"{label}-{name}.png")
        page.locator("#checks").evaluate("(el) => el.scrollIntoView({block:'start'})")
        page.screenshot(path=output / f"{label}-all-checks.png")
        if label == "mobile":
            page.locator("#attention").evaluate("(el) => el.scrollIntoView({block:'start'})")
            table = page.locator("#attention .tablewrap")
            table.focus()
            assert table.evaluate("(el) => getComputedStyle(el).outlineStyle") == "solid"
            table.evaluate("(el) => el.scrollLeft = el.scrollWidth")
            page.screenshot(path=output / "mobile-attention-evidence-columns.png")
            table.evaluate("(el) => el.scrollLeft = 0")
        page.locator("#check-4 summary").focus()
        page.keyboard.press("Enter")
        assert not page.locator("#check-4").evaluate("(el) => el.open")
        page.keyboard.press("Enter")
        assert page.locator("#check-4").evaluate("(el) => el.open")
        page.locator("#check-4 summary").focus()
        focus = page.locator("#check-4 summary").evaluate("(el) => getComputedStyle(el).outlineStyle")
        hrefs = page.locator("a").evaluate_all("(els) => els.map(el => el.getAttribute('href'))")
        assert all(h.startswith("#") or h.startswith("../../../target/evidence/") for h in hrefs)
        for href in set(h for h in hrefs if not h.startswith("#")):
            assert (report.parent / href).resolve().is_file()
        overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
        contrast = page.evaluate("""() => {
            const luminance = color => {
                const rgb = color.match(/[0-9.]+/g).slice(0, 3).map(Number).map(x => {
                    const v = x / 255;
                    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
                });
                return rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722;
            };
            const selectors = ['#overview .status', '#attention a', '#attention th',
                               '#attention .status', '#overview .notice', '#overview dd'];
            return Object.fromEntries(selectors.map(selector => {
                const el = document.querySelector(selector);
                const fg = luminance(getComputedStyle(el).color);
                let parent = el;
                while (parent && getComputedStyle(parent).backgroundColor === 'rgba(0, 0, 0, 0)')
                    parent = parent.parentElement;
                const bg = luminance(getComputedStyle(parent).backgroundColor);
                return [selector, (Math.max(fg,bg) + 0.05) / (Math.min(fg,bg) + 0.05)];
            }));
        }""")
        assert min(contrast.values()) >= 4.5
        manifest["checks"][label] = {"viewport": [width, height], "focus": focus,
            "contrast": contrast,
            "page_overflow": overflow, "external_requests": remote, "native_details": True,
            "csv_links": sorted(set(h for h in hrefs if not h.startswith("#")))}
        if overflow or remote or focus == "none":
            failures.append(label + " main report layout/focus/network")
        for variant in ("empty", "error", "long"):
            page.goto((output / f"{variant}.html").as_uri())
            page.screenshot(path=output / f"{label}-{variant}.png")
            overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
            manifest["checks"][label + "-" + variant] = {"page_overflow": overflow}
            if overflow:
                failures.append(label + "-" + variant + " overflow")
        page.close()
    page = browser.new_page(viewport={"width": 1280, "height": 960})
    page.goto(report.as_uri())
    page.emulate_media(media="print")
    page.screenshot(path=output / "print-preview.png", full_page=True)
    browser.close()
manifest["screenshots"] = sorted(path.name for path in output.glob("*.png"))
manifest["failures"] = failures
(output / "manifest.json").write_text(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2), flush=True)
assert not failures, failures
