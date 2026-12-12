"""Test-first local evidence namespace preflight; never adopt prior output."""

import json
import os
import stat
import subprocess
import sys
from collections.abc import Iterator
from contextlib import suppress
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
@pytest.mark.parametrize(
    "variant", ("duplicate", "reordered", "wrong_bytes", "foreign_invocation", "false_coverage")
)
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
    elif variant == "false_coverage":
        invalid = replace(late, detail=replace(late.detail, coverage=_EvidenceCoverage.TRUNCATED))
        sealed = replace(sealed, records=(first, invalid))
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
    if os.name == "nt" and not foreign:
        # The inherited result writer cannot traverse a missing component on
        # Windows, even when mkdir normalizes the final destination. Preserve
        # that failure; then supply the component to exercise the same
        # unverified-preflight binding proof without bypassing the writer.
        with pytest.raises(FileNotFoundError):
            _prepare_result_destination(target)
        assert not (root / "target" / "run_results.json").exists()
        assert not (root / "target" / "evidence").exists()
        assert not (root / "reports").exists()
        (root / "absent").mkdir()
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


def _output_acl(path: Path) -> tuple[str, ...]:
    if os.name == "nt":
        lines = subprocess.run(
            ["icacls", str(path)], check=True, capture_output=True, text=True, timeout=15
        ).stdout.splitlines()
        return tuple(
            line.strip()
            for line in (lines[0][len(str(path)) :], *lines[1:])
            if line.strip() and "processed" not in line.lower()
        )
    if sys.platform == "darwin":
        lines = subprocess.run(
            ["ls", "-lde", str(path)], check=True, capture_output=True, text=True, timeout=15
        ).stdout.splitlines()
        return tuple(line.strip() for line in lines[1:])
    return ()


def _output_access(path: Path) -> tuple[int, int, tuple[str, ...]]:
    info = path.stat()
    return stat.S_IMODE(info.st_mode), info.st_gid, _output_acl(path)


_OUTPUT_CASES = (
    ("ordinary", "restrictive", "shared")
    if os.name == "nt"
    else ("mask027", "mask077", "setgid") + (("inherited_acl",) if sys.platform == "darwin" else ())
)


@pytest.fixture(params=_OUTPUT_CASES)
def destination_access_fixture(
    tmp_path: Path, request: pytest.FixtureRequest
) -> Iterator[tuple[Path, str]]:
    """Configure test destinations only; the product must not set access policy."""
    case = request.param
    parent = tmp_path.resolve() / "destination"
    mask = None
    if case == "restrictive":
        from recon_core.adapters._windows_scratch_security import _create_private_directory

        _create_private_directory(parent)
    else:
        parent.mkdir()
        if case == "shared":
            subprocess.run(
                ["icacls", str(parent), "/grant", "*S-1-1-0:(OI)(CI)RX"],
                check=True,
                capture_output=True,
                timeout=15,
            )
        elif case == "inherited_acl":
            subprocess.run(
                [
                    "chmod",
                    "+a",
                    "everyone allow list,search,readattr,readsecurity,"
                    "file_inherit,directory_inherit",
                    str(parent),
                ],
                check=True,
                capture_output=True,
                timeout=15,
            )
        elif case == "setgid":
            parent.chmod(0o2750)
        elif case in ("mask027", "mask077"):
            mask = int(case[4:], 8)
    previous = os.umask(mask) if mask is not None else None
    try:
        yield parent, case
    finally:
        if previous is not None:
            assert os.umask(previous) == mask


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_output_uses_destination_permissions(destination_access_fixture) -> None:
    parent, case = destination_access_fixture
    owner = import_module("recon_core.artifacts._paths")
    mkdir = getattr(owner, "_create_output_directory", None)
    open_stage = getattr(owner, "_open_output_stage", None)
    assert callable(mkdir) and callable(open_stage), "Ordinary output creation is not implemented."
    parent_before = _output_access(parent)
    identity = owner._inspect_artifact_directory(parent)
    assert identity is not None
    control_parent = parent / "control"
    control_parent.mkdir()
    control_bundle = control_parent / "run"
    control_bundle.mkdir()
    control = control_bundle / "normal"
    control.write_bytes(b"control")
    evidence = parent / "evidence"
    evidence_identity = mkdir(evidence, parent_identity=identity)
    bundle = evidence / _RUN
    bundle_identity = mkdir(bundle, parent_identity=evidence_identity)
    assert _output_access(evidence) == _output_access(control_parent)
    assert _output_access(bundle) == _output_access(control_bundle)
    assert owner._inspect_artifact_directory(bundle) == bundle_identity
    if case in ("mask027", "mask077"):
        mask = int(case[4:], 8)
        assert stat.S_IMODE(bundle.stat().st_mode) == 0o777 & ~mask
        assert stat.S_IMODE(control.stat().st_mode) == 0o666 & ~mask
    for directory, directory_identity, name, data, oracle in (
        (bundle, bundle_identity, "check-1.csv", b"int:42\n", control),
        (bundle, bundle_identity, "report.html", b"<p>Report</p>\n", control),
        (parent, identity, "run_results.json", b'{"current":true}\n', parent / "normal-json"),
    ):
        if name == "run_results.json":
            oracle.write_bytes(b"control")
        stage = directory / (".stage-" + name)
        fd = open_stage(stage, parent_identity=directory_identity)
        with os.fdopen(fd, "wb") as stream:
            sid = owner._regular_artifact_identity(os.fstat(stream.fileno()))
            assert owner._inspect_regular_artifact(stage) == sid
            assert _output_access(stage) == _output_access(oracle)
            stream.write(data)
            stream.flush()
        final = directory / name
        # Commit simulation: the real writer lifecycle is tested in B16/B17.
        os.replace(stage, final)
        assert owner._inspect_regular_artifact(final) == sid
        assert not stage.exists()
        assert final.read_bytes() == data
        assert _output_access(final) == _output_access(oracle)
        if case == "shared":
            assert any("everyone" in line.lower() and "(I)" in line for line in _output_acl(final))
        if case == "inherited_acl":
            assert any("everyone" in line and "inherited" in line for line in _output_acl(final))
        if case == "restrictive":
            from recon_core.adapters._windows_scratch_security import _verify_private_file

            _verify_private_file(final)
    assert _output_access(parent) == parent_before


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("kind", ("directory", "stage"))
@pytest.mark.parametrize("collision", ("exact", "case", "changed_parent"))
def test_ordinary_output_creation_is_exclusive_and_identity_bound(
    tmp_path: Path, kind: str, collision: str
) -> None:
    owner = import_module("recon_core.artifacts._paths")
    create = getattr(
        owner, "_create_output_directory" if kind == "directory" else "_open_output_stage", None
    )
    assert callable(create)
    parent = tmp_path.resolve() / "parent"
    parent.mkdir()
    identity = owner._inspect_artifact_directory(parent)
    path = parent / "generated"
    existing = parent / ("GENERATED" if collision == "case" else "generated")
    if collision == "changed_parent":
        parent.rename(parent.with_name("moved"))
        parent.mkdir()
    else:
        existing.write_bytes(b"foreign")
    with pytest.raises(OSError):
        create(path, parent_identity=identity)
    if collision != "changed_parent":
        assert existing.read_bytes() == b"foreign"
    else:
        assert not path.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("change", ("directory", "parent"))
def test_ordinary_output_directory_refuses_changed_identity_at_handoff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    owner = import_module("recon_core.artifacts._paths")
    root = tmp_path.resolve()
    parent = root / "parent"
    parent.mkdir()
    path = parent / "generated"
    identity = owner._inspect_artifact_directory(parent)
    original = owner._matching_artifact_entries
    changed = False

    def inspect(candidate):
        nonlocal changed
        entries = original(candidate)
        if candidate == path and entries and not changed:
            changed = True
            if change == "directory":
                path.rename(parent / "moved")
                path.mkdir()
            else:
                parent.rename(root / "moved-parent")
                parent.mkdir()
                (root / "moved-parent" / "generated").rename(path)
            (path / "foreign").write_bytes(b"keep")
        return entries

    monkeypatch.setattr(owner, "_matching_artifact_entries", inspect)
    with pytest.raises(OSError, match="identity changed"):
        owner._create_output_directory(path, parent_identity=identity)
    assert changed
    assert (path / "foreign").read_bytes() == b"keep"


def _claim(batch):
    owner = import_module("recon_core.artifacts._evidence_publication")
    claim = getattr(owner, "_claim_evidence_namespaces", None)
    assert callable(claim), "Verified namespace ownership is not implemented."
    return claim(batch)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "relation", ("same", "alias", "distinct", "nested", "reverse_nested", "evidence_parent")
)
def test_owned_namespace_creation_preserves_verified_roles(tmp_path: Path, relation: str) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    (target / "ordinary").mkdir(parents=True)
    report = {
        "same": target,
        "alias": target / "ordinary" / "..",
        "distinct": root / "reports",
        "nested": target / "ordinary" / "reports",
        "reverse_nested": root,
        "evidence_parent": target / "evidence",
    }[relation]
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    owned = _claim(batch)
    assert owned.failed_csv_refs == ()
    assert not owned.report_failed
    assert len(owned.namespaces) == (1 if relation in ("same", "alias") else 2)
    csv = owned.namespaces[0].target
    html = owned.namespaces[-1].report
    assert csv is not None and html is not None
    assert csv.root == target and html.root == report
    assert csv.directory.is_dir() and html.directory.is_dir()
    assert (csv.directory_identity == html.directory_identity) is (relation in ("same", "alias"))
    csv.verify(_RUN)
    html.verify(_RUN)
    assert not list(csv.directory.iterdir())
    assert not list(html.directory.iterdir())


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_namespace_creation_handles_report_parent_created_by_csv(tmp_path: Path) -> None:
    target = tmp_path.resolve() / "target"
    report = target / "evidence" / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    owned = _claim(batch)
    assert owned.failed_csv_refs == () and not owned.report_failed
    assert len(owned.namespaces) == 2
    assert (report / "evidence" / _RUN).is_dir()
    assert (target / "evidence" / _RUN).is_dir()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("shared", (False, True))
def test_owned_namespace_creation_never_adopts_late_foreign_bundle(tmp_path: Path, shared: bool):
    root = tmp_path.resolve()
    target = root / "target"
    report = target if shared else root / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    foreign = target / "evidence" / _RUN
    foreign.mkdir(parents=True)
    (foreign / "keep").write_bytes(b"foreign")
    owned = _claim(batch)
    assert owned.failed_csv_refs == (1, 3)
    assert owned.report_failed is shared
    assert len(owned.namespaces) == (0 if shared else 1)
    assert (foreign / "keep").read_bytes() == b"foreign"


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_namespace_creation_uses_destination_permissions(destination_access_fixture) -> None:
    parent, _ = destination_access_fixture
    previous = _output_access(parent)
    target = parent / "target"
    report = target / "evidence"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    owned = _claim(batch)
    assert owned.failed_csv_refs == () and not owned.report_failed
    control = parent / "control"
    control.mkdir()
    for _ in range(3):
        control /= "ordinary"
        control.mkdir()
    assert _output_access(target) == _output_access(parent / "control")
    assert _output_access(report) == _output_access(parent / "control" / "ordinary")
    assert _output_access(target / "evidence" / _RUN) == _output_access(control.parent)
    assert _output_access(report / "evidence" / _RUN) == _output_access(control)
    assert _output_access(parent) == previous


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_namespace_creation_prevents_generated_parent_case_conflict(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    probe = root / "probe"
    probe.mkdir()
    if (root / "PROBE").exists():
        pytest.skip("Requires a case-sensitive filesystem")
    target = root / "target"
    report = target / "EVIDENCE" / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    owned = _claim(batch)
    assert owned.failed_csv_refs == ()
    assert owned.report_failed
    assert not (target / "EVIDENCE").exists()
    assert len(owned.namespaces) == 1
    owned.namespaces[0].target.verify(_RUN)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_namespace_creation_rechecks_earlier_bundle_before_handoff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    report = root / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    owner = import_module("recon_core.artifacts._evidence_publication")
    original = owner._create_output_directory
    directory = target / "evidence" / _RUN

    def create(path, **kwargs):
        identity = original(path, **kwargs)
        if path == report / "evidence" / _RUN:
            directory.rename(directory.with_name("moved"))
            directory.mkdir()
            (directory / "foreign").write_bytes(b"keep")
        return identity

    monkeypatch.setattr(owner, "_create_output_directory", create)
    owned = _claim(batch)
    assert owned.failed_csv_refs == (1, 3)
    assert not owned.report_failed
    assert len(owned.namespaces) == 1 and owned.namespaces[0].report is not None
    assert (directory / "foreign").read_bytes() == b"keep"


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_namespace_publishes_ordinary_output(
    destination_access_fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    from recon_core.evidence._failure_csv import _failure_csv_chunks
    from recon_core.evidence._html_report import _report_fragments
    from recon_core.services._run_result_projection import (
        _prepare_report_view,
        _prepare_structural_scope,
    )
    from tests.services.test_run_result_projection import _outcome

    parent, _ = destination_access_fixture
    before = _output_access(parent)
    target = parent / "target"
    report = target
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    sealed = _sealed()
    owned = _claim(_batch(roots, destination, sealed))
    namespace = owned.namespaces[0]
    assert namespace.target is not None and namespace.report is not None
    owner = import_module("recon_core.artifacts._evidence_publication")
    csv = getattr(owner, "_publish_owned_csv", None)
    html = getattr(owner, "_publish_owned_report", None)
    writer = import_module("recon_core.artifacts.run_result_writer")
    publish_json = getattr(writer, "_publish_v2_result", None)
    assert callable(csv) and callable(html) and callable(publish_json)
    control = namespace.target.directory / "ordinary-control"
    control.write_bytes(b"control")
    json_control = target / "ordinary-control"
    json_control.write_bytes(b"control")
    original = os.replace
    observed = []

    def commit(stage, final):
        oracle = json_control if final.name == "run_results.json" else control
        assert stage.parent == final.parent
        assert _output_access(stage) == _output_access(oracle)
        observed.append(final)
        return original(stage, final)

    monkeypatch.setattr(os, "replace", commit)
    receipt = csv(namespace, sealed, sealed.records[0])
    assert receipt.path.read_bytes() == b"".join(_failure_csv_chunks(sealed, sealed.records[0]))
    assert receipt.encoded_bytes == sealed.records[0].encoded_bytes
    receipt._verify_file()
    outcome = replace(
        _outcome(None, None, known_empty=True),
        run_id=_RUN,
        evidence_policy=_parse_evidence_policy({"report": "optional"}),
    )
    view = _prepare_report_view(outcome, _prepare_structural_scope(outcome), {})
    report_receipt = html(namespace, view)
    assert report_receipt.path.read_bytes() == b"".join(_report_fragments(view))
    report_receipt._verify_file()
    snapshot = {"artifact_version": 2, "invocation_id": _RUN}
    publish_json(destination, snapshot)
    assert json.loads(destination.final_path.read_bytes()) == snapshot
    assert observed == [receipt.path, report_receipt.path, destination.final_path]
    assert _output_access(receipt.path) == _output_access(control)
    assert _output_access(report_receipt.path) == _output_access(control)
    assert _output_access(destination.final_path) == _output_access(json_control)
    assert _output_access(parent) == before
    assert not list(target.rglob("*.tmp"))


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_ordinary_output_stage_never_writes_beyond_expected_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = import_module("recon_core.artifacts._paths")
    owner = import_module("recon_core.artifacts._output_stage")
    parent = tmp_path.resolve()
    identity = paths._inspect_artifact_directory(parent)
    final = parent / "check-1.csv"
    original = owner._discard_output_stage
    contents = []

    def discard(stage, stage_identity, verify):
        contents.append(stage.read_bytes())
        return original(stage, stage_identity, verify)

    def verify():
        assert paths._inspect_artifact_directory(parent) == identity

    monkeypatch.setattr(owner, "_discard_output_stage", discard)
    with pytest.raises(owner._OutputPublicationError) as failure:
        owner._commit_ordinary_output(
            final,
            parent_identity=identity,
            verify=verify,
            chunks=(b"allowed", b"overflow"),
            expected_bytes=len(b"allowed"),
        )
    assert not failure.value.cleanup_uncertain
    assert contents == [b"allowed"]
    assert not final.exists()
    assert not list(parent.iterdir())


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "fault",
    ("open_denied", "fdopen", "write_disk_full", "short_write", "flush", "close", "replace"),
)
def test_owned_publication_faults_and_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    import errno

    owner = import_module("recon_core.artifacts._output_stage")
    paths = import_module("recon_core.artifacts._paths")
    parent = tmp_path.resolve()
    prior = parent / "prior.csv"
    prior.write_bytes(b"previous")
    final = parent / "check-1.csv"
    identity = paths._inspect_artifact_directory(parent)
    original_fdopen = os.fdopen
    descriptor = []
    calls = []

    def fail(*args, **kwargs):
        calls.append(fault)
        raise OSError(
            errno.ENOSPC if fault == "write_disk_full" else errno.EACCES, "private-canary"
        )

    class Stream:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.stream.close()
            if fault == "close":
                fail()

        def write(self, data):
            if fault == "write_disk_full":
                fail()
            if fault == "short_write":
                calls.append(fault)
                return self.stream.write(data[:1])
            return self.stream.write(data)

        def flush(self):
            if fault == "flush":
                fail()
            self.stream.flush()

        def fileno(self):
            return self.stream.fileno()

    def fdopen(fd, *args, **kwargs):
        descriptor.append(fd)
        if fault == "fdopen":
            fail()
        return Stream(original_fdopen(fd, *args, **kwargs))

    def verify():
        assert paths._inspect_artifact_directory(parent) == identity

    if fault == "open_denied":
        monkeypatch.setattr(owner, "_open_output_stage", fail)
    else:
        monkeypatch.setattr(os, "fdopen", fdopen)
    if fault == "replace":
        monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(owner._OutputPublicationError) as error:
        owner._commit_ordinary_output(
            final,
            parent_identity=identity,
            verify=verify,
            chunks=(b"authorized",),
            expected_bytes=10,
        )
    assert calls == [fault]
    assert not error.value.cleanup_uncertain
    assert "private-canary" not in str(error.value)
    assert not final.exists()
    assert list(parent.iterdir()) == [prior]
    assert prior.read_bytes() == b"previous"
    for fd in descriptor:
        with pytest.raises(OSError):
            os.fstat(fd)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "change", ("leaf_replaced", "hardlink", "parent_replaced", "unlink_denied")
)
def test_owned_stage_cleanup_never_removes_unverified_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    owner = import_module("recon_core.artifacts._output_stage")
    paths = import_module("recon_core.artifacts._paths")
    root = tmp_path.resolve()
    parent = root / "output"
    parent.mkdir()
    identity = paths._inspect_artifact_directory(parent)
    final = parent / "check-1.csv"
    seen = []
    original_unlink = Path.unlink

    def verify():
        if paths._inspect_artifact_directory(parent) != identity:
            raise OSError("private-canary")

    def replace(stage, destination):
        seen.append(stage)
        if change == "leaf_replaced":
            stage.rename(stage.with_suffix(".moved"))
            stage.write_bytes(b"foreign")
        elif change == "hardlink":
            os.link(stage, parent / "foreign")
        elif change == "parent_replaced":
            parent.rename(root / "moved")
            parent.mkdir()
            stage.write_bytes(b"foreign")
        raise OSError("private-canary")

    def unlink(path, *args, **kwargs):
        if change == "unlink_denied" and path in seen:
            raise PermissionError("private-canary")
        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(Path, "unlink", unlink)
    with pytest.raises(owner._OutputPublicationError) as error:
        owner._commit_ordinary_output(
            final, parent_identity=identity, verify=verify, chunks=(b"authorized",)
        )
    assert error.value.cleanup_uncertain
    assert "private-canary" not in str(error.value)
    assert len(seen) == 1 and not final.exists()
    assert seen[0].read_bytes() == (
        b"foreign" if change in ("leaf_replaced", "parent_replaced") else b"authorized"
    )


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_stage_cleanup_rechecks_leaf_after_destination_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = import_module("recon_core.artifacts._output_stage")
    paths = import_module("recon_core.artifacts._paths")
    parent = tmp_path.resolve()
    identity = paths._inspect_artifact_directory(parent)
    final = parent / "check-1.csv"
    failed = False
    checks = 0
    stage_path = None

    def verify():
        nonlocal checks
        assert paths._inspect_artifact_directory(parent) == identity
        if failed:
            checks += 1
            if checks == 2:
                assert stage_path is not None
                stage_path.rename(stage_path.with_suffix(".moved"))
                stage_path.write_bytes(b"foreign")

    def replace(stage, destination):
        nonlocal failed, stage_path
        failed = True
        stage_path = stage
        raise OSError("private-canary")

    monkeypatch.setattr(os, "replace", replace)
    with pytest.raises(owner._OutputPublicationError) as error:
        owner._commit_ordinary_output(
            final, parent_identity=identity, verify=verify, chunks=(b"authorized",)
        )
    assert error.value.cleanup_uncertain
    assert stage_path is not None and stage_path.read_bytes() == b"foreign"
    assert not final.exists()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("change", ("stage", "final"))
def test_owned_stage_rechecks_reserved_entries_after_last_destination_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    owner = import_module("recon_core.artifacts._output_stage")
    paths = import_module("recon_core.artifacts._paths")
    parent = tmp_path.resolve()
    identity = paths._inspect_artifact_directory(parent)
    final = parent / "check-1.csv"
    original = owner._inspect_regular_artifact
    ready = False
    changed = False

    def inspect(path):
        nonlocal ready
        result = original(path)
        if path == final and list(parent.glob("*.tmp")):
            ready = True
        return result

    def verify():
        nonlocal changed
        assert paths._inspect_artifact_directory(parent) == identity
        if ready and not changed:
            changed = True
            if change == "final":
                final.write_bytes(b"foreign")
            else:
                stage = next(parent.glob("*.tmp"))
                stage.rename(stage.with_suffix(".moved"))
                stage.write_bytes(b"foreign")

    monkeypatch.setattr(owner, "_inspect_regular_artifact", inspect)
    with pytest.raises(owner._OutputPublicationError) as error:
        owner._commit_ordinary_output(
            final, parent_identity=identity, verify=verify, chunks=(b"authorized",)
        )
    assert changed
    if change == "final":
        assert final.read_bytes() == b"foreign"
        assert not error.value.cleanup_uncertain
    else:
        assert not final.exists()
        assert error.value.cleanup_uncertain
        assert next(parent.glob("*.tmp")).read_bytes() == b"foreign"


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_stage_descriptor_closed_when_stream_close_fails_before_releasing_handle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = import_module("recon_core.artifacts._output_stage")
    paths = import_module("recon_core.artifacts._paths")
    parent = tmp_path.resolve()
    identity = paths._inspect_artifact_directory(parent)
    original = os.fdopen
    streams = []
    descriptors = []

    class FailingClose:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            return self.stream

        def __exit__(self, *args):
            raise OSError("private-canary")

    def open_stream(fd, *args, **kwargs):
        descriptors.append(fd)
        stream = original(fd, *args, **kwargs)
        streams.append(stream)
        return FailingClose(stream)

    def verify():
        assert paths._inspect_artifact_directory(parent) == identity

    monkeypatch.setattr(os, "fdopen", open_stream)
    try:
        with pytest.raises(owner._OutputPublicationError) as error:
            owner._commit_ordinary_output(
                parent / "check-1.csv",
                parent_identity=identity,
                verify=verify,
                chunks=(b"authorized",),
            )
        assert not error.value.cleanup_uncertain
        assert len(descriptors) == 1
        with pytest.raises(OSError):
            os.fstat(descriptors[0])
        assert not list(parent.iterdir())
    finally:
        for stream in streams:
            with suppress(OSError):
                stream.close()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_stage_does_not_retry_uncertain_descriptor_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = import_module("recon_core.artifacts._output_stage")
    paths = import_module("recon_core.artifacts._paths")
    parent = tmp_path.resolve()
    identity = paths._inspect_artifact_directory(parent)
    original_open = owner._open_output_stage
    original_close = os.close
    descriptors = []
    attempted = []

    def open_stage(*args, **kwargs):
        fd = original_open(*args, **kwargs)
        descriptors.append(fd)
        return fd

    def close(fd):
        if fd in descriptors:
            attempted.append(fd)
            original_close(fd)
            raise OSError("private-canary")
        return original_close(fd)

    def verify():
        assert paths._inspect_artifact_directory(parent) == identity

    monkeypatch.setattr(owner, "_open_output_stage", open_stage)
    monkeypatch.setattr(os, "close", close)
    with pytest.raises(owner._OutputPublicationError) as error:
        owner._commit_ordinary_output(
            parent / "check-1.csv",
            parent_identity=identity,
            verify=verify,
            chunks=(b"authorized",),
        )
    assert error.value.cleanup_uncertain
    assert len(descriptors) == 1 and attempted == descriptors
    assert not (parent / "check-1.csv").exists()
    with pytest.raises(OSError):
        os.fstat(descriptors[0])


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "fault", ("parent_denied", "bundle_full", "post_mkdir", "handoff", "cleanup_denied")
)
def test_owned_namespace_creation_failure_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    import errno

    owner = import_module("recon_core.artifacts._evidence_publication")
    paths = import_module("recon_core.artifacts._paths")
    root = tmp_path.resolve()
    target = root / "target"
    report = root / "reports"
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    parent = target / "evidence"
    directory = parent / _RUN
    prior = target / "unrelated"
    prior.write_bytes(b"previous")
    original_mkdir = Path.mkdir
    original_inspect = paths._inspect_artifact_directory
    original_observe = owner._observe_artifact_root
    original_rmdir = Path.rmdir
    created = False
    attempts = []

    def mkdir(path, *args, **kwargs):
        nonlocal created
        if path == parent and fault == "parent_denied":
            attempts.append(path)
            raise PermissionError("private-canary")
        if path == directory and fault == "bundle_full":
            attempts.append(path)
            raise OSError(errno.ENOSPC, "private-canary")
        original_mkdir(path, *args, **kwargs)
        if path == directory:
            created = True
            attempts.append(path)

    def inspect(path, **kwargs):
        if fault == "post_mkdir" and created and path == directory:
            raise OSError("private-canary")
        return original_inspect(path, **kwargs)

    def observe(path):
        if fault in ("handoff", "cleanup_denied") and created and path == directory:
            raise OSError("private-canary")
        return original_observe(path)

    def rmdir(path):
        if fault == "cleanup_denied" and path == directory:
            raise PermissionError("private-canary")
        return original_rmdir(path)

    monkeypatch.setattr(Path, "mkdir", mkdir)
    monkeypatch.setattr(paths, "_inspect_artifact_directory", inspect)
    monkeypatch.setattr(owner, "_observe_artifact_root", observe)
    monkeypatch.setattr(Path, "rmdir", rmdir)
    result = _claim(batch)
    assert result.failed_csv_refs == (1, 3)
    assert not result.report_failed
    assert len(result.namespaces) == 1
    assert result.namespaces[0].report is not None
    assert result.cleanup_uncertain_csv_refs == (
        (1, 3) if fault in ("post_mkdir", "cleanup_denied") else ()
    )
    assert not result.report_cleanup_uncertain
    assert directory.exists() is (fault in ("post_mkdir", "cleanup_denied"))
    assert len(attempts) == 1
    assert prior.read_bytes() == b"previous"
    assert (report / "evidence" / _RUN).is_dir()
    assert "private-canary" not in repr(result)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("variant", ("empty", "foreign", "replaced", "denied", "committed"))
def test_empty_owned_namespace_cleanup_preserves_unrelated_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, variant: str
) -> None:
    owner = import_module("recon_core.artifacts._evidence_publication")
    root = tmp_path.resolve()
    target = root / "target"
    roots = _preflight(target, target)
    destination = _prepare_result_destination(target)
    sealed = _sealed()
    owned = _claim(_batch(roots, destination, sealed))
    namespace = owned.namespaces[0]
    bundle = namespace.target
    directory = bundle.directory
    prior = directory.parent / _OLD
    prior.mkdir()
    (prior / "keep").write_bytes(b"prior")
    cleanup = getattr(owner, "_discard_empty_owned_namespace", None)
    assert callable(cleanup), "Owned empty directory cleanup is not implemented."
    if variant == "foreign":
        (directory / "foreign").write_bytes(b"foreign")
    elif variant == "replaced":
        directory.rename(directory.with_name("moved"))
        directory.mkdir()
    elif variant == "denied":
        original = Path.rmdir

        def rmdir(path):
            if path == directory:
                raise PermissionError("private-canary")
            return original(path)

        monkeypatch.setattr(Path, "rmdir", rmdir)
    elif variant == "committed":
        receipt = owner._publish_owned_csv(namespace, sealed, sealed.records[0])
    assert cleanup(namespace) is (variant == "empty")
    assert directory.exists() is (variant != "empty")
    assert (prior / "keep").read_bytes() == b"prior"
    assert target.is_dir() and directory.parent.is_dir()
    if variant == "foreign":
        assert (directory / "foreign").read_bytes() == b"foreign"
    elif variant == "committed":
        receipt._verify_file()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("present", (True, False))
def test_owned_directory_cleanup_rechecks_parent_after_reserved_entry_inspection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, present: bool
) -> None:
    owner = import_module("recon_core.artifacts._evidence_publication")
    target = tmp_path.resolve() / "target"
    roots = _preflight(target, None)
    destination = _prepare_result_destination(target)
    namespace = _claim(_batch(roots, destination, _sealed())).namespaces[0]
    bundle = namespace.target
    directory = bundle.directory
    parent = directory.parent
    observation = owner._observe_artifact_root(parent)
    if not present:
        directory.rmdir()
    original = owner._matching_artifact_entries
    checks = 0

    def inspect(path):
        nonlocal checks
        entries = original(path)
        if path == directory:
            checks += 1
            if checks == 2:
                parent.rename(target / "moved")
                parent.mkdir()
                if present:
                    (target / "moved" / _RUN).rename(directory)
        return entries

    monkeypatch.setattr(owner, "_matching_artifact_entries", inspect)
    assert not owner._discard_owned_invocation_directory(
        observation, _RUN, bundle.directory_identity
    )
    assert checks == 2
    assert directory.exists() is present
    assert (target / "moved").is_dir()


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_shared_namespace_creation_uncertainty_retains_both_roles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = import_module("recon_core.artifacts._paths")
    target = tmp_path.resolve() / "target"
    (target / "ordinary").mkdir(parents=True)
    roots = _preflight(target, target / "ordinary" / "..")
    destination = _prepare_result_destination(target)
    batch = _batch(roots, destination, _sealed())
    directory = target / "evidence" / _RUN
    original = paths._inspect_artifact_directory

    def inspect(path, **kwargs):
        if path == directory and directory.exists():
            raise OSError("private-canary")
        return original(path, **kwargs)

    monkeypatch.setattr(paths, "_inspect_artifact_directory", inspect)
    result = _claim(batch)
    assert result.namespaces == ()
    assert result.failed_csv_refs == result.cleanup_uncertain_csv_refs == (1, 3)
    assert result.report_failed and result.report_cleanup_uncertain
    assert directory.is_dir()
    assert "private-canary" not in repr(result)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize(
    "failure",
    ("one_shot", "persistent", "cleanup_denied", "identity_unknown", "write_cleanup_denied"),
)
@pytest.mark.parametrize("report_enabled", (False, True))
def test_owned_csv_batch_retains_success_and_combined_failure_facts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str, report_enabled: bool
) -> None:
    owner = import_module("recon_core.artifacts._evidence_publication")
    stage_owner = import_module("recon_core.artifacts._output_stage")
    target = tmp_path.resolve() / "target"
    report = target if report_enabled else None
    roots = _preflight(target, report)
    destination = _prepare_result_destination(target)
    sealed = _sealed()
    batch = _claim(_batch(roots, destination, sealed))
    publish = getattr(owner, "_publish_owned_csv_batch", None)
    assert callable(publish), "Owned CSV batch publication is not implemented."
    directory = target / "evidence" / _RUN
    old = directory.parent / _OLD
    old.mkdir()
    (old / "keep").write_bytes(b"previous")
    original_replace = os.replace
    original_unlink = Path.unlink
    original_open = stage_owner._open_output_stage
    original_fstat = os.fstat
    original_chunks = owner._failure_csv_chunks
    attempted = []
    unknown_fds = set()

    def commit(stage, final):
        attempted.append(final.name)
        if final.name == "check-1.csv" or failure == "persistent":
            raise OSError("private-canary")
        return original_replace(stage, final)

    def unlink(path, *args, **kwargs):
        if failure in ("cleanup_denied", "write_cleanup_denied") and path.name.startswith(
            ".check-1.csv."
        ):
            raise PermissionError("private-canary")
        return original_unlink(path, *args, **kwargs)

    def open_stage(path, **kwargs):
        fd = original_open(path, **kwargs)
        if failure == "identity_unknown" and path.name.startswith(".check-1.csv."):
            unknown_fds.add(fd)
        return fd

    def fstat(fd):
        if fd in unknown_fds:
            unknown_fds.remove(fd)
            raise OSError("private-canary")
        return original_fstat(fd)

    def chunks(sealed, record):
        for chunk in original_chunks(sealed, record):
            yield chunk
            if failure == "write_cleanup_denied" and record.check_ref == 1:
                raise OSError(28, "private-canary")

    monkeypatch.setattr(owner, "_failure_csv_chunks", chunks)
    monkeypatch.setattr(os, "replace", commit)
    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(stage_owner, "_open_output_stage", open_stage)
    monkeypatch.setattr(os, "fstat", fstat)
    result = publish(batch, sealed)
    failed = (1, 3) if failure == "persistent" else (1,)
    uncertain = (
        (1,) if failure in ("cleanup_denied", "identity_unknown", "write_cleanup_denied") else ()
    )
    assert result.failed_csv_refs == failed
    assert result.cleanup_uncertain_csv_refs == uncertain
    assert tuple(receipt.check_ref for receipt in result.csv_receipts) == (
        () if failure == "persistent" else (3,)
    )
    assert attempted == (
        ["check-3.csv"]
        if failure in ("identity_unknown", "write_cleanup_denied")
        else ["check-1.csv", "check-3.csv"]
    )
    assert (old / "keep").read_bytes() == b"previous"
    assert not (directory / "check-1.csv").exists()
    assert directory.exists() is (report_enabled or failure != "persistent")
    for receipt in result.csv_receipts:
        receipt._verify_file()
    assert bool(list(directory.glob("*.tmp"))) is bool(uncertain)
    assert "private-canary" not in repr(result)
    assert not batch.report_failed


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("replace_on", (1, 2))
def test_owned_stage_absence_confirmation_rechecks_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replace_on: int
) -> None:
    owner = import_module("recon_core.artifacts._output_stage")
    paths = import_module("recon_core.artifacts._paths")
    root = tmp_path.resolve()
    parent = root / "output"
    parent.mkdir()
    identity = paths._inspect_artifact_directory(parent)
    stage = parent / ".stage.tmp"
    original = owner._inspect_regular_artifact
    inspections = 0

    def verify():
        if paths._inspect_artifact_directory(parent) != identity:
            raise OSError("private-canary")

    def inspect(path):
        nonlocal inspections
        result = original(path)
        inspections += 1
        if inspections == replace_on:
            parent.rename(root / "moved")
            parent.mkdir()
        return result

    monkeypatch.setattr(owner, "_inspect_regular_artifact", inspect)
    assert not owner._discard_output_stage(stage, (1, 1), verify)


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
def test_owned_csv_receipt_rechecks_leaf_after_final_bundle_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = import_module("recon_core.artifacts._evidence_publication")
    stage_owner = import_module("recon_core.artifacts._output_stage")
    target = tmp_path.resolve() / "target"
    destination = _prepare_result_destination(target)
    sealed = _sealed()
    namespace = _claim(_batch(_preflight(target, None), destination, sealed)).namespaces[0]
    receipt_verified = False
    changed = False
    original_receipt = owner._CsvReceipt._verify_file
    original_bundle = owner._EvidenceBundle.verify
    final = namespace.target.directory / "check-1.csv"

    def verify_file(receipt):
        nonlocal receipt_verified
        original_receipt(receipt)
        receipt_verified = True

    def verify_bundle(bundle, invocation_id):
        nonlocal changed
        original_bundle(bundle, invocation_id)
        if receipt_verified and not changed:
            changed = True
            final.rename(final.with_suffix(".moved"))
            final.write_bytes(b"foreign")

    monkeypatch.setattr(owner._CsvReceipt, "_verify_file", verify_file)
    monkeypatch.setattr(owner._EvidenceBundle, "verify", verify_bundle)
    with pytest.raises(stage_owner._OutputPublicationError) as error:
        owner._publish_owned_csv(namespace, sealed, sealed.records[0])
    assert changed and error.value.cleanup_uncertain
    assert final.read_bytes() == b"foreign"


_PROCESS_TIMESTAMP = "2026-11-28T00:00:00Z"
_PROCESS_EXIT = 91


def _process_evidence_outcome(root: Path, report: Path, run_id: str):
    """Seal a synthetic comparison, then use the real destination and finalizer."""
    from recon_core.artifacts._evidence_publication import _prepare_local_evidence_destination
    from recon_core.artifacts._paths import _observe_artifact_root
    from recon_core.check_engine.models import CheckStatus
    from recon_core.services._run_lifecycle import _RunInvocation
    from recon_core.services.results import ExitCategory, ServiceResult
    from tests.services.test_run_result_projection import _passed, _plan, _planned, _result

    target = root / "target"
    policy = _parse_evidence_policy(
        {
            "report": "optional",
            "failure-details": "required",
            "data-classes": ["counts", "differences"],
        }
    )
    checks = (_planned("first"), _planned("second"))
    comparison = replace(
        _result(*(replace(_passed(check), status=CheckStatus.FAIL) for check in checks)),
        run_id=run_id,
    )
    destination, roots = _prepare_local_evidence_destination(target, report)
    invocation = _RunInvocation(
        run_id=run_id,
        started_at=_PROCESS_TIMESTAMP,
        started_ns=100,
        project_name=comparison.project_name,
        plan=_plan(*checks),
        result_destination=destination,
        evidence_policy=policy,
        configured_report_root=report,
        evidence_roots=roots,
        project_root_observation=_observe_artifact_root(root),
    )
    outcome = invocation.finish(
        finished_at=_PROCESS_TIMESTAMP,
        finished_ns=200,
        service_result=ServiceResult(ExitCategory.CHECK_FAILURE),
        run_result=comparison,
    )
    records = tuple(
        _retain_check_detail(
            invocation_id=run_id,
            check_ref=ref,
            check_type="row_count_diff",
            key_count=0,
            detail=_FailureDetail(1, (_SummaryUnit(8, 7, 1),), _EvidenceCoverage.COMPLETE),
            policy=policy,
            rows=2,
            available_bytes=policy.limits.bytes_per_check,
        )
        for ref in (1, 2)
    )
    return replace(outcome, evidence=_SealedEvidence(run_id, policy, records))


def _run_evidence_process(root: Path, report: Path, run_id: str, leaf: str, boundary: str):
    """Exercise a real replacement boundary in an independent process."""
    from recon_core.services._run_publication import _finalize_run_publication

    outcome = _process_evidence_outcome(root, report, run_id)
    original = os.replace

    def commit(stage, final):
        if final.name == leaf and boundary.startswith("wait_"):
            import time

            # Synchronize independent real processes outside the output roots.
            # The parent releases the exact replacement order.
            (root / f"{run_id}.ready").touch()
            deadline = time.monotonic() + 45
            while not (root / f"{run_id}.release").exists():
                if time.monotonic() >= deadline:
                    raise TimeoutError("Replacement gate not released")
                time.sleep(0.01)
            if boundary == "wait_fail":
                raise OSError("Injected required JSON replacement failure")
        if final.name == leaf and boundary in ("before", "wait_exit_before"):
            assert stage.parent == final.parent
            assert stage.stat().st_size > 0
            os._exit(_PROCESS_EXIT)
        original(stage, final)
        if final.name == leaf and boundary in ("after", "wait_exit_after"):
            assert final.is_file()
            os._exit(_PROCESS_EXIT)

    os.replace = commit
    try:
        result = _finalize_run_publication(
            outcome, generated_at=_PROCESS_TIMESTAMP, artifact_version=2
        )
        if boundary == "wait_fail":
            assert result.exit_category.value == "runtime_error", result
            assert "Run result not written" in result.message
            assert [diagnostic.code for diagnostic in result.diagnostics] == [
                "RC_RUNTIME_RUN_RESULT_PUBLICATION_FAILED"
            ]
        else:
            assert result.exit_category.value == "check_failure", result
            assert "run_results.json written" in result.message
            assert not result.diagnostics
    finally:
        os.replace = original
    if boundary not in ("complete", "wait_success", "wait_fail"):
        raise AssertionError("Requested replacement boundary was not reached")


def _evidence_process_command(root, report, run_id, leaf="", boundary="complete"):
    return [
        sys.executable,
        "-c",
        "import sys; from pathlib import Path; "
        "from tests.artifacts.test_evidence_publication import _run_evidence_process; "
        "_run_evidence_process(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])",
        str(root),
        str(report),
        run_id,
        leaf,
        boundary,
    ]


def _completed_evidence_process(root, report, run_id, leaf="", boundary="complete"):
    return subprocess.run(
        _evidence_process_command(root, report, run_id, leaf, boundary),
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )


def _assert_process_snapshot(target, report, run_id):
    snapshot = json.loads((target / "run_results.json").read_bytes())
    assert snapshot["artifact_version"] == 2
    assert snapshot["invocation_id"] == run_id
    assert snapshot["invocation"]["exit_code"] == 1
    assert snapshot["command"]["exit_code"] == 1
    assert snapshot["evidence"]["report_status"] == "written"
    refs = snapshot["artifact_refs"]
    assert len(refs) == 4
    assert {ref["invocation_id"] for ref in refs} == {run_id}
    assert {(ref["root"], ref["path"]) for ref in refs} == {
        ("target", "run_results.json"),
        ("target", f"evidence/{run_id}/check-1.csv"),
        ("target", f"evidence/{run_id}/check-2.csv"),
        ("report", f"evidence/{run_id}/report.html"),
    }
    for ref in refs:
        base = target if ref["root"] == "target" else report
        assert (base / ref["path"]).is_file()
    return snapshot


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("shared", (False, True))
@pytest.mark.parametrize(
    ("leaf", "boundary"),
    [
        (name, when)
        for name in ("check-1.csv", "check-2.csv", "report.html", "run_results.json")
        for when in ("before", "after")
    ]
    + [("", "complete")],
)
def test_abrupt_publication_process_exit(tmp_path, shared, leaf, boundary):
    root = tmp_path.resolve()
    target = root / "target"
    report = target if shared else root / "reports"
    previous = _completed_evidence_process(root, report, _OLD)
    assert previous.returncode == 0, previous.stderr
    _assert_process_snapshot(target, report, _OLD)
    previous_files = {
        path: path.read_bytes()
        for directory in {target / "evidence" / _OLD, report / "evidence" / _OLD}
        for path in directory.iterdir()
    }
    process = _completed_evidence_process(root, report, _RUN, leaf, boundary)
    expected_exit = 0 if boundary == "complete" else _PROCESS_EXIT
    assert process.returncode == expected_exit, process.stderr
    assert all(path.read_bytes() == data for path, data in previous_files.items())

    finals = [
        target / "evidence" / _RUN / "check-1.csv",
        target / "evidence" / _RUN / "check-2.csv",
        report / "evidence" / _RUN / "report.html",
        target / "run_results.json",
    ]
    count = (
        len(finals)
        if boundary == "complete"
        else [path.name for path in finals].index(leaf) + (boundary == "after")
    )
    assert [path.is_file() for path in finals] == [index < count for index in range(4)]
    stages = {path for base in {target, report} for path in base.rglob("*.tmp")}
    if boundary == "before":
        assert len(stages) == 1
        stage = stages.pop()
        assert stage.parent == finals[count].parent
        assert stage.name.startswith(f".{leaf}.")
        assert stage.stat().st_size > 0
    else:
        assert not stages
    if count == 4:
        _assert_process_snapshot(target, report, _RUN)
    else:
        assert not (target / "run_results.json").exists()


def _await_replacement_gate(process, root, run_id):
    import time

    deadline = time.monotonic() + 30
    while not (root / f"{run_id}.ready").exists():
        assert process.poll() is None, process.communicate()
        if time.monotonic() >= deadline:
            pytest.fail("Child did not reach the replacement gate")
        time.sleep(0.01)
    assert process.poll() is None


@pytest.mark.regression_capture("local-evidence-receipt-and-namespace-lifecycle")
@pytest.mark.parametrize("shared", (False, True))
@pytest.mark.parametrize("order", ("first_then_second", "second_then_first"))
@pytest.mark.parametrize("second_fails", (False, True, "abrupt_before", "abrupt_after"))
def test_overlapping_publication_processes(tmp_path, shared, order, second_fails):
    root = tmp_path.resolve()
    target = root / "target"
    report = target if shared else root / "reports"
    earlier = "run-" + "c" * 32
    previous = _completed_evidence_process(root, report, earlier)
    assert previous.returncode == 0, previous.stderr
    _assert_process_snapshot(target, report, earlier)
    previous_files = {
        path: path.read_bytes()
        for directory in {target / "evidence" / earlier, report / "evidence" / earlier}
        for path in directory.iterdir()
    }
    processes = {}
    candidates = {}
    bundles = {}

    try:
        for run_id in (_RUN, _OLD):
            boundary = "wait_success"
            if run_id == _OLD:
                boundary = {
                    False: "wait_success",
                    True: "wait_fail",
                    "abrupt_before": "wait_exit_before",
                    "abrupt_after": "wait_exit_after",
                }[second_fails]
            processes[run_id] = subprocess.Popen(
                _evidence_process_command(root, report, run_id, "run_results.json", boundary),
                cwd=Path(__file__).resolve().parents[2],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            _await_replacement_gate(processes[run_id], root, run_id)
            bundles[run_id] = {
                path: path.read_bytes()
                for directory in {target / "evidence" / run_id, report / "evidence" / run_id}
                for path in directory.iterdir()
            }
            assert len(bundles[run_id]) == 3
            assert not (target / "run_results.json").exists()

        assert all(process.poll() is None for process in processes.values())
        # Read the complete, closed stage of each paused writer before
        # releasing either replacement. Compare the authoritative file with
        # these independent byte-level oracles, not with itself after commit.
        for stage in target.glob(".run_results.json.*.tmp"):
            data = stage.read_bytes()
            staged = json.loads(data)
            run_id = staged["invocation_id"]
            assert run_id in processes and run_id not in candidates
            candidates[run_id] = data
        assert set(candidates) == {_RUN, _OLD}
        assert candidates[_RUN] != candidates[_OLD]
        # Both invocations are actually poised to commit different complete
        # snapshots. The final authoritative file follows actual replace order.
        release_order = (_RUN, _OLD) if order == "first_then_second" else (_OLD, _RUN)
        last_success = None
        for run_id in release_order:
            (root / f"{run_id}.release").touch()
            _, stderr = processes[run_id].communicate(timeout=30)
            outcome = second_fails if run_id == _OLD else False
            abrupt = outcome in ("abrupt_before", "abrupt_after")
            assert processes[run_id].returncode == (_PROCESS_EXIT if abrupt else 0), stderr
            if outcome is True:
                assert all(not path.exists() for path in bundles[run_id])
                assert not (target / "evidence" / run_id).exists()
                assert not (report / "evidence" / run_id).exists()
            else:
                if outcome != "abrupt_before":
                    last_success = run_id
                    _assert_process_snapshot(target, report, run_id)
                assert all(path.read_bytes() == data for path, data in bundles[run_id].items())
            if last_success is None:
                assert not (target / "run_results.json").exists()
            else:
                assert (target / "run_results.json").read_bytes() == candidates[last_success]
            assert all(path.read_bytes() == data for path, data in previous_files.items())

        assert last_success is not None
        _assert_process_snapshot(target, report, last_success)
        assert all(
            path.read_bytes() == data
            for run_id, files in bundles.items()
            if not (run_id == _OLD and second_fails is True)
            for path, data in files.items()
        )
        stages = {path for base in {target, report} for path in base.rglob("*.tmp")}
        if second_fails == "abrupt_before":
            assert len(stages) == 1
            stage = stages.pop()
            assert stage.parent == target
            assert stage.name.startswith(".run_results.json.")
            assert stage.read_bytes() == candidates[_OLD]
        else:
            assert not stages
    finally:
        # Always reap our own test children, including assertion/timeout paths.
        for process in processes.values():
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=10)
