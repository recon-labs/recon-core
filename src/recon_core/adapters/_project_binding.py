"""Private adapter-neutral project binding contract and built-in dispatch."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

from recon_core._run_control import _RunControl
from recon_core.adapters._aggregate_runtime import (
    _AggregateQueryResult,
    _AggregateRuntimePlan,
    _GroupedEvidenceResult,
)
from recon_core.adapters.models import QueryResult, Relation
from recon_core.config._evidence_policy import _EvidencePolicy
from recon_core.config._local_resource_policy import _LocalResourcePolicy
from recon_core.diagnostics import Diagnostic, DiagnosticSeverity
from recon_core.diagnostics._run_projection import _with_run_projection
from recon_core.evidence._budget import _CheckEvidenceBudget
from recon_core.evidence._models import _KeyEvidenceBatch, _KeyEvidenceRequest
from recon_core.profiles import ConnectionConfig

# Temporary compatibility limit, not a calibrated resource ceiling.
_MAX_BOUNDED_LOCAL_DUCKDB_BYTES = 64 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class _LocalFileIdentity:
    path: Path
    device: int
    inode: int
    size: int
    modified_ns: int


def _exceeds_authored_footprint(identity: _LocalFileIdentity, policy: _LocalResourcePolicy) -> bool:
    limit = policy.max_database_bytes
    return limit is not None and identity.size > limit


class _BoundSessionError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.diagnostic = _diagnostic(code, message)


def _diagnostic(code: str, message: str) -> Diagnostic:
    """Construct a native-owner diagnostic from the fixed internal failure wording."""
    diagnostic = Diagnostic(
        code=code,
        severity=DiagnosticSeverity.ERROR,
        message=message,
        resource_type="adapter",
    )
    return _with_run_projection(diagnostic, diagnostic)


def _proof_error() -> _BoundSessionError:
    return _BoundSessionError(
        "RC_RUNTIME_BINDING_PROOF_FAILED", "Execution binding could not be verified."
    )


@dataclass(frozen=True, slots=True)
class _BindingScope:
    check_id: str = field(repr=False)
    operation: str
    source: Relation = field(repr=False)
    target: Relation = field(repr=False)


@dataclass(frozen=True, slots=True, eq=False)
class _BindingLease:
    """Identity-only proof owned by one single-use transaction."""

    scope: _BindingScope = field(repr=False)


class _InvalidAggregateResultError(ValueError):
    """Private malformed numeric transport; never include raw query or values."""


class _EstimateAvailability(StrEnum):
    NOT_REQUESTED = "not_requested"
    UNKNOWN = "unknown"
    WITHIN_ADVISORY = "within_advisory"
    EXCEEDS_ADVISORY = "exceeds_advisory"


class _NativeAdvisoryCode(StrEnum):
    RESOURCE = "RC_RUNTIME_RESOURCE_ADVISORY"
    ESTIMATE_UNKNOWN = "RC_RUNTIME_ESTIMATED_INPUT_ROWS_UNKNOWN"
    ESTIMATE_EXCEEDED = "RC_RUNTIME_ESTIMATED_INPUT_ROWS_ADVISORY"


@dataclass(frozen=True, slots=True)
class _NativeControlFact:
    """Authored request, adjusted target, proposed assignment and native report."""

    requested: int | None
    adjusted: int | None
    assignment: int | None
    reported_lower: int | None
    reported_upper: int | None


@dataclass(frozen=True, slots=True)
class _NativeResourceFacts:
    """Safe typed settings evidence; not actual scan or memory consumption."""

    memory: _NativeControlFact
    threads: _NativeControlFact
    spill: _NativeControlFact
    memory_capacity_known: bool | None
    cpu_capacity_known: bool | None
    spill_capacity_known: bool | None
    estimate: _EstimateAvailability | None
    readback_verified: bool
    advisory_codes: tuple[str, ...]
    execute_attempts: int = 0
    fetch_attempts: int = 0
    native_released: bool | None = None
    scratch_release: bool | None = None
    native_interrupt_requested: bool | None = None
    native_calls_returned: bool | None = None
    physical_enforcement_proven: bool = field(default=False, init=False)


class _OwnedSession(Protocol):
    @property
    def resource_facts(self) -> _NativeResourceFacts: ...

    @property
    def advisories(self) -> tuple[Diagnostic, ...]: ...

    @property
    def released(self) -> bool: ...

    def _set_run_control(self, control: _RunControl) -> None: ...

    def open(self) -> None: ...

    def bind(
        self, *, check_id: str, operation: str, source: str, target: str
    ) -> _BindingLease | None: ...

    def _read_bound_query(
        self,
        lease: _BindingLease,
        scope: _BindingScope,
        query: str,
        *,
        evidence_proof: bool = False,
    ) -> QueryResult: ...

    def _read_bound_key_evidence(
        self,
        lease: _BindingLease,
        scope: _BindingScope,
        request: _KeyEvidenceRequest,
        policy: _EvidencePolicy,
        budget: _CheckEvidenceBudget,
    ) -> _KeyEvidenceBatch | None: ...

    def _read_bound_grouped_evidence(
        self,
        lease: _BindingLease,
        scope: _BindingScope,
        operations: tuple[Mapping[str, Any], ...],
        policy: _EvidencePolicy,
        budget: _CheckEvidenceBudget,
        *,
        expected_plan: _AggregateRuntimePlan | None = None,
    ) -> _GroupedEvidenceResult: ...

    def _read_bound_aggregate(
        self,
        lease: _BindingLease,
        scope: _BindingScope,
        query: str,
        *,
        expected_columns: tuple[str, ...],
    ) -> _AggregateQueryResult: ...

    def close(self) -> tuple[Diagnostic, ...]: ...


def _local_file_identity(
    connection: ConnectionConfig, project_root: Path
) -> _LocalFileIdentity | None:
    if connection.type != "duckdb":
        return None
    from recon_core.adapters.duckdb.runtime_scan_guard import _local_file_identity as inspect

    return inspect(connection, project_root)


def _normalize_owned_resource_policy(
    adapter_type: str, project_root: Path, policy: _LocalResourcePolicy
) -> _LocalResourcePolicy:
    if adapter_type != "duckdb":
        raise _proof_error()
    from recon_core.adapters.duckdb._bound_execution import _normalize_resource_policy

    return _normalize_resource_policy(project_root, policy)


def _new_owned_session(
    adapter_type: str,
    identity: _LocalFileIdentity,
    *,
    project_root: Path,
    resource_policy: _LocalResourcePolicy,
) -> _OwnedSession:
    if adapter_type != "duckdb":
        raise _proof_error()
    from recon_core.adapters.duckdb._bound_execution import _OwnedDuckDbSession

    return _OwnedDuckDbSession(identity, project_root=project_root, resource_policy=resource_policy)
