"""Typed service errors; the API task maps ``code`` and ``http_status`` to responses (interfaces.md §7)."""

from __future__ import annotations

from homedesign.model.validation import ValidationResult


class ProjectError(Exception):
    code = "INTERNAL"
    http_status = 500
    headers: dict[str, str] | None = None  # extra response headers (Retry-After)

    def __init__(self, message: str = "") -> None:
        super().__init__(message or self.code)


class NotFound(ProjectError):
    code, http_status = "NOT_FOUND", 404


class RevisionConflict(ProjectError):
    code, http_status = "REVISION_CONFLICT", 409


class IdempotencyConflict(ProjectError):
    code, http_status = "IDEMPOTENCY_CONFLICT", 409


class PreviewRequired(ProjectError):
    code, http_status = "PREVIEW_REQUIRED", 428


class PreviewInvalid(ProjectError):
    code, http_status = "PREVIEW_INVALID", 409


class PreviewExpired(ProjectError):
    code, http_status = "PREVIEW_EXPIRED", 409


class CommandRejected(ProjectError):
    """The command failed validation; ``result`` carries the D035 details."""

    http_status = 422

    def __init__(self, result: ValidationResult) -> None:
        self.result = result
        self.code = result.code or "VALIDATION_FAILED"
        if self.code in ("REVISION_CONFLICT", "ALTERNATIVE_VERSION_CONFLICT"):  # ALT-001 §11: 409
            self.http_status = 409
        super().__init__(self.code)


class CorruptRevision(ProjectError):
    """A stored snapshot no longer matches its fingerprint. Never served (MODEL-004 §4.6)."""

    code, http_status = "INTERNAL", 500


class AiUnavailable(ProjectError):
    """No AI engine is configured, the provider failed, or the deadline passed (D095; API-002 §11).

    Only the create route returns it (D111). The message is fixed: never the exception's text.
    """

    code, http_status = "AI_UNAVAILABLE", 503

    def __init__(self) -> None:
        super().__init__("The AI is unavailable.")


class AiRateLimited(ProjectError):
    """The actor's request limit is reached (D095, D104): 429 with ``Retry-After`` in whole seconds."""

    code, http_status = "AI_RATE_LIMITED", 429

    def __init__(self, retry_after_s: int) -> None:
        super().__init__("The request limit is reached.")
        self.retry_after_s = retry_after_s
        self.headers = {"Retry-After": str(retry_after_s)}


class SiteLookupLimited(ProjectError):
    """The actor's site-lookup limit is reached (D145): 429 with ``Retry-After``; nothing is stored."""

    code, http_status = "SITE_LOOKUP_LIMITED", 429

    def __init__(self, retry_after_s: int) -> None:
        super().__init__("The site lookup limit is reached.")
        self.retry_after_s = retry_after_s
        self.headers = {"Retry-After": str(retry_after_s)}
