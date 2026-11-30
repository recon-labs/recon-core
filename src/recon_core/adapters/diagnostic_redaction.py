"""Adapter diagnostic redaction for profile-backed setup paths."""

from dataclasses import replace

from recon_core.adapters._diagnostic_redaction_core import sanitize_adapter_diagnostic
from recon_core.adapters._diagnostic_redaction_tokens import adapter_diagnostic_config_tokens
from recon_core.diagnostics import Diagnostic
from recon_core.diagnostics._run_projection import _with_run_projection
from recon_core.profiles import ConnectionConfig

ADAPTER_DIAGNOSTIC_CODE_SUPPRESSED = "RC_ADAPTER_DIAGNOSTIC_CODE_SUPPRESSED"


def sanitize_profile_backed_adapter_diagnostics(
    diagnostics: tuple[Diagnostic, ...],
    *,
    connection: ConnectionConfig,
) -> tuple[Diagnostic, ...]:
    """Suppress rendered connection config from adapter-provided diagnostics."""
    token_context = adapter_diagnostic_config_tokens(
        connection.config,
        adapter_type=connection.type,
    )
    # A repeated reference to one diagnostic is one event, including when redacted.
    sanitized_by_id: dict[int, Diagnostic] = {}
    for diagnostic in diagnostics:
        if id(diagnostic) in sanitized_by_id:
            continue
        sanitized = sanitize_adapter_diagnostic(
            diagnostic,
            connection_type=connection.type,
            connection_name=connection.name,
            config_tokens=token_context.config_tokens,
            code_config_tokens=token_context.code_config_tokens,
            numeric_field_tokens=token_context.numeric_field_tokens,
            suppressed_code=ADAPTER_DIAGNOSTIC_CODE_SUPPRESSED,
            suppression_reason=(
                "runtime adapter diagnostics must not expose rendered connection config."
            ),
        )
        if sanitized is not diagnostic and diagnostic._run_public is not None:
            # Retain only the independently attested view, not newly redacted text.
            sanitized = _with_run_projection(sanitized, diagnostic._run_public)
        sanitized_by_id[id(diagnostic)] = sanitized
    return tuple(sanitized_by_id[id(diagnostic)] for diagnostic in diagnostics)


def _with_adapter_run_projection(
    diagnostic: Diagnostic, public_message: str, *, public_hint: str | None = None
) -> Diagnostic:
    """Attest owner-supplied fixed text; never infer proof from a diagnostic code."""
    return _with_run_projection(
        diagnostic,
        replace(
            diagnostic,
            message=public_message,
            resource_name=None,
            hint=public_hint if public_hint is not None else diagnostic.hint,
        ),
    )


__all__ = [
    "ADAPTER_DIAGNOSTIC_CODE_SUPPRESSED",
    "sanitize_profile_backed_adapter_diagnostics",
]
