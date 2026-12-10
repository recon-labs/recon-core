"""Private evidence policy and invocation budget conformance."""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from recon_core.config import load_project_config
from recon_core.config._evidence_policy import (
    _EvidenceClass,
    _EvidenceLimits,
    _EvidenceMode,
    _EvidencePolicy,
    _EvidenceRequirement,
    _InvalidEvidencePolicyError,
    _parse_evidence_policy,
)
from recon_core.evidence._budget import (
    _candidate_limit,
    _EvidenceBudget,
    _EvidenceBudgetError,
    _logical_row_bytes,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ({}, _EvidencePolicy()),
        ({"report": "optional"}, _EvidencePolicy(report=_EvidenceRequirement.OPTIONAL)),
        (
            {"failure-details": "required", "data-classes": ["differences", "keys"]},
            _EvidencePolicy(
                failure_details=_EvidenceRequirement.REQUIRED,
                data_classes=(_EvidenceClass.KEYS, _EvidenceClass.DIFFERENCES),
            ),
        ),
        (
            {"mode": "terminal_only", "data-classes": []},
            _EvidencePolicy(mode=_EvidenceMode.TERMINAL_ONLY, data_classes=()),
        ),
        (
            {"limits": {"rows-per-check": 12, "bytes-per-run": 100}},
            _EvidencePolicy(limits=_EvidenceLimits(rows_per_check=12, bytes_per_run=100)),
        ),
    ],
)
def test_policy_validation_and_defaults(raw: object, expected: _EvidencePolicy) -> None:
    policy = _parse_evidence_policy(raw)
    assert policy == expected
    assert _parse_evidence_policy() == _EvidencePolicy()
    assert policy.permits(_EvidenceClass.KEYS) == (
        policy.failure_details is not _EvidenceRequirement.DISABLED
        and policy.mode is _EvidenceMode.LOCAL_ARTIFACTS
        and _EvidenceClass.KEYS in policy.data_classes
    )
    with pytest.raises(FrozenInstanceError):
        policy.report = _EvidenceRequirement.REQUIRED


@pytest.mark.parametrize(
    "raw",
    [
        None,
        [],
        True,
        "PRIVATE_CANARY",
        {"PRIVATE_CANARY": 1},
        {1: 2},
        {"mode": "table_sink"},
        {"mode": None},
        {"report": True},
        {"failure-details": "PRIVATE_CANARY"},
        {"report": None},
        {"mode": "terminal_only", "report": "optional"},
        {"mode": "terminal_only", "failure-details": "required"},
        {"failure-details": "optional", "data-classes": []},
        {"data-classes": "keys"},
        {"data-classes": None},
        {"data-classes": ["keys", "keys"]},
        {"data-classes": [True]},
        {"data-classes": ["PRIVATE_CANARY"]},
        {"limits": None},
        {"limits": {"PRIVATE_CANARY": 1}},
        {"limits": {"rows-per-check": 0}},
        {"limits": {"rows-per-check": -1}},
        {"limits": {"rows-per-run": True}},
        {"limits": {"bytes-per-check": 1.0}},
        {"limits": {"value-bytes": "1"}},
        {"limits": {"bytes-per-run": 2**63}},
    ],
)
@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_invalid_private_policy_is_safe(raw: object) -> None:
    with pytest.raises(_InvalidEvidencePolicyError) as caught:
        _parse_evidence_policy(raw)
    assert "PRIVATE_CANARY" not in str(caught.value)


def test_exact_policy_limits_and_class_restrictions() -> None:
    p = _parse_evidence_policy({"limits": {"rows-per-run": 2**63 - 1}})
    assert p.limits.rows_per_run == 2**63 - 1
    assert _EvidenceLimits() == _EvidenceLimits(100, 1000, 1048576, 8388608, 4096)
    p = _parse_evidence_policy({"failure-details": "optional", "data-classes": ["counts"]})
    assert p.permits(_EvidenceClass.COUNTS)
    assert not p.permits(_EvidenceClass.KEYS)
    assert not p.permits(_EvidenceClass.DIFFERENCES)
    assert not _parse_evidence_policy({"report": "required"}).permits(_EvidenceClass.COUNTS)
    with pytest.raises(_InvalidEvidencePolicyError):
        _EvidenceLimits(rows_per_check=True)


@pytest.mark.parametrize("partitions", [1, 5])
@pytest.mark.parametrize("width", [1, 32, 4096, 65536])
@pytest.mark.parametrize("available", [0, 1, 256, 1048576, 2**63 - 1])
@pytest.mark.parametrize("rows", [0, 1, 100, 1000])
def test_budget_reservations_and_cumulative_accounting(
    partitions: int, width: int, available: int, rows: int
) -> None:
    overhead = 17
    k = _candidate_limit(rows, available, width, overhead, partitions)
    assert 0 <= k <= rows
    if k:
        assert overhead + partitions * (k + 1) * width <= available
        assert k == rows or overhead + partitions * (k + 2) * width > available
    else:
        assert rows == 0 or overhead + partitions * 2 * width > available


def test_logical_overhead_and_invalid_arithmetic() -> None:
    assert _logical_row_bytes((40, 4096, 41, 5, 0)) == 9 + 5 * 9 + 40 + 4096 + 41 + 5
    with pytest.raises(_EvidenceBudgetError):
        _logical_row_bytes((True,))
    for args in ((1, 100, 0, 0, 1), (1, 100, 1, -1, 1), (1, 100, 1, 0, 2)):
        with pytest.raises(_EvidenceBudgetError):
            _candidate_limit(*args)


def test_consumed_and_retained_ledgers_are_independent() -> None:
    b = _EvidenceBudget(_EvidenceLimits(3, 4, 100, 150, 10))
    c = b.begin_check()
    assert c.remaining == (3, 100, 100)
    first = c.reserve_transport(80)
    c.settle_transport(first, 60)
    assert c.remaining == (3, 40, 100)
    second = c.reserve_transport(40)
    c.settle_transport(second, 40)
    assert c.remaining == (3, 0, 100)
    with pytest.raises(_EvidenceBudgetError):
        c.settle_transport(second, 0)
    c.finish(rows=2, encoded_bytes=80)
    d = b.begin_check()
    assert d.remaining == (2, 50, 70)
    d.finish(rows=0, encoded_bytes=0)
    e = b.begin_check()
    assert e.remaining == (2, 50, 70)
    e.finish(rows=2, encoded_bytes=70)
    f = b.begin_check()
    assert f.remaining == (0, 50, 0)
    f.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_discard_and_uncertain_consumption_do_not_refund_transport() -> None:
    b = _EvidenceBudget(_EvidenceLimits(3, 4, 100, 150, 10))
    c = b.begin_check()
    ticket = c.reserve_transport(80)
    with pytest.raises(_EvidenceBudgetError):
        c.settle_transport(ticket, 81)
    assert c.remaining == (3, 20, 100)
    with pytest.raises(_EvidenceBudgetError):
        c.reserve_transport(20)
    with pytest.raises(_EvidenceBudgetError):
        c.finish(rows=1, encoded_bytes=1)
    c.finish(rows=0, encoded_bytes=0)
    d = b.begin_check()
    assert d.remaining == (3, 70, 100)
    d.finish(rows=0, encoded_bytes=0)


def test_no_foreign_tickets_double_finish_or_partial_retention() -> None:
    b = _EvidenceBudget(_EvidenceLimits(2, 3, 50, 75, 10))
    c = b.begin_check()
    with pytest.raises(_EvidenceBudgetError):
        b.begin_check()
    ticket = c.reserve_transport(40)
    with pytest.raises(_EvidenceBudgetError):
        c.reserve_transport(1)
    with pytest.raises(_EvidenceBudgetError):
        c.settle_transport(object(), 0)
    c.settle_transport(ticket, 40)
    for rows, size in ((3, 1), (1, 51), (0, 1), (1, 0), (True, 1)):
        with pytest.raises(_EvidenceBudgetError):
            c.finish(rows=rows, encoded_bytes=size)
    assert c.remaining == (2, 10, 50)
    c.finish(rows=1, encoded_bytes=10)
    with pytest.raises(_EvidenceBudgetError):
        c.finish(rows=0, encoded_bytes=0)
    d = b.begin_check()
    t = d.reserve_transport(10)
    with pytest.raises(_EvidenceBudgetError):
        d.settle_transport(ticket, 0)
    d.settle_transport(t, 5)
    d.finish(rows=0, encoded_bytes=0)


def test_unsettled_or_uncertain_reservation_discards_retention() -> None:
    b = _EvidenceBudget(_EvidenceLimits(2, 3, 100, 150, 10))
    c = b.begin_check()
    ticket = c.reserve_transport(80)
    assert c.remaining == (2, 20, 100)
    c.settle_transport(ticket, None)
    with pytest.raises(_EvidenceBudgetError):
        c.finish(rows=1, encoded_bytes=1)
    c.finish(rows=0, encoded_bytes=0)
    d = b.begin_check()
    assert d.remaining == (2, 70, 100)
    d.reserve_transport(70)
    with pytest.raises(_EvidenceBudgetError):
        d.finish(rows=1, encoded_bytes=1)
    d.finish(rows=0, encoded_bytes=0)
    e = b.begin_check()
    assert e.remaining == (2, 0, 100)
    e.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("private-evidence-retention-exhaustion")
def test_exhausted_retention_prevents_new_transport_reservations() -> None:
    for rows, size in ((1, 1), (1, 100)):
        b = _EvidenceBudget(_EvidenceLimits(2, 1 if size == 1 else 2, 100, 100, 10))
        c = b.begin_check()
        c.finish(rows=rows, encoded_bytes=size)
        d = b.begin_check()
        with pytest.raises(_EvidenceBudgetError):
            d.reserve_transport(1)
        d.finish(rows=0, encoded_bytes=0)


@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_public_configuration_remains_closed(tmp_path: Path) -> None:
    project = tmp_path / "recon_project.yml"
    # M9.2 deliberately opens only the documented evidence mapping.
    project.write_text("name: fixture\nevidence:\n  failure-details: optional\n", encoding="utf-8")
    result = load_project_config(project)
    assert result.succeeded
    assert result.config is not None
    assert result.config._evidence_policy.failure_details is _EvidenceRequirement.OPTIONAL

    project.write_text("name: fixture\nevidence:\n  permissions: private\n", encoding="utf-8")
    result = load_project_config(project)
    assert not result.succeeded
    assert result.config is None
    assert result.diagnostics[0].message == "Unknown or invalid evidence setting."


@pytest.mark.regression_capture("private-evidence-policy-and-encoding")
def test_disabled_policy_never_authorizes_any_class() -> None:
    for raw in ({}, {"report": "required"}, {"mode": "terminal_only"}):
        policy = _parse_evidence_policy(raw)
        assert not any(policy.permits(kind) for kind in _EvidenceClass)
    for kind in _EvidenceClass:
        policy = _parse_evidence_policy(
            {"failure-details": "required", "data-classes": [kind.value]}
        )
        assert tuple(item for item in _EvidenceClass if policy.permits(item)) == (kind,)


def test_budget_reservation_header_and_verification_overhead() -> None:
    b = _EvidenceBudget(_EvidenceLimits(100, 100, 1000, 1000, 16))
    c = b.begin_check()
    metadata = c.reserve_transport(80)
    c.settle_transport(metadata, 60)
    rows, remaining, _ = c.remaining
    width = _logical_row_bytes((16, 40, 5))
    overhead = width * 2
    limit = _candidate_limit(rows, remaining, width, overhead, 5)
    assert limit == 0  # Two candidates per partition plus the summary/sentinel cannot fit.
    c.finish(rows=0, encoded_bytes=0)
    assert b.begin_check().remaining == (100, 940, 1000)
