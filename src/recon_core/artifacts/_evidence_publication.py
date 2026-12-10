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
    _inspect_regular_artifact,
    _matching_artifact_entries,
    _regular_artifact_identity,
)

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

    def verify(self, invocation_id: str) -> None:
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
        self.bundle.verify(invocation_id)
        path = self.path
        if _inspect_regular_artifact(path) != self.identity:
            raise _invalid_receipt()
        info = path.lstat()
        if (
            _regular_artifact_identity(info) != self.identity
            or info.st_size != self.encoded_bytes
        ):
            raise _invalid_receipt()
        self.bundle.verify(invocation_id)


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
        or type(context.csv_receipts) is not tuple
        or any(type(receipt) is not _CsvReceipt for receipt in context.csv_receipts)
        or any(type(receipt.check_ref) is not int for receipt in context.csv_receipts)
        or tuple(receipt.check_ref for receipt in context.csv_receipts) != tuple(written)
    ):
        raise _invalid_receipt()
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
    references: dict[int, _ReportReference] = {}
    for receipt in context.csv_receipts:
        if (
            receipt.bundle is not target
            or receipt.exported_records != written[receipt.check_ref]
        ):
            raise _invalid_receipt()
        receipt.verify(invocation_id)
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
            or _inspect_regular_artifact(destination) != receipt.identity
        ):
            raise _invalid_receipt()
        references[receipt.check_ref] = reference
    report.verify(invocation_id)
    target.verify(invocation_id)
    if _inspect_artifact_directory(context.project_directory) != context.project_identity:
        raise _invalid_receipt()
    return references
