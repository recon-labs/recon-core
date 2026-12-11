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
            verify()
            absent = _inspect_regular_artifact(stage) is None
            verify()
            return absent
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
    before_replace: Callable[[], None] | None = None,
) -> tuple[tuple[int, int], int]:
    """Commit authorized bytes using the destination's ordinary creation policy.

    The owner supplies a verified destination and canonical final leaf.
    Return the actual stage identity and byte count only after replace.
    The required JSON owner retains cooperative last-replace semantics.
    """
    stage: Path | None = None
    identity: tuple[int, int] | None = None
    fd: int | None = None
    close_uncertain = False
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
        # Keep one descriptor owner even if the stream wrapper fails to
        # close. Do not retry a close whose result is uncertain.
        count = 0
        with os.fdopen(fd, "wb", closefd=False) as stream:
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
        closing_fd, fd = fd, None
        close_uncertain = True
        os.close(closing_fd)
        close_uncertain = False
        verify()
        if _inspect_regular_artifact(stage) != identity or stage.lstat().st_size != count:
            raise OSError("Output stage identity or size changed.")
        if _inspect_regular_artifact(final) is not None and not replace_existing:
            raise OSError("Reserved output already exists.")
        verify()
        if before_replace is not None:
            before_replace()
        if _inspect_regular_artifact(stage) != identity or stage.lstat().st_size != count:
            raise OSError("Output stage identity or size changed.")
        if _inspect_regular_artifact(final) is not None and not replace_existing:
            raise OSError("Reserved output already exists.")
        os.replace(stage, final)
        return identity, count
    except Exception:
        cleanup_uncertain = close_uncertain
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                cleanup_uncertain = True
        if stage is not None and not _discard_output_stage(stage, identity, verify):
            cleanup_uncertain = True
        raise _OutputPublicationError(cleanup_uncertain=cleanup_uncertain) from None
