"""Private filesystem boundary for the required local run-result snapshot."""

from dataclasses import dataclass
from pathlib import Path

from recon_core.artifacts._paths import (
    _inspect_artifact_directory,
    _inspect_regular_artifact,
)

_RUN_RESULTS_FILENAME = "run_results.json"


@dataclass(frozen=True, slots=True)
class _ResultDestination:
    directory: Path
    identity: tuple[int, int]

    @property
    def final_path(self) -> Path:
        return self.directory / _RUN_RESULTS_FILENAME

    def verify(self) -> None:
        if _inspect_artifact_directory(self.directory) != self.identity:
            raise OSError("Result destination identity changed.")


def _prepare_result_destination(target_path: Path) -> _ResultDestination:
    """Verify the configured target and invalidate only the reserved old result."""
    directory = target_path.absolute()
    previous_identity = _inspect_artifact_directory(directory, allow_missing=True)
    directory.mkdir(parents=True, exist_ok=True)
    identity = _inspect_artifact_directory(directory)
    if identity is None or (previous_identity is not None and identity != previous_identity):
        raise OSError("Result destination identity unavailable or changed.")
    destination = _ResultDestination(directory, identity)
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
    try:
        destination.final_path.unlink()
    except FileNotFoundError:
        pass
    destination.verify()
    return destination
