"""Test-first local evidence namespace preflight; never adopt prior output."""

import os
from dataclasses import replace
from importlib import import_module
from pathlib import Path

import pytest

from recon_core.artifacts.run_result_writer import _prepare_result_destination
from recon_core.config._evidence_policy import _parse_evidence_policy
from recon_core.evidence._models import _EvidenceCoverage, _FailureDetail, _SummaryUnit
from recon_core.evidence._retention import _retain_check_detail, _SealedEvidence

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


def _sealed(refs=(1, 3)):
    policy = _parse_evidence_policy({"failure-details": "required"})
    return _SealedEvidence(
        _RUN,
        policy,
        tuple(
            _retain_check_detail(
                invocation_id=_RUN,
                check_ref=ref,
                check_type="row_count_diff",
                key_count=0,
                detail=_FailureDetail(1, (_SummaryUnit(8, 7, 1),), _EvidenceCoverage.COMPLETE),
                policy=policy,
                rows=1,
                available_bytes=policy.limits.bytes_per_check,
            )
            for ref in refs
        ),
    )


def _batch(roots, destination, sealed):
    owner = import_module("recon_core.artifacts._evidence_publication")
    prepare = getattr(owner, "_preflight_evidence_batch", None)
    assert callable(prepare), "Complete evidence batch preflight is not implemented."
    return prepare(roots, destination, _RUN, sealed)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("relation", ("same", "alias", "missing_same", "distinct", "nested"))
def test_batch_plans_one_namespace_per_actual_root(tmp_path: Path, relation: str) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    if relation == "alias":
        (target / "ordinary").mkdir(parents=True)
    elif relation != "missing_same":
        target.mkdir()
    report = {
        "same": target,
        "alias": target / "ordinary" / "..",
        "missing_same": target,
        "distinct": root / "reports",
        "nested": target / "evidence",
    }[relation]
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    before = sorted(str(path.relative_to(root)) for path in root.rglob("*"))
    batch = _batch(roots, destination, _sealed())
    assert batch.failed_csv_refs == ()
    assert not batch.csv_invalid and not batch.report_failed
    shared = relation in ("same", "alias", "missing_same")
    assert len(batch.namespaces) == (1 if shared else 2)
    csv = batch.namespaces[0]
    assert csv.csv_refs == (1, 3)
    assert csv.report is shared
    assert csv.directory == target / "evidence" / _RUN
    assert csv.names == (
        ("check-1.csv", "check-3.csv", "report.html") if shared else ("check-1.csv", "check-3.csv")
    )
    if not shared:
        html = batch.namespaces[1]
        assert html.csv_refs == () and html.report
        assert html.directory == report / "evidence" / _RUN
        assert html.names == ("report.html",)
    for namespace in batch.namespaces:
        namespace.verify()
    assert sorted(str(path.relative_to(root)) for path in root.rglob("*")) == before


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "collision", ("directory", "case", "file", "hardlink", "parent_case", "parent_file")
)
@pytest.mark.parametrize("shared", (False, True))
def test_batch_collision_fails_only_affected_namespace(
    tmp_path: Path, collision: str, shared: bool
):
    root = tmp_path.resolve()
    target = root / "target"
    target.mkdir()
    report = target if shared else root / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    parent = target / "evidence"
    if collision == "parent_case":
        (target / "EVIDENCE").mkdir()
    elif collision == "parent_file":
        parent.write_bytes(b"keep")
    else:
        parent.mkdir()
        leaf = parent / (_RUN.upper() if collision == "case" else _RUN)
        if collision in ("directory", "case"):
            leaf.mkdir()
            (leaf / "keep").write_bytes(b"keep")
        elif collision == "hardlink":
            original = root / "original"
            original.write_bytes(b"keep")
            os.link(original, leaf)
        else:
            leaf.write_bytes(b"keep")
    before = sorted(str(path.relative_to(root)) for path in root.rglob("*"))
    batch = _batch(roots, destination, _sealed())
    assert batch.failed_csv_refs == (1, 3)
    assert batch.report_failed is shared
    assert not batch.csv_invalid
    assert len(batch.namespaces) == (0 if shared else 1)
    if not shared:
        assert batch.namespaces[0].directory == report / "evidence" / _RUN
        assert batch.namespaces[0].names == ("report.html",)
    assert sorted(str(path.relative_to(root)) for path in root.rglob("*")) == before


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("variant", ("duplicate", "reordered", "wrong_bytes", "foreign_invocation"))
def test_batch_rejects_malformed_late_csv_before_namespace_inspection(tmp_path: Path, variant: str):
    root = tmp_path.resolve()
    target = root / "target"
    target.mkdir()
    report = root / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    sealed = _sealed()
    first, late = sealed.records
    if variant == "duplicate":
        sealed = replace(sealed, records=(first, first))
    elif variant == "reordered":
        sealed = replace(sealed, records=(late, first))
    elif variant == "wrong_bytes":
        sealed = replace(sealed, records=(first, replace(late, encoded_bytes=1)))
    else:
        sealed = replace(sealed, invocation_id=_OLD)
    # An invalid CSV batch must not be treated as a file-preflight failure.
    (target / "evidence").write_bytes(b"keep")
    batch = _batch(roots, destination, sealed)
    assert batch.csv_invalid and batch.failed_csv_refs == ()
    assert not batch.report_failed
    assert len(batch.namespaces) == 1
    assert batch.namespaces[0].names == ("report.html",)
    assert (target / "evidence").read_bytes() == b"keep"
    assert not report.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_batch_no_eligible_records_does_not_plan_empty_csv_bundle(tmp_path: Path):
    target = tmp_path.resolve() / "target"
    roots = _preflight(target, None)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed(()))
    assert batch.namespaces == ()
    assert batch.failed_csv_refs == ()
    assert not batch.csv_invalid and not batch.report_failed
    assert not (target / "evidence").exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("change", ("parent_replaced", "namespace_appeared", "case_appeared"))
def test_batch_revalidates_all_observed_namespace_components(tmp_path: Path, change: str):
    target = tmp_path.resolve() / "target"
    parent = target / "evidence"
    parent.mkdir(parents=True)
    roots = _preflight(target, None)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    namespace = batch.namespaces[0]
    if change == "parent_replaced":
        parent.rename(target / "moved")
        parent.mkdir()
    elif change == "namespace_appeared":
        (parent / _RUN).mkdir()
    else:
        (parent / _RUN.upper()).mkdir()
    with pytest.raises(ValueError, match="Unsafe local evidence destination"):
        namespace.verify()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_batch_preserves_prior_bundles_and_rejects_report_redirect(tmp_path: Path):
    root = tmp_path.resolve()
    target = root / "target"
    old = target / "evidence" / _OLD
    old.mkdir(parents=True)
    (old / "check-1.csv").write_bytes(b"prior")
    report = root / "reports"
    report.mkdir()
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    try:
        (report / "evidence").symlink_to(old, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlink creation unavailable in this environment")
    batch = _batch(roots, destination, _sealed())
    assert not batch.csv_invalid and batch.failed_csv_refs == ()
    assert batch.report_failed
    assert len(batch.namespaces) == 1
    assert batch.namespaces[0].names == ("check-1.csv", "check-3.csv")
    assert (old / "check-1.csv").read_bytes() == b"prior"
    assert not (target / "evidence" / _RUN).exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_batch_rechecks_earlier_namespace_after_later_preflight(tmp_path: Path, monkeypatch):
    root = tmp_path.resolve()
    target = root / "target"
    parent = target / "evidence"
    parent.mkdir(parents=True)
    report = root / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    owner = import_module("recon_core.artifacts._evidence_publication")
    original = owner._inspect_namespace_parent

    def observe(observed):
        result = original(observed)
        if observed.original == report and not (parent / _RUN).exists():
            (parent / _RUN).mkdir()
            (parent / _RUN / "keep").write_bytes(b"foreign")
        return result

    monkeypatch.setattr(owner, "_inspect_namespace_parent", observe)
    batch = _batch(roots, destination, _sealed())
    assert batch.failed_csv_refs == (1, 3)
    assert not batch.csv_invalid and not batch.report_failed
    assert len(batch.namespaces) == 1
    assert batch.namespaces[0].names == ("report.html",)
    assert (parent / _RUN / "keep").read_bytes() == b"foreign"


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("foreign", (False, True))
def test_batch_target_binding_survives_unverified_original_alias(tmp_path: Path, foreign: bool):
    root = tmp_path.resolve()
    target = root / "absent" / ".." / "target"
    roots = _preflight(target, root / "reports")
    assert roots.target is None and roots.report_failed
    destination = _prepare_result_destination(root / "foreign" if foreign else target)
    if foreign:
        with pytest.raises(ValueError, match="Unsafe local evidence destination"):
            _batch(roots, destination, _sealed())
    else:
        batch = _batch(roots, destination, _sealed())
        assert batch.failed_csv_refs == ()
        assert batch.report_failed and len(batch.namespaces) == 1
        assert batch.namespaces[0].directory == destination.directory / "evidence" / _RUN
        assert not batch.namespaces[0].directory.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "variant",
    ("different_parents", "duplicate", "bool_ref", "unordered", "bad_run", "empty", "empty_roots"),
)
def test_namespace_verification_rejects_inconsistent_shared_and_generated_facts(
    tmp_path: Path, variant: str
) -> None:
    target = tmp_path.resolve() / "target"
    report = tmp_path.resolve() / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    csv, html = batch.namespaces
    if variant == "different_parents":
        candidate = replace(
            csv, roots=csv.roots + html.roots, parents=csv.parents + html.parents, report=True
        )
    elif variant == "duplicate":
        candidate = replace(csv, csv_refs=(1, 1))
    elif variant == "bool_ref":
        candidate = replace(csv, csv_refs=(True,))
    elif variant == "unordered":
        candidate = replace(csv, csv_refs=(3, 1))
    elif variant == "bad_run":
        candidate = replace(csv, invocation_id="../other")
    elif variant == "empty":
        candidate = replace(csv, csv_refs=())
    else:
        candidate = replace(csv, roots=(), parents=())
    with pytest.raises(ValueError, match="Unsafe local evidence destination"):
        candidate.verify()
    assert not (target / "evidence").exists()
    assert not report.exists()
