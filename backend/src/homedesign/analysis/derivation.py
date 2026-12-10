"""The `structural_checks` derivation: generator, external inputs, and fingerprint (ANL-001 §11; artifacts.md §2.3, §8A).

External inputs (§11.4): the site's whole fingerprint fragment (``SiteInputs.fingerprint_fragment()``, every
field, because the builder reads each one), plus ``snow_retrieved_on``, the UTC day of a found snow load's
lookup (D153), and the two tables' identities. The tables' rows reach the builder as ``_tables``, context
only, fully determined by the identities (a table version identifies its rows exactly). Never the
coordinates, ``set_at``, or the full ``retrieved_at``: the store's ``get_site_lookup`` returns no coordinates.
"""

from __future__ import annotations

from typing import Any

from homedesign.dependencies.registry import Derivation, DerivationContext, Outcome
from homedesign.site.inputs import SiteInputs, fingerprint_fragment

from .checks import SiteView, build_structural_checks, retrieved_on
from .selection import select_structural_checks
from .settings import AnalysisSettings
from .tables import TableSet

ARTIFACT_TYPE = "structural_checks"
GENERATOR_ID = "structural-checks-vs04"
GENERATOR_VERSION = "1"


def external_inputs(site: SiteInputs | None, tables: TableSet) -> dict[str, Any]:
    day = retrieved_on(site.snow.retrieved_at) if site is not None and site.snow.status == "found" else None
    return {**fingerprint_fragment(site), "snow_retrieved_on": day, "tables": tables.identities(), "_tables": tables}


def _derive(context: DerivationContext) -> Outcome:
    external = context.external
    site = SiteView(external["site"], external["snow_retrieved_on"])
    payload, warnings = build_structural_checks(context.selection, site, external["_tables"])
    return Outcome("CURRENT", payload, warnings)


def structural_checks_derivation(settings: AnalysisSettings | None = None) -> Derivation:
    tables = (settings or AnalysisSettings()).table_set()

    def _external(tx: Any, project_id: str) -> dict[str, Any]:
        lookup = tx.get_site_lookup(project_id)  # the lookup column only (SITE-001 §8.1)
        return external_inputs(None if lookup is None else SiteInputs.from_lookup(lookup), tables)

    return Derivation(ARTIFACT_TYPE, GENERATOR_ID, GENERATOR_VERSION, select_structural_checks, _derive, external_inputs=_external)
