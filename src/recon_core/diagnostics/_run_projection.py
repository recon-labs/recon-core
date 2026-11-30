"""Private diagnostic projection for the run publication boundary."""

from dataclasses import replace

from recon_core.diagnostics.models import Diagnostic, DiagnosticSeverity

_UNAVAILABLE_RUN_DIAGNOSTIC = "RC_RUNTIME_DIAGNOSTIC_UNAVAILABLE"


def _with_run_projection(diagnostic: Diagnostic, public: Diagnostic) -> Diagnostic:
    """Retain an owner-authored public view without altering the original record."""
    owned = replace(diagnostic)
    object.__setattr__(owned, "_run_public", public)
    return owned


def _untrusted_run_diagnostic(diagnostic: Diagnostic) -> Diagnostic:
    """Do not trust text, codes or context supplied by persisted/injected inputs."""
    severity = (
        diagnostic.severity
        if isinstance(diagnostic.severity, DiagnosticSeverity)
        else DiagnosticSeverity.ERROR
    )
    return Diagnostic(
        code=_UNAVAILABLE_RUN_DIAGNOSTIC,
        severity=severity,
        message="Diagnostic details could not be verified for public run output.",
        hint="Inspect the originating input or operation locally.",
    )


def _with_untrusted_run_projection(diagnostic: Diagnostic) -> Diagnostic:
    return _with_run_projection(diagnostic, _untrusted_run_diagnostic(diagnostic))


def _project_run_diagnostic(diagnostic: Diagnostic, *, ordinal: int) -> Diagnostic:
    """Return only owner-attested fields, or a fixed safe diagnostic."""
    public = diagnostic._run_public
    if public is None:
        public = _untrusted_run_diagnostic(diagnostic)
    if public.code == _UNAVAILABLE_RUN_DIAGNOSTIC:
        public = replace(
            public,
            hint=f"Diagnostic #{ordinal}: inspect the originating input or operation locally.",
        )
    return public


def _is_untrusted_run_diagnostic(diagnostic: Diagnostic) -> bool:
    public = diagnostic._run_public
    return public is not None and public.code == _UNAVAILABLE_RUN_DIAGNOSTIC
