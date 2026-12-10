"""Which tables the checks read, from the environment (ANL-001 §9.3), as ``SiteSettings`` (SITE-001 §7.6).

``HOMEDESIGN_ANALYSIS_TABLES``: ``real`` (the default) or ``test``. ``scripts/dev.sh``, the end-to-end server,
and CI use ``test``. ``api`` reads it once and wires it into the application; an invalid value refuses to start.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from .tables import REAL, TEST, TableSet, table_set


class AnalysisConfigError(ValueError):
    """The server refuses to start with this analysis configuration."""


@dataclass(frozen=True)
class AnalysisSettings:
    tables: str = REAL

    def __post_init__(self) -> None:
        if self.tables not in (REAL, TEST):
            raise AnalysisConfigError("HOMEDESIGN_ANALYSIS_TABLES must be 'real' or 'test'.")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AnalysisSettings":
        env = os.environ if env is None else env
        return cls(tables=env.get("HOMEDESIGN_ANALYSIS_TABLES", "").strip() or REAL)

    def table_set(self) -> TableSet:
        return table_set(self.tables)
