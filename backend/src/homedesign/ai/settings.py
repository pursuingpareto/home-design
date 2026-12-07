"""AI configuration from the environment (AI-001 §8.1). The key is never logged, returned, or shown.

Read here rather than in ``api`` so that ``ai`` imports nothing from ``api`` (vs-03.md §17); ``API-002``
wires it into the application.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .engine import ProposalEngine
from .limits import DEFAULT_REQUESTS_PER_HOUR

ENGINES = ("none", "scripted", "anthropic")
DEFAULT_MODEL = "claude-opus-5-5"  # D102


class AiConfigError(ValueError):
    """The server refuses to start with this AI configuration. Messages never quote the key."""


@dataclass(frozen=True)
class AiSettings:
    engine: str = "none"  # D095: off unless configured
    model: str = DEFAULT_MODEL
    api_key: str | None = field(default=None, repr=False)
    requests_per_hour: int = DEFAULT_REQUESTS_PER_HOUR

    def __post_init__(self) -> None:
        if self.engine not in ENGINES:
            raise AiConfigError("HOMEDESIGN_AI_ENGINE must be 'none', 'scripted', or 'anthropic'.")
        if not self.model:
            raise AiConfigError("HOMEDESIGN_AI_MODEL must not be empty.")
        if self.engine == "anthropic" and not self.api_key:
            raise AiConfigError("HOMEDESIGN_AI_API_KEY is required when HOMEDESIGN_AI_ENGINE=anthropic.")
        if isinstance(self.requests_per_hour, bool) or not isinstance(self.requests_per_hour, int) or self.requests_per_hour < 1:
            raise AiConfigError("HOMEDESIGN_AI_REQUESTS_PER_HOUR must be a positive integer.")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AiSettings":
        """Reads the four ``HOMEDESIGN_AI_*`` variables. The key is read only from
        ``HOMEDESIGN_AI_API_KEY``, never from the SDK's own ``ANTHROPIC_API_KEY`` (§8.1)."""
        env = os.environ if env is None else env
        raw_limit = env.get("HOMEDESIGN_AI_REQUESTS_PER_HOUR", "").strip()
        try:
            limit = int(raw_limit) if raw_limit else DEFAULT_REQUESTS_PER_HOUR
        except ValueError as exc:
            raise AiConfigError("HOMEDESIGN_AI_REQUESTS_PER_HOUR must be a positive integer.") from exc
        return cls(
            engine=env.get("HOMEDESIGN_AI_ENGINE", "").strip() or "none",
            model=env.get("HOMEDESIGN_AI_MODEL", "").strip() or DEFAULT_MODEL,
            api_key=env.get("HOMEDESIGN_AI_API_KEY") or None,
            requests_per_hour=limit,
        )


def build_engine(settings: AiSettings, **adapter_options: Any) -> ProposalEngine | None:
    """The configured engine, or ``None`` when the AI is off (``decide`` then raises ``EngineUnavailable``)."""
    if settings.engine == "scripted":
        from .scripted import ScriptedEngine

        return ScriptedEngine()
    if settings.engine == "anthropic":
        from .adapters.anthropic import AnthropicEngine

        assert settings.api_key is not None  # checked in __post_init__
        return AnthropicEngine(api_key=settings.api_key, model=settings.model, **adapter_options)
    return None
