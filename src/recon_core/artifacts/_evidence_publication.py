"""Private local evidence receipt verification and report reference ownership.

Bundle identities and receipts are supplied by the publication owner, never
adopted from an existing arbitrary directory. Exclusive creation and staging
are handled by the later publication lifecycle in this same module.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from recon_core.artifacts._paths import (
    _inspect_artifact_directory,
    _matching_artifact_entries,
    _matching_artifact_entries_batch,
    _observe_artifact_root,
    _ObservedArtifactRoot,
    _regular_artifact_identity,
    _UnverifiedRootAliasError,
)
from recon_core.artifacts.run_result_writer import _RUN_RESULTS_FILENAME, _ResultDestination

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
        return _EvidenceRootPlan(target, None, False, False)
    try:
        report = _observe_artifact_root(report_path)
    except (OSError, ValueError):
        return _EvidenceRootPlan(target, None, True, False)
    if unverified is not None:
        if _reserved_bundle_suffix(unverified.suffix_under(report)):
            raise _unsafe_destination()
        # No other mutual conflict can be proved. Preserve the existing
        # mandatory target lifecycle without authorizing optional output.
        return _EvidenceRootPlan(None, None, True, False)
    assert target is not None
    target_suffix = target.suffix_under(report)
    if _reserved_bundle_suffix(target_suffix):
        raise _unsafe_destination()
    suffix = report.suffix_under(target)
    if _reserved_bundle_suffix(suffix) or (
        suffix and suffix[0].casefold() == _RUN_RESULTS_FILENAME
    ):
        return _EvidenceRootPlan(target, None, True, False)
    if (target_suffix is None and target.suffix_under(report, ambiguous_case=True) is not None) or (
        suffix is None and report.suffix_under(target, ambiguous_case=True) is not None
    ):
        # Missing configured components with different spellings cannot
        # establish an actual alias. Fail only the unverified report writer.
        return _EvidenceRootPlan(target, None, True, False)
    return _EvidenceRootPlan(target, report, False, suffix == ())


@dataclass(frozen=True, slots=True)
class _EvidenceBundle:
    root: Path = field(repr=False)
    invocation_id: str
    root_identity: _Identity = field(repr=False)
    parent_identity: _Identity = field(repr=False)
    directory_identity: _Identity = field(repr=False)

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
        if (
            _inspect_artifact_directory(self.root) != self.root_identity
            or _inspect_artifact_directory(directory.parent) != self.parent_identity
            or _inspect_artifact_directory(directory) != self.directory_identity
        ):
            raise _invalid_receipt()
        _matching_artifact_entries(directory.parent)
        _matching_artifact_entries(directory)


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


def _verify_snapshot_receipts(
    invocation_id: str,
    destination: _ResultDestination | None,
    report_root: Path | None,
    written: dict[int, int],
    encoded_bytes: dict[int, int],
    csv_receipts: tuple[_CsvReceipt, ...],
    report_receipt: _ReportReceipt | None,
) -> None:
    """Check owner-supplied evidence leaves against the invocation destinations.

    The later writer owns exclusive creation and the final commit event. This
    verification never adopts an existing file as an invocation-owned receipt.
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
            _matching_artifact_entries_batch(target.directory, names)
            target.verify(invocation_id)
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
            _matching_artifact_entries(report_receipt.path)
            report.verify(invocation_id)
        destination.verify()
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        raise _invalid_receipt() from None


@dataclass(frozen=True, slots=True)
class _ReportReceiptContext:
    report: _EvidenceBundle = field(repr=False)
    target: _EvidenceBundle | None = field(repr=False)
    project_directory: Path = field(repr=False)
    project_identity: _Identity = field(repr=False)
    csv_receipts: tuple[_CsvReceipt, ...] = field(repr=False)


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
    _matching_artifact_entries_batch(target.directory, names)
    report.verify(invocation_id)
    target.verify(invocation_id)
    if _inspect_artifact_directory(context.project_directory) != context.project_identity:
        raise _invalid_receipt()
    return references
