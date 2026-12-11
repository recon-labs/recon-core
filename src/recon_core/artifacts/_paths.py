"""Filesystem safeguards for generated artifact writers."""

import os
import stat
from dataclasses import dataclass, field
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


def _inspect_directory_component(path: Path) -> stat_result:
    info = path.lstat()
    if _is_redirect(info) or not stat.S_ISDIR(info.st_mode):
        raise OSError("Unsafe artifact directory.")
    return info


def _directory_component_identity(path: Path) -> tuple[int, int]:
    return _artifact_identity(_inspect_directory_component(path))


@dataclass(frozen=True, slots=True)
class _ObservedArtifactRoot:
    original: Path = field(repr=False)
    # Normalized chain only after actual components have been observed.
    chain: tuple[tuple[Path, tuple[int, int]], ...] = field(repr=False)
    missing: tuple[str, ...] = field(repr=False)
    # Include components traversed before '..', not only the final chain.
    visited: tuple[tuple[Path, tuple[int, int]], ...] = field(repr=False)

    def verify(self) -> None:
        if _observe_artifact_root(self.original) != self:
            raise OSError("Artifact root observation changed.")

    def suffix_under(
        self, parent: "_ObservedArtifactRoot", *, ambiguous_case: bool = False
    ) -> tuple[str, ...] | None:
        """Match an actual ancestor identity, then its planned missing suffix.

        Casefold comparison is only for rejecting unproven optional relations;
        it must never authorize sharing a configured root.
        """
        anchor = parent.chain[-1][1]
        for index in range(len(self.chain) - 1, -1, -1):
            if self.chain[index][1] != anchor:
                continue
            suffix = tuple(path.name for path, _ in self.chain[index + 1 :]) + self.missing
            prefix = suffix[: len(parent.missing)]
            if prefix == parent.missing or (
                ambiguous_case
                and tuple(part.casefold() for part in prefix)
                == tuple(part.casefold() for part in parent.missing)
            ):
                return suffix[len(parent.missing) :]
        return None


class _UnverifiedRootAliasError(ValueError):
    """A parent traversal could not be verified; retain the known prefix."""

    def __init__(self, prefix: _ObservedArtifactRoot) -> None:
        super().__init__("Artifact root alias could not be verified.")
        self.prefix = prefix


def _observe_artifact_root(path: Path) -> _ObservedArtifactRoot:
    """Read original components without creating, following redirects or guessing aliases."""
    original = path.absolute()
    current = Path(original.anchor)
    first = (current, _directory_component_identity(current))
    chain = [first]
    visited = [first]
    missing: list[str] = []
    for part in original.parts[1:]:
        if part == "..":
            prefix = _ObservedArtifactRoot(current, tuple(chain), tuple(missing), tuple(visited))
            if missing:
                raise _UnverifiedRootAliasError(prefix)
        current /= part
        if missing:
            missing.append(part)
            continue
        try:
            identity = _directory_component_identity(current)
        except FileNotFoundError:
            if part == "..":
                raise _UnverifiedRootAliasError(prefix) from None
            missing.append(part)
            continue
        visited.append((current, identity))
        if part == "..":
            if len(chain) > 1:
                chain.pop()
            if chain[-1][1] != identity:
                raise _UnverifiedRootAliasError(prefix)
        else:
            chain.append((current, identity))
    return _ObservedArtifactRoot(original, tuple(chain), tuple(missing), tuple(visited))


def _verify_root_extension(
    before: _ObservedArtifactRoot,
    after: _ObservedArtifactRoot,
    *,
    created: frozenset[tuple[int, int]] | None = None,
) -> None:
    # Only the mandatory target preparation may explain newly observed
    # components. A changed existing identity is never a creation.
    if (
        before.original != after.original
        or after.visited[: len(before.visited)] != before.visited
        or after.chain[: len(before.chain)] != before.chain
        or tuple(path.name for path, _ in after.chain[len(before.chain) :]) + after.missing
        != before.missing
        or (
            created is not None
            and any(identity not in created for _, identity in after.visited[len(before.visited) :])
        )
    ):
        raise OSError("Artifact root observation changed.")


def _inspect_artifact_directory(
    path: Path, *, allow_missing: bool = False
) -> tuple[int, int] | None:
    """Inspect components without resolving filesystem redirects."""
    for component in (*reversed(path.parents), path):
        try:
            info = _inspect_directory_component(component)
        except FileNotFoundError:
            if allow_missing:
                continue
            raise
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


def _verify_output_parent(path: Path, parent_identity: tuple[int, int]) -> None:
    """Require a verified existing parent and a vacant generated entry."""
    if (
        not path.is_absolute()
        or path.name in ("", ".", "..")
        or _inspect_artifact_directory(path.parent) != parent_identity
        or _matching_artifact_entries(path)
        or _inspect_artifact_directory(path.parent) != parent_identity
    ):
        raise OSError("Unsafe local output creation.")


class _OutputDirectoryCreationError(OSError):
    """Creation completed but the directory's ownership could not be proved."""

    def __init__(self) -> None:
        super().__init__("Local output directory identity changed.")


def _create_output_directory(path: Path, *, parent_identity: tuple[int, int]) -> tuple[int, int]:
    """Exclusively create a generated directory using ordinary OS inheritance."""
    _verify_output_parent(path, parent_identity)
    path.mkdir(mode=0o777)
    try:
        identity = _inspect_artifact_directory(path)
        if identity is None or _inspect_artifact_directory(path.parent) != parent_identity:
            raise _OutputDirectoryCreationError()
        _matching_artifact_entries(path)
        if (
            _inspect_artifact_directory(path) != identity
            or _inspect_artifact_directory(path.parent) != parent_identity
        ):
            raise _OutputDirectoryCreationError()
    except (OSError, ValueError):
        # mkdir succeeded, but do not remove an entry without a complete proof.
        raise _OutputDirectoryCreationError() from None
    return identity


def _open_output_stage(path: Path, *, parent_identity: tuple[int, int]) -> int:
    """Open an ordinary exclusive output stage; caller owns the returned descriptor.

    No ACL/mode adjustment, umask change or private-scratch policy. The
    publication owner must record handle identity, verify the path and parent,
    close the descriptor and handle only proven-owned residue.
    """
    _verify_output_parent(path, parent_identity)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    return os.open(path, flags, 0o666)


def _validate_artifact_filename_stem(artifact_name: str) -> None:
    if (
        not artifact_name
        or artifact_name in {".", ".."}
        or "/" in artifact_name
        or "\\" in artifact_name
        or Path(artifact_name).is_absolute()
    ):
        raise ValueError(f"Artifact name {artifact_name!r} is not a safe artifact filename stem.")
