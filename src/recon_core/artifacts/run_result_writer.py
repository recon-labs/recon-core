"""Private filesystem boundary for the required local run-result snapshot."""

import json
import os
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from recon_core.artifacts._output_stage import _commit_ordinary_output, _OutputPublicationError
from recon_core.artifacts._paths import (
    _inspect_artifact_directory,
    _inspect_regular_artifact,
    _observe_artifact_root,
    _ObservedArtifactRoot,
    _regular_artifact_identity,
    _verify_root_extension,
)

_RUN_RESULTS_FILENAME: Final = "run_results.json"


@dataclass(frozen=True, slots=True)
class _ResultDestination:
    directory: Path
    identity: tuple[int, int]
    observed: _ObservedArtifactRoot | None = field(default=None, repr=False)

    @property
    def final_path(self) -> Path:
        return self.directory / _RUN_RESULTS_FILENAME

    def verify(self) -> None:
        if self.observed is not None:
            self.observed.verify()
        if _inspect_artifact_directory(self.directory) != self.identity:
            raise OSError("Result destination identity changed.")


def _prepare_result_destination(
    target_path: Path, *, observed: _ObservedArtifactRoot | None = None
) -> _ResultDestination:
    """Verify the configured target and invalidate only the reserved old result."""
    directory = target_path.absolute()
    if observed is not None:
        if str(observed.original) != str(directory):
            raise OSError("Result destination observation does not match configured target.")
        observed.verify()
    previous_identity = _inspect_artifact_directory(directory, allow_missing=True)
    if observed is not None:
        observed.verify()
    directory.mkdir(parents=True, exist_ok=True)
    identity = _inspect_artifact_directory(directory)
    if identity is None or (previous_identity is not None and identity != previous_identity):
        raise OSError("Result destination identity unavailable or changed.")
    if observed is not None:
        prepared = _observe_artifact_root(directory)
        _verify_root_extension(observed, prepared)
        if prepared.missing or prepared.chain[-1][1] != identity:
            raise OSError("Result destination observation changed.")
        observed = prepared
    destination = _ResultDestination(directory, identity, observed)
    original = _inspect_regular_artifact(destination.final_path)
    destination.verify()
    if original is None:
        return destination

    current = _inspect_regular_artifact(destination.final_path)
    destination.verify()
    if current is None:
        return destination
    if current != original:
        raise OSError("Reserved result identity changed.")
    # Portable stat/unlink is not atomic compare-and-delete. Overlap is
    # ordered by actual unlink and replace under the cooperative boundary.
    destination.final_path.unlink(missing_ok=True)
    destination.verify()
    return destination


class _ResultPublicationError(OSError):
    """Safe failure with explicit uncertainty about owned staging residue."""

    def __init__(self, *, cleanup_uncertain: bool) -> None:
        super().__init__("Run result publication failed.")
        self.cleanup_uncertain = cleanup_uncertain


def _discard_owned_stage(
    destination: _ResultDestination, stage: Path, identity: tuple[int, int] | None
) -> bool:
    """Return whether cleanup is confirmed, never remove unverified entries."""
    try:
        destination.verify()
        current = _inspect_regular_artifact(stage)
        if current is None:
            return True
        if identity is None or current != identity:
            return False
        stage.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _publish_result(destination: _ResultDestination, snapshot: object) -> None:
    """Commit a previously validated snapshot; return only after atomic replace."""
    stage: Path | None = None
    identity: tuple[int, int] | None = None
    try:
        destination.verify()
        _inspect_regular_artifact(destination.final_path)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=".run_results.",
            suffix=".tmp",
            dir=destination.directory,
            delete=False,
        ) as stream:
            stage = Path(stream.name)
            destination.verify()
            identity = _regular_artifact_identity(os.fstat(stream.fileno()))
            if _inspect_regular_artifact(stage) != identity:
                raise OSError("Result staging identity unavailable or changed.")
            json.dump(snapshot, stream, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
            stream.flush()

        destination.verify()
        if _inspect_regular_artifact(stage) != identity:
            raise OSError("Result staging identity changed.")
        _inspect_regular_artifact(destination.final_path)
        destination.verify()
        os.replace(stage, destination.final_path)
    except Exception:
        cleanup_uncertain = stage is not None and not _discard_owned_stage(
            destination, stage, identity
        )
        raise _ResultPublicationError(cleanup_uncertain=cleanup_uncertain) from None


def _publish_v2_result(
    destination: _ResultDestination,
    snapshot: object,
    *,
    before_replace: Callable[[], None] | None = None,
) -> None:
    """Publish a validated v2 snapshot with ordinary destination inheritance."""

    def chunks() -> Iterator[bytes]:
        encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False)
        for fragment in encoder.iterencode(snapshot):
            yield fragment.encode("utf-8")
        yield b"\n"

    try:
        _commit_ordinary_output(
            destination.final_path,
            parent_identity=destination.identity,
            verify=destination.verify,
            chunks=chunks(),
            replace_existing=True,
            before_replace=before_replace,
        )
    except _OutputPublicationError as error:
        raise _ResultPublicationError(cleanup_uncertain=error.cleanup_uncertain) from None
