"""SITE-001 §14: the private site and its one site-load lookup (D131, D132, D143–D146).

The memory store and PostgreSQL run the same tests; the stand-ins, and the ASCE and USGS adapters over a
fake ``httpx2`` transport replaying ``fixtures/site/`` (ASCE's written from its documentation, USGS's
recorded at public landmarks). No network and no token.
"""

from __future__ import annotations

import dataclasses
import inspect
import itertools
import json
import logging
import uuid
from pathlib import Path
from typing import Any

import httpx2
import psycopg
import pytest

from api_support import NeverLimits, make_api
from homedesign.ai.context import build_context
from homedesign.ai.scripted import ScriptedEngine
from homedesign.model.jcs import canonical_json
from homedesign.project import MemoryStore, ProjectService
from homedesign.project.store import SiteRow
from homedesign.site import (
    LookupLimited,
    NoElevationProvider,
    NoSnowProvider,
    SiteConfigError,
    SiteInputs,
    SiteLookup,
    SitePoint,
    SiteSettings,
    SlidingWindowLimiter,
    build_lookup,
    build_providers,
    fingerprint_fragment,
    parse_site_body,
)
from homedesign.site.adapters.asce import AsceSnowProvider
from homedesign.site.adapters.usgs import UsgsElevationProvider
from homedesign.site.providers import ElevationResult, ProviderIdentity, SnowResult, psf_to_kpa
from homedesign.site.standin import TEST_SITE, TEST_SITE_SNOW_KPA, StandinElevationProvider, StandinSnowProvider
from test_ai import imports_of
from test_project import ACTOR, KEY, T0, create, head

FIXTURES = Path(__file__).parent / "fixtures" / "site"
SITE_DIR = Path(__file__).resolve().parents[1] / "src" / "homedesign" / "site"
TEST_POINT = {"latitude": 44.2622, "longitude": -72.5809}  # D142's test site: the Vermont State House
STANDIN = {"provider": "standin", "version": "standin-1", "test_values": True}


def standin_lookup(limit: int = 10, clock=None) -> SiteLookup:
    limiter = SlidingWindowLimiter(limit, clock=clock) if clock else SlidingWindowLimiter(limit)
    return SiteLookup(StandinSnowProvider(), StandinElevationProvider(), limiter, lookups_per_hour=limit)


def site_path(pid: str) -> str:
    return f"/api/v1/projects/{pid}/site"


# --- fakes ---------------------------------------------------------------------------------------------------


class Counting:
    """A provider that answers with a configurable result and counts its calls (§14 item 10)."""

    def __init__(self, kind: str, status: str = "found", reason: str | None = None, identity: ProviderIdentity | None = None) -> None:
        self.kind, self.calls = kind, []
        self.identity = identity or ProviderIdentity("fake", "fake-1", True)
        self.set(status, reason)

    def set(self, status: str, reason: str | None = None) -> None:
        self.status, self.reason = status, reason

    def _result(self, point: SitePoint):
        self.calls.append(point)
        if self.kind == "snow":
            return SnowResult.found("40", self.identity) if self.status == "found" else SnowResult.missing(self.status, self.reason, self.identity)
        return ElevationResult.found("100", self.identity) if self.status == "found" else ElevationResult.missing(self.reason, self.identity)

    def ground_snow_load(self, point, *, deadline):
        return self._result(point)

    def elevation(self, point, *, deadline):
        return self._result(point)


class FakeClock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def fixture(kind: str, name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / kind / f"{name}.json").read_text(encoding="utf-8"))


def response_of(item: dict[str, Any]) -> httpx2.Response:
    reply = item["response"]
    headers = {"content-type": reply["content_type"], **reply.get("headers", {})}
    return httpx2.Response(reply["status"], headers=headers, content=reply["body"].encode("utf-8"))


class Replay:
    """An httpx2 transport answering with fixtures, in order (the last repeats), or raising exceptions."""

    def __init__(self, kind: str, *items: str | Exception) -> None:
        self.kind, self.items, self.requests = kind, list(items), []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        item = self.items[min(len(self.requests), len(self.items)) - 1]
        if isinstance(item, Exception):
            raise item
        return response_of(fixture(self.kind, item))

    def transport(self) -> httpx2.MockTransport:
        return httpx2.MockTransport(self)


TOKEN = "ASCE-TOKEN-SENTINEL-7f3a91"


def asce(*items: str | Exception) -> tuple[AsceSnowProvider, Replay]:
    replay = Replay("asce", *items)
    return AsceSnowProvider(token=TOKEN, transport=replay.transport()), replay


def usgs(*items: str | Exception) -> tuple[UsgsElevationProvider, Replay]:
    replay = Replay("usgs", *items)
    return UsgsElevationProvider(transport=replay.transport()), replay


def far() -> float:
    import time

    return time.monotonic() + 20


# --- 1. migration (§5) ---------------------------------------------------------------------------------------


def test_migration_0007_on_a_database_at_0006(pg_url):
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    from homedesign.project.migrate import migrate, migration_files

    name = "homedesign_test_m0007"  # name-guarded, like the main test database (MODEL-004 §7)
    url = make_conninfo(pg_url, dbname=name)
    with psycopg.connect(make_conninfo(pg_url, dbname="postgres"), autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        with psycopg.connect(url, autocommit=True) as conn:
            conn.execute("CREATE TABLE schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
            for version, text in migration_files():
                if version < "0007":
                    with conn.transaction():
                        conn.execute(text)
                        conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
            pid, rev = str(uuid.uuid4()), str(uuid.uuid4())
            with conn.transaction():  # the head's foreign key is checked at commit
                conn.execute("INSERT INTO projects VALUES (%s, %s, 1, now(), %s)", (pid, rev, ACTOR))
                conn.execute("INSERT INTO revisions VALUES (%s, %s, NULL, 1, 3, '{}'::jsonb, 'sha256:0', now())", (rev, pid))
        applied = migrate(url)  # 0007, then any later migrations
        assert applied[0] == "0007_site" and all(v > "0007" for v in applied[1:])
        with psycopg.connect(url, autocommit=True) as conn:
            insert = "INSERT INTO sites VALUES (%s, %s, %s, %s, now(), '{}'::jsonb)"
            for lat, lon in ((90.5, 0.0), (-90.5, 0.0), (0.0, 180.5), (0.0, -180.5), (float("nan"), 0.0)):
                with pytest.raises(psycopg.errors.CheckViolation):
                    conn.execute(insert, (pid, lat, lon, ACTOR))
            with pytest.raises(psycopg.errors.CheckViolation):
                conn.execute("INSERT INTO sites VALUES (%s, 1, 1, %s, now(), '[]'::jsonb)", (pid, ACTOR))
            with pytest.raises(psycopg.errors.ForeignKeyViolation):
                conn.execute(insert, (str(uuid.uuid4()), 1.0, 1.0, ACTOR))
            conn.execute(insert, (pid, 90.0, -180.0, ACTOR))
            conn.execute("UPDATE sites SET latitude = -90, longitude = 180 WHERE project_id = %s", (pid,))  # no append-only trigger
            assert conn.execute("SELECT latitude, longitude FROM sites").fetchone() == (-90.0, 180.0)
            assert conn.execute("DELETE FROM sites WHERE project_id = %s", (pid,)).rowcount == 1
    finally:
        with psycopg.connect(make_conninfo(pg_url, dbname="postgres"), autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


def test_store_methods(store):
    svc = ProjectService(store, token_key=KEY)
    pid = create(svc).project_id
    row = SiteRow(pid, 44.2622, -72.5809, ACTOR, T0, {"snow": {"x": 1}, "elevation": {"y": 2}})
    with store.transaction() as tx:
        assert tx.get_site(pid) is None and tx.get_site_lookup(pid) is None and tx.delete_site(pid) is False
        tx.put_site(row)
    with store.transaction() as tx:
        assert tx.get_site(pid) == row and tx.get_site_lookup(pid) == row.lookup
        tx.put_site(dataclasses.replace(row, latitude=-1.5, lookup={"snow": None}))
    with store.transaction() as tx:
        assert (tx.get_site(pid).latitude, tx.get_site_lookup(pid)) == (-1.5, {"snow": None})
    # A rollback drops a write, in both stores.
    with pytest.raises(RuntimeError), store.transaction() as tx:
        assert tx.delete_site(pid) is True
        raise RuntimeError("roll back")
    with store.transaction() as tx:
        assert tx.get_site(pid) is not None and tx.delete_site(pid) is True
    with store.transaction() as tx:
        assert tx.get_site(pid) is None and tx.delete_site(pid) is False


# --- 2–4, 15. the routes (AC4-01, AC4-06; D050) ---------------------------------------------------------------


def expected_test_site(at: str) -> dict[str, Any]:
    """§6.2, exactly, for the test site with the stand-ins."""
    return {
        "latitude": 44.2622, "longitude": -72.5809, "set_at": at,
        "snow": {"status": "found", "reason": None, "standard": "ASCE/SEI 7-22", "risk_category": 2,
                 "ground_snow_load_kpa": 2.3940129490167923, "reported": {"value": "50", "unit": "psf"}, "source": STANDIN, "retrieved_at": at},
        "elevation": {"status": "found", "reason": None, "elevation_m": 150.0, "reported": {"value": "150", "unit": "m"}, "source": STANDIN, "retrieved_at": at},
    }


def test_set_read_replace(store):
    api = make_api(store, site_lookup=standin_lookup())
    pid = api.create()
    assert api.get(site_path(pid)).json() == {"site": None}
    response = api.put(site_path(pid), TEST_POINT)
    assert response.status_code == 200
    at = "2026-11-19T12:00:00.000000Z"
    assert response.json() == {"site": expected_test_site(at), "looked_up": ["snow", "elevation"]}
    assert api.get(site_path(pid)).json() == {"site": expected_test_site(at)}
    # Replace with another point: the default row; stored as sent, no rounding.
    response = api.put(site_path(pid), {"latitude": 10.123456789012345, "longitude": -20})
    site = response.json()["site"]
    assert (site["latitude"], site["longitude"]) == (10.123456789012345, -20.0)
    assert site["snow"]["reported"] == {"value": "40", "unit": "psf"} and site["elevation"]["elevation_m"] == 100.0
    assert api.get(site_path(pid)).json() == {"site": site}


def model_state(api, pid: str) -> Any:
    """Everything a site change must leave alone; `structural_checks`, which reads the site, is test_analysis.py's."""
    svc = api.service
    revisions = svc.list_revisions(pid)
    with svc.store.transaction() as tx:
        rows = [tx.get_artifacts(r["revision_id"], kind) for r in revisions
                for kind in ("plan2d", "mesh3d", "timber_schedule", "assembly_schedule", "preliminary_estimate")]
    manifest = svc.artifacts.manifest(pid)
    manifest["artifacts"] = [e for e in manifest["artifacts"] if e["artifact_type"] != "structural_checks"]
    return (svc.get_project(pid), revisions, [o.operation_id for o in svc.list_operations(pid)], manifest,
            [[(r.input_fingerprint, r.generated_at) for r in group] for group in rows])


def checks_status(api, pid: str) -> str:
    return next(e["status"] for e in api.service.artifacts.manifest(pid)["artifacts"] if e["artifact_type"] == "structural_checks")


def test_setting_replacing_and_deleting_create_no_revision(store):
    """AC4-06: no revision, operation, artifact row, or head change; every fingerprint unchanged."""
    api = make_api(store, site_lookup=standin_lookup())
    pid = api.create()
    for kind in ("plan2d", "timber_schedule", "preliminary_estimate"):
        api.get(f"/api/v1/projects/{pid}/artifacts/{kind}")
    before = model_state(api, pid)
    assert checks_status(api, pid) == "CURRENT"
    api.put(site_path(pid), TEST_POINT)
    assert model_state(api, pid) == before and checks_status(api, pid) == "STALE"  # only the checks read the site (ANL-001 §12)
    api.put(site_path(pid), {"latitude": 1, "longitude": 2})
    assert model_state(api, pid) == before
    assert api.delete(site_path(pid)).status_code == 204
    assert model_state(api, pid) == before
    assert checks_status(api, pid) == "CURRENT"  # back to the no-site inputs, whose row is still stored


def test_delete(store):
    api = make_api(store, site_lookup=standin_lookup())
    pid = api.create()
    assert api.delete(site_path(pid)).status_code == 204  # no site: harmless
    api.put(site_path(pid), TEST_POINT)
    assert api.service.site_inputs(pid) is not None
    assert api.delete(site_path(pid)).status_code == 204
    assert api.delete(site_path(pid)).status_code == 204
    assert api.get(site_path(pid)).json() == {"site": None}
    assert api.service.site_inputs(pid) is None
    if isinstance(store, MemoryStore):
        assert pid not in store.sites
    else:
        with psycopg.connect(store.conninfo) as conn:
            assert conn.execute("SELECT count(*) FROM sites WHERE project_id = %s", (pid,)).fetchone() == (0,)


def test_another_owner_gets_404_and_changes_nothing(store):
    api = make_api(store, site_lookup=standin_lookup())
    pid = api.create()
    api.put(site_path(pid), TEST_POINT)
    stored = api.get(site_path(pid)).json()
    for method, body in (("PUT", {"latitude": 1, "longitude": 1}), ("GET", None), ("DELETE", None)):
        response = api.call(method, site_path(pid), token="tok-b", json_body=body)
        assert response.status_code == 404 and response.json()["error"]["code"] == "NOT_FOUND"
    for unknown in (str(uuid.uuid4()), "not-a-uuid"):
        assert api.put(site_path(unknown), TEST_POINT).status_code == 404
        assert api.get(site_path(unknown)).status_code == 404
        assert api.delete(site_path(unknown)).status_code == 404
    assert api.get(site_path(pid)).json() == stored
    for method in ("PUT", "GET", "DELETE"):
        assert api.call(method, site_path(pid), token=None, json_body=TEST_POINT if method == "PUT" else None).status_code == 401
    assert api.get("/api/v1/site-lookup", token=None).status_code == 401


# --- 5. the body (§6.1, §6.4) ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "details"),
    [
        ({"latitude": 1}, [("longitude", "MISSING_FIELD", None)]),
        ({}, [("latitude", "MISSING_FIELD", None), ("longitude", "MISSING_FIELD", None)]),
        ({"latitude": 1, "longitude": 2, "elevation": 3}, [("elevation", "UNKNOWN_FIELD", None)]),
        ({"latitude": "44.2", "longitude": 2}, [("latitude", "WRONG_TYPE", "44.2")]),
        ({"latitude": True, "longitude": None}, [("latitude", "WRONG_TYPE", True), ("longitude", "WRONG_TYPE", None)]),
        ([44.2, -72.5], [("", "WRONG_TYPE", None)]),
        ({"latitude": 90.000001, "longitude": 0}, [("latitude", "OUT_OF_RANGE", 90.000001)]),
        ({"latitude": -91, "longitude": 0}, [("latitude", "OUT_OF_RANGE", -91)]),
        ({"latitude": 0, "longitude": 180.5}, [("longitude", "OUT_OF_RANGE", 180.5)]),
        ({"latitude": 0, "longitude": -181}, [("longitude", "OUT_OF_RANGE", -181)]),
    ],
)
def test_body_errors(body, details):
    api = make_api(MemoryStore(), site_lookup=standin_lookup())
    pid = api.create()
    response = api.put(site_path(pid), body)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_FAILED"
    assert [(d["path"], d["code"], d.get("value")) for d in error["details"]] == details
    assert api.get(site_path(pid)).json() == {"site": None}


@pytest.mark.parametrize("raw", [b'{"latitude": NaN, "longitude": 0}', b'{"latitude": Infinity, "longitude": 0}',
                                 b'{"latitude": 1e400, "longitude": 0}', b'{"latitude": 1, "latitude": 2, "longitude": 0}'])
def test_strict_parser_refuses_non_finite_and_duplicates(raw):
    api = make_api(MemoryStore(), site_lookup=standin_lookup())
    pid = api.create()
    response = api.call("PUT", site_path(pid), raw=raw)
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_FAILED"
    assert api.call("PUT", site_path(pid), raw=b"{}", content_type="text/plain").status_code == 415


@pytest.mark.parametrize(("lat", "lon"), [(90, 180), (-90, -180), (90.0, -180.0), (0, 0)])
def test_bounds_are_accepted(lat, lon):
    point, error = parse_site_body({"latitude": lat, "longitude": lon})
    assert error is None and (point.latitude, point.longitude) == (lat, lon)


# --- 6. statuses (§7.3, §7.5) ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("point", "snow", "elevation"),
    [
        ((44.2622, -72.5809), ("found", None, "50"), ("found", None, "150")),
        ((44.5438, -72.8143), ("unsupported", "case_study", None), ("found", None, "1000")),
        ((61.2176, -149.8953), ("unsupported", "alaska_local_values", None), ("found", None, "30")),
        ((40.0, -30.0), ("not_available", "no_value", None), ("not_available", "unrecognized_reply", None)),
        ((0.0, 0.0), ("not_available", "service_failed", None), ("not_available", "service_failed", None)),
        ((-0.0, 0.0), ("not_available", "service_failed", None), ("not_available", "service_failed", None)),
        ((44.2622, -72.58090001), ("found", None, "40"), ("found", None, "100")),
    ],
)
def test_standin_rows(point, snow, elevation):
    inputs = standin_lookup().lookup(SitePoint(*point), None, actor_id=ACTOR, retrieved_at="t").inputs
    for result, (status, reason, reported) in ((inputs.snow, snow), (inputs.elevation, elevation)):
        assert (result.status, result.reason, result.reported.value if result.reported else None) == (status, reason, reported)
        assert result.source == ProviderIdentity("standin", "standin-1", True)
    if snow[0] == "found":
        assert inputs.snow.ground_snow_load_kpa == psf_to_kpa(snow[2])


def test_none_providers_are_not_configured_and_make_no_call():
    lookup = SiteLookup(NoSnowProvider(), NoElevationProvider(), SlidingWindowLimiter(1))
    for _ in range(3):  # nothing counts against a limit of one
        outcome = lookup.lookup(TEST_SITE, None, actor_id=ACTOR, retrieved_at="t")
        assert outcome.called is False
    for result in (outcome.inputs.snow, outcome.inputs.elevation):
        assert (result.status, result.reason, result.source.provider, result.reported) == ("not_available", "not_configured", "none", None)


def test_a_provider_that_raises_is_service_failed(caplog):
    class Broken:
        identity = ProviderIdentity("fake", "fake-1", False)

        def ground_snow_load(self, point, *, deadline):
            raise RuntimeError(f"secret {point.latitude}")

        def elevation(self, point, *, deadline):
            return "not a result"

    caplog.set_level(logging.DEBUG)
    inputs = SiteLookup(Broken(), Broken(), SlidingWindowLimiter()).lookup(SitePoint(43.5, -71.5), None, actor_id=ACTOR, retrieved_at="t").inputs
    assert (inputs.snow.status, inputs.snow.reason) == ("not_available", "service_failed")
    assert (inputs.elevation.status, inputs.elevation.reason) == ("not_available", "service_failed")
    assert "43.5" not in caplog.text and "secret" not in caplog.text
    assert "RuntimeError" in caplog.text and "TypeError" in caplog.text


# --- 7. the ASCE adapter (§7.2; D144) --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("items", "expected"),
    [
        (("found-string",), ("found", None, "50")),
        (("found-number",), ("found", None, "50")),
        (("found-decimal",), ("found", None, "40.8318")),
        (("case-study-value",), ("unsupported", "case_study", None)),
        (("case-study-note",), ("unsupported", "case_study", None)),
        (("alaska-case-study",), ("unsupported", "case_study", None)),
        (("alaska-see-details",), ("unsupported", "alaska_local_values", None)),
        (("zero",), ("not_available", "no_value", None)),
        (("missing",), ("not_available", "no_value", None)),
        (("null",), ("not_available", "no_value", None)),
        (("empty",), ("not_available", "no_value", None)),
        (("negative",), ("not_available", "no_value", None)),
        (("no-snow-features",), ("not_available", "no_value", None)),
        (("not-a-number",), ("not_available", "unrecognized_reply", None)),
        (("results-not-a-list",), ("not_available", "unrecognized_reply", None)),
        (("no-snow-object",), ("not_available", "unrecognized_reply", None)),
        (("not-json",), ("not_available", "unrecognized_reply", None)),
        (("bad-request-400",), ("not_available", "service_failed", None)),
        (("token-required-401",), ("not_available", "service_failed", None)),
        (("rate-limited-429",), ("not_available", "limit_at_service", None)),
        (("server-error-500",), ("not_available", "service_failed", None)),
        (("bad-gateway-502", "found-string"), ("found", None, "50")),  # one retry
        (("bad-gateway-502", "bad-gateway-502", "found-string"), ("not_available", "service_failed", None)),  # only one
        (("unavailable-503-html",), ("not_available", "service_failed", None)),
        ((httpx2.ConnectError("refused"), "found-string"), ("found", None, "50")),
        ((httpx2.ConnectError("refused"),), ("not_available", "service_failed", None)),
        ((httpx2.ReadTimeout("slow"), "found-string"), ("not_available", "service_failed", None)),  # a timeout is not retried
    ],
)
def test_asce_adapter(items, expected):
    provider, replay = asce(*items)
    result = provider.ground_snow_load(TEST_SITE, deadline=far())
    assert (result.status, result.reason, result.reported.value if result.reported else None) == expected
    assert result.source == ProviderIdentity("asce-hazard-tool", "asce-7-22-rc2-1", False)
    assert (result.standard, result.risk_category) == ("ASCE/SEI 7-22", 2)
    if expected[0] == "found":
        assert result.ground_snow_load_kpa == psf_to_kpa(expected[2]) and result.reported.unit == "psf"
    retried = items[0] in ("bad-gateway-502", "unavailable-503-html") or isinstance(items[0], httpx2.ConnectError)
    assert len(replay.requests) == (2 if retried else 1)
    request = replay.requests[0]
    assert (request.method, f"{request.url.scheme}://{request.url.host}{request.url.path}") == ("GET", "https://api-hazard.asce.org/v1/snow")
    assert dict(request.url.params) == {"lat": "44.2622", "lon": "-72.5809", "standardsVersion": "7-22", "riskLevel": "2", "token": TOKEN}


def test_asce_fixtures_say_they_are_from_the_documentation():
    files = sorted((FIXTURES / "asce").glob("*.json"))
    assert len(files) >= 20
    for path in files:
        source = json.loads(path.read_text(encoding="utf-8"))["source"]
        assert source.startswith("Written from ASCE's documentation, not recorded"), path.name


def test_asce_adapter_respects_the_deadline():
    clock = FakeClock(100.0)
    replay = Replay("asce", "bad-gateway-502")
    provider = AsceSnowProvider(token=TOKEN, transport=replay.transport(), clock=clock)
    assert provider.ground_snow_load(TEST_SITE, deadline=100.5).reason == "service_failed"
    assert len(replay.requests) == 1  # under a second left: no retry
    assert provider.ground_snow_load(TEST_SITE, deadline=99.0).reason == "service_failed"
    assert len(replay.requests) == 1  # past the deadline: no request


# --- 8. the USGS adapter (§7.4) --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("items", "expected"),
    [
        (("state-house-meters",), ("found", None, "163.481887817", 163.481887817)),
        (("state-house-feet",), ("found", None, "536.3579168255263", 536.3579168255263)),  # a number: read as its text
        (("mount-mansfield-meters",), ("found", None, "1337.618408203", 1337.618408203)),
        (("anchorage-meters",), ("found", None, "33.340000153", 33.340000153)),
        (("zero-meters",), ("found", None, "0.000000000", 0.0)),
        (("open-atlantic-plain-text",), ("not_available", "unrecognized_reply", None, None)),
        (("missing-parameter-400",), ("not_available", "service_failed", None, None)),
        ((httpx2.ReadTimeout("slow"),), ("not_available", "service_failed", None, None)),
        ((httpx2.ConnectError("refused"), "state-house-meters"), ("found", None, "163.481887817", 163.481887817)),
    ],
)
def test_usgs_adapter(items, expected):
    provider, replay = usgs(*items)
    result = provider.elevation(TEST_SITE, deadline=far())
    assert (result.status, result.reason, result.reported.value if result.reported else None, result.elevation_m) == expected
    assert result.source == ProviderIdentity("usgs-epqs", "usgs-epqs-1", False)
    request = replay.requests[0]
    assert f"{request.url.scheme}://{request.url.host}{request.url.path}" == "https://epqs.nationalmap.gov/v1/json"
    assert dict(request.url.params) == {"x": "-72.5809", "y": "44.2622", "wkid": "4326", "units": "Meters", "includeDate": "false"}


def test_usgs_fixtures_say_where_they_come_from():
    for path in sorted((FIXTURES / "usgs").glob("*.json")):
        assert json.loads(path.read_text(encoding="utf-8"))["source"].startswith("Recorded from the USGS Elevation Point Query Service"), path.name


# --- 9. conversion (§7.2) ----------------------------------------------------------------------------------------


def test_conversion():
    assert psf_to_kpa("50") == 2.3940129490167923 == TEST_SITE_SNOW_KPA
    assert SnowResult.found("50", ProviderIdentity("x", "y", True)).reported.value == "50"
    assert SnowResult.found("50.0", ProviderIdentity("x", "y", True)).reported.value == "50.0"  # the text is kept as sent
    from fractions import Fraction

    for text in ("1", "40.8318", "12.4404", "0.001", "300"):
        exact = Fraction(text) * Fraction("4.4482216152605") / Fraction("0.09290304") / 1000
        assert psf_to_kpa(text) == float(exact)


# --- 10. repeats (D143) ------------------------------------------------------------------------------------------

P1, P2 = SitePoint(44.0, -72.0), SitePoint(45.0, -73.0)
STORED = [("found", None), ("unsupported", "case_study"), ("not_available", "service_failed"), ("not_available", "not_configured"),
          ("not_available", "limit_at_service"), ("not_available", "no_value"), ("not_available", "unrecognized_reply")]


@pytest.mark.parametrize(("status", "reason"), STORED)
@pytest.mark.parametrize("same_point", [True, False])
def test_repeats(status, reason, same_point):
    snow, elevation = Counting("snow"), Counting("elevation")
    lookup = SiteLookup(snow, elevation, SlidingWindowLimiter())
    snow.set(status, reason)
    if status != "unsupported" and reason != "limit_at_service":
        elevation.set(status, reason)
    first = lookup.lookup(P1, None, actor_id=ACTOR, retrieved_at="t1")
    snow.set("found"), elevation.set("found")
    again = lookup.lookup(P1 if same_point else P2, (P1, first.inputs), actor_id=ACTOR, retrieved_at="t2")
    looked_up = not same_point or status == "not_available"
    assert len(snow.calls) == (2 if looked_up else 1)
    assert again.inputs.snow == (dataclasses.replace(SnowResult.found("40", snow.identity), retrieved_at="t2") if looked_up else first.inputs.snow)
    assert "snow" in again.looked_up if looked_up else "snow" not in again.looked_up


def test_repeats_through_the_service(store):
    snow, elevation = Counting("snow"), Counting("elevation", "not_available", "service_failed")
    api = make_api(store, site_lookup=SiteLookup(snow, elevation, SlidingWindowLimiter(2)))
    pid = api.create()
    assert api.put(site_path(pid), TEST_POINT).json()["looked_up"] == ["snow", "elevation"]
    elevation.set("found")
    api.clock.now = T0.replace(hour=13)
    body = api.put(site_path(pid), TEST_POINT).json()
    assert body["looked_up"] == ["elevation"] and body["site"]["elevation"]["status"] == "found"
    assert body["site"]["snow"]["retrieved_at"] == "2026-11-19T12:00:00.000000Z" and body["site"]["set_at"] == "2026-11-19T13:00:00.000000Z"
    # Both found: reused, no call, nothing counted (the limit of two is used up).
    body = api.put(site_path(pid), TEST_POINT).json()
    assert body["looked_up"] == [] and (len(snow.calls), len(elevation.calls)) == (1, 2)


# --- 11. the limit (D145) ----------------------------------------------------------------------------------------


def test_the_11th_lookup_in_an_hour_is_limited(store):
    clock = FakeClock()
    api = make_api(store, site_lookup=standin_lookup(10, clock))
    pid = api.create()
    for k in range(10):
        clock.now += 60
        assert api.put(site_path(pid), {"latitude": k, "longitude": k}).status_code == 200
    before = api.get(site_path(pid)).json()
    clock.now += 60
    response = api.put(site_path(pid), {"latitude": 50, "longitude": 50})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "SITE_LOOKUP_LIMITED" and response.json()["error"]["details"] == []
    assert response.headers["Retry-After"] == str(3600 - 600)
    assert api.get(site_path(pid)).json() == before  # nothing stored
    # A set whose results are all reused does not count, even at the limit.
    assert api.put(site_path(pid), {"latitude": 9, "longitude": 9}).json()["looked_up"] == []
    # Another actor is counted separately.
    other = api.create(token="tok-b")
    assert api.put(site_path(other), TEST_POINT, token="tok-b").status_code == 200
    # The window slides: the first lookup leaves it an hour after it was made.
    clock.now = 1000 + 60 + 3600
    assert api.put(site_path(pid), {"latitude": 50, "longitude": 50}).status_code == 200
    assert api.put(site_path(pid), {"latitude": 51, "longitude": 50}).status_code == 429


def test_none_providers_do_not_count():
    api = make_api(MemoryStore(), site_lookup=SiteLookup(NoSnowProvider(), NoElevationProvider(), SlidingWindowLimiter(1)))
    pid = api.create()
    for k in range(3):
        body = api.put(site_path(pid), {"latitude": k, "longitude": 0}).json()
        assert body["site"]["snow"]["reason"] == "not_configured" and body["site"]["elevation"]["reason"] == "not_configured"


def test_limiter():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(2, clock=clock)
    limiter.acquire("a"), limiter.acquire("a"), limiter.acquire("b")
    with pytest.raises(LookupLimited) as limited:
        limiter.acquire("a")
    assert limited.value.retry_after_s == 3600
    with pytest.raises(ValueError):
        SlidingWindowLimiter(0)


# --- 12. SiteInputs and the fragment (§8) ------------------------------------------------------------------------


def field_names(kind: type) -> set[str]:
    names: set[str] = set()
    for item in dataclasses.fields(kind):
        names.add(item.name)
        for candidate in (SnowResult, ElevationResult, ProviderIdentity):
            if candidate.__name__ in str(item.type):
                names |= field_names(candidate)
    return names


def test_site_inputs_hold_no_coordinate(store):
    assert not {"latitude", "longitude", "lat", "lon", "point", "x", "y", "set_at"} & field_names(SiteInputs)
    svc = ProjectService(store, token_key=KEY, site=standin_lookup())
    pid = create(svc).project_id
    assert svc.site_inputs(pid) is None and fingerprint_fragment(None) == {"site": None}
    svc.set_site(pid, {"latitude": 43.123457, "longitude": -71.987654}, actor_id=ACTOR, now=T0)
    inputs = svc.site_inputs(pid)
    text = canonical_json(inputs.to_lookup()).decode() + canonical_json(inputs.fingerprint_fragment()).decode()
    assert "43.123457" not in text and "71.987654" not in text and "set_at" not in text


def test_fragment():
    lookup = standin_lookup(1000)
    a = lookup.lookup(SitePoint(1, 1), None, actor_id=ACTOR, retrieved_at="t1").inputs
    b = lookup.lookup(SitePoint(2, 2), None, actor_id=ACTOR, retrieved_at="t2").inputs
    assert a != b and a.fingerprint_fragment() == b.fingerprint_fragment()  # another point, same results; retrieved_at ignored
    assert "retrieved_at" not in canonical_json(a.fingerprint_fragment()).decode()
    fragment = a.fingerprint_fragment()
    assert set(fragment["site"]["snow"]) == {"status", "reason", "standard", "risk_category", "ground_snow_load_kpa", "reported", "source"}
    assert set(fragment["site"]["elevation"]) == {"status", "reason", "elevation_m", "reported", "source"}
    changes = [
        dataclasses.replace(a, snow=SnowResult.found("41", a.snow.source)),
        dataclasses.replace(a, snow=SnowResult.missing("not_available", "no_value", a.snow.source)),
        dataclasses.replace(a, snow=SnowResult.missing("not_available", "service_failed", a.snow.source)),
        dataclasses.replace(a, snow=SnowResult.found("40", ProviderIdentity("asce-hazard-tool", "asce-7-22-rc2-1", False))),
        dataclasses.replace(a, snow=SnowResult.found("40.0", a.snow.source)),  # same load, other reported text
        dataclasses.replace(a, elevation=ElevationResult.found("101", a.elevation.source)),
        dataclasses.replace(a, elevation=ElevationResult.missing("no_value", a.elevation.source)),
        dataclasses.replace(a, elevation=ElevationResult.found("100", ProviderIdentity("standin", "standin-2", True))),
    ]
    fragments = [canonical_json(c.fingerprint_fragment()) for c in changes]
    assert len(set(fragments)) == len(fragments) and canonical_json(fragment) not in fragments
    assert SiteInputs.from_lookup(a.to_lookup()) == a


# --- 13, 14. nowhere else (AC4-01, AC4-11; D131, D146) ------------------------------------------------------------

LAT, LON = 43.123457, -71.987654
LAT2, LON2 = 43.765432, -71.234567
COORDINATES = ("43.123457", "71.987654", "43.765432", "71.234567")
VALUES = ("73.1234567", "864.2071")  # the looked-up snow load and elevation: recorded in structural_checks only (ANL-001 §13)
SENTINELS = (*COORDINATES, *VALUES)


class SentinelAsce(httpx2.MockTransport):
    """ASCE and USGS over fake transports: sentinel values at the first point, failures (quoting the URL) at the second."""

    def __init__(self) -> None:
        super().__init__(self.answer)

    @staticmethod
    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "api-hazard.asce.org":
            if request.url.params["lat"] == repr(LAT2):
                return httpx2.Response(401, json={"code": 401, "message": f"Token {TOKEN} not recognized for {request.url}"})
            body = {"requestInfo": {"url": str(request.url)}, "snow": {"snowResults": [{"key": "riskCategory2", "value": "73.1234567"}]}}
            return httpx2.Response(200, json=body)
        if request.url.params["y"] == repr(LAT2):
            raise httpx2.ConnectError(f"Could not reach {request.url}")
        return httpx2.Response(200, json={"location": {"x": LON, "y": LAT}, "value": "864.2071"})


def sentinel_lookup() -> SiteLookup:
    settings = SiteSettings(snow="asce", asce_token=TOKEN, elevation="usgs")
    return build_lookup(settings, limiter=NeverLimits(), transport=SentinelAsce())


def store_text(store, without_checks: bool = False) -> str:
    """Everything the store holds except the site table, as text; ``without_checks`` also leaves out structural_checks rows."""
    if isinstance(store, MemoryStore):
        parts = {name: value for name, value in vars(store).items() if name not in ("sites", "_lock")}
        if without_checks:
            parts["artifacts"] = {k: v for k, v in parts["artifacts"].items() if v.artifact_type != "structural_checks"}
        return repr(parts) + json.dumps({k: repr(v) for k, v in parts.items()})
    with psycopg.connect(store.conninfo) as conn:
        tables = [r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'sites'")]
        assert {"projects", "revisions", "operations", "artifacts", "proposals", "proposal_events", "price_books"} <= set(tables)
        where = lambda t: " WHERE artifact_type <> 'structural_checks'" if without_checks and t == "artifacts" else ""  # noqa: E731
        return "\n".join(str(conn.execute(f"SELECT coalesce(json_agg(t)::text, '') FROM {t} t{where(t)}").fetchone()[0]) for t in tables)


def log_text(caplog) -> str:
    formatter = logging.Formatter("%(name)s %(levelname)s %(message)s")
    return "\n".join(formatter.format(r) + repr(r.args) for r in caplog.records)


def test_coordinates_values_and_token_appear_nowhere_else(store, caplog):
    caplog.set_level(logging.DEBUG)
    api = make_api(store, ai_engine=ScriptedEngine(), ai_limiter=NeverLimits(), site_lookup=sentinel_lookup())
    bodies: list[tuple[str, bytes]] = []
    call = api.call

    def recording(method, path, **kw):
        response = call(method, path, **kw)
        bodies.append((path, response.content))
        return response

    api.call = recording
    pid = api.create()
    set_body = api.put(site_path(pid), {"latitude": LAT, "longitude": LON}).json()["site"]
    assert set_body["snow"]["reported"]["value"] == "73.1234567" and set_body["elevation"]["reported"]["value"] == "864.2071"
    api.commit(pid, api.routine(pid, 0.7))
    api.preview(pid, api.width(pid, 12.0))
    created = api.post(f"/api/v1/projects/{pid}/proposals", {"request_key": str(uuid.uuid4()), "request_text": "use 10x10 posts"})
    assert created.status_code == 201
    proposal_id = created.json()["proposal_id"]
    api.get(f"/api/v1/projects/{pid}/proposals/{proposal_id}/views?command_id={uuid.uuid4()}")
    api.preview_commit(pid, api.command(pid, "ApplyProposal", {"proposal_id": proposal_id}))
    for kind in ("plan2d", "mesh3d", "timber_schedule", "assembly_schedule", "preliminary_estimate", "structural_checks"):
        api.get(f"/api/v1/projects/{pid}/artifacts/{kind}")
    checks = api.get(f"/api/v1/projects/{pid}/artifacts/structural_checks").json()
    assert checks["payload"]["basis"]["site"]["snow"]["reported"]["value"] == "73.1234567"  # recorded where it was used (§13)
    api.get(f"/api/v1/projects/{pid}/artifacts")
    for path in ("", "/revisions", "/proposals", "/price-book"):
        api.get(f"/api/v1/projects/{pid}{path}")
    api.get(f"/api/v1/projects/{pid}/revisions/{api.head(pid)}")
    api.get("/api/v1/projects"), api.get("/api/v1/site-lookup"), api.get("/api/v1/ai")
    replaced = api.put(site_path(pid), {"latitude": LAT2, "longitude": LON2}).json()["site"]  # the services fail
    assert (replaced["snow"]["reason"], replaced["elevation"]["reason"]) == ("service_failed", "service_failed")
    api.put(site_path(pid), {"latitude": 91, "longitude": LON2})  # a 422 echoes the value to its sender only
    api.get(site_path(pid))
    api.delete(site_path(pid))
    api.commit(pid, api.routine(pid, 0.8))

    site_routes = {site_path(pid)}
    checks_route = f"/api/v1/projects/{pid}/artifacts/structural_checks"
    for path, content in bodies:
        text = content.decode()
        assert TOKEN not in text, path
        if path not in site_routes:
            assert not [s for s in (COORDINATES if path == checks_route else SENTINELS) if s in text], path
    held = store_text(api.service.store)
    assert not [s for s in (*COORDINATES, TOKEN) if s in held]
    assert "73.1234567" in held  # the structural_checks row
    assert not [s for s in VALUES if s in store_text(api.service.store, without_checks=True)]
    logged = log_text(caplog)
    assert not [s for s in (*SENTINELS, TOKEN) if s in logged]
    assert "Site set: project=" in logged and "ConnectError" in logged and "HTTP 401" in logged  # the lines exist, without content
    assert {r.name for r in caplog.records if r.levelno == logging.WARNING} >= {"homedesign.site"}
    for name in ("httpx2", "httpcore2", "httpx", "httpcore"):
        assert logging.getLogger(name).getEffectiveLevel() == logging.WARNING


def test_reprs_hide_coordinates_and_token():
    point = SitePoint(LAT, LON)
    settings = SiteSettings(snow="asce", asce_token=TOKEN, elevation="usgs")
    snow, elevation = build_providers(settings)
    row = SiteRow(str(uuid.uuid4()), LAT, LON, ACTOR, T0, {})
    text = " ".join(map(repr, (point, settings, snow, elevation, row))) + str(settings)
    assert "43.123457" not in text and "71.987654" not in text and TOKEN not in text


def test_the_ai_context_holds_no_site():
    """AC4-11, D146: neither the coordinates nor the derived values reach the context."""
    svc = ProjectService(MemoryStore(), token_key=KEY, site=sentinel_lookup())
    pid = create(svc).project_id
    svc.set_site(pid, {"latitude": LAT, "longitude": LON}, actor_id=ACTOR, now=T0)
    assert svc.site_inputs(pid).snow.reported.value == "73.1234567"
    text = canonical_json(build_context(head(svc, pid)).to_dict()).decode()
    kpa = repr(psf_to_kpa("73.1234567"))
    assert not [s for s in (*SENTINELS, kpa, "ASCE", "asce-hazard-tool", "usgs") if s in text]
    assert list(inspect.signature(build_context).parameters) == ["head"]


# --- 16. the status route (§6.5) -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("env", "snow", "elevation"),
    [
        ({}, (False, None, None, False), (False, None, None, False)),
        ({"HOMEDESIGN_SITE_SNOW": "standin", "HOMEDESIGN_SITE_ELEVATION": "standin"},
         (True, "standin", "Test stand-in", True), (True, "standin", "Test stand-in", True)),
        ({"HOMEDESIGN_SITE_SNOW": "asce", "HOMEDESIGN_SITE_ASCE_TOKEN": TOKEN, "HOMEDESIGN_SITE_ELEVATION": "usgs", "HOMEDESIGN_SITE_LOOKUPS_PER_HOUR": "3"},
         (True, "asce-hazard-tool", "ASCE Hazard Tool", False), (True, "usgs-epqs", "USGS Elevation Point Query Service", False)),
        ({"HOMEDESIGN_SITE_SNOW": "none", "HOMEDESIGN_SITE_ELEVATION": "usgs"},
         (False, None, None, False), (True, "usgs-epqs", "USGS Elevation Point Query Service", False)),
    ],
)
def test_status_route(env, snow, elevation):
    settings = SiteSettings.from_env(env)
    api = make_api(MemoryStore(), site_lookup=build_lookup(settings))
    response = api.get("/api/v1/site-lookup")
    assert response.status_code == 200
    keys = ("available", "provider", "provider_name", "test_values")
    assert response.json() == {
        "snow": dict(zip(keys, snow)) | {"standard": "ASCE/SEI 7-22", "risk_category": 2},
        "elevation": dict(zip(keys, elevation)),
        "lookups_per_hour": settings.lookups_per_hour,
    }
    assert TOKEN not in response.text


def test_the_app_reads_site_settings_from_the_environment(monkeypatch):
    monkeypatch.setenv("HOMEDESIGN_SITE_SNOW", "standin")
    monkeypatch.delenv("HOMEDESIGN_SITE_ELEVATION", raising=False)
    api = make_api(MemoryStore())
    assert api.get("/api/v1/site-lookup").json()["snow"]["provider"] == "standin"
    assert api.get("/api/v1/site-lookup").json()["elevation"]["available"] is False


# --- 17. start-up (§7.6) -----------------------------------------------------------------------------------------------


def test_settings_defaults():
    assert SiteSettings.from_env({}) == SiteSettings("none", None, "none", 10)
    snow, elevation = build_providers(SiteSettings.from_env({}))
    assert isinstance(snow, NoSnowProvider) and isinstance(elevation, NoElevationProvider)


@pytest.mark.parametrize(
    "env",
    [
        {"HOMEDESIGN_SITE_SNOW": "asce"},
        {"HOMEDESIGN_SITE_SNOW": "asce", "HOMEDESIGN_SITE_ASCE_TOKEN": ""},
        {"HOMEDESIGN_SITE_SNOW": "usgs"},
        {"HOMEDESIGN_SITE_ELEVATION": "asce"},
        {"HOMEDESIGN_SITE_LOOKUPS_PER_HOUR": "0"},
        {"HOMEDESIGN_SITE_LOOKUPS_PER_HOUR": "ten"},
    ],
)
def test_bad_configuration_refuses_to_start(env):
    with pytest.raises(SiteConfigError) as error:
        SiteSettings.from_env(env)
    assert TOKEN not in str(error.value)


def test_create_app_refuses_asce_without_a_token(monkeypatch):
    monkeypatch.setenv("HOMEDESIGN_SITE_SNOW", "asce")
    monkeypatch.delenv("HOMEDESIGN_SITE_ASCE_TOKEN", raising=False)
    with pytest.raises(SiteConfigError):
        make_api(MemoryStore())


# --- 18. the import boundary --------------------------------------------------------------------------------------

FORBIDDEN = ("homedesign.project", "homedesign.api", "homedesign.dependencies", "homedesign.ai")


def test_import_boundary():
    files = sorted(SITE_DIR.rglob("*.py"))
    assert {f.name for f in files} >= {"providers.py", "lookup.py", "standin.py", "settings.py", "limits.py", "inputs.py", "asce.py", "usgs.py"}
    bad = {str(f.relative_to(SITE_DIR)): m for f in files for m in imports_of(f)
           if m == "homedesign" or m in FORBIDDEN or m.startswith(tuple(p + "." for p in FORBIDDEN))}
    assert bad == {}


# --- 19. OpenAPI --------------------------------------------------------------------------------------------------


def test_openapi_documents_the_site_routes():
    from api_support import OPENAPI

    paths = OPENAPI["paths"]
    assert set(paths["/api/v1/projects/{project_id}/site"]) == {"put", "get", "delete"}
    assert "get" in paths["/api/v1/site-lookup"]
    assert set(paths["/api/v1/projects/{project_id}/site"]["put"]["responses"]) == {"200", "401", "404", "415", "422", "429", "default"}
    schemas = OPENAPI["components"]["schemas"]
    assert {"SetSiteRequest", "Site", "SiteResponse", "SetSiteResponse", "SiteLookupStatus"} <= set(schemas)
    assert schemas["SetSiteRequest"]["examples"] == [TEST_POINT]


def test_stores_agree_on_the_site(store):
    """Both stores keep exactly what was set (the contract tests run on each)."""
    svc = ProjectService(store, token_key=KEY, site=standin_lookup())
    pid = create(svc).project_id
    for lat, lon in itertools.product((-90, 0.1 + 0.2, 90), (-180, 180)):
        svc.set_site(pid, {"latitude": lat, "longitude": lon}, actor_id=ACTOR, now=T0)
        site = svc.get_site(pid)
        assert (site["latitude"], site["longitude"]) == (lat, lon)
