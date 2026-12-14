"""Failure-unit semantics at the existing comparison owner boundaries."""

from dataclasses import replace
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from recon_core.adapters import ConnectionConfig, QueryResult, Relation
from recon_core.adapters._aggregate_runtime import (
    _SCALAR_COLUMNS,
    _SUMMARY_COLUMNS,
    _AggregateQueryResult,
    _NumericDomain,
)
from recon_core.adapters.duckdb import DuckDbAdapter, DuckDbSqlRenderer
from recon_core.artifacts import (
    LoadedCheckPlan,
    LoadedCompiledCheck,
    LoadedCompiledContractArtifact,
    LoadedCompiledEndpoint,
)
from recon_core.check_engine._evidence import _EvidenceCapture
from recon_core.check_engine.aggregate import _compare_aggregate_result, _grouped_failure_detail
from recon_core.check_engine.execution import _evaluate_row_count
from recon_core.check_engine.key_safety import (
    _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE,
    _evaluate_key_safety,
    _key_failure_detail,
)
from recon_core.check_engine.models import CheckStatus
from recon_core.check_engine.scan_budget import ScanBudgetDecision
from recon_core.config._evidence_policy import _EvidencePolicy, _parse_evidence_policy
from recon_core.evidence._encoding import _OmittedValue
from recon_core.evidence._models import (
    _EvidenceCoverage,
    _GroupCategory,
    _GroupedCandidate,
    _InvalidFailureEvidenceError,
    _KeyCandidate,
    _KeyUnit,
    _SummaryUnit,
)


def _policy(*classes: str) -> _EvidencePolicy:
    raw: dict[str, object] = {"failure-details": "optional"}
    if classes:
        raw["data-classes"] = list(classes)
    return _parse_evidence_policy(raw)


def _check(kind: str) -> LoadedCompiledCheck:
    if kind == "row_count_diff":
        operations = (
            {"type": "row_count", "side": "source"},
            {"type": "row_count", "side": "target"},
            {"type": "compare_counts"},
        )
    elif kind in _EXPECTED_KEY_OPERATION_BY_CHECK_TYPE:
        operations = (
            {
                **_EXPECTED_KEY_OPERATION_BY_CHECK_TYPE[kind],
                "identity": {"kind": "grain", "keys": ["row_count", "key_1"]},
            },
        )
    else:
        operations = ()
    return LoadedCompiledCheck(
        id="check.fixture.contract.test",
        name="test",
        check_type=kind,
        contract_name="contract",
        plan=LoadedCheckPlan(id="plan.fixture.contract.test", operations=operations),
    )


def _contract() -> LoadedCompiledContractArtifact:
    return LoadedCompiledContractArtifact(
        path=Path("contract.yml"),
        project_name="fixture",
        project_version=None,
        contract_id="contract.fixture.contract",
        contract_name="contract",
        source_file="contracts/contract.yml",
        source=LoadedCompiledEndpoint(connection="warehouse", relation="main.s"),
        target=LoadedCompiledEndpoint(connection="warehouse", relation="main.t"),
    )


@pytest.mark.regression_capture("private-failure-unit-semantics")
@pytest.mark.parametrize(
    "row,classes,status,expected",
    [
        ((7, 9, -2), ("counts",), CheckStatus.FAIL, _SummaryUnit(7, 9, _OmittedValue.POLICY)),
        (
            (7, 9, -2),
            ("differences",),
            CheckStatus.FAIL,
            _SummaryUnit(_OmittedValue.POLICY, _OmittedValue.POLICY, -2),
        ),
        ((7, 9, -2), ("keys",), CheckStatus.FAIL, None),
        ((7, 7, 0), ("counts",), CheckStatus.PASS, None),
        ((7, 9, 2), ("counts",), CheckStatus.ERROR, None),
        ((-1, 9, -10), ("counts",), CheckStatus.FAIL, None),
        ((True, 9, -8), ("counts",), CheckStatus.ERROR, None),
    ],
)
def test_row_count_failure_facts_do_not_change_primary_result(
    row: tuple[object, ...],
    classes: tuple[str, ...],
    status: CheckStatus,
    expected: _SummaryUnit | None,
) -> None:
    check = _check("row_count_diff")
    capture = _EvidenceCapture(check, _policy(*classes))
    queries = []

    def read(sql: str) -> QueryResult:
        queries.append(sql)
        return QueryResult(
            columns=("source_row_count", "target_row_count", "row_count_diff"),
            rows=(row,),
            row_count=1,
        )

    args = {
        "renderer": DuckDbSqlRenderer(),
        "source_relation": Relation("s", "main"),
        "target_relation": Relation("t", "main"),
        "read": read,
        "bound": True,
    }
    adapter = DuckDbAdapter(connection=ConnectionConfig(name="warehouse", type="duckdb"))
    baseline = _evaluate_row_count(check, _contract(), adapter, **args)
    actual = _evaluate_row_count(check, _contract(), adapter, evidence=capture, **args)
    assert actual == baseline
    assert actual.status is status
    assert len(queries) == 2
    assert queries[0] == queries[1]
    if expected is None:
        assert capture.detail is None or not capture.detail.units
    else:
        assert capture.detail is not None
        assert capture.detail.units == (expected,)
        assert capture.detail.coverage is _EvidenceCoverage.COMPLETE
    assert actual.artifact_refs == ()
    assert actual.sink_refs == ()


@pytest.mark.regression_capture("private-failure-unit-semantics")
@pytest.mark.parametrize("kind", tuple(_EXPECTED_KEY_OPERATION_BY_CHECK_TYPE))
@pytest.mark.parametrize("count", (0, 3, -1))
def test_key_failure_unit_and_prerequisite_semantics(kind: str, count: int) -> None:
    check = _check(kind)
    capture = _EvidenceCapture(check, _policy("counts"))
    queries = []

    def read(sql: str) -> QueryResult:
        queries.append(sql)
        return QueryResult(columns=("failure_count",), rows=((count,),), row_count=1)

    adapter = DuckDbAdapter(connection=ConnectionConfig(name="warehouse", type="duckdb"))
    kwargs = {
        "scan_budget_decision": ScanBudgetDecision(True, "bounded_local", "Allowed"),
        "renderer": DuckDbSqlRenderer(),
        "source_relation": Relation("s", "main"),
        "target_relation": Relation("t", "main"),
        "read": read,
        "bound": True,
    }
    baseline = _evaluate_key_safety(check, _contract(), adapter, **kwargs)
    actual = _evaluate_key_safety(check, _contract(), adapter, evidence=capture, **kwargs)
    assert actual == baseline
    assert len(queries) == 2 and queries[0] == queries[1]
    if count > 0:
        assert capture.detail is not None
        assert capture.detail.total_units == count
        assert capture.detail.units == ()
        assert capture.detail.coverage is _EvidenceCoverage.UNKNOWN
    else:
        assert capture.detail is None


@pytest.mark.parametrize("kind", tuple(_EXPECTED_KEY_OPERATION_BY_CHECK_TYPE))
def test_key_units_use_positional_identity_and_actual_occurrence_count(kind: str) -> None:
    duplicate = kind.startswith("duplicate")
    null = kind.startswith("null")
    candidate = _KeyCandidate(
        (None if null else 5, "private-key"),
        7 if duplicate else None,
    )
    detail = _key_failure_detail(
        _check(kind), _policy("keys"), total=1, candidates=(candidate,), cap=1
    )
    assert detail.total_units is _OmittedValue.POLICY
    assert detail.units == (_KeyUnit(candidate.keys, _OmittedValue.POLICY if duplicate else None),)
    assert detail.coverage is _EvidenceCoverage.COMPLETE
    assert "private-key" not in repr(detail)
    assert "private-key" not in repr(candidate)
    limited = _key_failure_detail(_check(kind), _policy(), total=3, candidates=(candidate,), cap=1)
    assert limited.total_units == 3
    assert limited.coverage is _EvidenceCoverage.TRUNCATED
    if duplicate:
        assert limited.units == (_KeyUnit(candidate.keys, 7),)


@pytest.mark.parametrize(
    "kind,candidate",
    [
        ("null_source_keys", _KeyCandidate((1, 2))),
        ("duplicate_source_keys", _KeyCandidate((None, 2), 2)),
        ("duplicate_target_keys", _KeyCandidate((1, 2), 1)),
        ("duplicate_target_keys", _KeyCandidate((1, 2), True)),
        ("missing_keys", _KeyCandidate((1, None))),
        ("extra_keys", _KeyCandidate((1, 2), 4)),
        ("extra_keys", _KeyCandidate((1,))),
        ("extra_keys", _KeyCandidate((1, object()))),
    ],
)
def test_key_units_reject_malformed_native_candidates(kind: str, candidate: _KeyCandidate) -> None:
    with pytest.raises(_InvalidFailureEvidenceError):
        _key_failure_detail(_check(kind), _policy(), total=1, candidates=(candidate,), cap=1)


def test_key_unit_cap_and_policy_omissions() -> None:
    check = _check("duplicate_source_keys")
    candidate = _KeyCandidate((1, "private-key"), 2)
    detail = _key_failure_detail(check, _policy("counts"), total=1, candidates=(candidate,), cap=1)
    assert detail.units == (_KeyUnit((_OmittedValue.POLICY, _OmittedValue.POLICY), 2),)
    for candidates in ((), (candidate, candidate)):
        with pytest.raises(_InvalidFailureEvidenceError):
            _key_failure_detail(check, _policy(), total=1, candidates=candidates, cap=1)


@pytest.mark.regression_capture("private-failure-unit-semantics")
@pytest.mark.parametrize(
    "row,domain,tolerance,status",
    [
        ((100, 80, 20), _NumericDomain.EXACT_INTEGER, "19", CheckStatus.FAIL),
        ((100, 80, 20), _NumericDomain.EXACT_INTEGER, "20", CheckStatus.PASS),
        ((None, None, None), _NumericDomain.EXACT_INTEGER, "0", CheckStatus.PASS),
        ((None, 10, None), _NumericDomain.EXACT_INTEGER, "0", CheckStatus.FAIL),
        ((10, None, None), _NumericDomain.EXACT_INTEGER, "0", CheckStatus.FAIL),
        ((10, 8, 3), _NumericDomain.EXACT_INTEGER, "0", CheckStatus.ERROR),
        (
            (
                Decimal("12345678901234567890.123"),
                Decimal("0.001"),
                Decimal("12345678901234567890.122"),
            ),
            _NumericDomain.EXACT_DECIMAL,
            "0",
            CheckStatus.FAIL,
        ),
        (
            (0.3, 0.1, 0.3 - 0.1),
            _NumericDomain.NATIVE_FLOAT,
            "0.19999999999999997",
            CheckStatus.FAIL,
        ),
        (
            (0.3, 0.1, 0.3 - 0.1),
            _NumericDomain.NATIVE_FLOAT,
            "0.19999999999999998",
            CheckStatus.PASS,
        ),
        ((float("inf"), 1.0, float("inf")), _NumericDomain.NATIVE_FLOAT, "0", CheckStatus.ERROR),
    ],
)
def test_scalar_and_grouped_evidence_preserve_numeric_truth(
    row: tuple, domain: _NumericDomain, tolerance: str, status: CheckStatus
) -> None:
    check = _check("sum_diff")
    capture = _EvidenceCapture(check, _policy("aggregates"))
    raw = _AggregateQueryResult(_SCALAR_COLUMNS, (domain,) * 3, row)
    with localcontext() as context:
        context.prec = 2
        actual = _compare_aggregate_result(
            check,
            _contract(),
            raw,
            domain=domain,
            tolerance=Decimal(tolerance),
            evidence=capture,
        )
    assert actual == _compare_aggregate_result(
        check, _contract(), raw, domain=domain, tolerance=Decimal(tolerance)
    )
    assert actual.status is status
    if status is CheckStatus.FAIL:
        assert capture.detail is not None
        assert capture.detail.units == (_SummaryUnit(row[0], row[1], _OmittedValue.POLICY),)
    else:
        assert capture.detail is None
    assert actual.source_value is None and actual.target_value is None


def _candidate(
    category: _GroupCategory,
    key: int,
    source: int | None,
    target: int | None,
    diff: int | None,
) -> _GroupedCandidate:
    return _GroupedCandidate(
        (key,),
        category,
        category is not _GroupCategory.TARGET_ONLY,
        category is not _GroupCategory.SOURCE_ONLY,
        source,
        target,
        diff,
    )


def test_grouped_candidates_use_all_five_partitions_and_actual_tolerance() -> None:
    rows = (
        _candidate(_GroupCategory.SOURCE_ONLY, 1, None, None, None),
        _candidate(_GroupCategory.TARGET_ONLY, 2, None, 4, None),
        _candidate(_GroupCategory.NULL_MISMATCH, 3, None, 5, None),
        _candidate(_GroupCategory.VALID, 4, 1, 10, -9),
        _candidate(_GroupCategory.VALID, 5, 2, 7, -5),
        _candidate(_GroupCategory.VALID, 6, 10, 2, 8),
        _candidate(_GroupCategory.VALID, 7, 7, 2, 5),
    )
    summary = (9, 1, 1, 1, 1, 5, 0, -9, 8)
    detail = _grouped_failure_detail(
        summary,
        _NumericDomain.EXACT_INTEGER,
        Decimal(5),
        _policy(),
        rows,
        key_count=1,
        cap=10,
    )
    assert detail.coverage is _EvidenceCoverage.COMPLETE
    assert detail.total_units == 5
    assert tuple(unit.keys for unit in detail.units) == ((1,), (2,), (3,), (4,), (6,))
    truncated = _grouped_failure_detail(
        summary,
        _NumericDomain.EXACT_INTEGER,
        Decimal(5),
        _policy(),
        rows,
        key_count=1,
        cap=2,
    )
    assert truncated.coverage is _EvidenceCoverage.TRUNCATED
    assert truncated.total_units is _OmittedValue.UNKNOWN
    assert len(truncated.units) == 2


@pytest.mark.parametrize(
    "summary,candidates",
    [
        ((2, 1, 0, 0, 0, 0, 1, None, None), ()),
        ((1, 1, 0, 0, 0, 0, 0, None, None), ()),
        ((1, 0, 0, 0, 0, 1, 0, 2, 2), (_candidate(_GroupCategory.VALID, 1, 5, 2, 2),)),
        (
            (1, 0, 0, 0, 0, 1, 0, 2, 2),
            (
                _candidate(_GroupCategory.VALID, 1, 4, 2, 2),
                _candidate(_GroupCategory.VALID, 2, 4, 2, 2),
            ),
        ),
        ((1, 0, 0, 0, 0, 1, 0, 2, 2), (_candidate(_GroupCategory.VALID, 1, 3, 2, 1),)),
        (
            (1, 1, 0, 0, 0, 0, 0, None, None),
            (
                replace(
                    _candidate(_GroupCategory.SOURCE_ONLY, 1, 3, None, None), target_present=True
                ),
            ),
        ),
    ],
)
def test_grouped_candidates_reject_invalid_summary_and_inconsistent_facts(
    summary: tuple, candidates: tuple[_GroupedCandidate, ...]
) -> None:
    with pytest.raises(_InvalidFailureEvidenceError):
        _grouped_failure_detail(
            summary,
            _NumericDomain.EXACT_INTEGER,
            Decimal(0),
            _policy(),
            candidates,
            key_count=1,
            cap=1,
        )


def test_grouped_summary_is_not_a_failure_example_without_candidates() -> None:
    check = _check("grouped_aggregate_diff")
    capture = _EvidenceCapture(check, _policy())
    domain = _NumericDomain.EXACT_INTEGER
    summary = _AggregateQueryResult(
        _SUMMARY_COLUMNS, (domain,) * 9, (1, 1, 0, 0, 0, 0, 0, None, None)
    )
    result = _compare_aggregate_result(
        check, _contract(), summary, domain=domain, tolerance=Decimal(0), evidence=capture
    )
    assert result.status is CheckStatus.FAIL
    assert capture.detail is None or capture.detail.units == ()


def test_disabled_capture_never_retains_values() -> None:
    check = _check("sum_diff")
    capture = _EvidenceCapture(check, _parse_evidence_policy())
    domain = _NumericDomain.EXACT_INTEGER
    result = _compare_aggregate_result(
        check,
        _contract(),
        _AggregateQueryResult(_SCALAR_COLUMNS, (domain,) * 3, (5, 2, 3)),
        domain=domain,
        tolerance=Decimal(0),
        evidence=capture,
    )
    assert result.status is CheckStatus.FAIL
    assert capture.detail is None


@pytest.mark.regression_capture("private-failure-unit-semantics")
def test_grouped_native_float_threshold_and_policy_omissions() -> None:
    domain = _NumericDomain.NATIVE_FLOAT
    difference = 0.3 - 0.1
    candidate = _GroupedCandidate(
        ("sensitive-group",), _GroupCategory.VALID, True, True, 0.3, 0.1, difference
    )
    summary = (1, 0, 0, 0, 0, 1, 0, difference, difference)
    detail = _grouped_failure_detail(
        summary,
        domain,
        Decimal("0.19999999999999997"),
        _policy("differences"),
        (candidate,),
        key_count=1,
        cap=1,
    )
    assert detail.coverage is _EvidenceCoverage.COMPLETE
    assert detail.total_units is _OmittedValue.POLICY
    unit = detail.units[0]
    assert unit.keys == (_OmittedValue.POLICY,)
    assert unit.category is _GroupCategory.OUTSIDE_TOLERANCE
    assert unit.source is _OmittedValue.POLICY
    assert unit.target is _OmittedValue.POLICY
    assert unit.difference == difference
    assert "sensitive-group" not in repr(detail)
    assert "sensitive-group" not in repr(candidate)
    with pytest.raises(_InvalidFailureEvidenceError):
        _grouped_failure_detail(
            summary,
            domain,
            Decimal("0.19999999999999998"),
            _policy(),
            (candidate,),
            key_count=1,
            cap=1,
        )


@pytest.mark.regression_capture("private-failure-unit-semantics")
def test_key_width_omission_does_not_establish_a_null_key() -> None:
    check = _check("null_source_keys")
    with pytest.raises(_InvalidFailureEvidenceError):
        _key_failure_detail(
            check,
            _policy(),
            total=1,
            candidates=(_KeyCandidate((_OmittedValue.WIDTH, "non-null")),),
            cap=1,
        )
    detail = _key_failure_detail(
        check,
        _policy("keys"),
        total=1,
        candidates=(_KeyCandidate((None, _OmittedValue.WIDTH)),),
        cap=1,
    )
    assert detail.units == (_KeyUnit((None, _OmittedValue.WIDTH)),)
    assert detail.coverage is _EvidenceCoverage.COMPLETE


@pytest.mark.regression_capture("private-failure-unit-semantics")
@pytest.mark.parametrize("kind", ("null_source_keys", "null_target_keys"))
def test_unsupported_key_omission_does_not_establish_a_null_key(kind: str) -> None:
    check = _check(kind)
    with pytest.raises(_InvalidFailureEvidenceError):
        _key_failure_detail(
            check,
            _policy(),
            total=1,
            candidates=(_KeyCandidate((_OmittedValue.UNSUPPORTED, "non-null")),),
            cap=1,
        )
    detail = _key_failure_detail(
        check,
        _policy("keys"),
        total=1,
        candidates=(_KeyCandidate((None, _OmittedValue.UNSUPPORTED)),),
        cap=1,
    )
    assert detail.units == (_KeyUnit((None, _OmittedValue.UNSUPPORTED)),)
    assert detail.coverage is _EvidenceCoverage.COMPLETE


def test_pending_capture_is_bound_to_original_check_instance() -> None:
    check = _check("sum_diff")
    capture = _EvidenceCapture(check, _policy())
    domain = _NumericDomain.EXACT_INTEGER
    raw = _AggregateQueryResult(_SCALAR_COLUMNS, (domain,) * 3, (5, 2, 3))
    with pytest.raises(_InvalidFailureEvidenceError, match="ownership"):
        _compare_aggregate_result(
            replace(check),
            _contract(),
            raw,
            domain=domain,
            tolerance=Decimal(0),
            evidence=capture,
        )
    assert capture.detail is None
    result = _compare_aggregate_result(
        check, _contract(), raw, domain=domain, tolerance=Decimal(0), evidence=capture
    )
    assert result.status is CheckStatus.FAIL
    with pytest.raises(_InvalidFailureEvidenceError, match="not available"):
        _compare_aggregate_result(
            check, _contract(), raw, domain=domain, tolerance=Decimal(0), evidence=capture
        )


def test_unbound_row_count_never_retains_private_evidence() -> None:
    check = _check("row_count_diff")
    capture = _EvidenceCapture(check, _policy())

    def read(sql: str) -> QueryResult:
        return QueryResult(
            columns=("source_row_count", "target_row_count", "row_count_diff"),
            rows=((5, 2, 3),),
            row_count=1,
        )

    result = _evaluate_row_count(
        check,
        _contract(),
        DuckDbAdapter(connection=ConnectionConfig(name="warehouse", type="duckdb")),
        renderer=DuckDbSqlRenderer(),
        source_relation=Relation("s", "main"),
        target_relation=Relation("t", "main"),
        read=read,
        evidence=capture,
    )
    assert result.status is CheckStatus.FAIL
    assert capture.detail is None


@pytest.mark.regression_capture("private-failure-unit-semantics")
@pytest.mark.parametrize(
    "kind",
    ("duplicate_source_keys", "duplicate_target_keys", "missing_keys", "extra_keys"),
)
def test_key_candidates_reject_repeated_visible_distinct_identity(kind: str) -> None:
    duplicate = kind.startswith("duplicate")
    first = _KeyCandidate((1, "a"), 2 if duplicate else None)
    different = _KeyCandidate((2, "a"), 3 if duplicate else None)
    repeated = _KeyCandidate((1, "a"), 3 if duplicate else None)
    check = _check(kind)
    assert (
        _key_failure_detail(
            check, _policy(), total=2, candidates=(first, different), cap=2
        ).coverage
        is _EvidenceCoverage.COMPLETE
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _key_failure_detail(check, _policy(), total=2, candidates=(first, repeated), cap=2)


@pytest.mark.regression_capture("private-failure-unit-semantics")
@pytest.mark.parametrize("kind", ("null_source_keys", "null_target_keys", "missing_keys"))
def test_key_candidates_preserve_repeated_rows_and_omitted_identities(kind: str) -> None:
    key = (None, "a") if kind.startswith("null") else (1, _OmittedValue.WIDTH)
    candidate = _KeyCandidate(key)
    detail = _key_failure_detail(
        _check(kind), _policy(), total=2, candidates=(candidate, candidate), cap=2
    )
    assert len(detail.units) == 2
    assert detail.coverage is _EvidenceCoverage.COMPLETE


@pytest.mark.regression_capture("private-failure-unit-semantics")
@pytest.mark.parametrize("cross_partition", (False, True))
def test_grouped_candidates_reject_repeated_visible_distinct_identity(
    cross_partition: bool,
) -> None:
    first = _candidate(_GroupCategory.SOURCE_ONLY, 1, 3, None, None)
    category = _GroupCategory.TARGET_ONLY if cross_partition else _GroupCategory.SOURCE_ONLY
    second = (
        _candidate(category, 2, None, 4, None)
        if cross_partition
        else _candidate(category, 2, 4, None, None)
    )
    summary = (
        (2, 1, 1, 0, 0, 0, 0, None, None) if cross_partition else (2, 2, 0, 0, 0, 0, 0, None, None)
    )
    kwargs = {"key_count": 1, "cap": 2}
    assert (
        _grouped_failure_detail(
            summary, _NumericDomain.EXACT_INTEGER, Decimal(0), _policy(), (first, second), **kwargs
        ).coverage
        is _EvidenceCoverage.COMPLETE
    )
    with pytest.raises(_InvalidFailureEvidenceError):
        _grouped_failure_detail(
            summary,
            _NumericDomain.EXACT_INTEGER,
            Decimal(0),
            _policy(),
            (first, replace(second, keys=first.keys)),
            **kwargs,
        )


@pytest.mark.regression_capture("private-failure-unit-semantics")
def test_grouped_candidates_preserve_repeated_omitted_identities() -> None:
    candidate = replace(
        _candidate(_GroupCategory.SOURCE_ONLY, 1, 3, None, None),
        keys=(_OmittedValue.WIDTH,),
    )
    detail = _grouped_failure_detail(
        (2, 2, 0, 0, 0, 0, 0, None, None),
        _NumericDomain.EXACT_INTEGER,
        Decimal(0),
        _policy(),
        (candidate, candidate),
        key_count=1,
        cap=2,
    )
    assert detail.coverage is _EvidenceCoverage.COMPLETE
    assert len(detail.units) == 2
