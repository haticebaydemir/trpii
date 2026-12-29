"""HTTP service: mask, restore and audit from any language.

    trpii serve --model models/berturk-v4

    POST /v1/mask     {"text": "..."}                       -> {"session_id", "masked", "entities"}
    POST /v1/restore  {"session_id": "...", "text": "..."}  -> {"text"}
    POST /v1/audit    {"session_id": "...", "text": "..."}  -> {"clean", "leaked", "new"}
    POST /v1/forget   {"session_id": "..."}                 -> {"forgotten"}
    GET  /health

Send ``session_id`` again with the next message of the same conversation. Values stay in memory
and are forgotten after 30 idle minutes. Requests are not logged, and no answer except
/v1/restore contains an original value.
"""

from __future__ import annotations

import hmac
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from trpii import __version__
from trpii.pipeline import Detector, build_detector
from trpii.protect import Session
from trpii.protect.store import SessionStore
from trpii.types import Span

MAX_CHARS = 100_000
Text = Annotated[str, Field(max_length=MAX_CHARS)]
SessionId = Annotated[str, Field(min_length=1, max_length=100)]


class MaskRequest(BaseModel):
    text: Text
    session_id: SessionId | None = None


class SessionText(BaseModel):
    session_id: SessionId
    text: Text


class SessionOnly(BaseModel):
    session_id: SessionId


class Entity(BaseModel):
    label: str
    start: int
    end: int


class MaskResponse(BaseModel):
    session_id: str
    masked: str
    entities: list[Entity]


class RestoreResponse(BaseModel):
    text: str


class AuditResponse(BaseModel):
    clean: bool
    leaked: list[Entity]
    new: list[Entity]


class ForgetResponse(BaseModel):
    forgotten: bool


def _entities(spans: tuple[Span, ...] | list[Span]) -> list[Entity]:
    return [Entity(label=s.label, start=s.start, end=s.end) for s in spans]


def create_app(
    model_path: str | None = None,
    *,
    speech: bool = False,
    api_key: str | None = None,
    detector: Detector | None = None,
    store: SessionStore | None = None,
) -> FastAPI:
    """The web application. With ``api_key``, requests need "Authorization: Bearer <key>"."""
    detect = detector or build_detector(model_path, speech=speech)
    sessions = store or SessionStore(lambda: Session(detector=detect))

    def authorize(authorization: Annotated[str | None, Header()] = None) -> None:
        expected = f"Bearer {api_key}".encode()
        if api_key and not hmac.compare_digest((authorization or "").encode(), expected):
            raise HTTPException(401, "missing or wrong API key")

    def find(session_id: str) -> Session:
        session = sessions.get(session_id)
        if session is None:
            raise HTTPException(404, "unknown or expired session")
        return session

    app = FastAPI(title="trpii", version=__version__, docs_url="/docs", redoc_url=None)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, error: RequestValidationError) -> JSONResponse:
        # FastAPI's own answer repeats the input, which may hold personal data.
        problems = [{"loc": e["loc"], "msg": e["msg"]} for e in error.errors()]
        return JSONResponse({"detail": problems}, status_code=422)

    @app.middleware("http")
    async def no_store(request: Request, call_next: Callable[[Request], Awaitable[Any]]) -> Any:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "version": __version__, "model": model_path is not None}

    # Plain functions: FastAPI runs them in threads, so the model does not block the server.
    guard = [Depends(authorize)]

    @app.post("/v1/mask", dependencies=guard)
    def mask(body: MaskRequest) -> MaskResponse:
        if body.session_id is None:
            session_id, session = sessions.create()
        else:
            session_id, session = body.session_id, find(body.session_id)
        masked, spans = session.mask_with_spans(body.text)
        return MaskResponse(session_id=session_id, masked=masked, entities=_entities(spans))

    @app.post("/v1/restore", dependencies=guard)
    def restore(body: SessionText) -> RestoreResponse:
        return RestoreResponse(text=find(body.session_id).restore(body.text))

    @app.post("/v1/audit", dependencies=guard)
    def audit(body: SessionText) -> AuditResponse:
        report = find(body.session_id).audit(body.text)
        return AuditResponse(
            clean=report.clean, leaked=_entities(report.leaked), new=_entities(report.new)
        )

    @app.post("/v1/forget", dependencies=guard)
    def forget(body: SessionOnly) -> ForgetResponse:
        return ForgetResponse(forgotten=sessions.forget(body.session_id))

    return app


def serve(
    model_path: str | None, host: str, port: int, *, speech: bool, api_key: str | None
) -> None:
    import uvicorn

    app = create_app(model_path, speech=speech, api_key=api_key)
    uvicorn.run(app, host=host, port=port, access_log=False)
