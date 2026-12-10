"""Test-first v2 candidate schema and sealed primary truth; no live publication."""

import json
from copy import deepcopy
from dataclasses import replace

import pytest
from tests.services.test_run_result_projection import (
    _outcome,
    _passed,
    _plan,
    _planned,
    _result,
)

from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.evidence._html_report import _ReportDetail
from recon_core.services import _run_result_projection as projection
from recon_core.services.results import ExitCategory

_TIMESTAMP = "2026-11-28T00:00:00Z"
_TOP_KEYS = {
    "artifact_type", "artifact_version", "recon_version", "generated_at",
    "invocation_id", "invocation", "project_name", "scope",
    "reconciliation_status", "summary", "contract_results", "diagnostics",
    "execution", "publication", "artifact_refs", "sink_refs", "evidence", "command",
}
_COUNTS = {"disabled": 0, "skipped": 0, "unavailable": 0, "written": 0, "failed": 0}


def _fixture(scope_kind):
    check = _planned("first")
    if scope_kind == "complete":
        outcome = _outcome(_plan(check), _result(_passed(check)), category=ExitCategory.SUCCESS)
        details = {1: _ReportDetail("disabled", "not_applicable", 0)}
    else:
        outcome = _outcome(None, None, known_empty=scope_kind == "empty")
        details = {}
    return replace(outcome, evidence_policy=_parse_evidence_policy()), details


def _candidate(outcome, details):
    # B12 starts with the disabled evidence case. Until the finalizer is
    # integrated, the existing v1 live path must remain unchanged.
    prepare = getattr(projection, "_prepare_v2_run_envelope", None)
    assert callable(prepare), "The approved v2 candidate projection is not implemented."
    return prepare(outcome, generated_at=_TIMESTAMP, details=details, report_status="disabled")


@pytest.mark.parametrize("scope_kind", ("complete", "empty", "unknown"))
def test_v2_closed_schema_and_owner_truth(scope_kind):
    outcome, details = _fixture(scope_kind)
    v1 = projection._prepare_run_envelope(outcome, generated_at=_TIMESTAMP)
    candidate = _candidate(outcome, details)
    assert set(candidate) == _TOP_KEYS
    assert type(candidate["artifact_version"]) is int
    assert candidate["artifact_version"] == 2
    assert candidate["artifact_refs"] == [{
        "artifact_type": "run_results", "artifact_version": 2, "root": "target",
        "path": "run_results.json", "invocation_id": outcome.run_id, "check_ref": None,
    }]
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
            None if scope_kind == "unknown"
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
                "status": "disabled", "coverage": "not_applicable", "exported_records": 0,
                "omissions": [], "reason_code": None, "artifact_ref": None,
            }
    assert primary == v1
    assert "private-" not in json.dumps(candidate, allow_nan=False)
    assert v1["artifact_version"] == 1


@pytest.mark.parametrize(
    "variant",
    ("version_bool", "version_float", "extra_key", "missing_key", "false_count",
     "wrong_primary", "foreign_ref", "duplicate_ref", "wrong_command", "unknown_count"),
)
def test_v2_rejects_mutated_candidate(variant):
    outcome, details = _fixture("unknown" if variant == "unknown_count" else "complete")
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
    else:
        candidate["evidence"]["detail_status_counts"] = dict(_COUNTS)
    with pytest.raises(ValueError, match="Invalid run result snapshot"):
        projection._validate_v2_run_envelope(
            candidate, outcome=outcome, details=details, report_status="disabled"
        )
