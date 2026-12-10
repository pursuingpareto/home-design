"""Analysis (ANL-001; analysis.md §3–§7): site-informed gravity loads and NDS 2024 member checks.

Reads the site only through ``SiteInputs`` (its fingerprint fragment) and imports nothing from ``project``,
``api``, or ``ai`` (§13). Every result is preliminary, automated, and unverified (D134; AGENTS.md principle 6).
"""

from .checks import SiteView, build_structural_checks
from .derivation import ARTIFACT_TYPE, GENERATOR_ID, GENERATOR_VERSION, external_inputs, structural_checks_derivation
from .payload import StructuralChecksPayload
from .selection import select_structural_checks
from .settings import AnalysisConfigError, AnalysisSettings
from .tables import TableSet, table_set

__all__ = [
    "ARTIFACT_TYPE",
    "GENERATOR_ID",
    "GENERATOR_VERSION",
    "AnalysisConfigError",
    "AnalysisSettings",
    "SiteView",
    "StructuralChecksPayload",
    "TableSet",
    "build_structural_checks",
    "external_inputs",
    "select_structural_checks",
    "structural_checks_derivation",
    "table_set",
]
