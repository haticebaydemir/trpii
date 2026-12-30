"""LiteLLM proxy guardrail: personal data never reaches the LLM provider.

    # config.yaml
    guardrails:
      - guardrail_name: trpii
        litellm_params:
          guardrail: trpii.integrations.litellm.TrpiiGuardrail
          mode: [pre_call, post_call]
          default_on: true
          model_path: models/berturk-v4   # a folder or a Hugging Face name

The request is masked before it is sent and the answer is restored on its way back, also when it
is streamed. The original values stay in this process and are forgotten when the request ends.
LiteLLM logs an answer after the guardrails changed it, so the guardrail also runs in
"logging_only" mode and gives the masked answer back to the loggers.
"""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict
from collections.abc import AsyncGenerator, Callable, Iterable, Iterator
from copy import deepcopy
from typing import Any
from uuid import uuid4

from litellm.integrations.custom_guardrail import CustomGuardrail

from trpii.integrations.messages import in_json, look_ahead, mask_content, mask_messages
from trpii.pipeline import build_detector
from trpii.protect import Session, StreamRestorer
from trpii.protect.links import Links
from trpii.protect.store import SessionStore
from trpii.types import check_labels, check_list

_log = logging.getLogger(__name__)
_ID = "litellm_call_id"
# LiteLLM takes the call id from the client ("x-litellm-call-id"), so two requests can have the same
# one. Sessions therefore get an id of their own, in LiteLLM's metadata.
_SESSION = "trpii_session"
_MAX_LOGS = 10_000

# Where a text is in an answer: (choice, field, tool call).
Place = tuple[int, str, int]


class TrpiiGuardrail(CustomGuardrail):
    def __init__(
        self,
        model_path: str | None = None,
        labels: Iterable[str] | None = None,
        allow: Iterable[str] = (),
        terms: Iterable[str] = (),
        speech: bool = False,
        instructions: bool = True,
        links: Iterable[str] = (),
        restore_tools: bool | Iterable[str] = True,
        **kwargs: Any,
    ) -> None:
        """
        links: sites whose links may hold original values (see protect/links.py).
        restore_tools: the tools that get original values in their arguments: all (True), none
            (False), or a list of names. The others get placeholders.
        """
        for name, given in (("labels", labels), ("allow", allow), ("terms", terms)):
            check_list(name, given)
        if model_path is None:
            _log.warning("trpii: no model_path, so names and addresses are NOT masked")
        self._tools = restore_tools if isinstance(restore_tools, bool) else frozenset(restore_tools)
        detector = build_detector(model_path, speech=speech)
        labels = None if labels is None else list(labels)
        check_labels(labels or ())
        allow, terms, links = list(allow), list(terms), list(links)
        Links(links)  # a mistake must show at the start, not at the first request
        self._instructions = instructions
        self._store = SessionStore(
            lambda: Session(
                detector=detector, labels=labels, allow=allow, terms=terms, links=links
            ),
            max_idle=600,
        )
        # Masked answers waiting to be logged. They hold placeholders only.
        self._masked: OrderedDict[str, dict[Place, str]] = OrderedDict()
        mode = kwargs.get("event_hook")
        if isinstance(mode, str):
            mode = [mode]
        if isinstance(mode, list) and "logging_only" not in mode:
            kwargs["event_hook"] = [*mode, "logging_only"]
        super().__init__(**kwargs)

    def _take(self, data: dict[str, Any]) -> Session | None:
        """The session of this request; it is needed only once."""
        key = _session_of(data)
        session = self._store.get(key)
        self._store.forget(key)
        return session

    def _may_see(self, tool: Any) -> bool:
        return self._tools if isinstance(self._tools, bool) else tool in self._tools

    def _keep_for_log(self, key: str, texts: dict[Place, str]) -> None:
        self._masked[key] = texts
        while len(self._masked) > _MAX_LOGS:
            self._masked.popitem(last=False)

    # LiteLLM passes the same ``data`` to every hook of one request. The session itself must not
    # go into it, because LiteLLM may log it.

    async def async_pre_call_hook(
        self, user_api_key_dict: Any, cache: Any, data: dict[str, Any], call_type: str
    ) -> dict[str, Any]:
        data.setdefault(_ID, str(uuid4()))
        key, session = self._store.create()
        _remember_session(data, key)
        try:
            # In a thread: the model would block all other requests.
            await asyncio.to_thread(self._mask, session, data)
        except BaseException:
            self._store.forget(key)
            raise  # never send a request that could not be masked
        return data

    def _mask(self, session: Session, data: dict[str, Any]) -> None:
        if isinstance(data.get("messages"), list):
            data["messages"] = mask_messages(
                session, data["messages"], instructions=self._instructions
            )
        # text completions, embeddings, the Responses API, the Anthropic format
        for field in ("prompt", "input", "instructions", "system"):
            if field in data:
                if isinstance(data[field], list):
                    look_ahead(session, data[field])
                data[field] = mask_content(session, data[field])

    async def async_post_call_success_hook(
        self, data: dict[str, Any], user_api_key_dict: Any, response: Any
    ) -> Any:
        session = self._take(data)
        if session is None:
            return response
        response = deepcopy(response)
        masked: dict[Place, str] = {}
        for place, owner, name in _texts(response, "message"):
            text = masked[place] = getattr(owner, name)
            if place[1] == "arguments" and not self._may_see(_get(owner, "name")):
                continue
            escape = in_json if place[1] == "arguments" else None
            setattr(owner, name, session.restore(text, escape=escape))
        self._keep_for_log(str(data.get(_ID)), masked)
        return response

    async def async_post_call_streaming_iterator_hook(
        self, user_api_key_dict: Any, response: Any, request_data: dict[str, Any]
    ) -> AsyncGenerator[Any, None]:
        session = self._take(request_data)
        if session is None:
            async for chunk in response:
                yield chunk
            return
        restorer = _ChunkRestorer(session, self._may_see)
        last = None
        async for chunk in response:
            last = restorer.restore(chunk)
            yield last
        if last is not None and (rest := restorer.rest(last)) is not None:
            yield rest
        self._keep_for_log(str(request_data.get(_ID)), restorer.masked)

    async def async_post_call_failure_hook(
        self, request_data: dict[str, Any], *args: Any, **kwargs: Any
    ) -> None:
        self._store.forget(_session_of(request_data))

    async def async_logging_hook(
        self, kwargs: dict[str, Any], result: Any, call_type: str
    ) -> tuple[dict[str, Any], Any]:
        return self.logging_hook(kwargs, result, call_type)

    def logging_hook(
        self, kwargs: dict[str, Any], result: Any, call_type: str
    ) -> tuple[dict[str, Any], Any]:
        masked = self._masked.get(str(kwargs.get(_ID)))
        if masked is None:
            return kwargs, result

        def hide(response: Any) -> Any:
            response = deepcopy(response)
            for place, owner, name in _texts(response, "message"):
                _set(owner, name, masked.get(place, "[trpii]"))
            return response

        kwargs = dict(kwargs)
        for name in _LOGGED_ANSWERS:
            if kwargs.get(name) is not None:
                kwargs[name] = hide(kwargs[name])
        standard = kwargs.get("standard_logging_object")
        if isinstance(standard, dict) and standard.get("response") is not None:
            kwargs["standard_logging_object"] = {**standard, "response": hide(standard["response"])}
        return kwargs, hide(result)


def _metadata(data: dict[str, Any]) -> str:
    """LiteLLM's own metadata. Where it is "litellm_metadata", "metadata" is sent to the LLM."""
    return "litellm_metadata" if isinstance(data.get("litellm_metadata"), dict) else "metadata"


def _remember_session(data: dict[str, Any], key: str) -> None:
    name = _metadata(data)
    data[name] = {**(data.get(name) or {}), _SESSION: key}


def _session_of(data: dict[str, Any]) -> str:
    return str((data.get(_metadata(data)) or {}).get(_SESSION))


_LOGGED_ANSWERS = ("complete_streaming_response", "async_complete_streaming_response")


def _get(owner: Any, name: str) -> Any:
    """LiteLLM's answers are objects, in its log records plain dictionaries."""
    return owner.get(name) if isinstance(owner, dict) else getattr(owner, name, None)


def _set(owner: Any, name: str, value: str) -> None:
    if isinstance(owner, dict):
        owner[name] = value
    else:
        setattr(owner, name, value)


def _texts(answer: Any, part: str) -> Iterator[tuple[Place, Any, str]]:
    """Every text in an answer (part="message") or in a chunk of one (part="delta")."""
    for choice in _get(answer, "choices") or []:
        i = _get(choice, "index") or 0
        body = _get(choice, part)
        for owner, name in ((body, "content"), (body, "reasoning_content"), (choice, "text")):
            if isinstance(_get(owner, name), str):
                yield (i, name, 0), owner, name
        old_call = _get(body, "function_call")  # the older form of a tool call
        if isinstance(_get(old_call, "arguments"), str):
            yield (i, "arguments", -1), old_call, "arguments"
        for n, call in enumerate(_get(body, "tool_calls") or []):
            function = _get(call, "function")
            if isinstance(_get(function, "arguments"), str):
                yield (i, "arguments", _get(call, "index") or n), function, "arguments"


class _ChunkRestorer:
    """Restores the chunks of one streamed answer; each choice and tool call has its own text."""

    def __init__(self, session: Session, may_see: Callable[[Any], bool] = lambda _: True) -> None:
        self.masked: dict[Place, str] = {}
        self._may_see = may_see
        self._tool: dict[Place, Any] = {}  # only the first chunk of a tool call holds its name
        self._session = session
        self._streams: dict[Place, StreamRestorer] = {}

    def _stream(self, place: Place) -> StreamRestorer:
        if place not in self._streams:
            escape = in_json if place[1] == "arguments" else None
            self._streams[place] = self._session.stream(escape=escape)
        return self._streams[place]

    def restore(self, chunk: Any) -> Any:
        chunk = deepcopy(chunk)
        for place, owner, name in _texts(chunk, "delta"):
            text = getattr(owner, name)
            self.masked[place] = self.masked.get(place, "") + text
            if place[1] == "arguments":
                self._tool[place] = self._tool.get(place) or _get(owner, "name")
                if not self._may_see(self._tool[place]):
                    continue
            setattr(owner, name, self._stream(place).feed(text))
        for choice in getattr(chunk, "choices", None) or []:
            delta = getattr(choice, "delta", None)
            if delta is not None and getattr(choice, "finish_reason", None):
                # Text held back must come before the end of the answer.
                rest = self._stream((getattr(choice, "index", 0) or 0, "content", 0)).flush()
                if rest:
                    delta.content = (delta.content or "") + rest
        return chunk

    def rest(self, last: Any) -> Any | None:
        """A final chunk with text still held back, when the answer stopped without an ending."""
        choices = getattr(last, "choices", None) or []
        if not choices or getattr(choices[0], "delta", None) is None:
            return None
        text = self._stream((getattr(choices[0], "index", 0) or 0, "content", 0)).flush()
        if not text:
            return None
        last = deepcopy(last)
        last.choices[0].delta.content = text
        return last
