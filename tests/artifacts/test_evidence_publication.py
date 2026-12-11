"""Test-first local evidence namespace preflight; never adopt prior output."""

from importlib import import_module
from pathlib import Path

import pytest

from recon_core.artifacts.run_result_writer import _prepare_result_destination

_RUN = "run-" + "a" * 32
_OLD = "run-" + "b" * 32


def _preflight(target: Path, report: Path | None):
    owner = import_module("recon_core.artifacts._evidence_publication")
    prepare = getattr(owner, "_preflight_evidence_roots", None)
    assert callable(prepare), "Read-only evidence root preflight is not implemented."
    return prepare(target, report)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "relation",
    ("same", "alias", "distinct", "nested", "evidence_parent", "missing_same", "missing_distinct"),
)
def test_verified_root_and_namespace_conflicts(tmp_path: Path, relation: str) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    target.mkdir()
    (target / "ordinary").mkdir()
    (target / "evidence").mkdir()
    old = target / "run_results.json"
    old.write_bytes(b"old")
    report = {
        "same": target,
        "alias": target / "ordinary" / "..",
        "distinct": root / "reports",
        "nested": target / "ordinary" / "reports",
        "evidence_parent": target / "evidence",
        "missing_same": root / "new",
        "missing_distinct": root / "new-report",
    }[relation]
    if relation == "missing_same":
        target = report
    before = sorted(str(path.relative_to(root)) for path in root.rglob("*"))
    plan = _preflight(target, report)
    assert plan.target is not None
    assert plan.report is not None
    assert not plan.report_failed
    assert plan.shared_root is (relation in ("same", "alias", "missing_same"))
    plan.verify_observed()
    assert sorted(str(path.relative_to(root)) for path in root.rglob("*")) == before
    assert old.read_bytes() == b"old"


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("bundle", (_RUN, _OLD, _OLD.upper()))
@pytest.mark.parametrize("nested", (False, True))
def test_report_inside_reserved_target_bundle_fails_report_only(
    tmp_path: Path, bundle: str, nested: bool
) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    report = target / "evidence" / bundle
    report.mkdir(parents=True)
    keep = report / "keep.csv"
    keep.write_bytes(b"previous")
    if nested:
        report /= "missing"
    old = target / "run_results.json"
    old.write_bytes(b"old snapshot")
    plan = _preflight(target, report)
    assert plan.report_failed and plan.report is None
    assert old.read_bytes() == b"old snapshot"
    _prepare_result_destination(target)
    assert not old.exists()
    assert keep.read_bytes() == b"previous"
    if nested:
        assert not report.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("bundle", (_RUN, _OLD))
@pytest.mark.parametrize("alias", (False, True))
def test_target_inside_reserved_report_bundle_preserves_existing_snapshot(
    tmp_path: Path, bundle: str, alias: bool
) -> None:
    root = tmp_path.resolve()
    report = root / "reports"
    target = report / "evidence" / bundle / "target"
    target.mkdir(parents=True)
    old = target / "run_results.json"
    old.write_bytes(b"foreign")
    if alias:
        (report / "ordinary").mkdir()
        report = report / "ordinary" / ".."
    with pytest.raises(ValueError, match="Unsafe local evidence destination"):
        _preflight(target, report)
    assert old.read_bytes() == b"foreign"


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "kind", ("json_leaf", "json_case", "missing_bundle", "missing_dotdot", "file")
)
def test_independent_invalid_report_root_does_not_mutate_target(tmp_path: Path, kind: str) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    target.mkdir()
    old = target / "run_results.json"
    old.write_bytes(b"keep")
    report = {
        "json_leaf": old / "reports",
        "json_case": target / "RUN_RESULTS.JSON" / "reports",
        "missing_bundle": target / "evidence" / _RUN / "missing",
        "missing_dotdot": root / "absent" / ".." / "reports",
        "file": root / "file",
    }[kind]
    if kind == "file":
        report.write_bytes(b"private")
    plan = _preflight(target, report)
    assert plan.report_failed and plan.report is None
    assert old.read_bytes() == b"keep"
    assert not (target / "evidence").exists()
    if kind == "file":
        assert report.read_bytes() == b"private"


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_disabled_report_does_not_inspect_unrelated_root(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    plan = _preflight(target, None)
    assert plan.target is not None
    assert plan.report is None
    assert not plan.report_failed
    assert not plan.shared_root
    assert not target.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_root_observation_rejects_replaced_ancestor(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    parent = root / "parent"
    target = parent / "target"
    target.mkdir(parents=True)
    report = root / "reports"
    plan = _preflight(target, report)
    parent.rename(root / "moved")
    target.mkdir(parents=True)
    with pytest.raises(ValueError, match="Unsafe local evidence destination"):
        plan.verify_observed()
    assert not report.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_root_observation_rejects_redirect_before_dotdot(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    target.mkdir()
    redirect = root / "redirect"
    try:
        redirect.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlink creation unavailable in this environment")
    plan = _preflight(target, redirect / ".." / "reports")
    assert plan.report_failed and plan.report is None
    with pytest.raises(ValueError, match="Unsafe local evidence destination"):
        _preflight(redirect / ".." / "target", root / "reports")
    assert not (root / "reports").exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_unverified_parent_traversal_inside_known_reserved_bundle(tmp_path: Path) -> None:
    report = tmp_path.resolve() / "reports"
    prior = report / "evidence" / _OLD
    prior.mkdir(parents=True)
    keep = prior / "report.html"
    keep.write_bytes(b"keep")
    target = prior / "absent" / ".." / "target"
    with pytest.raises(ValueError, match="Unsafe local evidence destination"):
        _preflight(target, report)
    assert keep.read_bytes() == b"keep"
    assert not (prior / "absent").exists()
    assert not (prior / "target").exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_unverified_ordinary_target_alias_preserves_v1_owner(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    target = root / "absent" / ".." / "target"
    report = root / "reports"
    plan = _preflight(target, report)
    assert plan.target is None
    assert plan.report is None and plan.report_failed
    assert not (root / "absent").exists()
    assert not report.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_ambiguous_missing_root_case_does_not_authorize_report(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    report = root / "TARGET" / "evidence" / _OLD
    plan = _preflight(target, report)
    assert plan.report_failed and plan.report is None
    assert not target.exists()
    assert not report.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_observed_alias_revalidates_traversed_component(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    ordinary = target / "ordinary"
    ordinary.mkdir(parents=True)
    plan = _preflight(target, ordinary / "..")
    ordinary.rename(target / "moved")
    ordinary.mkdir()
    with pytest.raises(ValueError, match="Unsafe local evidence destination"):
        plan.verify_observed()
