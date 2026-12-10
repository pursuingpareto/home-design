"""TEST-006 §5.4 and §10 item 6: ``Api.call`` validates each distinct response once, and nothing it checks gets weaker.

A response whose schema reference and exact bytes already passed is not validated again. These tests show the record
never hides a failure (a failing response fails on every call), that different bytes under the same schema are
validated, and that the request-ID checks run on every call, recorded or not. The client is a stub that returns the
given response, so each test controls the bytes exactly.
"""

from __future__ import annotations

import hashlib
import json
import uuid

import httpx
import jsonschema
import pytest

from api_support import UUID_RE, VALIDATED, Api, make_api
from homedesign.project import MemoryStore

PATH = "/api/v1/projects/p-test006"  # GET: 404 is documented as an ErrorEnvelope
REF = "#/components/schemas/ErrorEnvelope"


class StubClient:
    """Answers every request with the next queued response."""

    def __init__(self) -> None:
        self.responses: list[httpx.Response] = []

    def request(self, method, path, **kw) -> httpx.Response:
        return self.responses.pop(0)


@pytest.fixture
def api() -> tuple[Api, StubClient]:
    api = make_api(MemoryStore())
    api.client = StubClient()
    return api, api.client


def respond(client: StubClient, body: dict, request_id: str, status: int = 404) -> bytes:
    content = json.dumps(body).encode()
    client.responses.append(httpx.Response(status, content=content, headers={"x-request-id": request_id, "content-type": "application/json"}))
    return content


def recorded(content: bytes) -> bool:
    return (REF, hashlib.sha256(content).digest()) in VALIDATED


def error(request_id: str, **extra) -> dict:
    # A distinct message per test, so no other test's record can cover these bytes.
    return {"error": {"code": "NOT_FOUND", "message": f"not found {uuid.uuid4()}", "details": [], "request_id": request_id} | extra}


def test_a_failing_response_fails_on_every_call(api):
    api, client = api
    rid = str(uuid.uuid4())
    broken = error(rid)
    del broken["error"]["details"]  # required by ErrorBody
    for _ in range(3):
        content = respond(client, broken, rid)
        with pytest.raises(jsonschema.ValidationError):
            api.get(PATH)
    assert not recorded(content)


def test_different_bytes_under_the_same_schema_are_validated(api):
    api, client = api
    rid = str(uuid.uuid4())
    good = error(rid)
    content = respond(client, good, rid)
    assert api.get(PATH).status_code == 404
    assert recorded(content)
    respond(client, error(rid, unexpected=True), rid)  # the same schema, other bytes, not allowed by it
    with pytest.raises(jsonschema.ValidationError):
        api.get(PATH)


def test_the_request_id_checks_run_on_every_call(api):
    api, client = api
    rid = str(uuid.uuid4())
    body = error(rid)
    respond(client, body, rid)
    api.get(PATH)  # recorded
    # The same bytes again, so validation is skipped, but under another request ID: the body's request_id must match.
    other = str(uuid.uuid4())
    respond(client, body, other)
    with pytest.raises(AssertionError):
        api.get(PATH)
    # The same bytes again with a request ID that is not a UUID v4.
    respond(client, body, "not-a-uuid")
    assert not UUID_RE.match("not-a-uuid")
    with pytest.raises(AssertionError):
        api.get(PATH)
    # And the recorded case itself still passes.
    respond(client, body, rid)
    assert api.get(PATH).status_code == 404
