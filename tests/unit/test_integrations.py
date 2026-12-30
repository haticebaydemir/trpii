from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import pytest

from trpii import Session, Span
from trpii.integrations.messages import mask_content, mask_messages

VALUES = {"Ayşe Kaya": "KISI", 'Koç "A" Ltd': "KURUM"}


def detect(text: str) -> list[Span]:
    return [
        Span(i, i + len(v), label, 1.0, "test")
        for v, label in VALUES.items()
        if (i := text.find(v)) >= 0
    ]


def test_messages_are_masked_and_originals_kept() -> None:
    session = Session(detector=detect)
    image = {"type": "image_url", "image_url": {"url": "data:..."}}
    arguments = json.dumps({"ad": "Ayşe Kaya", "adet": 2})  # written with \u escapes
    call = {"function": {"arguments": arguments}}
    messages = [
        {"role": "user", "content": [{"type": "text", "text": "Ben Ayşe Kaya"}, image]},
        {"role": "assistant", "content": None, "tool_calls": [call]},
        {"role": "tool", "content": "Ayşe Kaya bulundu"},
    ]  # fmt: skip
    before = json.dumps(messages)
    system, user, assistant, tool = mask_messages(session, messages)
    assert json.dumps(messages) == before
    assert system == {"role": "system", "content": Session.instructions("Ben [KISI_1]")}
    assert user["content"] == [{"type": "text", "text": "Ben [KISI_1]"}, image]
    assert json.loads(assistant["tool_calls"][0]["function"]["arguments"]) == {
        "ad": "[KISI_1]",
        "adet": 2,
    }
    assert tool["content"] == "[KISI_1] bulundu"


def test_no_instructions_when_nothing_was_masked() -> None:
    messages = [{"role": "user", "content": "merhaba"}]
    assert mask_messages(Session(detector=detect), messages) == messages


def test_nested_input_of_other_apis() -> None:
    part = {"type": "input_text", "text": "Ben Ayşe Kaya"}
    call = {"type": "function_call", "arguments": '{"ad": "Ayşe Kaya"}'}
    nested = [{"role": "user", "content": [part]}, call, {"output": "Ayşe Kaya"}, 3]
    masked = mask_content(Session(detector=detect), nested)
    assert "Ayşe" not in json.dumps(masked, ensure_ascii=False)
    assert masked[0]["content"][0] == {"type": "input_text", "text": "Ben [KISI_1]"}


def test_no_field_is_forgotten() -> None:
    name = "Ayşe Kaya"
    signed = {"type": "thinking", "thinking": name, "signature": "abc"}
    messages = [
        {"role": "user", "name": name, "content": "merhaba"},
        {"role": "assistant", "content": "tamam", "reasoning_content": name},
        {"role": "assistant", "content": [signed], "thinking_blocks": [signed]},
        {"role": "assistant", "content": None, "function_call": {"name": "f", "arguments": name}},
        {
            "role": "assistant",
            "content": [{"type": "tool_use", "id": "t1", "name": "crm", "input": {"a": [name]}}],
        },
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "t1", "content": name},
                {"type": "document", "title": name, "source": {"type": "text", "data": name}},
            ],
        },
        {"role": "assistant", "content": "x", "a_field_of_tomorrow": {"note": name}},
    ]
    masked = mask_messages(Session(detector=detect), messages, instructions=False)
    assert name not in json.dumps(masked, ensure_ascii=False)
    assert masked[0]["name"] == "KISI_1"  # no brackets: APIs refuse them in a name


def test_technical_fields_stay() -> None:
    name = "Ayşe Kaya"
    image = {"type": "image", "source": {"type": "base64", "data": name}}
    tool = {"role": "tool", "name": name, "tool_call_id": name, "content": [image]}
    assert mask_messages(Session(detector=detect), [tool]) == [tool]


# ------------------------------------------------------------------- LiteLLM


@pytest.fixture
def guardrail(monkeypatch: pytest.MonkeyPatch) -> Any:
    pytest.importorskip("litellm")
    from trpii.integrations import litellm as module

    monkeypatch.setattr(module, "build_detector", lambda path, speech: detect)
    return module.TrpiiGuardrail(guardrail_name="trpii")


def request_data() -> dict[str, Any]:
    text = 'Ben Ayşe Kaya, Koç "A" Ltd için yazıyorum'
    return {"messages": [{"role": "user", "content": text}]}


def test_guardrail_answer(guardrail: Any) -> None:
    from litellm.types.utils import ModelResponse

    async def run() -> tuple[dict[str, Any], Any, Any]:
        data = await guardrail.async_pre_call_hook(None, None, request_data(), "completion")
        call = {
            "id": "1",
            "type": "function",
            "function": {"name": "ara", "arguments": '{"firma": "[KURUM_1]"}'},
        }
        message = {"role": "assistant", "content": "Merhaba [KISI_1_AD]", "tool_calls": [call]}
        response = ModelResponse(choices=[{"index": 0, "message": message}])
        return data, response, await guardrail.async_post_call_success_hook(data, None, response)

    data, logged, answer = asyncio.run(run())
    assert data["messages"][1]["content"] == "Ben [KISI_1], [KURUM_1] için yazıyorum"
    assert "Kaya" not in json.dumps(data, ensure_ascii=False)
    message = answer.choices[0].message
    assert message.content == "Merhaba Ayşe"
    assert json.loads(message.tool_calls[0].function.arguments) == {"firma": 'Koç "A" Ltd'}
    assert logged.choices[0].message.content == "Merhaba [KISI_1_AD]"
    # LiteLLM logs the restored answer; the logging hook must give back the masked one.
    record = data | {"standard_logging_object": {"response": answer.model_dump()}}
    record, seen = asyncio.run(guardrail.async_logging_hook(record, answer, "completion"))
    assert "Ayşe" not in json.dumps(record, ensure_ascii=False)
    assert seen.choices[0].message.content == "Merhaba [KISI_1_AD]"
    assert seen.choices[0].message.tool_calls[0].function.arguments == '{"firma": "[KURUM_1]"}'
    assert message.content == "Merhaba Ayşe"
    assert len(guardrail._store) == 0


def test_two_requests_with_the_same_call_id(guardrail: Any) -> None:
    """LiteLLM takes the call id from the client, so it says nothing about whose request it is."""
    from litellm.types.utils import ModelResponse

    def request(text: str) -> dict[str, Any]:
        metadata = {"trpii_session": "sent by the client"}
        return {
            "litellm_call_id": "same",
            "metadata": metadata,
            "messages": [{"role": "user", "content": text}],
        }

    async def run() -> list[str]:
        first = await guardrail.async_pre_call_hook(None, None, request("Ben Ayşe Kaya"), "")
        second = await guardrail.async_pre_call_hook(None, None, request('Koç "A" Ltd'), "")
        out = []
        for data in (first, second, request("")):
            message = {"role": "assistant", "content": "[KISI_1] [KURUM_1]"}
            response = ModelResponse(choices=[{"index": 0, "message": message}])
            answer = await guardrail.async_post_call_success_hook(data, None, response)
            out.append(answer.choices[0].message.content)
        return out

    assert asyncio.run(run()) == [
        "Ayşe Kaya [KURUM_1]",
        '[KISI_1] Koç "A" Ltd',
        "[KISI_1] [KURUM_1]",
    ]


def test_guardrail_refuses_unknown_labels() -> None:
    pytest.importorskip("litellm")
    from trpii.integrations.litellm import TrpiiGuardrail

    with pytest.raises(ValueError, match="PHONE"):
        TrpiiGuardrail(labels=["PHONE"])
    with pytest.raises(TypeError):
        TrpiiGuardrail(terms="Atlas")


def test_guardrail_always_watches_the_logs() -> None:
    pytest.importorskip("litellm")
    from trpii.integrations.litellm import TrpiiGuardrail

    guardrail: Any = TrpiiGuardrail(event_hook=["pre_call", "post_call"])
    assert guardrail.event_hook == ["pre_call", "post_call", "logging_only"]


@pytest.mark.parametrize("ending", ["stop", None])
def test_guardrail_stream(guardrail: Any, ending: str | None) -> None:
    from litellm.types.utils import ModelResponseStream

    async def chunks() -> AsyncIterator[Any]:
        parts = ["Merhaba [KI", "SI", "_1", "], nasıl", "sınız? [", "a"]
        for part in parts:
            yield ModelResponseStream(choices=[{"index": 0, "delta": {"content": part}}])
        yield ModelResponseStream(choices=[{"index": 0, "delta": {}, "finish_reason": ending}])

    async def run() -> list[Any]:
        data = await guardrail.async_pre_call_hook(None, None, request_data(), "completion")
        hook = guardrail.async_post_call_streaming_iterator_hook(None, chunks(), data)
        return [c async for c in hook]

    got = asyncio.run(run())
    text = "".join(c.choices[0].delta.content or "" for c in got)
    assert text == "Merhaba Ayşe Kaya, nasılsınız? [a"
    [masked] = guardrail._masked.values()
    assert masked == {(0, "content", 0): "Merhaba [KISI_1], nasılsınız? [a"}
    if ending:
        assert got[-1].choices[0].finish_reason == "stop"


def test_guardrail_failure(guardrail: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    async def failed_call() -> None:
        data = await guardrail.async_pre_call_hook(None, None, request_data(), "completion")
        assert len(guardrail._store) == 1
        await guardrail.async_post_call_failure_hook(data, ValueError("x"), None)

    asyncio.run(failed_call())
    assert len(guardrail._store) == 0

    def broken(self: Session, text: str) -> str:
        raise RuntimeError("model")

    # A request that could not be masked must not be sent.
    monkeypatch.setattr(Session, "mask", broken)
    with pytest.raises(RuntimeError):
        asyncio.run(guardrail.async_pre_call_hook(None, None, request_data(), "completion"))
    assert len(guardrail._store) == 0


def test_guardrail_old_function_call(guardrail: Any) -> None:
    from litellm.types.utils import ModelResponse

    async def run() -> Any:
        data = await guardrail.async_pre_call_hook(None, None, request_data(), "completion")
        call = {"name": "ara", "arguments": '{"firma": "[KURUM_1]"}'}
        message = {"role": "assistant", "content": None, "function_call": call}
        response = ModelResponse(choices=[{"index": 0, "message": message}])
        return await guardrail.async_post_call_success_hook(data, None, response)

    answer = asyncio.run(run())
    arguments = answer.choices[0].message.function_call.arguments
    assert json.loads(arguments) == {"firma": 'Koç "A" Ltd'}


@pytest.mark.parametrize(("allowed", "seen"), [(True, True), (False, False), (["ara"], True)])
@pytest.mark.parametrize("stream", [False, True])
def test_guardrail_tools(
    monkeypatch: pytest.MonkeyPatch, allowed: Any, seen: bool, stream: bool
) -> None:
    pytest.importorskip("litellm")
    from litellm.types.utils import ModelResponse, ModelResponseStream

    from trpii.integrations import litellm as module

    monkeypatch.setattr(module, "build_detector", lambda path, speech: detect)
    guard: Any = module.TrpiiGuardrail(guardrail_name="trpii", restore_tools=allowed)

    def call(index: int, name: str | None, arguments: str) -> dict[str, Any]:
        function = {"name": name, "arguments": arguments}
        return {"index": index, "id": str(index), "type": "function", "function": function}

    async def chunks() -> AsyncIterator[Any]:
        for calls in (
            [call(0, "ara", '{"q": "[KISI'), call(1, "web", '{"q": "[KI')],
            [call(0, None, '_1]"}'), call(1, None, 'SI_1]"}')],
        ):
            yield ModelResponseStream(choices=[{"index": 0, "delta": {"tool_calls": calls}}])

    async def run() -> list[str]:
        data = await guard.async_pre_call_hook(None, None, request_data(), "completion")
        if stream:
            out = ["", ""]
            hook = guard.async_post_call_streaming_iterator_hook(None, chunks(), data)
            async for chunk in hook:
                for c in chunk.choices[0].delta.tool_calls or []:
                    out[c.index] += c.function.arguments
            return out
        calls = [call(i, n, '{"q": "[KISI_1]"}') for i, n in enumerate(("ara", "web"))]
        message = {"role": "assistant", "content": None, "tool_calls": calls}
        response = ModelResponse(choices=[{"index": 0, "message": message}])
        response = await guard.async_post_call_success_hook(data, None, response)
        return [c.function.arguments for c in response.choices[0].message.tool_calls]

    full, hidden = '{"q": "Ayşe Kaya"}', '{"q": "[KISI_1]"}'
    assert asyncio.run(run()) == [full if seen else hidden, full if allowed is True else hidden]
