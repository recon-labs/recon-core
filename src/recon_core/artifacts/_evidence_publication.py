"""Private local evidence namespace ownership, publication and receipt verification.

Bundle identities and receipts are supplied by the publication owner, never
adopted from an existing arbitrary directory. Shared same-directory staging
uses ordinary destination creation; this owner controls evidence roles.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

from recon_core.artifacts._output_stage import _commit_ordinary_output, _OutputPublicationError
from recon_core.artifacts._paths import (
    _create_output_directory,
    _inspect_artifact_directory,
    _matching_artifact_entries,
    _matching_artifact_entries_batch,
    _observe_artifact_root,
    _ObservedArtifactRoot,
    _OutputDirectoryCreationError,
    _regular_artifact_identity,
    _UnverifiedRootAliasError,
    _verify_root_extension,
)
from recon_core.artifacts.run_result_writer import (
    _RUN_RESULTS_FILENAME,
    _prepare_result_destination,
    _ResultDestination,
)
from recon_core.evidence._failure_csv import _failure_csv_chunks, _prepare_failure_csv_batch
from recon_core.evidence._html_report import _report_fragments, _ReportView
from recon_core.evidence._retention import _RetainedCheckEvidence, _SealedEvidence

_Identity = tuple[int, int]
_ReportReference = Literal["same_bundle", "default_siblings", "root_relative"]


def _invalid_receipt() -> ValueError:
    return ValueError("Invalid or unverified local evidence receipt.")


def _valid_identity(identity: object) -> bool:
    return (
        type(identity) is tuple
        and len(identity) == 2
        and all(type(part) is int for part in identity)
        and identity[0] >= 0
        and identity[1] > 0
    )


def _valid_invocation(value: object) -> bool:
    return type(value) is str and re.fullmatch(r"run-[0-9a-f]{32}", value) is not None


def _unsafe_destination() -> ValueError:
    return ValueError("Unsafe local evidence destination.")


@dataclass(frozen=True, slots=True)
class _EvidenceRootPlan:
    target: _ObservedArtifactRoot | None = field(repr=False)
    report: _ObservedArtifactRoot | None = field(repr=False)
    report_failed: bool
    shared_root: bool
    target_path: Path = field(repr=False)

    def verify_observed(self) -> None:
        """Revalidate the read-only observations before the first mutation."""
        try:
            for observed in (self.target, self.report):
                if observed is not None:
                    observed.verify()
        except (OSError, ValueError):
            raise _unsafe_destination() from None


def _reserved_bundle_suffix(suffix: tuple[str, ...] | None) -> bool:
    return (
        suffix is not None
        and len(suffix) >= 2
        and suffix[0].casefold() == "evidence"
        and _valid_invocation(suffix[1].casefold())
    )


def _preflight_evidence_roots(target_path: Path, report_path: Path | None) -> _EvidenceRootPlan:
    """Read-only configured-root relation proof, before mandatory JSON invalidation.

    A disabled report has no configured path here. A report-only conflict or
    unverified alias is an independent writer fault. An observed target inside
    a report's reserved bundle must not reach the existing target writer.
    """
    target: _ObservedArtifactRoot | None
    unverified: _ObservedArtifactRoot | None = None
    try:
        target = _observe_artifact_root(target_path)
    except _UnverifiedRootAliasError as error:
        # Preserve known conflicts even if the full target alias is unproved.
        target = None
        unverified = error.prefix
    except (OSError, ValueError):
        raise _unsafe_destination() from None
    if report_path is None:
        return _EvidenceRootPlan(target, None, False, False, target_path.absolute())
    try:
        report = _observe_artifact_root(report_path)
    except (OSError, ValueError):
        return _EvidenceRootPlan(target, None, True, False, target_path.absolute())
    if unverified is not None:
        if _reserved_bundle_suffix(unverified.suffix_under(report)):
            raise _unsafe_destination()
        # No other mutual conflict can be proved. Preserve the existing
        # mandatory target lifecycle without authorizing optional output.
        return _EvidenceRootPlan(None, None, True, False, target_path.absolute())
    assert target is not None
    target_suffix = target.suffix_under(report)
    if _reserved_bundle_suffix(target_suffix):
        raise _unsafe_destination()
    suffix = report.suffix_under(target)
    if _reserved_bundle_suffix(suffix) or (
        suffix and suffix[0].casefold() == _RUN_RESULTS_FILENAME
    ):
        return _EvidenceRootPlan(target, None, True, False, target_path.absolute())
    if (target_suffix is None and target.suffix_under(report, ambiguous_case=True) is not None) or (
        suffix is None and report.suffix_under(target, ambiguous_case=True) is not None
    ):
        # Missing configured components with different spellings cannot
        # establish an actual alias. Fail only the unverified report writer.
        return _EvidenceRootPlan(target, None, True, False, target_path.absolute())
    return _EvidenceRootPlan(target, report, False, suffix == (), target_path.absolute())


def _refresh_prepared_roots(
    roots: _EvidenceRootPlan, destination: _ResultDestination
) -> _EvidenceRootPlan:
    """Revalidate target preparation and retain only independently proven report facts."""
    try:
        if str(destination.directory) != str(roots.target_path):
            raise _unsafe_destination()
        destination.verify()
        target = _observe_artifact_root(destination.directory)
        if target.missing or target.chain[-1][1] != destination.identity:
            raise _unsafe_destination()
        if roots.target is not None:
            _verify_root_extension(roots.target, target)
    except (OSError, ValueError):
        raise _unsafe_destination() from None

    report = None
    report_failed = roots.report_failed
    if roots.report is not None and not report_failed:
        try:
            observed = _observe_artifact_root(roots.report.original)
            previous = roots.target.visited if roots.target is not None else ()
            created = frozenset(identity for _, identity in target.visited[len(previous) :])
            _verify_root_extension(roots.report, observed, created=created)
            if _reserved_bundle_suffix(target.suffix_under(observed)):
                raise _unsafe_destination()
            suffix = observed.suffix_under(target)
            if _reserved_bundle_suffix(suffix) or (
                suffix and suffix[0].casefold() == _RUN_RESULTS_FILENAME
            ):
                raise _unsafe_destination()
            report = observed
        except (OSError, ValueError):
            report_failed = True

    return replace(
        roots,
        target=target,
        report=report,
        report_failed=report_failed,
        shared_root=report is not None and report.suffix_under(target) == (),
    )


def _prepare_local_evidence_destination(
    target_path: Path, report_path: Path | None
) -> tuple[_ResultDestination, _EvidenceRootPlan]:
    """Check configured roles before the existing mandatory target writer mutates anything."""
    initial = _preflight_evidence_roots(target_path, report_path)
    current = _preflight_evidence_roots(target_path, report_path)
    if initial.target != current.target:
        raise _unsafe_destination()
    if initial.report_failed or initial.report != current.report:
        current = replace(current, report=None, report_failed=True, shared_root=False)
    if current.target is not None:
        current.target.verify()
    destination = _prepare_result_destination(target_path, observed=current.target)
    return destination, _refresh_prepared_roots(current, destination)


def _inspect_namespace_parent(root: _ObservedArtifactRoot) -> _ObservedArtifactRoot:
    root.verify()
    if not root.missing:
        _matching_artifact_entries(root.original / "evidence")
    return _observe_artifact_root(root.original / "evidence")


@dataclass(frozen=True, slots=True)
class _EvidenceNamespacePlan:
    """Read-only plan, not an owned bundle or permission to adopt a directory."""

    roots: tuple[_ObservedArtifactRoot, ...] = field(repr=False)
    parents: tuple[_ObservedArtifactRoot, ...] = field(repr=False)
    invocation_id: str
    csv_refs: tuple[int, ...]
    report: bool

    @property
    def directory(self) -> Path:
        return self.parents[0].original / self.invocation_id

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(f"check-{ref}.csv" for ref in self.csv_refs) + (
            ("report.html",) if self.report else ()
        )

    def verify(self) -> None:
        try:
            if (
                type(self.roots) is not tuple
                or type(self.parents) is not tuple
                or len(self.roots) != len(self.parents)
                or len(self.roots) not in (1, 2)
                or any(type(root) is not _ObservedArtifactRoot for root in self.roots)
                or any(type(parent) is not _ObservedArtifactRoot for parent in self.parents)
                or not _valid_invocation(self.invocation_id)
                or type(self.csv_refs) is not tuple
                or any(type(ref) is not int or ref <= 0 for ref in self.csv_refs)
                or tuple(sorted(set(self.csv_refs))) != self.csv_refs
                or type(self.report) is not bool
                or (not self.csv_refs and not self.report)
                or (len(self.roots) == 2 and (not self.csv_refs or not self.report))
                or (len(self.parents) == 2 and self.parents[1].suffix_under(self.parents[0]) != ())
            ):
                raise _unsafe_destination()
            for root, parent in zip(self.roots, self.parents, strict=True):
                if _inspect_namespace_parent(root) != parent:
                    raise _unsafe_destination()
                if not parent.missing and _matching_artifact_entries(
                    parent.original / self.invocation_id
                ):
                    raise _unsafe_destination()
        except (OSError, ValueError):
            raise _unsafe_destination() from None


@dataclass(frozen=True, slots=True)
class _EvidenceBatchPlan:
    namespaces: tuple[_EvidenceNamespacePlan, ...]
    eligible: tuple[_RetainedCheckEvidence, ...] = field(repr=False)
    failed_csv_refs: tuple[int, ...]
    csv_invalid: bool
    report_failed: bool


def _plan_namespace(
    roots: tuple[_ObservedArtifactRoot, ...],
    invocation_id: str,
    csv_refs: tuple[int, ...],
    report: bool,
) -> _EvidenceNamespacePlan:
    parents = tuple(_inspect_namespace_parent(root) for root in roots)
    plan = _EvidenceNamespacePlan(roots, parents, invocation_id, csv_refs, report)
    plan.verify()
    return plan


def _preflight_evidence_batch(
    roots: _EvidenceRootPlan,
    destination: _ResultDestination,
    invocation_id: str,
    sealed: _SealedEvidence | None,
) -> _EvidenceBatchPlan:
    """Validate the complete retained batch and applicable reserved namespaces.

    No mkdir, exclusive creation or evidence file write occurs here. The
    later writer must use the plan and revalidate at ownership creation.
    """
    if type(roots) is not _EvidenceRootPlan or not _valid_invocation(invocation_id):
        raise _unsafe_destination()
    roots = _refresh_prepared_roots(roots, destination)
    target = roots.target
    assert target is not None

    eligible: tuple[_RetainedCheckEvidence, ...] = ()
    csv_invalid = False
    if sealed is not None:
        try:
            if type(sealed) is not _SealedEvidence or sealed.invocation_id != invocation_id:
                raise _unsafe_destination()
            eligible = _prepare_failure_csv_batch(sealed)
        except (ValueError, TypeError, AttributeError):
            csv_invalid = True
    refs = tuple(record.check_ref for record in eligible)

    report = roots.report
    report_failed = roots.report_failed

    namespaces: list[_EvidenceNamespacePlan] = []
    failed_refs: tuple[int, ...] = ()
    if refs and report is not None and report.suffix_under(target) == ():
        try:
            namespaces.append(_plan_namespace((target, report), invocation_id, refs, True))
        except (OSError, ValueError):
            failed_refs = refs
            report_failed = True
    else:
        if refs:
            try:
                namespaces.append(_plan_namespace((target,), invocation_id, refs, False))
            except (OSError, ValueError):
                failed_refs = refs
        if report is not None:
            try:
                html = _plan_namespace((report,), invocation_id, (), True)
                if namespaces and html.parents[0].suffix_under(namespaces[0].parents[0]) == ():
                    csv = namespaces[0]
                    merged = _EvidenceNamespacePlan(
                        csv.roots + html.roots,
                        csv.parents + html.parents,
                        invocation_id,
                        refs,
                        True,
                    )
                    namespaces[0] = merged
                else:
                    namespaces.append(html)
            except (OSError, ValueError):
                report_failed = True
    # Finish every applicable namespace inspection before the first writer
    # can consume the plan. Later inspection may expose an earlier change.
    verified: list[_EvidenceNamespacePlan] = []
    for namespace in namespaces:
        try:
            namespace.verify()
        except (OSError, ValueError):
            if namespace.csv_refs:
                failed_refs = namespace.csv_refs
            if namespace.report:
                report_failed = True
        else:
            verified.append(namespace)
    return _EvidenceBatchPlan(tuple(verified), eligible, failed_refs, csv_invalid, report_failed)


@dataclass(frozen=True, slots=True)
class _EvidenceBundle:
    root: Path = field(repr=False)
    invocation_id: str
    root_identity: _Identity = field(repr=False)
    parent_identity: _Identity = field(repr=False)
    directory_identity: _Identity = field(repr=False)
    observed: _ObservedArtifactRoot | None = field(default=None, repr=False)

    @property
    def directory(self) -> Path:
        return self.root / "evidence" / self.invocation_id

    def verify(self, invocation_id: str) -> None:
        if (
            type(self) is not _EvidenceBundle
            or not _valid_invocation(self.invocation_id)
            or self.invocation_id != invocation_id
            or not isinstance(self.root, Path)
            or not self.root.is_absolute()
            or not all(
                _valid_identity(identity)
                for identity in (self.root_identity, self.parent_identity, self.directory_identity)
            )
        ):
            raise _invalid_receipt()
        directory = self.directory
        if self.observed is not None:
            self.observed.verify()
        if (
            _inspect_artifact_directory(self.root) != self.root_identity
            or _inspect_artifact_directory(directory.parent) != self.parent_identity
            or _inspect_artifact_directory(directory) != self.directory_identity
        ):
            raise _invalid_receipt()
        _matching_artifact_entries(directory.parent)
        _matching_artifact_entries(directory)


@dataclass(frozen=True, slots=True)
class _OwnedEvidenceNamespace:
    target: _EvidenceBundle | None = field(repr=False)
    report: _EvidenceBundle | None = field(repr=False)
    csv_refs: tuple[int, ...]
    eligible: tuple[_RetainedCheckEvidence, ...] = field(default=(), repr=False)


@dataclass(frozen=True, slots=True)
class _OwnedEvidenceBatch:
    namespaces: tuple[_OwnedEvidenceNamespace, ...]
    failed_csv_refs: tuple[int, ...]
    report_failed: bool
    eligible: tuple[_RetainedCheckEvidence, ...] = field(repr=False)
    csv_invalid: bool
    cleanup_uncertain_csv_refs: tuple[int, ...] = ()
    report_cleanup_uncertain: bool = False


class _NamespaceClaimError(OSError):
    """Safe namespace failure facts without destination or exception text."""

    def __init__(self, *, cleanup_uncertain: bool) -> None:
        super().__init__("Local evidence namespace creation failed.")
        self.cleanup_uncertain = cleanup_uncertain


def _discard_owned_invocation_directory(
    parent: _ObservedArtifactRoot, invocation_id: str, identity: _Identity
) -> bool:
    """Remove only the exact proved empty invocation directory, never ancestors."""
    if parent.missing or not _valid_invocation(invocation_id) or not _valid_identity(identity):
        return False
    directory = parent.original / invocation_id
    try:
        parent.verify()
        _matching_artifact_entries(parent.original)
        if not _matching_artifact_entries(directory):
            parent.verify()
            absent = not _matching_artifact_entries(directory)
            parent.verify()
            return absent
        if _inspect_artifact_directory(directory) != identity:
            return False
        parent.verify()
        _matching_artifact_entries(directory)
        if _inspect_artifact_directory(directory) != identity:
            return False
        parent.verify()
        if _inspect_artifact_directory(directory) != identity:
            return False
        # rmdir is deliberately non-recursive and fails on nonempty directories.
        directory.rmdir()
        return True
    except (OSError, ValueError):
        return False


def _discard_empty_owned_namespace(namespace: _OwnedEvidenceNamespace) -> bool:
    """After all writers fail, attempt cleanup of their single empty owned bundle.

    Callers with successful receipts retain the bundle instead. Configured
    roots and reusable evidence parents are never removed by this operation.
    """
    try:
        bundles = tuple(bundle for bundle in (namespace.target, namespace.report) if bundle)
        if not bundles:
            return False
        first = bundles[0]
        for bundle in bundles:
            bundle.verify(first.invocation_id)
            if bundle.directory_identity != first.directory_identity:
                return False
        parent = _observe_artifact_root(first.directory.parent)
        if parent.missing or parent.chain[-1][1] != first.parent_identity:
            return False
        if first.observed is None:
            return False
        first.observed.verify()
        return _discard_owned_invocation_directory(
            parent, first.invocation_id, first.directory_identity
        )
    except (OSError, ValueError):
        return False


def _refresh_namespace(
    plan: _EvidenceNamespacePlan, created: set[_Identity]
) -> _EvidenceNamespacePlan:
    roots = tuple(_observe_artifact_root(root.original) for root in plan.roots)
    parents = tuple(_inspect_namespace_parent(root) for root in roots)
    for before, after in zip(plan.roots + plan.parents, roots + parents, strict=True):
        _verify_root_extension(before, after, created=frozenset(created))
    refreshed = replace(plan, roots=roots, parents=parents)
    refreshed.verify()
    return refreshed


def _materialize_configured_root(
    root: _ObservedArtifactRoot,
    created: set[_Identity],
    reserved: set[tuple[_Identity, str]],
) -> _ObservedArtifactRoot:
    """Create only missing authored components, preserving their actual spelling."""
    while root.missing:
        root.verify()
        prefix = root.original.parents[len(root.missing) - 1]
        child = prefix / root.missing[0]
        parent_identity = root.chain[-1][1]
        if (
            _inspect_artifact_directory(prefix) != parent_identity
            or (parent_identity, child.name.casefold()) in reserved
        ):
            raise _unsafe_destination()
        # Authored components are not generated reserved names. Do not impose
        # a case-insensitive spelling policy on otherwise valid configured roots.
        child.mkdir(mode=0o777)
        try:
            identity = _inspect_artifact_directory(child)
            if identity is None or _inspect_artifact_directory(prefix) != parent_identity:
                raise _unsafe_destination()
            updated = _observe_artifact_root(root.original)
            _verify_root_extension(root, updated, created=frozenset((identity,)))
            if len(updated.missing) != len(root.missing) - 1:
                raise _unsafe_destination()
            updated.verify()
        except (OSError, ValueError):
            raise _OutputDirectoryCreationError() from None
        created.add(identity)
        root = updated
    return root


def _claim_namespace(
    plan: _EvidenceNamespacePlan,
    created: set[_Identity],
    reserved: set[tuple[_Identity, str]],
) -> _OwnedEvidenceNamespace:
    plan = _refresh_namespace(plan, created)
    root = _materialize_configured_root(plan.roots[0], created, reserved)
    plan = _refresh_namespace(plan, created)
    parent = plan.parents[0]
    reserved.add((root.chain[-1][1], "evidence"))
    if parent.missing:
        if parent.missing != ("evidence",):
            raise _unsafe_destination()
        identity = _create_output_directory(parent.original, parent_identity=root.chain[-1][1])
        created.add(identity)
    plan = _refresh_namespace(plan, created)
    parent_identity = plan.parents[0].chain[-1][1]
    reserved.add((parent_identity, plan.invocation_id))
    directory_identity = _create_output_directory(plan.directory, parent_identity=parent_identity)
    try:
        bundles = []
        for root, parent in zip(plan.roots, plan.parents, strict=True):
            root.verify()
            parent.verify()
            observation = _observe_artifact_root(parent.original / plan.invocation_id)
            if observation.missing or observation.chain[-1][1] != directory_identity:
                raise _unsafe_destination()
            bundle = _EvidenceBundle(
                root.original,
                plan.invocation_id,
                root.chain[-1][1],
                parent.chain[-1][1],
                directory_identity,
                observation,
            )
            bundle.verify(plan.invocation_id)
            bundles.append(bundle)
        target = bundles[0] if plan.csv_refs else None
        report = bundles[-1] if plan.report else None
        return _OwnedEvidenceNamespace(target, report, plan.csv_refs)
    except (OSError, ValueError):
        confirmed = _discard_owned_invocation_directory(
            plan.parents[0], plan.invocation_id, directory_identity
        )
        raise _NamespaceClaimError(cleanup_uncertain=not confirmed) from None


def _claim_evidence_namespaces(batch: _EvidenceBatchPlan) -> _OwnedEvidenceBatch:
    """Create verified invocation directories, never adopt existing bundles.

    Only actual ordinary ancestors created by this batch may explain an
    observed missing-prefix transition for a later, independent namespace.
    File staging and failure cleanup are separate publication steps.
    """
    created: set[_Identity] = set()
    reserved: set[tuple[_Identity, str]] = set()
    failed = set(batch.failed_csv_refs)
    report_failed = batch.report_failed
    owned: list[_OwnedEvidenceNamespace] = []
    uncertain: set[int] = set()
    report_uncertain = False
    for plan in batch.namespaces:
        try:
            eligible = tuple(
                record for record in batch.eligible if record.check_ref in plan.csv_refs
            )
            if tuple(record.check_ref for record in eligible) != plan.csv_refs:
                raise _unsafe_destination()
            namespace = _claim_namespace(plan, created, reserved)
            owned.append(replace(namespace, eligible=eligible))
        except (OSError, ValueError) as error:
            failed.update(plan.csv_refs)
            report_failed |= plan.report
            if isinstance(error, _OutputDirectoryCreationError) or (
                isinstance(error, _NamespaceClaimError) and error.cleanup_uncertain
            ):
                uncertain.update(plan.csv_refs)
                report_uncertain |= plan.report
    verified = []
    for namespace in owned:
        try:
            for bundle in (namespace.target, namespace.report):
                if bundle is not None:
                    bundle.verify(bundle.invocation_id)
        except (OSError, ValueError):
            failed.update(namespace.csv_refs)
            report_failed |= namespace.report is not None
            uncertain.update(namespace.csv_refs)
            report_uncertain |= namespace.report is not None
        else:
            verified.append(namespace)
    return _OwnedEvidenceBatch(
        tuple(verified),
        tuple(sorted(failed)),
        report_failed,
        batch.eligible,
        batch.csv_invalid,
        tuple(sorted(uncertain)),
        report_uncertain,
    )


@dataclass(frozen=True, slots=True)
class _CsvReceipt:
    bundle: _EvidenceBundle = field(repr=False)
    check_ref: int
    identity: _Identity = field(repr=False)
    encoded_bytes: int
    exported_records: int
    artifact_version: int = 1

    @property
    def path(self) -> Path:
        return self.bundle.directory / f"check-{self.check_ref}.csv"

    def _verify_file(self) -> None:
        """Verify the leaf inside a bundle checked by the batch owner."""
        if (
            type(self) is not _CsvReceipt
            or type(self.bundle) is not _EvidenceBundle
            or type(self.artifact_version) is not int
            or self.artifact_version != 1
            or type(self.check_ref) is not int
            or self.check_ref <= 0
            or type(self.encoded_bytes) is not int
            or self.encoded_bytes <= 0
            or type(self.exported_records) is not int
            or self.exported_records <= 0
            or not _valid_identity(self.identity)
        ):
            raise _invalid_receipt()
        _verify_receipt_file(self.path, self.identity, self.encoded_bytes)


def _verify_receipt_file(path: Path, identity: _Identity, encoded_bytes: int) -> None:
    info = path.lstat()
    if _regular_artifact_identity(info) != identity or info.st_size != encoded_bytes:
        raise _invalid_receipt()


@dataclass(frozen=True, slots=True)
class _ReportReceipt:
    bundle: _EvidenceBundle = field(repr=False)
    identity: _Identity = field(repr=False)
    encoded_bytes: int
    artifact_version: int = 1

    @property
    def path(self) -> Path:
        return self.bundle.directory / "report.html"

    def _verify_file(self) -> None:
        if (
            type(self) is not _ReportReceipt
            or type(self.bundle) is not _EvidenceBundle
            or type(self.artifact_version) is not int
            or self.artifact_version != 1
            or type(self.encoded_bytes) is not int
            or self.encoded_bytes <= 0
            or not _valid_identity(self.identity)
        ):
            raise _invalid_receipt()
        _verify_receipt_file(self.path, self.identity, self.encoded_bytes)


def _verify_committed_receipt(receipt: _CsvReceipt | _ReportReceipt) -> None:
    """A commit with lost proof is not a successful receipt."""
    try:
        receipt.bundle.verify(receipt.bundle.invocation_id)
        _matching_artifact_entries(receipt.path)
        receipt._verify_file()
        receipt.bundle.verify(receipt.bundle.invocation_id)
        _matching_artifact_entries(receipt.path)
        receipt._verify_file()
    except (OSError, ValueError):
        # Do not delete or rewrite a final entry after losing its proof.
        raise _OutputPublicationError(cleanup_uncertain=True) from None


def _rollback_unpublished_receipts(
    invocation_id: str,
    csv_receipts: tuple[_CsvReceipt, ...],
    report_receipt: _ReportReceipt | None,
) -> tuple[tuple[int, ...], bool]:
    """Remove only still-proved current receipts after required JSON failure.

    Never inspect or remove the authoritative JSON or a previous bundle.
    Independent receipts remain individually eligible even if a sibling
    loses proof. Empty-directory cleanup is nonrecursive.
    """
    groups: dict[_Identity, list[_CsvReceipt | _ReportReceipt]] = {}
    for receipt in (*csv_receipts, *((report_receipt,) if report_receipt else ())):
        groups.setdefault(receipt.bundle.directory_identity, []).append(receipt)
    uncertain_csv: set[int] = set()
    uncertain_report = False

    def uncertain(receipt: _CsvReceipt | _ReportReceipt) -> None:
        nonlocal uncertain_report
        if isinstance(receipt, _CsvReceipt):
            uncertain_csv.add(receipt.check_ref)
        else:
            uncertain_report = True

    for receipts in groups.values():
        complete = True
        for receipt in receipts:
            try:
                if receipt.bundle.invocation_id != invocation_id or receipt.bundle.observed is None:
                    raise _invalid_receipt()
                _verify_committed_receipt(receipt)
                receipt.path.unlink()
                receipt.bundle.verify(invocation_id)
                if _matching_artifact_entries(receipt.path):
                    raise _invalid_receipt()
            except (OSError, ValueError):
                complete = False
                uncertain(receipt)
        if complete:
            first = receipts[0].bundle
            namespace = _OwnedEvidenceNamespace(first, None, ())
            if not _discard_empty_owned_namespace(namespace):
                for receipt in receipts:
                    uncertain(receipt)
    return tuple(sorted(uncertain_csv)), uncertain_report


def _publish_owned_csv(
    namespace: _OwnedEvidenceNamespace,
    sealed: _SealedEvidence,
    record: _RetainedCheckEvidence,
) -> _CsvReceipt:
    bundle = namespace.target
    if (
        bundle is None
        or bundle.invocation_id != sealed.invocation_id
        or not any(candidate is record for candidate in namespace.eligible)
        or record.check_ref not in namespace.csv_refs
    ):
        raise _invalid_receipt()
    identity, count = _commit_ordinary_output(
        bundle.directory / f"check-{record.check_ref}.csv",
        parent_identity=bundle.directory_identity,
        verify=lambda: bundle.verify(sealed.invocation_id),
        chunks=_failure_csv_chunks(sealed, record),
        expected_bytes=record.encoded_bytes,
    )
    receipt = _CsvReceipt(bundle, record.check_ref, identity, count, len(record.detail.units))
    _verify_committed_receipt(receipt)
    return receipt


def _publish_owned_report(namespace: _OwnedEvidenceNamespace, view: _ReportView) -> _ReportReceipt:
    bundle = namespace.report
    if bundle is None or bundle.invocation_id != view.invocation_id:
        raise _invalid_receipt()
    identity, count = _commit_ordinary_output(
        bundle.directory / "report.html",
        parent_identity=bundle.directory_identity,
        verify=lambda: bundle.verify(view.invocation_id),
        chunks=_report_fragments(view),
    )
    receipt = _ReportReceipt(bundle, identity, count)
    _verify_committed_receipt(receipt)
    return receipt


@dataclass(frozen=True, slots=True)
class _CsvPublicationFacts:
    csv_receipts: tuple[_CsvReceipt, ...] = field(repr=False)
    failed_csv_refs: tuple[int, ...]
    cleanup_uncertain_csv_refs: tuple[int, ...]


def _publish_owned_csv_batch(
    batch: _OwnedEvidenceBatch, sealed: _SealedEvidence | None
) -> _CsvPublicationFacts:
    """Attempt each preflight-authorized CSV once; preserve independent successes."""
    receipts: list[_CsvReceipt] = []
    failed = set(batch.failed_csv_refs)
    uncertain = set(batch.cleanup_uncertain_csv_refs)
    for namespace in batch.namespaces:
        if not namespace.csv_refs:
            continue
        written = False
        for record in namespace.eligible:
            try:
                if sealed is None:
                    raise _invalid_receipt()
                receipt = _publish_owned_csv(namespace, sealed, record)
            except (OSError, ValueError) as error:
                failed.add(record.check_ref)
                if isinstance(error, _OutputPublicationError) and error.cleanup_uncertain:
                    uncertain.add(record.check_ref)
            else:
                receipts.append(receipt)
                written = True
        # A shared report writer still needs its namespace. Only a CSV-only
        # bundle with no successful publication is eligible for empty cleanup.
        if (
            not written
            and namespace.report is None
            and not _discard_empty_owned_namespace(namespace)
        ):
            uncertain.update(namespace.csv_refs)
    return _CsvPublicationFacts(tuple(receipts), tuple(sorted(failed)), tuple(sorted(uncertain)))


@dataclass(frozen=True, slots=True)
class _ReportPublicationFacts:
    status: Literal["written", "failed", "unavailable"]
    receipt: _ReportReceipt | None = field(default=None, repr=False)
    cleanup_uncertain: bool = False


def _publish_owned_report_result(
    batch: _OwnedEvidenceBatch,
    csv: _CsvPublicationFacts,
    prepare_view: Callable[[_OwnedEvidenceNamespace], _ReportView],
) -> _ReportPublicationFacts:
    """Preserve successful sibling files; report only actual writer outcomes."""
    if batch.report_failed:
        return _ReportPublicationFacts("failed", cleanup_uncertain=batch.report_cleanup_uncertain)
    namespaces = tuple(namespace for namespace in batch.namespaces if namespace.report is not None)
    if len(namespaces) != 1:
        raise _invalid_receipt()
    namespace = namespaces[0]
    bundle = namespace.report
    assert bundle is not None

    def failure(
        status: Literal["failed", "unavailable"], uncertain: bool = False
    ) -> _ReportPublicationFacts:
        has_csv = any(
            receipt.bundle.directory_identity == bundle.directory_identity
            for receipt in csv.csv_receipts
        )
        if not has_csv and not _discard_empty_owned_namespace(namespace):
            uncertain = True
        return _ReportPublicationFacts(status, cleanup_uncertain=uncertain)

    try:
        bundle.verify(bundle.invocation_id)
    except (OSError, ValueError):
        return failure("failed")
    try:
        view = prepare_view(namespace)
    except Exception:
        return failure("unavailable")
    try:
        receipt = _publish_owned_report(namespace, view)
    except Exception as error:
        return failure(
            "failed", isinstance(error, _OutputPublicationError) and error.cleanup_uncertain
        )
    return _ReportPublicationFacts("written", receipt)


def _validate_csv_receipt_order(receipts: tuple[_CsvReceipt, ...], written: dict[int, int]) -> None:
    if (
        type(receipts) is not tuple
        or any(type(receipt) is not _CsvReceipt for receipt in receipts)
        or any(type(receipt.check_ref) is not int for receipt in receipts)
        or tuple(receipt.check_ref for receipt in receipts) != tuple(written)
    ):
        raise _invalid_receipt()


def _verify_csv_receipt(
    receipt: _CsvReceipt, target: _EvidenceBundle, written: dict[int, int]
) -> None:
    if receipt.bundle is not target or receipt.exported_records != written[receipt.check_ref]:
        raise _invalid_receipt()
    receipt._verify_file()


def _verify_report_root_binding(
    roots: _EvidenceRootPlan | None, report_root: Path | None, report: _EvidenceBundle
) -> None:
    """Bind the receipt to the invocation's observed configured report root."""
    if (
        type(roots) is not _EvidenceRootPlan
        or roots.report_failed
        or roots.report is None
        or report_root is None
        or roots.report.original != report_root
        or report.root != report_root
    ):
        raise _invalid_receipt()
    current = _observe_artifact_root(report_root)
    _verify_root_extension(roots.report, current)
    if current.missing or current.chain[-1][1] != report.root_identity:
        raise _invalid_receipt()
    # A previously missing root needs the actual namespace owner's observation
    # of its completed chain; the current pathname alone is insufficient.
    observed = report.observed
    if observed is None:
        if roots.report.missing:
            raise _invalid_receipt()
    elif (
        observed.original != report.directory
        or observed.missing
        or observed.chain[: len(current.chain)] != current.chain
        or observed.visited[: len(current.visited)] != current.visited
        or observed.chain[-1][1] != report.directory_identity
    ):
        raise _invalid_receipt()


def _verify_snapshot_receipts(
    invocation_id: str,
    destination: _ResultDestination | None,
    report_root: Path | None,
    written: dict[int, int],
    encoded_bytes: dict[int, int],
    csv_receipts: tuple[_CsvReceipt, ...],
    report_receipt: _ReportReceipt | None,
    *,
    roots: _EvidenceRootPlan | None,
) -> None:
    """Check owner-supplied evidence leaves against the invocation destinations.

    The publication owner supplies exclusive creation and the final commit
    facts. Verification never adopts an existing file as an owned receipt.
    """
    try:
        _validate_csv_receipt_order(csv_receipts, written)
        if set(encoded_bytes) != set(written):
            raise _invalid_receipt()
        if type(destination) is not _ResultDestination:
            raise _invalid_receipt()
        destination.verify()
        if csv_receipts:
            target = csv_receipts[0].bundle
            if (
                type(target) is not _EvidenceBundle
                or target.root != destination.directory
                or target.root_identity != destination.identity
            ):
                raise _invalid_receipt()
            target.verify(invocation_id)
            names = tuple(f"check-{ref}.csv" for ref in written)
            _matching_artifact_entries_batch(target.directory, names)
            for receipt in csv_receipts:
                _verify_csv_receipt(receipt, target, written)
                if receipt.encoded_bytes != encoded_bytes[receipt.check_ref]:
                    raise _invalid_receipt()
        if report_receipt is not None:
            if (
                type(report_receipt) is not _ReportReceipt
                or type(report_receipt.bundle) is not _EvidenceBundle
                or report_root is None
                or report_receipt.bundle.root != report_root
            ):
                raise _invalid_receipt()
            report = report_receipt.bundle
            report.verify(invocation_id)
            _matching_artifact_entries(report_receipt.path)
            report_receipt._verify_file()
        destination.verify()
        if report_receipt is not None:
            _verify_report_root_binding(roots, report_root, report_receipt.bundle)
            report_receipt.bundle.verify(invocation_id)
        if csv_receipts:
            csv_receipts[0].bundle.verify(invocation_id)
        # Context verification can outlive an earlier leaf observation. Recheck
        # each reserved leaf after the final guards without a per-leaf scan.
        if csv_receipts:
            target = csv_receipts[0].bundle
            _matching_artifact_entries_batch(
                target.directory, tuple(f"check-{ref}.csv" for ref in written)
            )
            for receipt in csv_receipts:
                _verify_csv_receipt(receipt, target, written)
        if report_receipt is not None:
            _matching_artifact_entries(report_receipt.path)
            report_receipt._verify_file()
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        raise _invalid_receipt() from None


@dataclass(frozen=True, slots=True)
class _ReportReceiptContext:
    report: _EvidenceBundle = field(repr=False)
    target: _EvidenceBundle | None = field(repr=False)
    project_directory: Path = field(repr=False)
    project_identity: _Identity = field(repr=False)
    csv_receipts: tuple[_CsvReceipt, ...] = field(repr=False)
    project_observation: _ObservedArtifactRoot | None = field(default=None, repr=False)


def _verify_report_project(context: _ReportReceiptContext) -> None:
    observation = context.project_observation
    if observation is not None:
        if (
            type(observation) is not _ObservedArtifactRoot
            or observation.original != context.project_directory
            or observation.missing
            or observation.chain[-1][1] != context.project_identity
        ):
            raise _invalid_receipt()
        observation.verify()
    if _inspect_artifact_directory(context.project_directory) != context.project_identity:
        raise _invalid_receipt()


def _verified_report_references(
    context: _ReportReceiptContext | None,
    invocation_id: str,
    written: dict[int, int],
) -> dict[int, _ReportReference]:
    """Validate actual receipt facts and return only fixed locator categories."""
    if context is None:
        if written:
            raise _invalid_receipt()
        return {}
    try:
        return _verify_references(context, invocation_id, written)
    except (OSError, ValueError, TypeError, AttributeError):
        # Filesystem exceptions may contain authored paths. Never forward them.
        raise _invalid_receipt() from None


def _verify_references(
    context: _ReportReceiptContext,
    invocation_id: str,
    written: dict[int, int],
) -> dict[int, _ReportReference]:
    if (
        type(context) is not _ReportReceiptContext
        or not _valid_invocation(invocation_id)
        or type(context.report) is not _EvidenceBundle
        or not isinstance(context.project_directory, Path)
        or not context.project_directory.is_absolute()
        or not _valid_identity(context.project_identity)
    ):
        raise _invalid_receipt()
    _validate_csv_receipt_order(context.csv_receipts, written)
    if _inspect_artifact_directory(context.project_directory) != context.project_identity:
        raise _invalid_receipt()
    report = context.report
    report.verify(invocation_id)
    target = context.target
    if target is None:
        if written:
            raise _invalid_receipt()
        _verify_report_project(context)
        report.verify(invocation_id)
        return {}
    if type(target) is not _EvidenceBundle:
        raise _invalid_receipt()
    target.verify(invocation_id)
    same = report.directory_identity == target.directory_identity
    default_siblings = (
        report.root == context.project_directory / "reports"
        and target.root == context.project_directory / "target"
    )
    names = tuple(f"check-{ref}.csv" for ref in written)
    _matching_artifact_entries_batch(target.directory, names)
    references: dict[int, _ReportReference] = {}
    for receipt in context.csv_receipts:
        _verify_csv_receipt(receipt, target, written)
        if same:
            destination = report.directory / receipt.path.name
            reference: _ReportReference = "same_bundle"
        elif default_siblings:
            destination = (
                report.directory.parents[2]
                / "target"
                / "evidence"
                / invocation_id
                / receipt.path.name
            )
            reference = "default_siblings"
        else:
            references[receipt.check_ref] = "root_relative"
            continue
        if (
            _inspect_artifact_directory(destination.parent) != target.directory_identity
            or _regular_artifact_identity(destination.lstat()) != receipt.identity
        ):
            raise _invalid_receipt()
        references[receipt.check_ref] = reference
    _verify_report_project(context)
    report.verify(invocation_id)
    target.verify(invocation_id)
    _matching_artifact_entries_batch(target.directory, names)
    for receipt in context.csv_receipts:
        _verify_csv_receipt(receipt, target, written)
    return references
