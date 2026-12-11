"""Shared ordinary same-directory staging for authorized persistent output."""

import os
from collections.abc import Callable, Iterable
from pathlib import Path
from uuid import uuid4

from recon_core.artifacts._paths import (
    _inspect_regular_artifact,
    _open_output_stage,
    _regular_artifact_identity,
)


class _OutputPublicationError(OSError):
    """Sanitized publication fault; unverified residue must not be removed."""

    def __init__(self, *, cleanup_uncertain: bool) -> None:
        super().__init__("Local output publication failed.")
        self.cleanup_uncertain = cleanup_uncertain


def _discard_output_stage(
    stage: Path, identity: tuple[int, int] | None, verify: Callable[[], None]
) -> bool:
    try:
        verify()
        current = _inspect_regular_artifact(stage)
        if current is None:
            return True
        if identity is None or current != identity:
            return False
        verify()
        if _inspect_regular_artifact(stage) != identity:
            return False
        stage.unlink(missing_ok=True)
        return True
    except (OSError, ValueError):
        return False


def _commit_ordinary_output(
    final: Path,
    *,
    parent_identity: tuple[int, int],
    verify: Callable[[], None],
    chunks: Iterable[bytes],
    expected_bytes: int | None = None,
    replace_existing: bool = False,
) -> tuple[tuple[int, int], int]:
    """Commit authorized bytes using the destination's ordinary creation policy.

    The owner supplies a verified destination and canonical final leaf.
    Return the actual stage identity and byte count only after replace.
    The required JSON owner retains cooperative last-replace semantics.
    """
    stage: Path | None = None
    identity: tuple[int, int] | None = None
    fd: int | None = None
    try:
        verify()
        if _inspect_regular_artifact(final) is not None and not replace_existing:
            raise OSError("Reserved output already exists.")
        candidate = final.parent / f".{final.name}.{uuid4().hex}.tmp"
        fd = _open_output_stage(candidate, parent_identity=parent_identity)
        stage = candidate
        identity = _regular_artifact_identity(os.fstat(fd))
        verify()
        if _inspect_regular_artifact(stage) != identity:
            raise OSError("Output stage identity changed.")
        stream = os.fdopen(fd, "wb")
        fd = None
        count = 0
        with stream:
            for chunk in chunks:
                if type(chunk) is not bytes:
                    raise OSError("Invalid output chunk.")
                if expected_bytes is not None and count + len(chunk) > expected_bytes:
                    raise OSError("Output byte count disagrees.")
                if stream.write(chunk) != len(chunk):
                    raise OSError("Incomplete output write.")
                count += len(chunk)
            if count <= 0 or (expected_bytes is not None and count != expected_bytes):
                raise OSError("Output byte count disagrees.")
            stream.flush()
            info = os.fstat(stream.fileno())
            if _regular_artifact_identity(info) != identity or info.st_size != count:
                raise OSError("Output stage identity or size changed.")
        verify()
        if _inspect_regular_artifact(stage) != identity or stage.lstat().st_size != count:
            raise OSError("Output stage identity or size changed.")
        if _inspect_regular_artifact(final) is not None and not replace_existing:
            raise OSError("Reserved output already exists.")
        verify()
        if _inspect_regular_artifact(stage) != identity or stage.lstat().st_size != count:
            raise OSError("Output stage identity or size changed.")
        if _inspect_regular_artifact(final) is not None and not replace_existing:
            raise OSError("Reserved output already exists.")
        os.replace(stage, final)
        return identity, count
    except Exception:
        cleanup_uncertain = False
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                cleanup_uncertain = True
        if stage is not None and not _discard_output_stage(stage, identity, verify):
            cleanup_uncertain = True
        raise _OutputPublicationError(cleanup_uncertain=cleanup_uncertain) from None
