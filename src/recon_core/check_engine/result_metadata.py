"""Neutral result metadata helpers for check-engine modules."""

from collections.abc import Mapping
from dataclasses import replace

from recon_core.artifacts import LoadedCompiledCheck
from recon_core.check_engine.models import (
    CheckResult,
    CheckStatus,
    _ComparisonFacts,
    _ComparisonTolerance,
)
from recon_core.diagnostics import Diagnostic


def identity_label(check: LoadedCompiledCheck) -> str | None:
    """Return the check identity kind for result display."""
    payload = check.payload
    if payload is None:
        return None
    identity = payload.get("identity")
    if not isinstance(identity, Mapping):
        return None
    kind = identity.get("kind")
    return kind if isinstance(kind, str) else None


_KEY_NULL_RULES = {
    "null_source_keys": "null_identity_source",
    "null_target_keys": "null_identity_target",
    "duplicate_source_keys": "duplicate_non_null_source",
    "duplicate_target_keys": "duplicate_non_null_target",
    "missing_keys": "non_null_source_exists_in_target",
    "extra_keys": "non_null_target_exists_in_source",
}


def _attest_comparison(
    result: CheckResult,
    *,
    tolerance_mode: _ComparisonTolerance | None = None,
    numeric_tolerance_evaluated: bool | None = None,
) -> CheckResult:
    """Attach fixed categories only at a validated successful comparison owner."""
    if result.executed is not True or result.status not in (CheckStatus.PASS, CheckStatus.FAIL):
        return result
    family = result.check_type
    if family == "row_count_diff":
        if (
            tolerance_mode is not _ComparisonTolerance.EXACT
            or numeric_tolerance_evaluated is not None
        ):
            return result
        identity, null_rule = "none", "all_admitted_rows"
    elif family in _KEY_NULL_RULES:
        if tolerance_mode is not None or numeric_tolerance_evaluated is not None:
            return result
        identity, null_rule = "grain", _KEY_NULL_RULES[family]
    elif family in ("sum_diff", "grouped_aggregate_diff"):
        if (
            type(tolerance_mode) is not _ComparisonTolerance
            or tolerance_mode
            not in (_ComparisonTolerance.ABSOLUTE_EXPLICIT, _ComparisonTolerance.ABSOLUTE_DEFAULT)
            or type(numeric_tolerance_evaluated) is not bool
        ):
            return result
        identity = "none"
        null_rule = (
            "group_presence_and_null_classification"
            if family == "grouped_aggregate_diff"
            else "scalar_both_null_equal_one_null_mismatch"
        )
    else:
        return result
    facts = _ComparisonFacts(
        family=family,
        identity_kind=identity,
        null_rule=null_rule,
        tolerance_mode=tolerance_mode,
        numeric_tolerance_evaluated=numeric_tolerance_evaluated,
        grouping_applied=family == "grouped_aggregate_diff",
    )
    object.__setattr__(result, "_comparison_facts", facts)
    return result


def _replace_comparison_diagnostics(
    result: CheckResult, diagnostics: tuple[Diagnostic, ...]
) -> CheckResult:
    """The known diagnostic-only replacement preserves existing owner facts."""
    updated = replace(result, diagnostics=diagnostics)
    object.__setattr__(updated, "_comparison_facts", result._comparison_facts)
    return updated
