from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.client import HTTPConnection
from pathlib import Path

import pytest

from trpii.cli import main
from trpii.pipeline import build_detector
from trpii.server.demo import Demo, make_server

TEXT = "Akbank için: ali.kaya@example.com"


@pytest.fixture(autouse=True)
def no_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TRPII_MODEL", raising=False)


def test_mask_text(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["mask", TEXT]) == 0
    assert capsys.readouterr().out == "[KURUM_1] için: [EPOSTA_1]\n"


def test_mask_file_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    f = tmp_path / "a.txt"
    f.write_text(TEXT, encoding="utf-8")
    assert main(["mask", "-f", str(f), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["vault"]["[KURUM_1]"] == "Akbank"


def test_missing_model_is_an_error() -> None:
    with pytest.raises(SystemExit):
        main(["mask", "x", "--model", "yok/boyle/klasor"])


@pytest.fixture
def port() -> Iterator[int]:
    server = make_server(Demo(build_detector(), has_model=False), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield int(server.server_address[1])
    server.shutdown()
    server.server_close()


def request(
    port: int, method: str, path: str, body: object = None, **headers: str
) -> tuple[int, str]:
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Content-Type": "application/json"} | headers
    conn.request(method, path, None if body is None else json.dumps(body), headers)
    r = conn.getresponse()
    return r.status, r.read().decode()


def test_demo_round_trip(port: int) -> None:
    status, page = request(port, "GET", "/")
    assert status == 200 and "trpii" in page
    status, raw = request(port, "POST", "/api/mask", {"text": TEXT})
    got = json.loads(raw)
    assert status == 200 and got["masked"] == "[KURUM_1] için: [EPOSTA_1]"
    assert "".join(p["text"] for p in got["parts"]) == TEXT
    status, raw = request(port, "POST", "/api/restore", {"id": got["id"], "text": "[KURUM_1]"})
    assert json.loads(raw) == {"restored": "Akbank"}


def test_demo_refuses_bad_requests(port: int) -> None:
    assert request(port, "POST", "/api/restore", {"id": "yok", "text": "x"})[0] == 400
    assert request(port, "POST", "/api/mask", {"text": "x"}, Host="evil.example")[0] == 403
    assert request(port, "POST", "/api/mask", {}, **{"Content-Type": "text/plain"})[0] == 403
    assert request(port, "GET", "/etc/passwd")[0] == 404


def test_unreadable_model_gives_a_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(model: str, **kw: object) -> None:
        raise OSError("bulunamadı")

    monkeypatch.setattr("trpii.cli.Session", fail)
    with pytest.raises(SystemExit):
        main(["mask", "x", "--model", "kimse/yok"])
    assert "bulunamadı" in capsys.readouterr().err


def test_mask_with_own_term(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["mask", "proje atlas'ı erteledik", "--term", "Proje Atlas"]) == 0
    assert capsys.readouterr().out == "[OZEL_1]'ı erteledik\n"
