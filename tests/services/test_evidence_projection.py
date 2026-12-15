"""Test-first v2 candidate schema and sealed primary truth; no live publication."""

import json
import os
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from recon_core.artifacts._evidence_publication import (
    _CsvReceipt,
    _EvidenceBundle,
    _preflight_evidence_roots,
    _ReportReceipt,
)
from recon_core.artifacts._paths import (
    _inspect_artifact_directory,
    _inspect_regular_artifact,
    _observe_artifact_root,
)
from recon_core.artifacts.run_result_writer import _ResultDestination
from recon_core.check_engine.models import CheckReason, CheckResult, CheckStatus
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._failure_csv import _failure_csv_chunks
from recon_core.evidence._html_report import _ReportDetail
from recon_core.evidence._models import _EvidenceCoverage, _FailureDetail, _KeyUnit, _SummaryUnit
from recon_core.evidence._retention import (
    _retain_check_detail,
    _RetainedCheckEvidence,
    _RetentionReason,
    _SealedEvidence,
)
from recon_core.services import _run_publication as publication
from recon_core.services import _run_result_projection as projection
from recon_core.services.results import ExitCategory, ServiceResult
from tests.services.test_run_result_projection import (
    _outcome,
    _passed,
    _plan,
    _planned,
    _result,
)

_TIMESTAMP = "2026-11-28T00:00:00Z"
_TOP_KEYS = {
    "artifact_type",
    "artifact_version",
    "recon_version",
    "generated_at",
    "invocation_id",
    "invocation",
    "project_name",
    "scope",
    "reconciliation_status",
    "summary",
    "contract_results",
    "diagnostics",
    "execution",
    "publication",
    "artifact_refs",
    "sink_refs",
    "evidence",
    "command",
}
_COUNTS = {"disabled": 0, "skipped": 0, "unavailable": 0, "written": 0, "failed": 0}


def _fixture(scope_kind, tmp_path):
    check = _planned("first")
    if scope_kind == "complete":
        outcome = _outcome(_plan(check), _result(_passed(check)), category=ExitCategory.SUCCESS)
        details = {1: _ReportDetail("disabled", "not_applicable", 0)}
    else:
        outcome = _outcome(None, None, known_empty=scope_kind == "empty")
        details = {}
    target = tmp_path / "target"
    target.mkdir()
    identity = _inspect_artifact_directory(target)
    assert identity is not None
    return replace(
        outcome,
        evidence_policy=_parse_evidence_policy(),
        result_destination=_ResultDestination(target, identity),
    ), details


def _candidate(outcome, details):
    # B12 starts with the disabled evidence case. Until the finalizer is
    # integrated, the existing v1 live path must remain unchanged.
    prepare = getattr(projection, "_prepare_v2_run_envelope", None)
    assert callable(prepare), "The approved v2 candidate projection is not implemented."
    return prepare(outcome, generated_at=_TIMESTAMP, details=details, report_status="disabled")


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("scope_kind", ("complete", "empty", "unknown"))
def test_v2_closed_schema_and_owner_truth(scope_kind, tmp_path):
    outcome, details = _fixture(scope_kind, tmp_path)
    v1 = projection._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    candidate = _candidate(outcome, details)
    assert set(candidate) == _TOP_KEYS
    assert type(candidate["artifact_version"]) is int
    assert candidate["artifact_version"] == 2
    assert candidate["artifact_refs"] == [
        {
            "artifact_type": "run_results",
            "artifact_version": 2,
            "root": "target",
            "path": "run_results.json",
            "invocation_id": outcome.run_id,
            "check_ref": None,
        }
    ]
    assert candidate["publication"] == v1["publication"]
    assert candidate["command"] == {
        "exit_category": v1["invocation"]["exit_category"],
        "exit_code": v1["invocation"]["exit_code"],
        "diagnostics": [],
    }
    assert candidate["evidence"] == {
        "report_policy": "disabled",
        "failure_details_policy": "disabled",
        "report_status": "disabled",
        "report_ref": None,
        "detail_status_counts": (
            None
            if scope_kind == "unknown"
            else {**_COUNTS, "disabled": int(scope_kind == "complete")}
        ),
        "data_classes": [],
        "limits": None,
    }
    primary = deepcopy(candidate)
    del primary["evidence"], primary["command"]
    primary["artifact_version"] = 1
    primary["artifact_refs"] = v1["artifact_refs"]
    for contract in primary["contract_results"] or ():
        for check in contract["check_results"]:
            assert check["artifact_refs"] == []
            assert check.pop("evidence") == {
                "status": "disabled",
                "coverage": "not_applicable",
                "exported_records": 0,
                "omissions": [],
                "reason_code": None,
                "artifact_ref": None,
            }
    assert primary == v1
    assert "private-" not in json.dumps(candidate, allow_nan=False)
    assert v1["artifact_version"] == 1


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    "variant",
    (
        "version_bool",
        "version_float",
        "extra_key",
        "missing_key",
        "false_count",
        "wrong_primary",
        "foreign_ref",
        "duplicate_ref",
        "wrong_command",
        "unknown_count",
        "nested_extra",
        "nested_nan",
        "nested_false_ordinal",
        "nested_unverified_ref",
        "nested_wrong_count",
        "missing_ref",
    ),
)
def test_v2_rejects_mutated_candidate(variant, tmp_path):
    outcome, details = _fixture("unknown" if variant == "unknown_count" else "complete", tmp_path)
    candidate = _candidate(outcome, details)
    if variant == "version_bool":
        candidate["artifact_version"] = True
    elif variant == "version_float":
        candidate["artifact_version"] = 2.0
    elif variant == "extra_key":
        candidate["evidence"]["private-extra"] = "private-value"
    elif variant == "missing_key":
        del candidate["command"]["diagnostics"]
    elif variant == "false_count":
        candidate["evidence"]["detail_status_counts"]["disabled"] = True
    elif variant == "wrong_primary":
        candidate["invocation"]["exit_code"] = 3
    elif variant == "foreign_ref":
        candidate["artifact_refs"][0]["invocation_id"] = "run-" + "f" * 32
    elif variant == "duplicate_ref":
        candidate["artifact_refs"].append(candidate["artifact_refs"][0])
    elif variant == "wrong_command":
        candidate["command"]["exit_code"] = 3
    elif variant == "unknown_count":
        candidate["evidence"]["detail_status_counts"] = dict(_COUNTS)
    elif variant == "missing_ref":
        candidate["artifact_refs"] = []
    else:
        check = candidate["contract_results"][0]["check_results"][0]
        if variant == "nested_extra":
            check["evidence"]["private-extra"] = "private-value"
        elif variant == "nested_nan":
            check["evidence"]["exported_records"] = float("nan")
        elif variant == "nested_false_ordinal":
            check["check_ref"] = True
        elif variant == "nested_unverified_ref":
            check["artifact_refs"] = candidate["artifact_refs"]
        else:
            check["evidence"]["exported_records"] = 1
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection._validate_v2_run_envelope(
            candidate, outcome=outcome, details=details, report_status="disabled"
        )


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    "variant",
    (
        "terminal_only",
        "missing_policy",
        "missing_detail",
        "foreign_detail",
        "boolean_ordinal",
        "boolean_count",
        "unverified_written",
        "report_written",
    ),
)
def test_v2_rejects_unowned_or_invalid_disabled_facts(variant, tmp_path):
    outcome, details = _fixture("complete", tmp_path)
    report_status = "disabled"
    if variant == "terminal_only":
        outcome = replace(
            outcome, evidence_policy=_parse_evidence_policy({"mode": "terminal_only"})
        )
    elif variant == "missing_policy":
        outcome = replace(outcome, evidence_policy=None)
    elif variant == "missing_detail":
        details = {}
    elif variant == "foreign_detail":
        details[2] = details[1]
    elif variant == "boolean_ordinal":
        details = {True: details[1]}
    elif variant == "boolean_count":
        details = {1: _ReportDetail("disabled", "not_applicable", False)}
    elif variant == "unverified_written":
        details = {1: _ReportDetail("written", "complete", 1)}
    else:
        report_status = "written"
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection._prepare_v2_run_envelope(
            outcome, generated_at=_TIMESTAMP, details=details, report_status=report_status
        )


def _bundle(root: Path, invocation_id: str) -> _EvidenceBundle:
    directory = root / "evidence" / invocation_id
    directory.mkdir(parents=True, exist_ok=True)
    root_identity = _inspect_artifact_directory(root)
    parent_identity = _inspect_artifact_directory(directory.parent)
    directory_identity = _inspect_artifact_directory(directory)
    assert root_identity is not None and parent_identity is not None
    assert directory_identity is not None
    return _EvidenceBundle(root, invocation_id, root_identity, parent_identity, directory_identity)


def _written_fixture(
    tmp_path: Path,
    mode: str = "both",
    *,
    omitted: bool = False,
    key_coverage: _EvidenceCoverage | None = None,
):
    # Synthetic owner receipts over actual filesystem entries, not a
    # production publication claim. The CSV uses the canonical encoder.
    first = _planned("first")
    if key_coverage is not None:
        first = replace(first, check_type="missing_keys")
    checks = (first, _planned("second"))
    actual = tuple(replace(_passed(check), status=CheckStatus.FAIL) for check in checks)
    if key_coverage is not None:
        actual = (
            replace(
                actual[0], failure_count=1 if key_coverage is _EvidenceCoverage.COMPLETE else 2
            ),
            actual[1],
        )
    outcome = _outcome(_plan(*checks), _result(*actual), category=ExitCategory.CHECK_FAILURE)
    policy = _parse_evidence_policy(
        {
            "report": "disabled" if mode == "csv" else "optional",
            "failure-details": "disabled" if mode == "report" else "required",
            "data-classes": ["keys", "counts", "differences"]
            if key_coverage is not None
            else ["counts", "differences"],
            "limits": {"rows-per-check": 2},
        }
    )
    target = _bundle(tmp_path / "private-target", outcome.run_id)
    report = _bundle(tmp_path / "private-reports", outcome.run_id)
    records = ()
    receipts = ()
    details = {ref: _ReportDetail("disabled", "not_applicable", 0) for ref in (1, 2)}
    if mode != "report":
        records = tuple(
            _retain_check_detail(
                invocation_id=outcome.run_id,
                check_ref=ref,
                check_type=(
                    "missing_keys" if ref == 1 and key_coverage is not None else "row_count_diff"
                ),
                key_count=1 if ref == 1 and key_coverage is not None else 0,
                detail=(
                    _FailureDetail(
                        1 if key_coverage is _EvidenceCoverage.COMPLETE else 2,
                        (_KeyUnit((8,)),),
                        key_coverage,
                    )
                    if ref == 1 and key_coverage is not None
                    else _FailureDetail(
                        1,
                        (_SummaryUnit(_OmittedValue.WIDTH if omitted else 8, 7, 1),),
                        _EvidenceCoverage.COMPLETE,
                    )
                ),
                policy=policy,
                rows=2,
                available_bytes=policy.limits.bytes_per_check,
            )
            for ref in (1, 2)
        )
        sealed = _SealedEvidence(outcome.run_id, policy, records)
        collected = []
        for record in records:
            path = target.directory / f"check-{record.check_ref}.csv"
            path.write_bytes(b"".join(_failure_csv_chunks(sealed, record)))
            identity = _inspect_regular_artifact(path)
            assert identity is not None
            collected.append(
                _CsvReceipt(target, record.check_ref, identity, record.encoded_bytes, 1)
            )
        receipts = tuple(collected)
        details = {
            ref: _ReportDetail(
                "written",
                key_coverage.value if ref == 1 and key_coverage is not None else "complete",
                1,
                omissions=("width",) if omitted else (),
            )
            for ref in (1, 2)
        }
    outcome = replace(
        outcome,
        evidence_policy=policy,
        evidence=_SealedEvidence(outcome.run_id, policy, records),
        result_destination=_ResultDestination(target.root, target.root_identity),
        configured_report_root=report.root if mode != "csv" else None,
        evidence_roots=_preflight_evidence_roots(
            target.root, report.root if mode != "csv" else None
        ),
    )
    report_receipt = None
    if mode != "csv":
        path = report.directory / "report.html"
        payload = b"<!doctype html><title>Synthetic report receipt</title>"
        path.write_bytes(payload)
        identity = _inspect_regular_artifact(path)
        assert identity is not None
        report_receipt = _ReportReceipt(report, identity, len(payload))
    return outcome, details, receipts, report_receipt


def _written_candidate(outcome, details, receipts, report_receipt):
    return projection._prepare_v2_run_envelope(
        outcome,
        generated_at=_TIMESTAMP,
        details=details,
        report_status="written" if report_receipt is not None else "disabled",
        csv_receipts=receipts,
        report_receipt=report_receipt,
    )


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("mode", ("both", "csv", "report"))
def test_v2_written_references_and_enabled_policy(tmp_path: Path, mode: str) -> None:
    outcome, details, receipts, report_receipt = _written_fixture(tmp_path, mode)
    candidate = _written_candidate(outcome, details, receipts, report_receipt)
    invocation = outcome.run_id
    report_ref = {
        "artifact_type": "html_report",
        "artifact_version": 1,
        "root": "report",
        "path": f"evidence/{invocation}/report.html",
        "invocation_id": invocation,
        "check_ref": None,
    }
    csv_refs = (
        [
            {
                "artifact_type": "failure_details",
                "artifact_version": 1,
                "root": "target",
                "path": f"evidence/{invocation}/check-{ref}.csv",
                "invocation_id": invocation,
                "check_ref": ref,
            }
            for ref in (1, 2)
        ]
        if mode != "report"
        else []
    )
    assert candidate["artifact_refs"][1:] == (([report_ref] if mode != "csv" else []) + csv_refs)
    evidence = candidate["evidence"]
    assert evidence["report_ref"] == (report_ref if mode != "csv" else None)
    assert evidence["report_policy"] == ("disabled" if mode == "csv" else "optional")
    assert evidence["failure_details_policy"] == ("disabled" if mode == "report" else "required")
    assert evidence["data_classes"] == ([] if mode == "report" else ["counts", "differences"])
    assert evidence["limits"] == (
        None
        if mode == "report"
        else {
            "rows_per_check": 2,
            "rows_per_run": 1000,
            "bytes_per_check": 1048576,
            "bytes_per_run": 8388608,
            "value_bytes": 4096,
        }
    )
    assert evidence["detail_status_counts"] == {
        **_COUNTS,
        ("disabled" if mode == "report" else "written"): 2,
    }
    for index, check in enumerate(candidate["contract_results"][0]["check_results"]):
        assert check["status"] == "fail"
        assert check["artifact_refs"] == (csv_refs[index : index + 1])
        assert check["evidence"]["artifact_ref"] == (csv_refs[index] if csv_refs else None)
    assert candidate["command"] == {
        "exit_category": "check_failure",
        "exit_code": 1,
        "diagnostics": [],
    }
    assert "private-" not in json.dumps(candidate, allow_nan=False)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "variant",
    (
        "missing",
        "duplicate",
        "reordered",
        "wrong_count",
        "wrong_bytes",
        "wrong_version",
        "wrong_root",
        "foreign_invocation",
        "deleted_csv",
        "deleted_report",
        "wrong_report_root",
        "wrong_report_version",
        "wrong_report_bytes",
        "wrong_coverage",
        "wrong_ledger",
        "invented_reason",
        "invented_omission",
        "wrong_receipt_identity",
    ),
)
def test_v2_rejects_unverified_written_receipts(tmp_path: Path, variant: str) -> None:
    outcome, details, receipts, report_receipt = _written_fixture(tmp_path)
    if variant == "missing":
        receipts = receipts[:1]
    elif variant == "duplicate":
        receipts = (receipts[0], receipts[0])
    elif variant == "reordered":
        receipts = receipts[::-1]
    elif variant == "wrong_count":
        receipts = (replace(receipts[0], exported_records=2), receipts[1])
    elif variant == "wrong_bytes":
        receipts = (replace(receipts[0], encoded_bytes=1), receipts[1])
    elif variant == "wrong_version":
        receipts = (replace(receipts[0], artifact_version=True), receipts[1])
    elif variant == "wrong_root":
        other = _bundle(tmp_path / "foreign-target", outcome.run_id)
        receipts = (replace(receipts[0], bundle=other), receipts[1])
    elif variant == "foreign_invocation":
        receipts = (
            replace(
                receipts[0], bundle=replace(receipts[0].bundle, invocation_id="run-" + "f" * 32)
            ),
            receipts[1],
        )
    elif variant == "deleted_csv":
        receipts[0].path.unlink()
    elif variant == "deleted_report":
        report_receipt.path.unlink()
    elif variant == "wrong_report_root":
        outcome = replace(outcome, configured_report_root=tmp_path / "foreign-report")
    elif variant == "wrong_report_version":
        report_receipt = replace(report_receipt, artifact_version=True)
    elif variant == "wrong_report_bytes":
        report_receipt = replace(report_receipt, encoded_bytes=1)
    elif variant == "wrong_coverage":
        details[1] = _ReportDetail("written", "truncated", 1)
    elif variant == "invented_reason":
        details[1] = _ReportDetail("written", "complete", 1, "budget_limited")
    elif variant == "invented_omission":
        details[1] = _ReportDetail("written", "complete", 1, omissions=("width",))
    elif variant == "wrong_receipt_identity":
        receipts = (replace(receipts[0], identity=receipts[1].identity), receipts[1])
    else:
        outcome = replace(outcome, evidence=None)
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        _written_candidate(outcome, details, receipts, report_receipt)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "variant",
    (
        "reordered",
        "foreign",
        "missing",
        "wrong_check_ref",
        "wrong_root",
        "wrong_version",
        "wrong_path",
        "wrong_limits",
        "wrong_classes",
        "wrong_policy",
        "wrong_report_ref",
        "wrong_counts",
        "wrong_status",
    ),
)
def test_v2_rejects_mutated_written_references(tmp_path: Path, variant: str) -> None:
    outcome, details, receipts, report_receipt = _written_fixture(tmp_path)
    candidate = _written_candidate(outcome, details, receipts, report_receipt)
    if variant == "reordered":
        candidate["artifact_refs"][2:] = candidate["artifact_refs"][2:][::-1]
    elif variant == "foreign":
        candidate["artifact_refs"][2]["invocation_id"] = "run-" + "f" * 32
    elif variant == "missing":
        candidate["artifact_refs"].pop()
    elif variant == "wrong_check_ref":
        candidate["contract_results"][0]["check_results"][0]["evidence"]["artifact_ref"] = (
            candidate["artifact_refs"][3]
        )
    elif variant == "wrong_root":
        candidate["artifact_refs"][1]["root"] = "target"
    elif variant == "wrong_version":
        candidate["artifact_refs"][2]["artifact_version"] = 2
    elif variant == "wrong_path":
        candidate["artifact_refs"][2]["path"] = "../private-path.csv"
    elif variant == "wrong_limits":
        candidate["evidence"]["limits"]["rows_per_check"] = 3
    elif variant == "wrong_classes":
        candidate["evidence"]["data_classes"].reverse()
    elif variant == "wrong_policy":
        candidate["evidence"]["failure_details_policy"] = "optional"
    elif variant == "wrong_report_ref":
        candidate["evidence"]["report_ref"] = None
    elif variant == "wrong_counts":
        candidate["evidence"]["detail_status_counts"]["written"] = 3
    else:
        candidate["evidence"]["report_status"] = "failed"
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection._validate_v2_run_envelope(
            candidate,
            outcome=outcome,
            details=details,
            report_status="written",
            csv_receipts=receipts,
            report_receipt=report_receipt,
        )


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_v2_written_omissions_match_typed_retained_values(tmp_path: Path) -> None:
    outcome, details, receipts, report_receipt = _written_fixture(tmp_path, "csv", omitted=True)
    candidate = _written_candidate(outcome, details, receipts, report_receipt)
    assert candidate["contract_results"][0]["check_results"][0]["evidence"]["omissions"] == [
        "width"
    ]
    details[1] = _ReportDetail("written", "complete", 1)
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        _written_candidate(outcome, details, receipts, report_receipt)


def _failure_candidate(outcome, details, report_status, *, failed_csv_refs=(), csv_receipts=()):
    command = publication._resolve_evidence_command(outcome, details, report_status=report_status)
    return projection._prepare_v2_run_envelope(
        outcome,
        generated_at=_TIMESTAMP,
        details=details,
        report_status=report_status,
        failed_csv_refs=failed_csv_refs,
        csv_receipts=csv_receipts,
        command=command,
    )


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    ("requirement", "case", "status", "reason", "omissions", "exported"),
    (
        ("disabled", "missing", "disabled", None, (), 0),
        ("optional", "pass", "skipped", "not_failed", (), 0),
        ("required", "warn", "skipped", "not_failed", (), 0),
        ("required", "blocked", "skipped", "not_executed", (), 0),
        ("required", "not_executable", "skipped", "not_executed", (), 0),
        ("required", "skipped", "skipped", "not_executed", (), 0),
        ("required", "executed_error", "skipped", "not_failed", (), 0),
        ("required", "nonexecuted_error", "skipped", "not_executed", (), 0),
        ("optional", "missing", "unavailable", "acquisition_unavailable", ("unknown",), None),
        ("required", "untrusted", "unavailable", "acquisition_unavailable", ("unknown",), None),
        ("optional", "empty", "unavailable", "acquisition_unavailable", ("unknown",), None),
        ("required", "budget", "unavailable", "budget_limited", ("budget", "unknown"), None),
        ("optional", "invalid", "unavailable", "invalid_detail", ("unknown",), None),
        ("required", "malformed", "unavailable", "acquisition_unavailable", ("unknown",), None),
        ("optional", "writer_failed", "failed", "publication_failed", ("unknown",), None),
        ("required", "writer_failed", "failed", "publication_failed", ("unknown",), None),
    ),
)
def test_evidence_status_and_reason_truth_table(
    tmp_path, requirement, case, status, reason, omissions, exported
):
    check = _planned("first")
    actual = _passed(check)
    if case == "warn":
        actual = replace(actual, status=CheckStatus.WARN)
    elif case == "executed_error":
        actual = replace(actual, status=CheckStatus.ERROR)
    elif case in ("blocked", "not_executable", "skipped", "nonexecuted_error"):
        status_reason = {
            "blocked": (CheckStatus.BLOCKED, CheckReason.PREREQUISITE_MISSING),
            "not_executable": (CheckStatus.NOT_EXECUTABLE, CheckReason.MISSING_ENGINE_CAPABILITY),
            "skipped": (CheckStatus.SKIPPED, CheckReason.SKIPPED_BY_POLICY),
            "nonexecuted_error": (CheckStatus.ERROR, None),
        }
        check_status, check_reason = status_reason[case]
        actual = CheckResult(
            check_id=check.check_id,
            name=check.name,
            check_type=check.check_type,
            contract_name="orders",
            status=check_status,
            executed=False,
            blocked_by=("check.shop.orders.prerequisite",) if case == "blocked" else (),
            message="private-blocked-message",
            diagnostics=(
                Diagnostic(
                    code="RC_TEST_PRIVATE",
                    severity=DiagnosticSeverity.ERROR,
                    message="private-blocked-canary",
                ),
            ),
            reason_code=check_reason,
        )
    elif case != "pass":
        actual = replace(actual, status=CheckStatus.FAIL)
    category = (
        ExitCategory.CHECK_FAILURE
        if actual.status is CheckStatus.FAIL
        else ExitCategory.RUNTIME_ERROR
        if actual.status is CheckStatus.ERROR
        else ExitCategory.SUCCESS
    )
    outcome = _outcome(_plan(check), _result(actual), category=category)
    policy = _parse_evidence_policy({"failure-details": requirement})
    target = _bundle(tmp_path / "target", outcome.run_id)
    sealed = None
    if case in ("empty", "budget", "invalid"):
        retention_reason = {
            "empty": _RetentionReason.UNAVAILABLE,
            "budget": _RetentionReason.BUDGET_LIMITED,
            "invalid": _RetentionReason.INVALID_DETAIL,
        }[case]
        record = _RetainedCheckEvidence(
            1,
            "row_count_diff",
            _FailureDetail(_OmittedValue.UNKNOWN, (), _EvidenceCoverage.UNKNOWN),
            0,
            retention_reason,
            invocation_id=outcome.run_id,
        )
        sealed = _SealedEvidence(outcome.run_id, policy, (record,))
    elif case in ("writer_failed", "malformed", "untrusted"):
        record = _retain_check_detail(
            invocation_id=outcome.run_id,
            check_ref=1,
            check_type="row_count_diff",
            key_count=0,
            detail=_FailureDetail(1, (_SummaryUnit(8, 7, 1),), _EvidenceCoverage.COMPLETE),
            policy=policy,
            rows=1,
            available_bytes=policy.limits.bytes_per_check,
        )
        if case == "malformed":
            record = replace(record, encoded_bytes=1)
        sealed = _SealedEvidence(
            "run-" + "f" * 32 if case == "untrusted" else outcome.run_id,
            policy,
            (record,),
        )
    outcome = replace(
        outcome,
        evidence_policy=policy,
        evidence=sealed,
        result_destination=_ResultDestination(target.root, target.root_identity),
    )
    coverage = "not_applicable" if status in ("disabled", "skipped") else "unknown"
    details = {1: _ReportDetail(status, coverage, exported, reason, omissions)}
    candidate = _failure_candidate(
        outcome, details, "disabled", failed_csv_refs=(1,) if case == "writer_failed" else ()
    )
    record = candidate["contract_results"][0]["check_results"][0]
    assert record["status"] == actual.status.value
    assert record["evidence"] == {
        "status": status,
        "coverage": coverage,
        "exported_records": exported,
        "omissions": list(omissions),
        "reason_code": reason,
        "artifact_ref": None,
    }
    assert record["artifact_refs"] == []
    assert len(candidate["artifact_refs"]) == 1
    assert candidate["evidence"]["detail_status_counts"] == {**_COUNTS, status: 1}
    assert candidate["invocation"]["exit_category"] == category.value
    failed = status in ("unavailable", "failed")
    assert candidate["command"]["exit_code"] == (
        3 if failed and requirement == "required" else candidate["invocation"]["exit_code"]
    )
    assert len(candidate["command"]["diagnostics"]) == int(failed)
    if failed:
        diagnostic = candidate["command"]["diagnostics"][0]
        assert diagnostic["severity"] == ("error" if requirement == "required" else "warning")
        assert diagnostic["resource_name"] == "check-1"
        assert diagnostic["code"] == (
            "RC_EVIDENCE_DETAIL_UNAVAILABLE"
            if status == "unavailable"
            else "RC_EVIDENCE_DETAIL_PUBLICATION_FAILED"
        )
        assert diagnostic["path"] is None
    assert candidate["diagnostics"] == []


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("category", tuple(ExitCategory))
@pytest.mark.parametrize("requirement", ("optional", "required"))
@pytest.mark.parametrize("report_status", ("unavailable", "failed"))
@pytest.mark.parametrize("scope_kind", ("empty", "unknown"))
def test_v2_report_failure_preserves_primary_and_command_precedence(
    tmp_path, category, requirement, report_status, scope_kind
):
    outcome = _outcome(None, None, known_empty=scope_kind == "empty", category=category)
    policy = _parse_evidence_policy({"report": requirement, "failure-details": "optional"})
    target = _bundle(tmp_path / "target", outcome.run_id)
    outcome = replace(
        outcome,
        evidence_policy=policy,
        result_destination=_ResultDestination(target.root, target.root_identity),
        configured_report_root=tmp_path / "private-report-root",
    )
    candidate = _failure_candidate(outcome, {}, report_status)
    assert candidate["invocation"]["exit_category"] == category.value
    expected = (
        "runtime_error"
        if requirement == "required"
        and category in (ExitCategory.SUCCESS, ExitCategory.CHECK_FAILURE)
        else category.value
    )
    codes = {
        "success": 0,
        "check_failure": 1,
        "validation_error": 2,
        "runtime_error": 3,
        "configuration_error": 4,
    }
    assert candidate["command"]["exit_category"] == expected
    assert candidate["command"]["exit_code"] == codes[expected]
    assert candidate["command"]["diagnostics"] == [
        {
            "code": "RC_EVIDENCE_REPORT_UNAVAILABLE"
            if report_status == "unavailable"
            else "RC_EVIDENCE_REPORT_PUBLICATION_FAILED",
            "severity": "warning" if requirement == "optional" else "error",
            "message": "Requested report could not be prepared from verified outcome facts."
            if report_status == "unavailable"
            else "Report publication failed.",
            "resource_type": "html_report",
            "resource_name": None,
            "path": None,
            "line": None,
            "column": None,
            "hint": "Inspect the invocation diagnostics locally."
            if report_status == "unavailable"
            else "Inspect the configured report destination and available storage locally.",
        }
    ]
    assert candidate["evidence"]["report_status"] == report_status
    assert candidate["evidence"]["report_ref"] is None
    assert candidate["evidence"]["detail_status_counts"] == (
        _COUNTS if scope_kind == "empty" else None
    )
    assert len(candidate["artifact_refs"]) == 1
    assert "private-" not in json.dumps(candidate, allow_nan=False)


@pytest.mark.regression_capture("run-result-projection-privacy")
def test_v2_mixed_written_and_failed_detail_receipts(tmp_path):
    outcome, details, receipts, _ = _written_fixture(tmp_path, "csv")
    details[2] = _ReportDetail("failed", "unknown", None, "publication_failed", ("unknown",))
    receipts[1].path.unlink()
    candidate = _failure_candidate(
        outcome, details, "disabled", failed_csv_refs=(2,), csv_receipts=receipts[:1]
    )
    assert candidate["evidence"]["detail_status_counts"] == {**_COUNTS, "written": 1, "failed": 1}
    assert [ref["check_ref"] for ref in candidate["artifact_refs"]] == [None, 1]
    assert candidate["invocation"]["exit_code"] == 1
    assert candidate["command"]["exit_code"] == 3
    assert candidate["command"]["diagnostics"][0]["resource_name"] == "check-2"
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        _failure_candidate(outcome, details, "disabled", csv_receipts=receipts[:1])
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        _failure_candidate(
            outcome, details, "disabled", failed_csv_refs=(2,), csv_receipts=receipts
        )


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    "variant", ("category", "foreign_outcome", "different_status", "unattested")
)
def test_v2_rejects_unattested_or_stale_command_owner_facts(tmp_path, variant):
    outcome, details, receipts, _ = _written_fixture(tmp_path, "csv")
    details[2] = _ReportDetail("failed", "unknown", None, "publication_failed", ("unknown",))
    receipts[1].path.unlink()
    owner = publication._resolve_evidence_command(outcome, details, report_status="disabled")
    if variant == "category":
        owner = replace(owner, result=replace(owner.result, exit_category=ExitCategory.SUCCESS))
    elif variant == "foreign_outcome":
        owner = publication._resolve_evidence_command(
            replace(outcome), details, report_status="disabled"
        )
    elif variant == "different_status":
        owner = publication._resolve_evidence_command(
            outcome,
            {
                1: details[1],
                2: _ReportDetail("unavailable", "unknown", None, "acquisition_unavailable"),
            },
            report_status="disabled",
        )
    else:
        diagnostic = replace(owner.result.diagnostics[0], message="private-unattested-canary")
        owner = replace(
            owner, result=ServiceResult(ExitCategory.RUNTIME_ERROR, diagnostics=(diagnostic,))
        )
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection._prepare_v2_run_envelope(
            outcome,
            generated_at=_TIMESTAMP,
            details=details,
            report_status="disabled",
            failed_csv_refs=(2,),
            csv_receipts=receipts[:1],
            command=owner,
        )


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("variant", ("missing", "removed", "wrong_identity", "missing_report_root"))
def test_v2_requires_verified_publication_lifecycle(tmp_path, variant):
    outcome, details = _fixture("unknown", tmp_path)
    report_status = "disabled"
    if variant == "missing":
        outcome = replace(outcome, result_destination=None)
    elif variant == "removed":
        outcome.result_destination.directory.rmdir()
    elif variant == "wrong_identity":
        destination = outcome.result_destination
        outcome = replace(
            outcome,
            result_destination=replace(destination, identity=(0, 1)),
        )
    else:
        outcome = replace(outcome, evidence_policy=_parse_evidence_policy({"report": "optional"}))
        report_status = "unavailable"
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        _failure_candidate(outcome, details, report_status)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("scope_kind", ("empty", "unknown"))
def test_v2_early_report_with_no_detail_records(tmp_path, scope_kind):
    outcome = _outcome(None, None, known_empty=scope_kind == "empty")
    target = tmp_path / "target"
    target.mkdir()
    identity = _inspect_artifact_directory(target)
    assert identity is not None
    report = _bundle(tmp_path / "reports", outcome.run_id)
    payload = b"<!doctype html><title>Early outcome</title>"
    path = report.directory / "report.html"
    path.write_bytes(payload)
    receipt = _ReportReceipt(report, _inspect_regular_artifact(path), len(payload))
    outcome = replace(
        outcome,
        evidence_policy=_parse_evidence_policy(
            {"report": "required", "failure-details": "required"}
        ),
        configured_report_root=report.root,
        result_destination=_ResultDestination(target, identity),
        evidence_roots=_preflight_evidence_roots(target, report.root),
    )
    candidate = _written_candidate(outcome, {}, (), receipt)
    assert candidate["evidence"]["report_status"] == "written"
    assert candidate["evidence"]["detail_status_counts"] == (
        _COUNTS if scope_kind == "empty" else None
    )
    assert candidate["command"]["diagnostics"] == []
    assert candidate["command"]["exit_code"] == 3
    assert not (target / "evidence").exists()


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("detail_requirement", ("optional", "required"))
@pytest.mark.parametrize("report_requirement", ("optional", "required"))
def test_v2_combined_failure_order_and_shared_detail_facts(
    tmp_path, detail_requirement, report_requirement
):
    outcome, _, receipts, report_receipt = _written_fixture(tmp_path)
    policy = replace(
        outcome.evidence_policy,
        failure_details=type(outcome.evidence_policy.failure_details)(detail_requirement),
        report=type(outcome.evidence_policy.report)(report_requirement),
    )
    # First check has no retained record, second had a writer fault.
    sealed = replace(outcome.evidence, policy=policy, records=outcome.evidence.records[1:])
    outcome = replace(outcome, evidence_policy=policy, evidence=sealed)
    for receipt in receipts:
        receipt.path.unlink()
    report_receipt.path.unlink()
    details = projection._prepare_evidence_details(
        outcome, projection._prepare_structural_scope(outcome), failed_csv_refs=(2,)
    )
    assert details == {
        1: _ReportDetail("unavailable", "unknown", None, "acquisition_unavailable", ("unknown",)),
        2: _ReportDetail("failed", "unknown", None, "publication_failed", ("unknown",)),
    }
    # Reverse the input order; the finalizer must still emit plan order.
    candidate = _failure_candidate(
        outcome, dict(reversed(tuple(details.items()))), "failed", failed_csv_refs=(2,)
    )
    diagnostics = candidate["command"]["diagnostics"]
    assert [(d["code"], d["resource_name"]) for d in diagnostics] == [
        ("RC_EVIDENCE_DETAIL_UNAVAILABLE", "check-1"),
        ("RC_EVIDENCE_DETAIL_PUBLICATION_FAILED", "check-2"),
        ("RC_EVIDENCE_REPORT_PUBLICATION_FAILED", None),
    ]
    assert [d["severity"] for d in diagnostics] == [
        "error" if detail_requirement == "required" else "warning",
        "error" if detail_requirement == "required" else "warning",
        "error" if report_requirement == "required" else "warning",
    ]
    assert candidate["invocation"]["exit_code"] == 1
    assert candidate["command"]["exit_code"] == (
        3 if "required" in (detail_requirement, report_requirement) else 1
    )
    assert candidate["diagnostics"] == []
    assert candidate["evidence"]["detail_status_counts"] == {
        **_COUNTS,
        "unavailable": 1,
        "failed": 1,
    }
    assert len(candidate["artifact_refs"]) == 1


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("coverage", ("complete", "truncated", "unknown"))
def test_v2_shared_detail_facts_preserve_coverage_without_inventing_budget(tmp_path, coverage):
    # Key failures can have more than one unit. Construct truthful coverage
    # without a retention budget reason; do not forge scalar summary coverage.
    outcome, _, receipts, _ = _written_fixture(
        tmp_path, "csv", key_coverage=_EvidenceCoverage(coverage)
    )
    scope = projection._prepare_structural_scope(outcome)
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection._prepare_evidence_details(outcome, scope)
    details = projection._prepare_evidence_details(outcome, scope, csv_receipts=receipts)
    assert details[1] == _ReportDetail("written", coverage, 1, total_known=True)
    candidate = _written_candidate(outcome, details, receipts, None)
    detail = candidate["contract_results"][0]["check_results"][0]["evidence"]
    assert detail["coverage"] == coverage
    assert detail["reason_code"] is None
    assert detail["omissions"] == []
    assert candidate["command"]["exit_code"] == 1


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("coverage", (_EvidenceCoverage.TRUNCATED, _EvidenceCoverage.UNKNOWN))
def test_v2_rejects_contradictory_scalar_coverage(tmp_path, coverage):
    outcome, _, receipts, _ = _written_fixture(tmp_path, "csv")
    record = outcome.evidence.records[0]
    malformed = replace(record, detail=replace(record.detail, coverage=coverage))
    # These coverage mutations do not alter the CSV bytes. Existing file
    # receipts cannot authorize contradictory private failure-unit facts.
    sealed = replace(outcome.evidence, records=(malformed, outcome.evidence.records[1]))
    outcome = replace(outcome, evidence=sealed)
    scope = projection._prepare_structural_scope(outcome)
    details = projection._prepare_evidence_details(outcome, scope)
    assert all(detail.status == "unavailable" for detail in details.values())
    assert all(detail.coverage == "unknown" for detail in details.values())
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection._prepare_evidence_details(outcome, scope, csv_receipts=receipts)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("variant", ("budget", "unknown_total"))
def test_v2_valid_limited_or_omitted_total_does_not_fail_command(tmp_path, variant):
    check = replace(_planned("first"), check_type="missing_keys")
    actual = replace(_passed(check), status=CheckStatus.FAIL, failure_count=2)
    outcome = _outcome(_plan(check), _result(actual), category=ExitCategory.CHECK_FAILURE)
    policy = _parse_evidence_policy(
        {"failure-details": "required", "data-classes": ["keys", "counts"]}
    )
    total = 2 if variant == "budget" else _OmittedValue.UNKNOWN
    units = (_KeyUnit((8,)), _KeyUnit((9,))) if variant == "budget" else (_KeyUnit((8,)),)
    record = _retain_check_detail(
        invocation_id=outcome.run_id,
        check_ref=1,
        check_type="missing_keys",
        key_count=1,
        detail=_FailureDetail(
            total,
            units,
            _EvidenceCoverage.COMPLETE if variant == "budget" else _EvidenceCoverage.UNKNOWN,
        ),
        policy=policy,
        rows=1,
        available_bytes=policy.limits.bytes_per_check,
    )
    assert record.reason is (_RetentionReason.BUDGET_LIMITED if variant == "budget" else None)
    sealed = _SealedEvidence(outcome.run_id, policy, (record,))
    target = _bundle(tmp_path / "target", outcome.run_id)
    path = target.directory / "check-1.csv"
    path.write_bytes(b"".join(_failure_csv_chunks(sealed, record)))
    identity = _inspect_regular_artifact(path)
    assert identity is not None
    receipts = (_CsvReceipt(target, 1, identity, record.encoded_bytes, 1),)
    outcome = replace(
        outcome,
        evidence_policy=policy,
        evidence=sealed,
        result_destination=_ResultDestination(target.root, target.root_identity),
    )
    details = projection._prepare_evidence_details(
        outcome, projection._prepare_structural_scope(outcome), csv_receipts=receipts
    )
    candidate = _written_candidate(outcome, details, receipts, None)
    evidence = candidate["contract_results"][0]["check_results"][0]["evidence"]
    assert evidence["status"] == "written"
    assert evidence["coverage"] == ("truncated" if variant == "budget" else "unknown")
    assert evidence["exported_records"] == 1
    assert evidence["reason_code"] == ("budget_limited" if variant == "budget" else None)
    assert evidence["omissions"] == (["budget"] if variant == "budget" else ["unknown"])
    assert details[1].total_known is (variant == "budget")
    assert candidate["command"]["diagnostics"] == []
    assert candidate["command"]["exit_code"] == candidate["invocation"]["exit_code"] == 1


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("requirement", ("optional", "required"))
def test_v2_cleanup_uncertainty_is_adjacent_and_preserves_primary(tmp_path, requirement):
    outcome, _, receipts, report_receipt = _written_fixture(tmp_path)
    policy = replace(
        outcome.evidence_policy,
        failure_details=type(outcome.evidence_policy.failure_details)(requirement),
        report=type(outcome.evidence_policy.report)(requirement),
    )
    sealed = replace(outcome.evidence, policy=policy)
    outcome = replace(outcome, evidence_policy=policy, evidence=sealed)
    for receipt in receipts:
        receipt.path.unlink()
    report_receipt.path.unlink()
    details = projection._prepare_evidence_details(
        outcome, projection._prepare_structural_scope(outcome), failed_csv_refs=(1, 2)
    )
    command = publication._resolve_evidence_command(
        outcome,
        details,
        report_status="failed",
        cleanup_uncertain_csv_refs=(1,),
        report_cleanup_uncertain=True,
    )
    candidate = projection._prepare_v2_run_envelope(
        outcome,
        generated_at=_TIMESTAMP,
        details=details,
        report_status="failed",
        failed_csv_refs=(1, 2),
        command=command,
    )
    diagnostics = candidate["command"]["diagnostics"]
    assert [(d["code"], d["resource_name"]) for d in diagnostics] == [
        ("RC_EVIDENCE_DETAIL_PUBLICATION_FAILED", "check-1"),
        ("RC_EVIDENCE_CLEANUP_UNCERTAIN", "check-1"),
        ("RC_EVIDENCE_DETAIL_PUBLICATION_FAILED", "check-2"),
        ("RC_EVIDENCE_REPORT_PUBLICATION_FAILED", None),
        ("RC_EVIDENCE_CLEANUP_UNCERTAIN", None),
    ]
    assert all(d["path"] is None for d in diagnostics)
    assert diagnostics[1]["message"] == "Evidence file cleanup could not be confirmed."
    assert diagnostics[1]["hint"] == (
        "Inspect the configured evidence destination locally; do not remove unverified files."
    )
    assert {d["severity"] for d in diagnostics} == {
        "warning" if requirement == "optional" else "error"
    }
    assert candidate["invocation"]["exit_code"] == 1
    assert candidate["command"]["exit_code"] == (1 if requirement == "optional" else 3)
    assert candidate["diagnostics"] == []
    assert len(candidate["artifact_refs"]) == 1
    assert "private-" not in json.dumps(candidate)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    "refs, report_uncertain",
    (((1,), False), ((2, 2), False), ((True,), False), ((3,), False), ((), True)),
)
def test_v2_cleanup_uncertainty_requires_matching_failed_role(tmp_path, refs, report_uncertain):
    outcome, details, receipts, _ = _written_fixture(tmp_path, "csv")
    details[2] = _ReportDetail("failed", "unknown", None, "publication_failed", ("unknown",))
    receipts[1].path.unlink()
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        publication._resolve_evidence_command(
            outcome,
            details,
            report_status="disabled",
            cleanup_uncertain_csv_refs=refs,
            report_cleanup_uncertain=report_uncertain,
        )


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("shared", (False, True))
@pytest.mark.parametrize(
    "fault",
    (
        "none",
        "csv",
        "report",
        "both",
        "report_cleanup",
        "view",
        "view_cleanup",
        "report_receipt",
        "csv_receipt",
        "all_csv",
        "all",
        "render",
    ),
)
def test_actual_evidence_publication_handoff(tmp_path, monkeypatch, shared, fault):
    from recon_core.artifacts import _evidence_publication as owner

    outcome, _, synthetic_csv, synthetic_report = _written_fixture(tmp_path)
    # Remove only this test's synthetic receipts; the actual writer must
    # establish fresh exclusive namespace ownership.
    for receipt in (*synthetic_csv, synthetic_report):
        receipt.path.unlink()
    synthetic_csv[0].bundle.directory.rmdir()
    synthetic_report.bundle.directory.rmdir()
    target = outcome.result_destination.directory
    report = target if shared else outcome.configured_report_root
    destination, roots = owner._prepare_local_evidence_destination(target, report)
    outcome = replace(
        outcome,
        result_destination=destination,
        evidence_roots=roots,
        configured_report_root=report,
        project_root_observation=_observe_artifact_root(tmp_path.resolve()),
    )
    prior = target / "evidence" / ("run-" + "f" * 32)
    prior.mkdir()
    (prior / "keep").write_bytes(b"prior")
    prepare = getattr(publication, "_publish_local_evidence", None)
    assert callable(prepare), "Actual evidence writer handoff is not implemented."
    original_replace = os.replace
    original_unlink = Path.unlink
    original_rmdir = Path.rmdir
    attempted = []
    report_final = report / "evidence" / outcome.run_id / "report.html"
    csv_final = target / "evidence" / outcome.run_id / "check-1.csv"
    csv_failed = fault in ("csv", "both", "csv_receipt", "all_csv", "all")
    all_csv_failed = fault in ("all_csv", "all")

    def commit(stage, final):
        attempted.append(final.name)
        if (final == csv_final and fault in ("csv", "both")) or (
            final.suffix == ".csv" and all_csv_failed
        ):
            raise OSError("private-canary")
        if final == report_final and fault in ("report", "both", "report_cleanup", "all"):
            raise OSError("private-canary")
        original_replace(stage, final)
        if (final == report_final and fault == "report_receipt") or (
            final == csv_final and fault == "csv_receipt"
        ):
            final.rename(final.with_suffix(".moved"))
            final.write_bytes(b"foreign")

    def unlink(path, *args, **kwargs):
        if fault == "report_cleanup" and path.name.startswith(".report.html."):
            raise PermissionError("private-canary")
        return original_unlink(path, *args, **kwargs)

    def rmdir(path):
        if fault == "view_cleanup" and path == report_final.parent:
            raise PermissionError("private-canary")
        return original_rmdir(path)

    def prepare_view(*args, **kwargs):
        raise ValueError("private-canary")

    def render(view):
        yield b"<!doctype html>"
        raise RuntimeError("private-canary")

    if fault == "render":
        monkeypatch.setattr(owner, "_report_fragments", render)
    monkeypatch.setattr(os, "replace", commit)
    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(Path, "rmdir", rmdir)
    if fault in ("view", "view_cleanup"):
        monkeypatch.setattr(publication, "_prepare_report_view", prepare_view)
    facts = prepare(outcome)
    report_status = (
        "written"
        if fault in ("none", "csv", "csv_receipt", "all_csv")
        else "unavailable"
        if fault in ("view", "view_cleanup")
        else "failed"
    )
    assert facts.report_status == report_status
    assert tuple(receipt.check_ref for receipt in facts.csv_receipts) == (
        () if all_csv_failed else (2,) if csv_failed else (1, 2)
    )
    assert (facts.report_receipt is not None) == (report_status == "written")
    assert facts.failed_csv_refs == ((1, 2) if all_csv_failed else (1,) if csv_failed else ())
    assert attempted == (
        ["check-1.csv", "check-2.csv"]
        if fault in ("view", "view_cleanup", "render")
        else ["check-1.csv", "check-2.csv", "report.html"]
    )
    candidate = projection._prepare_v2_run_envelope(
        outcome,
        generated_at=_TIMESTAMP,
        details=facts.details,
        report_status=facts.report_status,
        csv_receipts=facts.csv_receipts,
        report_receipt=facts.report_receipt,
        failed_csv_refs=facts.failed_csv_refs,
        command=facts.command,
    )
    codes = [d["code"] for d in candidate["command"]["diagnostics"]]
    if csv_failed:
        assert codes[0] == "RC_EVIDENCE_DETAIL_PUBLICATION_FAILED"
    if report_status != "written":
        assert (
            "RC_EVIDENCE_REPORT_UNAVAILABLE"
            if report_status == "unavailable"
            else "RC_EVIDENCE_REPORT_PUBLICATION_FAILED"
        ) in codes
    assert ("RC_EVIDENCE_CLEANUP_UNCERTAIN" in codes) is (
        fault in ("report_cleanup", "report_receipt", "csv_receipt")
        or (fault == "view_cleanup" and not shared)
    )
    assert candidate["command"]["exit_code"] == (3 if csv_failed else 1)
    assert candidate["invocation"]["exit_code"] == 1
    assert not destination.final_path.exists()
    assert (prior / "keep").read_bytes() == b"prior"
    if fault == "csv_receipt":
        assert csv_final.read_bytes() == b"foreign"
    if fault == "report_receipt":
        assert report_final.read_bytes() == b"foreign"
    elif report_status != "written":
        assert not report_final.exists()
    if (fault in ("view", "report", "render") and not shared) or fault == "all":
        assert not report_final.parent.exists()
    if fault == "all":
        assert not csv_final.parent.exists()
    assert "private-canary" not in repr(facts.command)
    assert "private-" not in json.dumps(candidate)


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("known_empty", (False, True))
@pytest.mark.parametrize("requirement", ("disabled", "optional", "required"))
@pytest.mark.parametrize("collision", (False, True))
def test_actual_report_only_publication_preserves_scope_and_preflight(
    tmp_path, known_empty, requirement, collision
):
    from recon_core.artifacts import _evidence_publication as owner

    outcome = _outcome(None, None, known_empty=known_empty, category=ExitCategory.VALIDATION_ERROR)
    project = tmp_path.resolve()
    target = project / "target"
    report = project / "reports"
    bundle = report / "evidence" / outcome.run_id
    if collision:
        bundle.mkdir(parents=True)
        (bundle / "keep").write_bytes(b"previous")
    policy = _parse_evidence_policy({"report": requirement})
    configured = None if requirement == "disabled" else report
    destination, roots = owner._prepare_local_evidence_destination(target, configured)
    outcome = replace(
        outcome,
        evidence_policy=policy,
        evidence_roots=roots,
        result_destination=destination,
        configured_report_root=configured,
        project_root_observation=(
            _observe_artifact_root(project) if requirement != "disabled" else None
        ),
    )
    facts = publication._publish_local_evidence(outcome)
    expected = "disabled" if requirement == "disabled" else "failed" if collision else "written"
    assert facts.report_status == expected
    assert facts.csv_receipts == () and facts.failed_csv_refs == () and facts.details == {}
    candidate = projection._prepare_v2_run_envelope(
        outcome,
        generated_at=_TIMESTAMP,
        details=facts.details,
        report_status=facts.report_status,
        report_receipt=facts.report_receipt,
        command=facts.command,
    )
    assert candidate["invocation"]["exit_code"] == candidate["command"]["exit_code"] == 2
    assert candidate["evidence"]["detail_status_counts"] == (_COUNTS if known_empty else None)
    assert not (target / "evidence").exists()
    assert not destination.final_path.exists()
    if collision:
        assert (bundle / "keep").read_bytes() == b"previous"
    if expected == "written":
        assert facts.report_receipt is not None
        assert facts.report_receipt.path == bundle / "report.html"
        assert facts.report_receipt.path.is_file()
        assert candidate["command"]["diagnostics"] == []
    else:
        assert facts.report_receipt is None
        assert not (bundle / "report.html").exists()
        diagnostics = candidate["command"]["diagnostics"]
        if expected == "failed":
            assert [d["code"] for d in diagnostics] == ["RC_EVIDENCE_REPORT_PUBLICATION_FAILED"]
            assert diagnostics[0]["severity"] == (
                "error" if requirement == "required" else "warning"
            )
        else:
            assert diagnostics == []
            assert report.exists() is collision


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("boundary", ("snapshot_csv", "snapshot_report", "report_link"))
@pytest.mark.parametrize("drift", ("none", "missing", "replaced"))
def test_receipt_revalidation_after_final_context_guard(tmp_path, monkeypatch, boundary, drift):
    from recon_core.artifacts import _evidence_publication as owner

    outcome, details, receipts, report = _written_fixture(tmp_path)
    assert report is not None
    leaf = report if boundary == "snapshot_report" else receipts[0]
    project = tmp_path.resolve()
    project_identity = _inspect_artifact_directory(project)
    context = owner._ReportReceiptContext(
        report.bundle, receipts[0].bundle, project, project_identity, receipts
    )
    observed = False
    changed = False
    original_csv = owner._CsvReceipt._verify_file
    original_report = owner._ReportReceipt._verify_file
    original_destination = _ResultDestination.verify
    original_directory = owner._inspect_artifact_directory

    def verify_csv(receipt):
        nonlocal observed
        original_csv(receipt)
        if receipt is leaf:
            observed = True

    def verify_report(receipt):
        nonlocal observed
        original_report(receipt)
        if receipt is leaf:
            observed = True

    def change_leaf():
        nonlocal changed
        if observed and not changed and drift != "none":
            changed = True
            leaf.path.rename(leaf.path.with_suffix(".moved"))
            if drift == "replaced":
                leaf.path.write_bytes(b"foreign")

    def verify_destination(destination):
        original_destination(destination)
        if boundary != "report_link":
            change_leaf()

    def inspect_directory(path):
        identity = original_directory(path)
        if boundary == "report_link" and path == project:
            change_leaf()
        return identity

    monkeypatch.setattr(owner._CsvReceipt, "_verify_file", verify_csv)
    monkeypatch.setattr(owner._ReportReceipt, "_verify_file", verify_report)
    monkeypatch.setattr(_ResultDestination, "verify", verify_destination)
    monkeypatch.setattr(owner, "_inspect_artifact_directory", inspect_directory)

    def verify():
        if boundary == "report_link":
            return owner._verified_report_references(context, outcome.run_id, {1: 1, 2: 1})
        return _written_candidate(outcome, details, receipts, report)

    if drift == "none":
        result = verify()
        assert observed and not changed
        if boundary == "report_link":
            assert result == {1: "root_relative", 2: "root_relative"}
        else:
            assert len(result["artifact_refs"]) == 4
    else:
        with pytest.raises(ValueError, match="Invalid"):
            verify()
        assert changed
        assert leaf.path.with_suffix(".moved").is_file()
        if drift == "replaced":
            assert leaf.path.read_bytes() == b"foreign"
        else:
            assert not leaf.path.exists()
    assert not outcome.result_destination.final_path.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("guard", (1, 2))
@pytest.mark.parametrize("drift", ("none", "missing", "replaced"))
def test_report_project_guard_precedes_final_csv_verification(tmp_path, monkeypatch, guard, drift):
    from recon_core.artifacts import _evidence_publication as owner
    from recon_core.artifacts._paths import _ObservedArtifactRoot

    outcome, _, synthetic_csv, synthetic_report = _written_fixture(tmp_path)
    for receipt in (*synthetic_csv, synthetic_report):
        receipt.path.unlink()
    synthetic_csv[0].bundle.directory.rmdir()
    synthetic_report.bundle.directory.rmdir()
    target = outcome.result_destination.directory
    report = outcome.configured_report_root
    destination, roots = owner._prepare_local_evidence_destination(target, report)
    project = _observe_artifact_root(tmp_path.resolve())
    outcome = replace(
        outcome,
        result_destination=destination,
        evidence_roots=roots,
        project_root_observation=project,
    )
    leaf = target / "evidence" / outcome.run_id / "check-1.csv"
    original = _ObservedArtifactRoot.verify
    observed = 0
    changed = False

    def verify(observation):
        nonlocal observed, changed
        original(observation)
        if observation is project:
            observed += 1
            if observed == guard and drift != "none":
                changed = True
                leaf.rename(leaf.with_suffix(".moved"))
                if drift == "replaced":
                    leaf.write_bytes(b"foreign")

    monkeypatch.setattr(_ObservedArtifactRoot, "verify", verify)
    facts = publication._publish_local_evidence(outcome)
    assert observed >= guard
    assert changed is (drift != "none")
    assert facts.report_status == ("written" if drift == "none" else "unavailable")
    assert (facts.report_receipt is not None) is (drift == "none")
    if drift != "none":
        assert leaf.with_suffix(".moved").is_file()
        assert not (report / "evidence" / outcome.run_id / "report.html").exists()
        if drift == "replaced":
            assert leaf.read_bytes() == b"foreign"
        else:
            assert not leaf.exists()
    assert (target / "evidence" / outcome.run_id / "check-2.csv").is_file()
    assert not destination.final_path.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("variant", ("unchanged", "replaced_root", "failed_plan", "missing_plan"))
def test_snapshot_report_receipt_bound_to_preflight_root(tmp_path, variant):
    outcome, details, receipts, report = _written_fixture(tmp_path)
    assert report is not None
    if variant == "replaced_root":
        # A current, internally consistent receipt at the same configured
        # spelling is not proof of the root observed by this invocation.
        payload = report.path.read_bytes()
        report.bundle.root.rename(report.bundle.root.with_name("old-reports"))
        new = _bundle(report.bundle.root, outcome.run_id)
        path = new.directory / "report.html"
        path.write_bytes(payload)
        report = _ReportReceipt(new, _inspect_regular_artifact(path), len(payload))
        report.bundle.verify(outcome.run_id)
        report._verify_file()
    elif variant == "failed_plan":
        outcome = replace(
            outcome,
            evidence_roots=replace(outcome.evidence_roots, report=None, report_failed=True),
        )
    elif variant == "missing_plan":
        outcome = replace(outcome, evidence_roots=None)

    if variant == "unchanged":
        candidate = _written_candidate(outcome, details, receipts, report)
        assert candidate["evidence"]["report_status"] == "written"
    else:
        with pytest.raises(ValueError, match="Invalid run result snapshot"):
            _written_candidate(outcome, details, receipts, report)
    assert report.path.is_file()
    assert all(receipt.path.is_file() for receipt in receipts)
    assert not outcome.result_destination.final_path.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_actual_receipt_revalidation_and_separate_volumes(tmp_path, monkeypatch):
    import errno
    import sys
    from tempfile import TemporaryDirectory

    from recon_core.artifacts import _evidence_publication as owner
    from recon_core.artifacts.run_result_writer import _publish_v2_result

    # Require an actual independently mounted filesystem, not a lexical
    # path imitation. The Linux validation lane checks the selected result.
    shared_memory = Path("/dev/shm")
    if not sys.platform.startswith("linux") or not shared_memory.is_dir():
        pytest.skip("Independent-volume fixture unavailable on this platform")
    if shared_memory.stat().st_dev == tmp_path.stat().st_dev:
        pytest.skip("No independently mounted fixture")
    try:
        external = TemporaryDirectory(prefix="recon-b17-", dir=shared_memory)
    except OSError:
        pytest.skip("Independent-volume fixture not writable")
    with external as directory:
        report_root = Path(directory)
        outcome, _, synthetic_csv, synthetic_report = _written_fixture(tmp_path)
        assert synthetic_report is not None
        for receipt in (*synthetic_csv, synthetic_report):
            receipt.path.unlink()
        synthetic_csv[0].bundle.directory.rmdir()
        synthetic_report.bundle.directory.rmdir()
        target = outcome.result_destination.directory
        destination, roots = owner._prepare_local_evidence_destination(target, report_root)
        outcome = replace(
            outcome,
            result_destination=destination,
            evidence_roots=roots,
            configured_report_root=report_root,
            project_root_observation=_observe_artifact_root(tmp_path.resolve()),
        )
        # Negative control: the kernel rejects a cross-device replace.
        source = target / "volume-control"
        source.write_bytes(b"control")
        with pytest.raises(OSError) as error:
            os.replace(source, report_root / "volume-control")
        assert error.value.errno == errno.EXDEV
        assert source.read_bytes() == b"control"
        assert not (report_root / "volume-control").exists()
        source.unlink()

        original = os.replace
        observed = []

        def commit(stage, final):
            assert stage.parent == final.parent
            assert stage.stat().st_dev == final.parent.stat().st_dev
            observed.append((final.name, final.parent.stat().st_dev))
            return original(stage, final)

        monkeypatch.setattr(os, "replace", commit)
        facts = publication._publish_local_evidence(outcome)
        assert facts.report_status == "written"
        assert facts.report_receipt is not None
        assert len(facts.csv_receipts) == 2
        candidate = projection._prepare_v2_run_envelope(
            outcome,
            generated_at=_TIMESTAMP,
            details=facts.details,
            report_status=facts.report_status,
            csv_receipts=facts.csv_receipts,
            report_receipt=facts.report_receipt,
            failed_csv_refs=facts.failed_csv_refs,
            command=facts.command,
        )
        _publish_v2_result(destination, candidate)
        target_device = target.stat().st_dev
        report_device = report_root.stat().st_dev
        assert target_device != report_device
        assert observed == [
            ("check-1.csv", target_device),
            ("check-2.csv", target_device),
            ("report.html", report_device),
            ("run_results.json", target_device),
        ]
        assert json.loads(destination.final_path.read_bytes()) == candidate
        html = facts.report_receipt.path.read_text(encoding="utf-8")
        assert "use the configured target root" in html
        assert "target: evidence/" in html
        assert 'href="check-1.csv"' not in html
        assert str(report_root) not in html
        assert str(target) not in html
        assert not list(report_root.rglob("*.tmp"))
        assert not list(target.rglob("*.tmp"))


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("boundary", ("snapshot_csv", "snapshot_report", "report_link"))
@pytest.mark.parametrize("drift", (False, True))
def test_final_receipt_guard_rejects_replaced_bundle_with_preserved_leaves(
    tmp_path, monkeypatch, boundary, drift
):
    from recon_core.artifacts import _evidence_publication as owner

    outcome, details, receipts, report = _written_fixture(tmp_path)
    assert report is not None
    bundle = report.bundle if boundary == "snapshot_report" else receipts[0].bundle
    project = tmp_path.resolve()
    context = owner._ReportReceiptContext(
        report.bundle,
        receipts[0].bundle,
        project,
        _inspect_artifact_directory(project),
        receipts,
    )
    original_csv = owner._CsvReceipt._verify_file
    original_report = owner._ReportReceipt._verify_file
    original_destination = _ResultDestination.verify
    original_directory = owner._inspect_artifact_directory
    observed = False
    changed = False

    def verify_csv(receipt):
        nonlocal observed
        original_csv(receipt)
        if receipt.bundle is bundle:
            observed = True

    def verify_report(receipt):
        nonlocal observed
        original_report(receipt)
        if receipt.bundle is bundle:
            observed = True

    def change_bundle():
        nonlocal changed
        if observed and drift and not changed:
            changed = True
            # Moving the original leaves back preserves every file identity,
            # size and name, but cannot establish the original bundle identity.
            old = bundle.directory.with_name("moved-bundle")
            bundle.directory.rename(old)
            bundle.directory.mkdir()
            for leaf in old.iterdir():
                leaf.rename(bundle.directory / leaf.name)

    def verify_destination(destination):
        original_destination(destination)
        if boundary != "report_link":
            change_bundle()

    def inspect_directory(path):
        identity = original_directory(path)
        if boundary == "report_link" and path == project:
            change_bundle()
        return identity

    monkeypatch.setattr(owner._CsvReceipt, "_verify_file", verify_csv)
    monkeypatch.setattr(owner._ReportReceipt, "_verify_file", verify_report)
    monkeypatch.setattr(_ResultDestination, "verify", verify_destination)
    monkeypatch.setattr(owner, "_inspect_artifact_directory", inspect_directory)

    def verify():
        if boundary == "report_link":
            return owner._verified_report_references(context, outcome.run_id, {1: 1, 2: 1})
        return _written_candidate(outcome, details, receipts, report)

    if drift:
        with pytest.raises(ValueError, match="Invalid"):
            verify()
        assert changed
        assert _inspect_artifact_directory(bundle.directory) != bundle.directory_identity
    else:
        assert verify()
        assert not changed
    assert observed
    for receipt in (*receipts, report):
        assert _inspect_regular_artifact(receipt.path) == receipt.identity
    assert not outcome.result_destination.final_path.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("shared", (False, True))
@pytest.mark.parametrize(
    "fault",
    ("none", "json", "foreign_json", "foreign_csv", "unlink", "foreign_bundle", "json_stage"),
)
def test_json_last_finalizer_and_owned_rollback(tmp_path, monkeypatch, shared, fault):
    from recon_core.artifacts import _evidence_publication as owner

    outcome, _, synthetic_csv, synthetic_report = _written_fixture(tmp_path)
    assert synthetic_report is not None
    for receipt in (*synthetic_csv, synthetic_report):
        receipt.path.unlink()
    synthetic_csv[0].bundle.directory.rmdir()
    synthetic_report.bundle.directory.rmdir()
    target = outcome.result_destination.directory
    report = target if shared else outcome.configured_report_root
    destination, roots = owner._prepare_local_evidence_destination(target, report)
    outcome = replace(
        outcome,
        result_destination=destination,
        evidence_roots=roots,
        configured_report_root=report,
        project_root_observation=_observe_artifact_root(tmp_path.resolve()),
    )
    prior = target / "evidence" / ("run-" + "f" * 32)
    prior.mkdir()
    (prior / "keep.csv").write_bytes(b"previous")
    target_bundle = target / "evidence" / outcome.run_id
    report_bundle = report / "evidence" / outcome.run_id
    first = target_bundle / "check-1.csv"
    second = target_bundle / "check-2.csv"
    html = report_bundle / "report.html"
    attempts = []
    original_replace = os.replace
    original_unlink = Path.unlink

    def commit(stage, final):
        attempts.append(final.name)
        assert stage.parent == final.parent
        if final == destination.final_path:
            assert first.is_file() and second.is_file() and html.is_file()
            candidate = json.loads(stage.read_bytes())
            assert candidate["artifact_version"] == 2
            assert candidate["invocation"]["exit_code"] == 1
            assert candidate["evidence"]["report_status"] == "written"
            assert len(candidate["artifact_refs"]) == 4
            if fault != "none":
                if fault == "foreign_json":
                    final.write_bytes(b"other invocation")
                elif fault == "foreign_csv":
                    first.rename(first.with_suffix(".moved"))
                    first.write_bytes(b"foreign evidence")
                elif fault == "foreign_bundle":
                    target_bundle.rename(target_bundle.with_name("moved-bundle"))
                    target_bundle.mkdir()
                    (target_bundle / "keep").write_bytes(b"foreign bundle")
                raise OSError("private-canary")
        return original_replace(stage, final)

    def unlink(path, *args, **kwargs):
        if fault == "unlink" and path == first:
            raise PermissionError("private-canary")
        if fault == "json_stage" and path.name.startswith(".run_results.json."):
            raise PermissionError("private-canary")
        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(os, "replace", commit)
    monkeypatch.setattr(Path, "unlink", unlink)
    primary = outcome.service_result
    result = publication._finalize_run_publication(
        outcome, generated_at=_TIMESTAMP, artifact_version=2
    )
    assert outcome.service_result is primary
    assert attempts == ["check-1.csv", "check-2.csv", "report.html", "run_results.json"]
    assert (prior / "keep.csv").read_bytes() == b"previous"
    assert "private-canary" not in repr(result)
    codes = [diag.code for diag in result.diagnostics]
    if fault == "none":
        assert result.exit_category is ExitCategory.CHECK_FAILURE
        assert destination.final_path.is_file()
        assert first.is_file() and second.is_file() and html.is_file()
        assert "run_results.json written" in result.message
        assert codes == []
        return

    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert "Run result not written" in result.message
    assert "primary: check_failure" in result.message
    assert "RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED" in codes
    assert ("RC_RUNTIME_RUN_RESULT_CLEANUP_UNCERTAIN" in codes) is (fault == "json_stage")
    assert ("RC_EVIDENCE_CLEANUP_UNCERTAIN" in codes) is (
        fault in ("foreign_csv", "unlink", "foreign_bundle")
    )
    if fault == "foreign_json":
        assert destination.final_path.read_bytes() == b"other invocation"
    else:
        assert not destination.final_path.exists()
    if fault == "foreign_csv":
        assert first.read_bytes() == b"foreign evidence"
        assert first.with_suffix(".moved").is_file()
    elif fault == "unlink":
        assert first.is_file()
    elif fault == "foreign_bundle":
        assert (target_bundle / "keep").read_bytes() == b"foreign bundle"
        moved = target_bundle.with_name("moved-bundle")
        assert (moved / "check-1.csv").is_file()
        assert (moved / "check-2.csv").is_file()
        if shared:
            assert (moved / "report.html").is_file()
    else:
        assert not target_bundle.exists()
    assert not second.exists()
    assert not html.exists()
    if not shared:
        assert not report_bundle.exists()
    assert bool(list(target.glob(".run_results.json.*.tmp"))) is (fault == "json_stage")


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("boundary", ("detail_handoff", "json_stage"))
@pytest.mark.parametrize("shared", (False, True))
def test_json_last_rejects_late_receipt_loss_and_rolls_back(
    tmp_path, monkeypatch, boundary, shared
):
    from recon_core.artifacts import _evidence_publication as owner
    from recon_core.artifacts import _output_stage

    outcome, _, synthetic_csv, synthetic_report = _written_fixture(tmp_path)
    assert synthetic_report is not None
    for receipt in (*synthetic_csv, synthetic_report):
        receipt.path.unlink()
    synthetic_csv[0].bundle.directory.rmdir()
    synthetic_report.bundle.directory.rmdir()
    target = outcome.result_destination.directory
    report = target if shared else outcome.configured_report_root
    destination, roots = owner._prepare_local_evidence_destination(target, report)
    outcome = replace(
        outcome,
        result_destination=destination,
        evidence_roots=roots,
        configured_report_root=report,
        project_root_observation=_observe_artifact_root(tmp_path.resolve()),
    )
    first = target / "evidence" / outcome.run_id / "check-1.csv"
    second = first.with_name("check-2.csv")
    html = report / "evidence" / outcome.run_id / "report.html"
    prior = target / "evidence" / ("run-" + "f" * 32)
    prior.mkdir()
    (prior / "keep").write_bytes(b"previous")
    changed = False
    original_details = publication._prepare_evidence_details
    original_open = _output_stage._open_output_stage

    def change():
        nonlocal changed
        assert first.is_file() and second.is_file()
        first.rename(first.with_suffix(".moved"))
        first.write_bytes(b"foreign")
        changed = True

    def details(*args, **kwargs):
        if boundary == "detail_handoff":
            change()
        return original_details(*args, **kwargs)

    def open_stage(path, **kwargs):
        fd = original_open(path, **kwargs)
        if boundary == "json_stage" and path.name.startswith(".run_results.json."):
            change()
        return fd

    monkeypatch.setattr(publication, "_prepare_evidence_details", details)
    monkeypatch.setattr(_output_stage, "_open_output_stage", open_stage)
    result = publication._finalize_run_publication(
        outcome, generated_at=_TIMESTAMP, artifact_version=2
    )
    assert changed
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    assert "Run result not written" in result.message
    assert not destination.final_path.exists()
    assert not second.exists()
    assert not html.exists()
    assert first.read_bytes() == b"foreign"
    assert first.with_suffix(".moved").is_file()
    assert (prior / "keep").read_bytes() == b"previous"
    assert not list(target.glob(".run_results.json.*.tmp"))
    if not shared:
        assert not html.parent.exists()
    codes = [diag.code for diag in result.diagnostics]
    assert "RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED" in codes
    assert "RC_EVIDENCE_CLEANUP_UNCERTAIN" in codes
    assert "RC_RUNTIME_RUN_RESULT_CLEANUP_UNCERTAIN" not in codes


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("shared", (False, True))
@pytest.mark.parametrize("boundary", ("committed", "json_failure", "detail_handoff"))
def test_combined_writer_failures_keep_ordered_terminal_diagnostics(
    tmp_path, monkeypatch, shared, boundary
):
    from recon_core.artifacts import _evidence_publication as owner

    outcome, _, synthetic_csv, synthetic_report = _written_fixture(tmp_path)
    assert synthetic_report is not None
    for receipt in (*synthetic_csv, synthetic_report):
        receipt.path.unlink()
    synthetic_csv[0].bundle.directory.rmdir()
    synthetic_report.bundle.directory.rmdir()
    target = outcome.result_destination.directory
    report = target if shared else outcome.configured_report_root
    destination, roots = owner._prepare_local_evidence_destination(target, report)
    outcome = replace(
        outcome,
        result_destination=destination,
        evidence_roots=roots,
        configured_report_root=report,
        project_root_observation=_observe_artifact_root(tmp_path.resolve()),
    )
    first = target / "evidence" / outcome.run_id / "check-1.csv"
    second = first.with_name("check-2.csv")
    html = report / "evidence" / outcome.run_id / "report.html"
    prior = target / "evidence" / ("run-" + "f" * 32)
    prior.mkdir()
    (prior / "keep").write_bytes(b"previous")
    original_replace = os.replace
    original_details = publication._prepare_evidence_details
    attempted = []

    def lose_first():
        first.rename(first.with_suffix(".moved"))
        first.write_bytes(b"foreign")

    def commit(stage, final):
        attempted.append(final.name)
        if final in (second, html):
            raise OSError("private-canary")
        if final == destination.final_path and boundary == "json_failure":
            lose_first()
            raise OSError("private-canary")
        return original_replace(stage, final)

    def details(*args, **kwargs):
        if boundary == "detail_handoff":
            lose_first()
        return original_details(*args, **kwargs)

    monkeypatch.setattr(os, "replace", commit)
    monkeypatch.setattr(publication, "_prepare_evidence_details", details)
    primary = outcome.service_result
    result = publication._finalize_run_publication(
        outcome, generated_at=_TIMESTAMP, artifact_version=2
    )
    assert outcome.service_result is primary
    assert result.exit_category is ExitCategory.RUNTIME_ERROR
    actual = [(d.code, d.resource_name, d.severity.value) for d in result.diagnostics]
    detail = ("RC_EVIDENCE_DETAIL_PUBLICATION_FAILED", "check-2", "error")
    report_failure = ("RC_EVIDENCE_REPORT_PUBLICATION_FAILED", None, "warning")
    cleanup = ("RC_EVIDENCE_CLEANUP_UNCERTAIN", "check-1", "error")
    json_failure = ("RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED", None, "error")
    expected = (
        [detail, report_failure]
        if boundary == "committed"
        else [cleanup, detail, report_failure, json_failure]
        if boundary == "json_failure"
        else [cleanup, detail, json_failure]
    )
    assert actual == expected
    assert (prior / "keep").read_bytes() == b"previous"
    assert not second.exists() and not html.exists()
    assert not list(target.rglob("*.tmp"))
    assert "private-canary" not in repr(result)
    assert "primary: check_failure" in result.message
    if boundary == "committed":
        candidate = json.loads(destination.final_path.read_bytes())
        assert candidate["invocation"]["exit_code"] == 1
        assert candidate["command"]["exit_code"] == 3
        assert candidate["command"]["diagnostics"] == [d.to_dict() for d in result.diagnostics]
        assert first.is_file()
    else:
        assert not destination.final_path.exists()
        assert first.read_bytes() == b"foreign"
        assert first.with_suffix(".moved").is_file()
    assert attempted == (
        ["check-1.csv", "check-2.csv"]
        if boundary == "detail_handoff"
        else ["check-1.csv", "check-2.csv", "report.html", "run_results.json"]
    )


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize(
    "kind",
    (
        "null_source_keys",
        "null_target_keys",
        "duplicate_source_keys",
        "duplicate_target_keys",
        "missing_keys",
        "extra_keys",
    ),
)
@pytest.mark.parametrize("retained_total", (2, 5, 8))
def test_v2_key_evidence_agrees_with_authoritative_count(tmp_path, kind, retained_total):
    check = replace(_planned("first"), check_type=kind)
    actual = replace(_passed(check), status=CheckStatus.FAIL, failure_count=5)
    outcome = _outcome(_plan(check), _result(actual), category=ExitCategory.CHECK_FAILURE)
    policy = _parse_evidence_policy({"failure-details": "required"})
    key = None if kind.startswith("null_") else 8
    occurrences = 2 if kind.startswith("duplicate_") else None
    record = _retain_check_detail(
        invocation_id=outcome.run_id,
        check_ref=1,
        check_type=kind,
        key_count=1,
        detail=_FailureDetail(
            retained_total, (_KeyUnit((key,), occurrences),), _EvidenceCoverage.TRUNCATED
        ),
        policy=policy,
        rows=2,
        available_bytes=policy.limits.bytes_per_check,
    )
    sealed = _SealedEvidence(outcome.run_id, policy, (record,))
    # Prove the candidate is internally valid, including its exact CSV bytes.
    assert len(b"".join(_failure_csv_chunks(sealed, record))) == record.encoded_bytes
    outcome = replace(outcome, evidence_policy=policy, evidence=sealed)
    scope = projection._prepare_structural_scope(outcome)
    trusted = projection._trusted_evidence_records(outcome, scope, policy)
    assert trusted == ({1: record} if retained_total == 5 else {})
    assert outcome.run_result is not None
    assert outcome.run_result.contract_results[0].check_results[0] is actual


@pytest.mark.regression_capture("run-result-projection-privacy")
@pytest.mark.parametrize("total", (_OmittedValue.UNKNOWN, _OmittedValue.POLICY))
@pytest.mark.parametrize(
    "count,coverage,valid",
    (
        (1, _EvidenceCoverage.COMPLETE, True),
        (2, _EvidenceCoverage.COMPLETE, False),
        (2, _EvidenceCoverage.TRUNCATED, True),
        (1, _EvidenceCoverage.TRUNCATED, False),
        (1, _EvidenceCoverage.UNKNOWN, True),
    ),
)
def test_v2_omitted_key_total_preserves_authoritative_cardinality(
    total, count, coverage, valid
):
    check = replace(_planned("first"), check_type="missing_keys")
    actual = replace(_passed(check), status=CheckStatus.FAIL, failure_count=count)
    outcome = _outcome(_plan(check), _result(actual), category=ExitCategory.CHECK_FAILURE)
    policy = _parse_evidence_policy(
        {
            "failure-details": "required",
            "data-classes": ["keys"] if total is _OmittedValue.POLICY else ["keys", "counts"],
        }
    )
    record = _retain_check_detail(
        invocation_id=outcome.run_id,
        check_ref=1,
        check_type=check.check_type,
        key_count=1,
        detail=_FailureDetail(total, (_KeyUnit((8,)),), coverage),
        policy=policy,
        rows=2,
        available_bytes=policy.limits.bytes_per_check,
    )
    sealed = _SealedEvidence(outcome.run_id, policy, (record,))
    assert len(b"".join(_failure_csv_chunks(sealed, record))) == record.encoded_bytes
    outcome = replace(outcome, evidence_policy=policy, evidence=sealed)
    scope = projection._prepare_structural_scope(outcome)
    assert projection._trusted_evidence_records(outcome, scope, policy) == (
        {1: record} if valid else {}
    )
