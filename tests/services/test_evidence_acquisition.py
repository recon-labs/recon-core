"""Invocation-owned evidence retention, without public artifact changes."""

import csv
import io
from pathlib import Path
from threading import Event

import pytest

from recon_core.adapters.duckdb import _bound_execution as binding
from recon_core.check_engine import CheckStatus
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.diagnostics import Diagnostic
from recon_core.evidence._models import _EvidenceCoverage
from recon_core.services import RunService
from recon_core.services._run_result_projection import _prepare_run_envelope
from recon_core.services.results import ExitCategory
from tests.services._run_service_fixtures import (
    _all_key_safety_checks,
    _compiled_check_payload,
    _duckdb_module,
    _write_duckdb_key_safety_tables,
    row_count_plan,
    write_compiled_checks,
    write_duckdb_key_safety_run_inputs,
)


def _aggregate(*, grouped: bool) -> dict[str, object]:
    groups = ["customer_id", "month"] if grouped else []
    kind = "grouped_aggregate_diff" if grouped else "sum_diff"
    operation = "grouped_aggregate" if grouped else "aggregate"
    operations: list[dict[str, object]] = [
        {"type": operation, "side": side, "aggregate": "sum", "column": "revenue"}
        for side in ("source", "target")
    ]
    if grouped:
        for item in operations:
            item["group_by"] = groups
    operations.append({"type": "compare_grouped_aggregates" if grouped else "compare_aggregates"})
    check = _compiled_check_payload(
        check_id=f"check.ecommerce_recon.customer_revenue.{kind}",
        name=kind,
        check_type=kind,
        operations=operations,
        required_capabilities=[operation],
        metric={"type": "sum", "column": "revenue", "group_by": groups},
    )
    requirements = check["requirements"]
    assert isinstance(requirements, dict)
    requirements["required_columns"] = ["revenue", *groups]
    requirements["required_metrics"] = [kind]
    return check


@pytest.fixture
def project(tmp_path: Path) -> Path:
    database = tmp_path / "warehouse.duckdb"
    duckdb = _duckdb_module()
    columns = ("customer_id integer", "month varchar", "revenue bigint")
    _write_duckdb_key_safety_tables(
        duckdb,
        database,
        source_rows=(
            (1, "private-canary", 7),
            (1, "private-canary", 3),
            (None, "month", 1),
            (3, "source", 4),
        ),
        target_rows=((4, "target", 1), (4, "target", 2), (None, "month", 2)),
        source_column_definitions=columns,
        target_column_definitions=columns,
    )
    write_duckdb_key_safety_run_inputs(
        tmp_path,
        database,
        checks=[
            _compiled_check_payload(operations=row_count_plan()),
            *_all_key_safety_checks(keys=("customer_id", "month")),
            _aggregate(grouped=False),
            _aggregate(grouped=True),
        ],
    )
    return tmp_path


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_cumulative_private_budget_and_no_extra_disabled_calls(project: Path) -> None:
    service = RunService(start_path=project)
    before = (project / "warehouse.duckdb").read_bytes()
    baseline = service._execute_invocation()
    assert baseline.evidence is None
    assert baseline.run_result is not None
    checks = baseline.run_result.contract_results[0].check_results
    assert len(checks) == 9
    assert all(check.status is CheckStatus.FAIL and check.executed for check in checks)

    disabled = service._execute_invocation(evidence_policy=_parse_evidence_policy())
    assert disabled.evidence is None
    assert disabled.execution_facts == baseline.execution_facts

    policy = _parse_evidence_policy(
        {"failure-details": "optional", "limits": {"rows-per-run": 2, "rows-per-check": 1}}
    )
    outcome = service._execute_invocation(evidence_policy=policy)
    assert outcome.run_result is not None
    assert outcome.scope_facts.complete is True
    assert outcome.run_result.contract_results[0].check_results == checks
    assert outcome.evidence is not None
    assert outcome.evidence.policy == policy
    records = outcome.evidence.records
    assert tuple(record.check_ref for record in records) == tuple(range(1, 10))
    assert tuple(len(record.detail.units) for record in records) == (1, 1, 0, 0, 0, 0, 0, 0, 0)
    assert records[2].detail.coverage is _EvidenceCoverage.UNKNOWN
    assert sum(record.encoded_bytes for record in records[2:]) == 0
    assert outcome.execution_facts.attempted_check_count == 9
    assert (project / "warehouse.duckdb").read_bytes() == before
    assert not (project / "target" / "evidence").exists()
    assert not (project / "reports").exists()
    assert not (project / "target" / "run_results.json").exists()
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        (
            "invocation_id",
            "check_ref",
            "encoding_version",
            "check_type",
            "total_failure_units",
            "source",
            "target",
            "difference",
        )
    )
    writer.writerow(
        (outcome.run_id, "1", "1", "row_count_diff", "int:1", "int:4", "int:3", "int:1")
    )
    assert records[0].encoded_bytes == len(stream.getvalue().encode("utf-8"))


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_unavailable_evidence_preserves_primary_outcome_and_privacy(project: Path) -> None:
    service = RunService(start_path=project)
    policy = _parse_evidence_policy(
        {"failure-details": "required", "limits": {"bytes-per-check": 1}}
    )
    outcome = service._execute_invocation(evidence_policy=policy)
    assert outcome.service_result.exit_category is ExitCategory.CHECK_FAILURE
    assert outcome.evidence is not None
    assert outcome.evidence.policy == policy
    assert len(outcome.evidence.records) == 9
    assert all(
        record.encoded_bytes == 0 and not record.detail.units for record in outcome.evidence.records
    )
    assert all(
        record.detail.coverage is _EvidenceCoverage.UNKNOWN for record in outcome.evidence.records
    )
    assert outcome.execution_facts == service._execute_invocation().execution_facts
    full = service._execute_invocation(
        evidence_policy=_parse_evidence_policy({"failure-details": "optional"})
    )
    assert full.evidence is not None
    assert len(full.evidence.records) == 9
    assert all(record.detail.units for record in full.evidence.records)
    snapshot = _prepare_run_envelope(full, generated_at=full.finished_at)
    assert snapshot["artifact_version"] == 1
    assert "evidence" not in snapshot
    assert "private-canary" not in repr(snapshot)
    assert "private-canary" not in repr(full)
    assert "private-canary" not in repr(full.evidence)


@pytest.mark.parametrize("phase", ("cleanup_failure", "cancel_during_cleanup"))
@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_stop_cleanup_and_private_handoff(
    project: Path, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    event = Event()
    close = binding._OwnedDuckDbSession.close
    closed = 0

    def fault(session: binding._OwnedDuckDbSession) -> tuple[Diagnostic, ...]:
        nonlocal closed
        diagnostics = close(session)
        closed += 1
        if closed == 2:
            if phase == "cancel_during_cleanup":
                event.set()
            else:
                diagnostics += (
                    binding._diagnostic("RC_ADAPTER_CLOSE_FAILED", "Read-only cleanup failed."),
                )
        return diagnostics

    monkeypatch.setattr(binding._OwnedDuckDbSession, "close", fault)
    outcome = RunService(start_path=project)._execute_invocation(
        cancel_event=event,
        evidence_policy=_parse_evidence_policy({"failure-details": "optional"}),
    )
    assert outcome.evidence is not None
    assert outcome.service_result.exit_category is ExitCategory.RUNTIME_ERROR
    assert outcome.run_result is not None
    records = outcome.evidence.records
    assert records[0].check_ref == 1 and records[0].detail.units
    assert 2 not in {record.check_ref for record in records}
    if phase == "cancel_during_cleanup":
        assert tuple(record.check_ref for record in records) == (1,)
        assert outcome.stop_cause is not None
        assert closed == 2
    else:
        assert tuple(record.check_ref for record in records) == (1, 3, 4, 5, 6, 7, 8, 9)
        assert closed == 9


@pytest.mark.regression_capture("invocation-owned-evidence-handoff")
def test_prerequisite_execution_order_charges_budget_but_seals_plan_order(project: Path) -> None:
    first = _compiled_check_payload(check_id="first", name="first", operations=row_count_plan())
    second = _compiled_check_payload(check_id="second", name="second", operations=row_count_plan())
    # The existing scheduler resolves the prerequisite first. Its failure blocks first.
    first["prerequisites"] = ["second"]
    write_compiled_checks(project, checks=[first, second])
    outcome = RunService(start_path=project)._execute_invocation(
        evidence_policy=_parse_evidence_policy(
            {"failure-details": "optional", "limits": {"rows-per-run": 1}}
        ),
    )
    assert outcome.run_result is not None
    assert outcome.scope_facts.complete is True
    assert outcome.evidence is not None
    assert tuple(record.check_ref for record in outcome.evidence.records) == (2,)
    assert outcome.evidence.records[0].detail.units
