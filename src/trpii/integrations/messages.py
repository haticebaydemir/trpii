"""Mask and restore chat messages in the OpenAI format."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

from trpii.protect import Session

Message = dict[str, Any]
_TEXT_FIELDS = {"text", "content", "output"}


def in_json(value: str) -> str:
    """A value as it must be written inside a JSON string."""
    return json.dumps(value, ensure_ascii=False)[1:-1]


def mask_content(session: Session, content: Any) -> Any:
    """Mask a text, or the texts inside message parts and messages. Images are left as they are."""
    if isinstance(content, str):
        return session.mask(content)
    if isinstance(content, list):
        return [mask_content(session, part) for part in content]
    if isinstance(content, Mapping):
        new = dict(content)
        for name in _TEXT_FIELDS & new.keys():
            new[name] = mask_content(session, new[name])
        if isinstance(new.get("arguments"), str):
            new["arguments"] = _mask_json(session, new["arguments"])
        return new
    return content


def mask_messages(
    session: Session, messages: Iterable[Mapping[str, Any]], *, instructions: bool = True
) -> list[Message]:
    """Copies of the messages without personal data; the originals are not changed.

    instructions: put a system message in front that explains the placeholders to the LLM.
    It is added only when something was masked.
    """
    out: list[Message] = []
    for message in messages:
        new = dict(message)
        new["content"] = mask_content(session, message.get("content"))
        if message.get("tool_calls"):
            new["tool_calls"] = [_mask_call(session, call) for call in message["tool_calls"]]
        out.append(new)
    if instructions and session.vault:
        out.insert(0, {"role": "system", "content": session.instructions()})
    return out


def _mask_call(session: Session, call: Mapping[str, Any]) -> dict[str, Any]:
    function = dict(call.get("function") or {})
    if isinstance(function.get("arguments"), str):
        function["arguments"] = _mask_json(session, function["arguments"])
    return {**call, "function": function}


def _mask_json(session: Session, arguments: str) -> str:
    """Mask the strings inside a JSON text, so that escapes such as \\u015f are understood."""

    def walk(value: Any) -> Any:
        if isinstance(value, str):
            return session.mask(value)
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, dict):
            return {k: walk(v) for k, v in value.items()}
        return value

    try:
        return json.dumps(walk(json.loads(arguments)), ensure_ascii=False)
    except ValueError:
        return session.mask(arguments)
