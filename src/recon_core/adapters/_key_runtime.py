"""Private key operation identity shared by the count and detail owners."""

from typing import Final

_EXPECTED_KEY_OPERATION_BY_CHECK_TYPE: Final[dict[str, dict[str, str]]] = {
    "null_source_keys": {"type": "null_key", "side": "source"},
    "null_target_keys": {"type": "null_key", "side": "target"},
    "duplicate_source_keys": {"type": "duplicate_key", "side": "source"},
    "duplicate_target_keys": {"type": "duplicate_key", "side": "target"},
    "missing_keys": {"type": "key_diff", "direction": "source_minus_target"},
    "extra_keys": {"type": "key_diff", "direction": "target_minus_source"},
}


def _key_count_sql(failure_relation: str) -> str:
    return (
        f"select count(*) as failure_count\nfrom (\n{failure_relation}\n)"
        " as recon_key_safety_failures"
    )
