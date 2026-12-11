"""Filesystem conformance for the reserved run-result destination."""

import errno
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from importlib import import_module
from pathlib import Path

import pytest


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("old_content", ['{"old": true}', "malformed", None])
def test_preflight_invalidates_only_reserved_snapshot(
    tmp_path: Path, old_content: str | None
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve() / "target"
    target.mkdir()
    final = target / "run_results.json"
    if old_content is not None:
        final.write_text(old_content, encoding="utf-8")
    unrelated = target / "manifest.json"
    unrelated.write_text("keep", encoding="utf-8")
    residue = target / ".run_results.abandoned.tmp"
    residue.write_text("keep residue", encoding="utf-8")

    writer._prepare_result_destination(target)

    assert not final.exists()
    assert unrelated.read_text(encoding="utf-8") == "keep"
    assert residue.read_text(encoding="utf-8") == "keep residue"


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_preflight_creates_missing_configured_directory(tmp_path: Path) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve() / "external" / "nested"
    writer._prepare_result_destination(target)
    assert target.is_dir()
    assert list(target.iterdir()) == []


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("kind", ["directory", "hardlink", "case_collision", "symlink"])
def test_preflight_refuses_unsafe_reserved_entry(tmp_path: Path, kind: str) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    root = tmp_path.resolve()
    target = root / "target"
    target.mkdir()
    final = target / "run_results.json"
    original = root / "private-original"
    original.write_text("keep", encoding="utf-8")
    if kind == "directory":
        final.mkdir()
        (final / "keep").write_text("keep", encoding="utf-8")
    elif kind == "hardlink":
        os.link(original, final)
    elif kind == "case_collision":
        final = target / "RUN_RESULTS.JSON"
        final.write_text("keep", encoding="utf-8")
    else:
        try:
            final.symlink_to(original)
        except OSError:
            pytest.skip("Symlink creation unavailable in this environment")

    with pytest.raises(OSError):
        writer._prepare_result_destination(target)

    assert final.exists()
    assert original.read_text(encoding="utf-8") == "keep"
    if kind == "directory":
        assert (final / "keep").read_text(encoding="utf-8") == "keep"
    else:
        assert final.read_text(encoding="utf-8") == "keep"


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_preflight_refuses_file_as_target_directory(tmp_path: Path) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve() / "target"
    target.write_text("keep", encoding="utf-8")
    with pytest.raises(OSError):
        writer._prepare_result_destination(target)
    assert target.read_text(encoding="utf-8") == "keep"


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_preflight_rejects_redirected_parent(tmp_path: Path) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    root = tmp_path.resolve()
    actual = root / "actual"
    actual.mkdir()
    final = actual / "run_results.json"
    final.write_text("keep", encoding="utf-8")
    redirect = root / "redirect"
    try:
        redirect.symlink_to(actual, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlink creation unavailable in this environment")
    with pytest.raises(OSError):
        writer._prepare_result_destination(redirect)
    assert final.read_text(encoding="utf-8") == "keep"


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("change", ["replaced", "disappeared"])
def test_preflight_observed_concurrent_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    final = target / "run_results.json"
    final.write_text("old", encoding="utf-8")
    other = target / "other.json"
    other.write_text("new", encoding="utf-8")
    inspect = writer._inspect_regular_artifact

    def observe(path: Path) -> tuple[int, int] | None:
        identity = inspect(path)
        if identity is not None and other.exists():
            if change == "replaced":
                other.replace(final)
            else:
                final.unlink()
                other.unlink()
        return identity

    monkeypatch.setattr(writer, "_inspect_regular_artifact", observe)
    if change == "replaced":
        with pytest.raises(OSError, match="identity changed"):
            writer._prepare_result_destination(target)
        assert final.read_text(encoding="utf-8") == "new"
    else:
        writer._prepare_result_destination(target)
        assert not final.exists()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_preflight_preserves_snapshot_on_unlink_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    final = target / "run_results.json"
    final.write_text("old", encoding="utf-8")
    original_unlink = Path.unlink

    def refuse(path: Path, missing_ok: bool = False) -> None:
        if path == final:
            raise PermissionError("Injected unlink denial")
        original_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", refuse)
    with pytest.raises(PermissionError):
        writer._prepare_result_destination(target)
    assert final.read_text(encoding="utf-8") == "old"


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_publication_stages_complete_utf8_before_atomic_replace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    destination = writer._prepare_result_destination(target)
    payload = {"invocation_id": "new", "label": "réconciliation", "count": 0}
    original_replace = os.replace
    final = target / "run_results.json"
    observed: list[Path] = []

    def observe(source: Path, destination_path: Path) -> None:
        stage = Path(source)
        assert stage.parent == target
        assert stage != final
        assert Path(destination_path) == final
        assert not final.exists()
        assert json.loads(stage.read_text(encoding="utf-8")) == payload
        observed.append(stage)
        original_replace(source, destination_path)

    monkeypatch.setattr(os, "replace", observe)
    writer._publish_result(destination, payload)
    assert len(observed) == 1
    assert not observed[0].exists()
    assert json.loads(final.read_text(encoding="utf-8")) == payload
    assert list(target.iterdir()) == [final]


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("invalid", [float("nan"), float("inf"), object()])
def test_publication_rejects_non_json_without_final_or_residue(
    tmp_path: Path, invalid: object
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    destination = writer._prepare_result_destination(target)
    with pytest.raises(OSError):
        writer._publish_result(destination, {"invalid": invalid})
    assert list(target.iterdir()) == []


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_publication_failed_replace_preserves_other_committed_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    first = writer._prepare_result_destination(target)
    second = writer._prepare_result_destination(target)
    writer._publish_result(second, {"invocation_id": "second"})
    final = target / "run_results.json"
    residue = target / ".run_results.abandoned.tmp"
    residue.write_text("keep", encoding="utf-8")

    def refuse(source: Path, destination_path: Path) -> None:
        assert Path(source).parent == target
        assert Path(destination_path) == final
        raise PermissionError("Injected replacement denial")

    monkeypatch.setattr(os, "replace", refuse)
    with pytest.raises(OSError):
        writer._publish_result(first, {"invocation_id": "first"})
    assert json.loads(final.read_text(encoding="utf-8")) == {"invocation_id": "second"}
    assert residue.read_text(encoding="utf-8") == "keep"
    assert set(target.iterdir()) == {final, residue}


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_publication_overlapping_runs_commit_in_replace_order(tmp_path: Path) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    first = writer._prepare_result_destination(target)
    second = writer._prepare_result_destination(target)
    writer._publish_result(second, {"invocation_id": "second"})
    writer._publish_result(first, {"invocation_id": "first"})
    final = target / "run_results.json"
    assert json.loads(final.read_text(encoding="utf-8")) == {"invocation_id": "first"}
    writer._prepare_result_destination(target)
    assert not final.exists()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("fault", ["disk_full", "close", "cleanup"])
def test_publication_faults_report_owned_cleanup_truthfully(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    destination = writer._prepare_result_destination(target)
    original_unlink = Path.unlink
    original_temp = writer.tempfile.NamedTemporaryFile

    def fail_dump(*args: object, **kwargs: object) -> None:
        raise OSError(errno.ENOSPC, "private disk fault")

    @contextmanager
    def fail_close(*args, **kwargs):
        with original_temp(*args, **kwargs) as stream:
            yield stream
        raise OSError("private close fault")

    def refuse_cleanup(path: Path, missing_ok: bool = False) -> None:
        if path.name.startswith(".run_results."):
            raise PermissionError("private cleanup fault")
        original_unlink(path, missing_ok=missing_ok)

    if fault == "close":
        monkeypatch.setattr(writer.tempfile, "NamedTemporaryFile", fail_close)
    else:
        monkeypatch.setattr(writer.json, "dump", fail_dump)
    if fault == "cleanup":
        monkeypatch.setattr(Path, "unlink", refuse_cleanup)

    with pytest.raises(writer._ResultPublicationError) as caught:
        writer._publish_result(destination, {"invocation_id": "new"})
    assert caught.value.cleanup_uncertain is (fault == "cleanup")
    assert "private" not in str(caught.value)
    assert not destination.final_path.exists()
    assert len(list(target.iterdir())) == int(fault == "cleanup")


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.parametrize("change", ["stage", "directory"])
def test_publication_preserves_unowned_replacements(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    root = tmp_path.resolve()
    target = root / "target"
    destination = writer._prepare_result_destination(target)
    original_temp = writer.tempfile.NamedTemporaryFile
    moved = root / "moved"

    @contextmanager
    def substitute(*args, **kwargs):
        with original_temp(*args, **kwargs) as stream:
            stage = Path(stream.name)
            yield stream
        if change == "stage":
            stage.rename(root / "original-stage")
            stage.write_text("foreign stage", encoding="utf-8")
        else:
            target.rename(moved)
            target.mkdir()
            (target / stage.name).write_text("foreign stage", encoding="utf-8")

    monkeypatch.setattr(writer.tempfile, "NamedTemporaryFile", substitute)
    with pytest.raises(writer._ResultPublicationError) as caught:
        writer._publish_result(destination, {"invocation_id": "new"})
    assert caught.value.cleanup_uncertain is True
    assert not destination.final_path.exists()
    assert [entry.read_text(encoding="utf-8") for entry in target.iterdir()] == ["foreign stage"]


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_publication_abrupt_exit_leaves_no_partial_final(tmp_path: Path) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    script = """
import os
import sys
from pathlib import Path
from recon_core.artifacts.run_result_writer import (
    _prepare_result_destination, _publish_result,
)
destination = _prepare_result_destination(Path(sys.argv[1]))
os.replace = lambda *args: os._exit(73)
_publish_result(destination, {"invocation_id": "abrupt"})
"""
    child = subprocess.run([sys.executable, "-c", script, str(target)], check=False)
    assert child.returncode == 73
    final = target / "run_results.json"
    assert not final.exists()
    residue = list(target.iterdir())
    assert len(residue) == 1
    assert residue[0].name.startswith(".run_results.")
    destination = writer._prepare_result_destination(target)
    writer._publish_result(destination, {"invocation_id": "later"})
    assert residue[0].exists()
    assert json.loads(final.read_text(encoding="utf-8")) == {"invocation_id": "later"}


@pytest.mark.regression_capture("run-result-publication-lifecycle")
@pytest.mark.skipif(os.name != "nt", reason="Windows junction")
def test_preflight_rejects_actual_windows_junction(tmp_path: Path) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    root = tmp_path.resolve()
    actual = root / "actual"
    actual.mkdir()
    final = actual / "run_results.json"
    final.write_text("keep", encoding="utf-8")
    junction = root / "junction"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(actual)], check=True)
    try:
        with pytest.raises(OSError):
            writer._prepare_result_destination(junction)
        assert final.read_text(encoding="utf-8") == "keep"
    finally:
        junction.rmdir()


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_publication_requires_open_handle_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    target = tmp_path.resolve()
    destination = writer._prepare_result_destination(target)
    foreign = target / "foreign"
    foreign.write_text("keep", encoding="utf-8")
    foreign_info = foreign.stat()

    def wrong_identity(fd: int) -> os.stat_result:
        return foreign_info

    monkeypatch.setattr(writer.os, "fstat", wrong_identity)
    with pytest.raises(writer._ResultPublicationError) as caught:
        writer._publish_result(destination, {"invocation_id": "new"})
    assert caught.value.cleanup_uncertain is True
    assert not destination.final_path.exists()
    assert foreign.read_text(encoding="utf-8") == "keep"
    assert len(list(target.glob(".run_results.*.tmp"))) == 1


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_observed_target_rejects_ancestor_replacement_before_invalidation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    paths = import_module("recon_core.artifacts._paths")
    root = tmp_path.resolve()
    parent = root / "parent"
    target = parent / "target"
    target.mkdir(parents=True)
    final = target / "run_results.json"
    final.write_bytes(b"previous")
    observed = paths._observe_artifact_root(target)
    original = writer._inspect_artifact_directory
    changed = False

    def inspect(path, *, allow_missing=False):
        nonlocal changed
        identity = original(path, allow_missing=allow_missing)
        if allow_missing and not changed:
            changed = True
            parent.rename(root / "moved")
            parent.mkdir()
            (root / "moved" / "target").rename(target)
        return identity

    monkeypatch.setattr(writer, "_inspect_artifact_directory", inspect)
    with pytest.raises(OSError, match="observation changed"):
        writer._prepare_result_destination(target, observed=observed)
    assert changed
    assert final.read_bytes() == b"previous"


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_observed_target_rejects_changed_ancestor_after_mkdir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    paths = import_module("recon_core.artifacts._paths")
    root = tmp_path.resolve()
    parent = root / "parent"
    parent.mkdir()
    target = parent / "target"
    observed = paths._observe_artifact_root(target)
    original = Path.mkdir
    changed = False

    def mkdir(path, *args, **kwargs):
        nonlocal changed
        original(path, *args, **kwargs)
        if path == target and not changed:
            changed = True
            parent.rename(root / "moved")
            original(parent)
            original(target)
            (target / "run_results.json").write_bytes(b"foreign")

    monkeypatch.setattr(Path, "mkdir", mkdir)
    with pytest.raises(OSError, match="observation changed"):
        writer._prepare_result_destination(target, observed=observed)
    assert changed
    assert (target / "run_results.json").read_bytes() == b"foreign"


@pytest.mark.regression_capture("run-result-publication-lifecycle")
def test_observed_target_creation_retains_ancestor_identity_for_publication(tmp_path: Path) -> None:
    writer = import_module("recon_core.artifacts.run_result_writer")
    paths = import_module("recon_core.artifacts._paths")
    root = tmp_path.resolve()
    parent = root / "parent"
    target = parent / "target"
    destination = writer._prepare_result_destination(
        target, observed=paths._observe_artifact_root(target)
    )
    writer._publish_result(destination, {"current": True})
    final = target / "run_results.json"
    assert json.loads(final.read_bytes()) == {"current": True}
    parent.rename(root / "moved")
    parent.mkdir()
    (root / "moved" / "target").rename(target)
    with pytest.raises(writer._ResultPublicationError):
        writer._publish_result(destination, {"foreign": True})
    assert json.loads(final.read_bytes()) == {"current": True}
