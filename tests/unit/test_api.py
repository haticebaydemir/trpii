from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from trpii.cli import main
from trpii.protect import Session
from trpii.protect.store import SessionStore
from trpii.server.api import MAX_CHARS, create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_conversation(client: TestClient) -> None:
    first = client.post("/v1/mask", json={"text": "mail: ali.kaya@example.com"}).json()
    assert first["masked"] == "mail: [EPOSTA_1]"
    assert first["entities"] == [{"label": "EPOSTA", "start": 6, "end": 26}]
    sid = first["session_id"]
    second = client.post(
        "/v1/mask", json={"text": "ali.kaya@example.com ve b@example.com", "session_id": sid}
    ).json()
    assert second["masked"] == "[EPOSTA_1] ve [EPOSTA_2]"
    got = client.post("/v1/restore", json={"text": "Yazdım: [EPOSTA_1]", "session_id": sid}).json()
    assert got == {"text": "Yazdım: ali.kaya@example.com"}
    audit = client.post("/v1/audit", json={"text": "c@example.com", "session_id": sid}).json()
    assert not audit["clean"] and audit["new"][0]["label"] == "EPOSTA"
    assert client.post("/v1/forget", json={"session_id": sid}).json() == {"forgotten": True}
    assert client.post("/v1/restore", json={"text": "x", "session_id": sid}).status_code == 404


def test_sessions_do_not_mix(client: TestClient) -> None:
    a = client.post("/v1/mask", json={"text": "a@example.com"}).json()
    b = client.post("/v1/mask", json={"text": "b@example.com"}).json()
    assert a["session_id"] != b["session_id"]
    got = client.post("/v1/restore", json={"text": "[EPOSTA_1]", "session_id": b["session_id"]})
    assert got.json() == {"text": "b@example.com"}


def test_errors_do_not_repeat_the_input(client: TestClient) -> None:
    for body in ({"text": ["gizli@example.com"]}, {"text": "gizli" * MAX_CHARS}):
        r = client.post("/v1/mask", json=body)
        assert r.status_code == 422
        assert "gizli" not in r.text


def test_api_key() -> None:
    client = TestClient(create_app(api_key="anahtar"))
    assert client.get("/health").status_code == 200
    for headers in ({}, {"Authorization": "Bearer yanlış".encode()}, {"Authorization": "anahtar"}):
        assert client.post("/v1/mask", json={"text": "x"}, headers=headers).status_code == 401
    ok = client.post("/v1/mask", json={"text": "x"}, headers={"Authorization": "Bearer anahtar"})
    assert ok.status_code == 200
    assert ok.headers["cache-control"] == "no-store"


def test_public_address_needs_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TRPII_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        main(["serve", "--host", "0.0.0.0"])


def test_store_forgets_idle_and_oldest() -> None:
    now = [0.0]
    store = SessionStore(Session, max_idle=10, max_sessions=2, clock=lambda: now[0])
    a, session = store.create()
    now[0] = 8
    assert store.get(a) is session  # using it keeps it alive
    now[0] = 16
    assert store.get(a) is session
    b, _ = store.create()
    store.create("c")
    assert store.get(a) is None  # more than two: the least recently used goes
    assert store.get(b) is not None
    now[0] = 30
    assert len(store) == 0
    assert not store.forget(b)
