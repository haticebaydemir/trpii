"""Mask and restore chat messages in the OpenAI format."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from typing import Any

from trpii.protect import Session
from trpii.protect.writer import writer_of

Message = dict[str, Any]
# Fields that hold names of things, ids, links or files, never what a person wrote. Every other
# text in a message is masked, so that a field nobody thought of cannot leak. Links and files are
# not looked into (docs/integrations.md).
_NOT_TEXT = frozenset(
    {
        "type", "role", "id", "index", "tool_call_id", "tool_use_id", "call_id", "item_id",
        "status", "format", "detail", "media_type", "mime_type", "cache_control", "signature",
        "encrypted_content", "url", "image_url", "input_audio", "file", "file_id", "file_url",
        "file_data", "container_id",
    }
)  # fmt: skip
_JSON_TEXT = "arguments"  # JSON written as a text
_NAMES = ("function", "tool", "tool_use", "function_call", "server_tool_use", "mcp_call")


def in_json(value: str) -> str:
    """A value as it must be written inside a JSON string."""
    return json.dumps(value, ensure_ascii=False)[1:-1]


def mask_content(session: Session, content: Any) -> Any:
    """Mask a text, or every text inside message parts and messages. Images are left as they are."""
    if isinstance(content, str):
        return session.mask(content)
    if isinstance(content, list):
        return [mask_content(session, part) for part in content]
    if isinstance(content, Mapping):
        return {name: _mask_field(session, content, name) for name in content}
    return content


def _mask_field(session: Session, owner: Mapping[str, Any], name: str) -> Any:
    value = owner[name]
    if name == "source" and isinstance(value, Mapping):  # an Anthropic document
        plain = value.get("type") == "text" and isinstance(value.get("data"), str)
        if plain:
            return {**value, "data": session.mask(value["data"])}
        return value if "data" in value else mask_content(session, value)
    if name in _NOT_TEXT:
        return value
    if name == _JSON_TEXT and isinstance(value, str):
        return _mask_json(session, value)
    if name == "input" and not isinstance(value, str):  # the values given to a tool, any shape
        return _mask_values(session, value)
    if name == "name" and isinstance(value, str):
        # The name of a tool must stay; the name of a person must not, and APIs allow no brackets.
        if owner.get("type") in _NAMES or owner.get("role") in _NAMES or _is_call(owner):
            return value
        masked = session.mask(value)
        return value if masked == value else re.sub(r"[^A-Za-z0-9_-]+", "", masked)
    return mask_content(session, value)


def _is_call(owner: Mapping[str, Any]) -> bool:
    return _JSON_TEXT in owner or "parameters" in owner


def mask_messages(
    session: Session, messages: Iterable[Mapping[str, Any]], *, instructions: bool = True
) -> list[Message]:
    """Copies of the messages without personal data; the originals are not changed.

    instructions: put a system message in front that explains the placeholders to the LLM.
    It is added only when something was masked.
    """
    messages = list(messages)
    look_ahead(session, messages)
    out: list[Message] = []
    for message in messages:
        out.append({"content": None, **mask_content(session, message)})
    if instructions and session.vault:
        out.insert(0, {"role": "system", "content": session.instructions(_introduction(out))})
    return out


def _introduction(masked: list[Message]) -> str:
    """The last text of the user that says who wrote it, or ""."""
    for message in reversed(masked):
        content = message["content"] if message.get("role") == "user" else None
        for part in content if isinstance(content, list) else [content]:
            text = part.get("text") if isinstance(part, Mapping) else part
            if isinstance(text, str) and writer_of(text):
                return text
    return ""


def look_ahead(session: Session, messages: Iterable[Any]) -> None:
    """Show the session what was said in all messages, for numbers split over them."""
    texts: list[str] = []
    for message in messages:
        content = message.get("content") if isinstance(message, Mapping) else message
        for part in content if isinstance(content, list) else [content]:
            text = part.get("text") if isinstance(part, Mapping) else part
            if isinstance(text, str):
                texts.append(text)
    session.look_ahead(texts)


def _mask_values(session: Session, value: Any) -> Any:
    """Mask every text in JSON-like data. The names of its fields are kept."""
    if isinstance(value, str):
        return session.mask(value)
    if isinstance(value, list):
        return [_mask_values(session, v) for v in value]
    if isinstance(value, Mapping):
        return {k: _mask_values(session, v) for k, v in value.items()}
    return value


def _mask_json(session: Session, arguments: str) -> str:
    """Mask the strings inside a JSON text, so that escapes such as \\u015f are understood."""
    try:
        return json.dumps(_mask_values(session, json.loads(arguments)), ensure_ascii=False)
    except ValueError:
        return session.mask(arguments)
