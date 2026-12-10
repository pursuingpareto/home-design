"""Which price table the estimate reads, from the environment (EST-002 §6.4), as ``AnalysisSettings`` (ANL-001 §9.3).

``HOMEDESIGN_ESTIMATING_TABLES``: ``real`` (the default) or ``test``. ``scripts/dev.sh``, the end-to-end server, CI,
and the tests use ``test``. ``api`` reads it once and wires it into the application; an invalid value refuses to
start. It is named for the module, so ENV-001's carbon table can share it.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from .tables import REAL, TEST, PriceTable, price_table

ENV = "HOMEDESIGN_ESTIMATING_TABLES"


class EstimatingConfigError(ValueError):
    """The server refuses to start with this estimating configuration."""


@dataclass(frozen=True)
class EstimatingSettings:
    tables: str = REAL

    def __post_init__(self) -> None:
        if self.tables not in (REAL, TEST):
            raise EstimatingConfigError(f"{ENV} must be 'real' or 'test'.")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "EstimatingSettings":
        env = os.environ if env is None else env
        return cls(tables=env.get(ENV, "").strip() or REAL)

    def price_table(self) -> PriceTable:
        return price_table(self.tables)
