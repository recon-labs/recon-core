"""Private boundary between admitted checks and check-scoped native reads."""

from collections.abc import Callable, Mapping
from typing import Any, Protocol, runtime_checkable

from recon_core.adapters._aggregate_runtime import (
    _AggregateQueryExecutor,
    _AggregateRuntimePlan,
    _GroupedEvidenceResult,
)
from recon_core.adapters.base import BaseAdapter
from recon_core.adapters.models import QueryResult, Relation
from recon_core.artifacts import LoadedCompiledCheck, LoadedCompiledContractArtifact
from recon_core.check_engine.models import CheckResult
from recon_core.config._evidence_policy import _EvidencePolicy
from recon_core.evidence._budget import _CheckEvidenceBudget
from recon_core.evidence._models import _KeyEvidenceBatch, _KeyEvidenceRequest


class _BoundReader(_AggregateQueryExecutor, Protocol):
    def execute(self, query: str) -> QueryResult: ...


@runtime_checkable
class _KeyEvidenceReader(Protocol):
    """Optional private capability of the owned reader, never a public adapter API."""

    def _read_key_count(self, query: str) -> QueryResult: ...

    def _read_key_evidence(
        self, request: _KeyEvidenceRequest, policy: _EvidencePolicy, budget: _CheckEvidenceBudget
    ) -> _KeyEvidenceBatch | None: ...


@runtime_checkable
class _GroupedEvidenceReader(Protocol):
    """Optional same-evaluation aggregate capability on the owned reader."""

    def _read_grouped_evidence(
        self,
        operations: tuple[Mapping[str, Any], ...],
        plan: _AggregateRuntimePlan,
        policy: _EvidencePolicy,
        budget: _CheckEvidenceBudget,
    ) -> _GroupedEvidenceResult: ...


_BoundEvaluation = Callable[[Relation, Relation, _BoundReader], CheckResult]


class _BoundRunner(Protocol):
    def run(
        self,
        check: LoadedCompiledCheck,
        contract: LoadedCompiledContractArtifact,
        adapter: BaseAdapter,
        evaluate: _BoundEvaluation,
    ) -> CheckResult: ...
