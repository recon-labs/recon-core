"""Filesystem conformance for the reserved run-result destination."""

import os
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
