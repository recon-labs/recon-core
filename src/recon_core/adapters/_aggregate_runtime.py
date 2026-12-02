"""Private typed aggregate transport contract, independent of SQL dialect."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any, Protocol

from recon_core.adapters.models import Relation, RenderedSql
from recon_core.evidence._models import _GroupedCandidate

_NumericValue = int | Decimal | float | None

_SCALAR_COLUMNS = ("source_aggregate_value", "target_aggregate_value", "aggregate_diff")
_SUMMARY_COLUMNS = (
    "total_group_count",
    "source_only_group_count",
    "target_only_group_count",
    "both_null_group_count",
    "null_mismatch_group_count",
    "valid_numeric_pair_count",
    "invalid_numeric_count",
    "min_signed_diff",
    "max_signed_diff",
)


class _NumericDomain(StrEnum):
    EXACT_INTEGER = "exact_integer"
    EXACT_DECIMAL = "exact_decimal"
    NATIVE_FLOAT = "native_float"


@dataclass(frozen=True, slots=True)
class _AggregateQueryResult:
    """One final row with verified numeric domains, not a public QueryResult."""

    columns: tuple[str, ...]
    domains: tuple[_NumericDomain, ...]
    row: tuple[_NumericValue, ...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class _GroupedEvidenceResult:
    domain: _NumericDomain
    summary: _AggregateQueryResult
    candidates: tuple[_GroupedCandidate, ...] = field(repr=False)
    cap: int
    fused: bool


class _AggregateQueryExecutor(Protocol):
    """Private collaborator using an already-open adapter connection."""

    def _execute_aggregate_query(
        self, query: str, *, expected_columns: tuple[str, ...]
    ) -> _AggregateQueryResult: ...


@dataclass(frozen=True, slots=True)
class _AggregateRuntimePlan:
    """Ordered private guards and a bounded final query for the proven domain."""

    type_guards: tuple[RenderedSql, ...] = field(repr=False)
    domain_guard: RenderedSql = field(repr=False)
    exact_query: RenderedSql = field(repr=False)
    floating_query: RenderedSql = field(repr=False)
    columns: tuple[str, ...]
    required_capabilities: tuple[str, ...]

    def domain_from_guard(self, result: _AggregateQueryResult) -> _NumericDomain:
        if (
            result.columns != ("numeric_domain",)
            or result.domains != (_NumericDomain.EXACT_INTEGER,)
            or len(result.row) != 1
            or type(result.row[0]) is not int
        ):
            raise ValueError("Invalid aggregate numeric domain proof.")
        domains = {
            1: _NumericDomain.EXACT_INTEGER,
            2: _NumericDomain.EXACT_DECIMAL,
            3: _NumericDomain.NATIVE_FLOAT,
        }
        domain = domains.get(result.row[0])
        if domain is None:
            raise ValueError("Invalid aggregate numeric domain proof.")
        return domain

    def final_query(self, domain: _NumericDomain | str) -> RenderedSql:
        if domain == _NumericDomain.NATIVE_FLOAT:
            return self.floating_query
        if domain in (_NumericDomain.EXACT_INTEGER, _NumericDomain.EXACT_DECIMAL):
            return self.exact_query
        raise ValueError("Unproven aggregate numeric domain.")


class _AggregateRuntimeRenderer(Protocol):
    adapter_type: str

    def render_plan(
        self,
        operations: tuple[Mapping[str, Any], ...],
        *,
        source_relation: Relation,
        target_relation: Relation,
    ) -> _AggregateRuntimePlan: ...

    def render_bound_grouped_plan(
        self,
        operations: tuple[Mapping[str, Any], ...],
        *,
        source_relation: Relation,
        target_relation: Relation,
    ) -> _AggregateRuntimePlan:
        """Render for owned bound execution with all ordered guards still required."""
        ...


class _InvalidAggregateGuardError(ValueError):
    """Ordered aggregate guards did not establish the required numeric proof."""


def _guard_integer(result: object, column: str) -> int:
    if (
        type(result) is not _AggregateQueryResult
        or type(result.columns) is not tuple
        or any(type(name) is not str for name in result.columns)
        or result.columns != (column,)
        or type(result.domains) is not tuple
        or len(result.domains) != 1
        or result.domains[0] is not _NumericDomain.EXACT_INTEGER
        or type(result.row) is not tuple
        or len(result.row) != 1
        or type(result.row[0]) is not int
    ):
        raise _InvalidAggregateGuardError
    return result.row[0]


def _prove_aggregate_domain(
    plan: _AggregateRuntimePlan, execute: Callable[..., _AggregateQueryResult]
) -> _NumericDomain:
    """Run the original ordered guards for either final comparison shape."""
    for guard in plan.type_guards:
        proof = execute(guard.sql, expected_columns=("type_check",))
        if _guard_integer(proof, "type_check") != 1:
            raise _InvalidAggregateGuardError
    proof = execute(plan.domain_guard.sql, expected_columns=("numeric_domain",))
    if _guard_integer(proof, "numeric_domain") not in (1, 2, 3):
        raise _InvalidAggregateGuardError
    return plan.domain_from_guard(proof)
