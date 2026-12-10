"""Filesystem safeguards for generated artifact writers."""

import stat
from os import stat_result
from pathlib import Path


def ensure_real_artifact_directory(output_dir: Path) -> None:
    """Create an artifact directory after rejecting symlinked path components."""
    reject_symlinked_path_components(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    reject_symlinked_path_components(output_dir)


def reject_symlinked_path_components(path: Path) -> None:
    """Reject a path if any existing component is a symlink."""
    current_path = Path(path.anchor) if path.is_absolute() else Path()
    parts = path.parts[1:] if path.is_absolute() else path.parts

    for part in parts:
        current_path = current_path / part
        if current_path.is_symlink():
            raise FileExistsError(f"Artifact path contains a symlink: {current_path}")


def artifact_output_path(output_dir: Path, artifact_name: str) -> Path:
    """Build an artifact path from a safe filename stem."""
    _validate_artifact_filename_stem(artifact_name)
    return output_dir / f"{artifact_name}.yml"


def ensure_safe_artifact_write(output_path: Path, *, overwrite: bool) -> None:
    """Reject unintentional overwrites and case-insensitive path collisions."""
    output_dir = output_path.parent
    if not output_dir.exists():
        return

    if output_path.is_symlink():
        raise FileExistsError(f"Artifact output path is a symlink: {output_path}")
    if output_path.exists() and not output_path.is_file():
        raise FileExistsError(f"Artifact output path is not a file: {output_path}")

    matching_paths = _matching_artifact_entries(output_path)

    if matching_paths and not overwrite:
        raise FileExistsError(f"Artifact already exists: {output_path}")


def _matching_artifact_entries(output_path: Path) -> tuple[Path, ...]:
    """Find the reserved name and reject alternate case spellings."""
    return _matching_artifact_entries_batch(output_path.parent, (output_path.name,))[
        output_path.name
    ]


def _matching_artifact_entries_batch(
    directory: Path, names: tuple[str, ...]
) -> dict[str, tuple[Path, ...]]:
    """Apply the existing case-collision guard with one directory enumeration."""
    folded = {name.casefold(): name for name in names}
    if len(folded) != len(names):
        raise ValueError("Duplicate reserved artifact names.")
    matches: dict[str, list[Path]] = {name: [] for name in names}
    for entry in directory.iterdir():
        reserved = folded.get(entry.name.casefold())
        if reserved is not None:
            matches[reserved].append(entry)

    for name, entries in matches.items():
        case_collisions = tuple(entry for entry in entries if entry.name != name)
        if case_collisions:
            colliding_names = ", ".join(path.name for path in case_collisions)
            raise FileExistsError(
                f"Artifact filename {name} has a case-insensitive collision "
                f"with existing artifact {colliding_names} under {directory}."
            )
    return {name: tuple(entries) for name, entries in matches.items()}


def _is_redirect(info: stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _artifact_identity(info: stat_result) -> tuple[int, int]:
    if info.st_ino <= 0 or info.st_dev < 0:
        raise OSError("Artifact filesystem identity unavailable.")
    return info.st_dev, info.st_ino


def _inspect_artifact_directory(
    path: Path, *, allow_missing: bool = False
) -> tuple[int, int] | None:
    """Inspect components without resolving filesystem redirects."""
    for component in (*reversed(path.parents), path):
        try:
            info = component.lstat()
        except FileNotFoundError:
            if allow_missing:
                continue
            raise
        if _is_redirect(info) or not stat.S_ISDIR(info.st_mode):
            raise OSError("Unsafe artifact directory.")
        if component == path:
            return _artifact_identity(info)
    return None


def _inspect_regular_artifact(path: Path) -> tuple[int, int] | None:
    """Inspect the reserved name without following or accepting linked files."""
    _matching_artifact_entries(path)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return _regular_artifact_identity(info)


def _regular_artifact_identity(info: stat_result) -> tuple[int, int]:
    """Require a regular single-link artifact with a known filesystem identity."""
    if _is_redirect(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise OSError("Unsafe reserved artifact entry.")
    return _artifact_identity(info)


def _validate_artifact_filename_stem(artifact_name: str) -> None:
    if (
        not artifact_name
        or artifact_name in {".", ".."}
        or "/" in artifact_name
        or "\\" in artifact_name
        or Path(artifact_name).is_absolute()
    ):
        raise ValueError(f"Artifact name {artifact_name!r} is not a safe artifact filename stem.")
