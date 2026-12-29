"""A local demo page. Standard library only; listens on this computer only.

The page never contacts an LLM: the visitor copies the masked text, or edits the sample
answer, to see what is restored.
"""

from __future__ import annotations

import json
import webbrowser
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

from trpii.pipeline import Detector, build_detector
from trpii.protect import Session

PAGE = Path(__file__).with_name("demo.html")
MAX_BODY = 200_000
MAX_SESSIONS = 50


class Demo:
    """The demo's logic, without HTTP."""

    def __init__(self, detector: Detector, has_model: bool) -> None:
        self._detector = detector
        self._has_model = has_model
        self._sessions: OrderedDict[str, Session] = OrderedDict()
        self._lock = Lock()

    def mask(self, text: str) -> dict[str, Any]:
        with self._lock:
            session = Session(detector=self._detector)
            masked, spans = session.mask_with_spans(text)
            sid = uuid4().hex
            self._sessions[sid] = session
            while len(self._sessions) > MAX_SESSIONS:
                self._sessions.popitem(last=False)
        token_of = {value: token for token, value in session.vault.items()}
        parts: list[dict[str, str]] = []
        pos = 0
        for s in spans:
            value = text[s.start : s.end]
            parts += [
                {"text": text[pos : s.start]},
                {"text": value, "label": s.label, "token": token_of[value], "source": s.source},
            ]
            pos = s.end
        parts.append({"text": text[pos:]})
        return {"id": sid, "masked": masked, "parts": parts, "model": self._has_model}

    def restore(self, sid: str, text: str) -> dict[str, Any]:
        with self._lock:
            session = self._sessions.get(sid)
        if session is None:
            raise KeyError(sid)
        return {"restored": session.restore(text)}


def make_server(demo: Demo, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            """Stay quiet: no request logging."""

        def _send(self, status: int, body: bytes, kind: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _local(self) -> bool:
            # Other web pages must not reach the demo through the visitor's browser.
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            return host in {"127.0.0.1", "localhost"}

        def do_GET(self) -> None:
            if self._local() and self.path == "/":
                self._send(200, PAGE.read_bytes(), "text/html")
            else:
                self._send(404, b"{}")

        def do_POST(self) -> None:
            # Read the body before any answer: on Windows, closing a connection with unread data
            # resets it, and the browser never sees the answer.
            size = self.headers.get("Content-Length") or ""
            length = int(size) if size.isdigit() else 0
            body = self.rfile.read(length) if length <= MAX_BODY else b""
            is_json = (self.headers.get("Content-Type") or "").startswith("application/json")
            if not (self._local() and is_json):
                self._send(403, b"{}")
                return
            try:
                data = json.loads(body)
                if self.path == "/api/mask":
                    result = demo.mask(str(data["text"]))
                elif self.path == "/api/restore":
                    result = demo.restore(str(data["id"]), str(data["text"]))
                else:
                    self._send(404, b"{}")
                    return
            except (ValueError, KeyError, TypeError):
                self._send(400, b"{}")
                return
            self._send(200, json.dumps(result, ensure_ascii=False).encode())

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(
    model_path: str | None, port: int = 8000, *, speech: bool = False, open_browser: bool = True
) -> None:
    server = make_server(
        Demo(build_detector(model_path, speech=speech), model_path is not None), port
    )
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"trpii demo: {url}  (kapatmak için Ctrl+C)", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
