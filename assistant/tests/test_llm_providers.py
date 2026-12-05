"""T-17 acceptance: provider layer (factory, both adapters, errors, logs, import boundary).
No network: SDK client methods are stubbed, SDK response objects are built locally."""

import json
import logging
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import openai
import pytest
from mcp_client.fake import FakeMfsClient
from openai.types.chat import ChatCompletion
from openai.types.chat.chat_completion_message_function_tool_call import (
    ChatCompletionMessageFunctionToolCall,
    Function,
)
from pydantic import ValidationError

from ai.errors import ChatError
from ai.llm import LLMResponse, Message, ToolCall, ToolResult, ToolSpec, Usage, get_ai_client
from ai.llm.anthropic_provider import (
    AnthropicClient,
    from_anthropic_response,
    to_anthropic_request,
)
from ai.llm.fake import FakeLLMClient
from ai.llm.openrouter_provider import (
    OllamaClient,
    OpenAICompatibleClient,
    OpenRouterClient,
    XAIClient,
    from_openai_response,
    to_openai_request,
    tool_calls_from_text,
)
from ai.service import ChatEngine
from config import AISettings
from logger import JsonFormatter

ROOT = Path(__file__).resolve().parents[1]
LOG = logging.getLogger("test.llm")
CUSTOMER = "c-nadia"
KEYED = ["anthropic", "openrouter", "xai"]  # a missing key is a 502 before any SDK call
PROVIDERS = [*KEYED, "ollama", "openai_compatible"]
COMPAT_URL = "http://compat.test/v1"


def settings(provider: str, key: str = "k-test", **extra: Any) -> AISettings:
    keys = {
        "anthropic": "anthropic_api_key",
        "openrouter": "openrouter_api_key",
        "xai": "xai_api_key",
        "ollama": None,
        "openai_compatible": "llm_api_key",
    }
    if provider == "openai_compatible":
        extra = {"llm_base_url": COMPAT_URL, "llm_model": "compat-model", **extra}
    if keys[provider]:
        extra[keys[provider]] = key
    return AISettings(llm_provider=provider, **extra)


# ---------- SDK fixtures: build vendor objects from neutral ones ----------


def anthropic_sdk(resp: LLMResponse) -> anthropic.types.Message:
    content: list[dict[str, Any]] = [{"type": "text", "text": resp.text}] if resp.text else []
    content += [
        {"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments}
        for c in resp.tool_calls
    ]
    stop = {"tool_calls": "tool_use", "stop": "end_turn", "length": "max_tokens"}
    usage = resp.usage or Usage(0, 0)
    return anthropic.types.Message.model_validate(
        {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "m",
            "content": content,
            "stop_reason": stop.get(resp.finish_reason, "end_turn"),
            "stop_sequence": None,
            "usage": {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens},
        }
    )


def openai_sdk(resp: LLMResponse, finish: str | None = None) -> ChatCompletion:
    message: dict[str, Any] = {"role": "assistant", "content": resp.text}
    if resp.tool_calls:
        message["tool_calls"] = [
            {
                "id": c.id,
                "type": "function",
                "function": {"name": c.name, "arguments": json.dumps(c.arguments)},
            }
            for c in resp.tool_calls
        ]
    usage = resp.usage or Usage(0, 0)
    return ChatCompletion.model_validate(
        {
            "id": "gen-1",
            "object": "chat.completion",
            "created": 0,
            "model": "m",
            "choices": [
                {"index": 0, "finish_reason": finish or resp.finish_reason, "message": message}
            ],
            "usage": {
                "prompt_tokens": usage.input_tokens,
                "completion_tokens": usage.output_tokens,
                "total_tokens": usage.input_tokens + usage.output_tokens,
            },
        }
    )


class Stub:
    """Replaces the SDK create method. Records kwargs; plays a script of SDK objects/errors."""

    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


def stub_sdk(client: Any, monkeypatch: pytest.MonkeyPatch, script: list[Any]) -> Stub:
    stub = Stub(script)
    if isinstance(client, AnthropicClient):
        monkeypatch.setattr(client._client.messages, "create", stub)
    else:
        monkeypatch.setattr(client._client.chat.completions, "create", stub)
    return stub


def sdk_converter(provider: str) -> Callable[[LLMResponse], Any]:
    return anthropic_sdk if provider == "anthropic" else openai_sdk


def resp(*calls: tuple[str, dict[str, Any]], usage: Usage | None = None) -> LLMResponse:
    return LLMResponse(
        text=None,
        tool_calls=[ToolCall(f"call_{i}", n, a) for i, (n, a) in enumerate(calls)],
        finish_reason="tool_calls" if calls else "stop",
        usage=usage or Usage(11, 7),
    )


HISTORY = [
    Message(role="user", text="send 50 to rafiq and show balance"),
    Message(
        role="assistant",
        tool_calls=(
            ToolCall("id_a", "start_action", {"action": "send_money", "phrasing": "command"}),
            ToolCall("id_b", "show_balance", {}),
        ),
    ),
    Message(
        role="tool",
        tool_results=(
            ToolResult("id_a", '{"ok": true, "status": "asked", "error": null}'),
            ToolResult("id_b", '{"ok": true, "status": "shown", "error": null}'),
        ),
    ),
]
TOOLS = [ToolSpec("show_help", "Help.", {"type": "object", "properties": {}})]


# ---------- 1, 2: factory and config ----------


def test_factory_selects_adapter_and_default_model() -> None:
    a = get_ai_client(settings("anthropic"), LOG)
    assert isinstance(a, AnthropicClient) and a.model == "claude-haiku-4-5"
    assert a.provider == "anthropic"
    o = get_ai_client(settings("openrouter"), LOG)
    assert isinstance(o, OpenRouterClient) and o.model == "openrouter/free"
    assert o.provider == "openrouter"
    assert str(o._client.base_url).rstrip("/") == "https://openrouter.ai/api/v1"
    headers = {h.lower() for h in o._client.default_headers}
    assert "http-referer" not in headers and "x-title" not in headers
    x = get_ai_client(settings("xai"), LOG)
    assert isinstance(x, XAIClient) and x.model == "grok-4.3" and x.provider == "xai"
    assert str(x._client.base_url).rstrip("/") == "https://api.x.ai/v1"
    ol = get_ai_client(settings("ollama"), LOG)
    assert isinstance(ol, OllamaClient) and ol.model == "qwen2.5:7b" and ol.provider == "ollama"
    assert str(ol._client.base_url).rstrip("/") == "http://localhost:11434/v1"
    assert ol._client.timeout == 120.0  # local models: longer than LLM_TIMEOUT_SECONDS
    oc = get_ai_client(settings("openai_compatible"), LOG)
    assert isinstance(oc, OpenAICompatibleClient) and oc.model == "compat-model"
    assert str(oc._client.base_url).rstrip("/") == COMPAT_URL
    for provider in PROVIDERS:
        assert get_ai_client(settings(provider, llm_model="x/y"), LOG).model == "x/y"


def test_provider_env_trimmed_and_lowercased(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", " OpenRouter ")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "http://router.test/api/v1")
    s = AISettings()
    assert s.llm_provider == "openrouter"
    client = get_ai_client(s, LOG)
    assert isinstance(client, OpenRouterClient)
    assert str(client._client.base_url).rstrip("/") == "http://router.test/api/v1"


def test_grok_alias_selects_xai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", " Grok ")
    monkeypatch.setenv("XAI_BASE_URL", "http://xai.test/v1")
    s = AISettings()
    assert s.llm_provider == "xai"
    client = get_ai_client(s, LOG)
    assert isinstance(client, XAIClient)
    assert str(client._client.base_url).rstrip("/") == "http://xai.test/v1"


def test_openai_alias_and_generic_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", " OpenAI ")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setenv("LLM_MODEL", "llama-3.3-70b-versatile")
    monkeypatch.setenv("LLM_API_KEY", "gsk-test")
    s = AISettings(_env_file=None)
    assert s.llm_provider == "openai_compatible"
    client = get_ai_client(s, LOG)
    assert isinstance(client, OpenAICompatibleClient)
    assert str(client._client.base_url).rstrip("/") == "https://api.groq.com/openai/v1"
    assert client.model == "llama-3.3-70b-versatile" and client._client.api_key == "gsk-test"


@pytest.mark.parametrize("missing", ["LLM_BASE_URL", "LLM_MODEL"])
def test_openai_compatible_needs_url_and_model(
    missing: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("LLM_BASE_URL", "http://compat.test/v1")
    monkeypatch.setenv("LLM_MODEL", "m")
    monkeypatch.setenv(missing, " ")
    with pytest.raises(ValidationError) as err:
        AISettings(_env_file=None)
    assert missing in str(err.value)


def test_ollama_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434/v1")
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "300")
    client = get_ai_client(AISettings(_env_file=None), LOG)
    assert isinstance(client, OllamaClient) and client.model == "qwen2.5:7b"
    assert str(client._client.base_url).rstrip("/") == "http://host.docker.internal:11434/v1"
    assert client._client.timeout == 300.0


@pytest.mark.parametrize("provider", ["ollama", "openai_compatible"])
def test_keyless_provider_app_starts(provider: str, tmp_path: Path) -> None:
    extra = {"LLM_BASE_URL": COMPAT_URL, "LLM_MODEL": "m"} if provider != "ollama" else {}
    code = (
        "from fastapi.testclient import TestClient\n"
        "import main\n"
        "with TestClient(main.app) as client:\n"
        "    assert main.app.state.chat._model.provider == " + repr(provider) + "\n"
        "    assert client.get('/health').status_code == 200\n"
        "print('HEALTH_OK')\n"
    )
    proc = _run_main(tmp_path, {"LLM_PROVIDER": provider, **extra}, code)
    assert proc.returncode == 0, proc.stderr
    assert "HEALTH_OK" in proc.stdout


def test_unknown_provider_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    with pytest.raises(ValidationError) as err:
        AISettings()
    assert "anthropic" in str(err.value) and "openrouter" in str(err.value)


def _run_main(tmp_path: Path, env_over: dict[str, str], code: str) -> subprocess.CompletedProcess:
    drop = {
        "ANTHROPIC_API_KEY",
        "OPENROUTER_API_KEY",
        "XAI_API_KEY",
        "LLM_API_KEY",
        "LLM_BASE_URL",
        "LLM_PROVIDER",
        "LLM_MODEL",
    }
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env.update({"PYTHONPATH": str(ROOT), "MFS_MCP_URL": "http://127.0.0.1:1/mcp", **env_over})
    return subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_unknown_provider_refuses_to_start(tmp_path: Path) -> None:
    proc = _run_main(tmp_path, {"LLM_PROVIDER": "gemini"}, "import main")
    assert proc.returncode != 0
    assert "LLM_PROVIDER" in proc.stderr
    assert "anthropic" in proc.stderr and "openrouter" in proc.stderr


# ---------- 3: missing key ----------


@pytest.mark.anyio
@pytest.mark.parametrize("provider", KEYED)
async def test_missing_key_is_502_without_sdk_call(
    provider: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    client = get_ai_client(settings(provider, key="  "), LOG)
    stub = stub_sdk(client, monkeypatch, [])
    with caplog.at_level(logging.ERROR, logger="test.llm"), pytest.raises(ChatError) as err:
        await client.chat(system="s", messages=HISTORY, tools=TOOLS)
    assert (err.value.status, err.value.code) == (502, "AI_PROVIDER_ERROR")
    assert stub.calls == []
    record = next(r for r in caplog.records if "missing api key" in r.getMessage())
    assert record.fields == {"provider": provider}


@pytest.mark.parametrize("provider", KEYED)
def test_missing_key_app_still_starts(provider: str, tmp_path: Path) -> None:
    code = (
        "from fastapi.testclient import TestClient\n"
        "import main\n"
        "with TestClient(main.app) as client:\n"  # runs the lifespan: ChatEngine is built there
        "    assert main.app.state.chat._model.provider == " + repr(provider) + "\n"
        "    assert client.get('/health').status_code == 200\n"
        "print('HEALTH_OK')\n"
    )
    proc = _run_main(tmp_path, {"LLM_PROVIDER": provider}, code)
    assert proc.returncode == 0, proc.stderr
    assert "HEALTH_OK" in proc.stdout


# ---------- 4, 5: request translation ----------


def test_anthropic_request_translation() -> None:
    req = to_anthropic_request("SYS", HISTORY, TOOLS, "required")
    assert req["system"] == "SYS"
    assert all(m["role"] != "system" for m in req["messages"])
    user, assistant, results = req["messages"]
    assert user == {"role": "user", "content": "send 50 to rafiq and show balance"}
    uses = [b for b in assistant["content"] if b["type"] == "tool_use"]
    assert assistant["role"] == "assistant" and len(uses) == 2
    assert uses[0] == {
        "type": "tool_use",
        "id": "id_a",
        "name": "start_action",
        "input": {"action": "send_money", "phrasing": "command"},
    }
    assert results["role"] == "user"
    assert [b["type"] for b in results["content"]] == ["tool_result", "tool_result"]
    assert [b["tool_use_id"] for b in results["content"]] == ["id_a", "id_b"]
    assert [u["id"] for u in uses] == [b["tool_use_id"] for b in results["content"]]
    assert req["tool_choice"] == {"type": "any"}
    assert req["tools"] == [
        {"name": "show_help", "description": "Help.", "input_schema": TOOLS[0].parameters}
    ]
    assert to_anthropic_request("S", HISTORY, TOOLS, "auto")["tool_choice"] == {"type": "auto"}
    assert to_anthropic_request("S", HISTORY, TOOLS, "none")["tool_choice"] == {"type": "none"}
    bare = to_anthropic_request("S", [Message(role="assistant", text="hi")], [], "auto")
    assert "tools" not in bare and "tool_choice" not in bare
    assert bare["messages"] == [{"role": "assistant", "content": "hi"}]


def test_openai_request_translation() -> None:
    req = to_openai_request("SYS", HISTORY, TOOLS, "required")
    msgs = req["messages"]
    assert msgs[0] == {"role": "system", "content": "SYS"}
    assert msgs[1] == {"role": "user", "content": "send 50 to rafiq and show balance"}
    assistant = msgs[2]
    assert assistant["role"] == "assistant" and assistant["content"] is None
    calls = assistant["tool_calls"]
    assert len(calls) == 2 and all(c["type"] == "function" for c in calls)
    assert all(isinstance(c["function"]["arguments"], str) for c in calls)
    assert json.loads(calls[0]["function"]["arguments"]) == {
        "action": "send_money",
        "phrasing": "command",
    }
    assert msgs[3:] == [
        {"role": "tool", "tool_call_id": "id_a", "content": HISTORY[2].tool_results[0].content},
        {"role": "tool", "tool_call_id": "id_b", "content": HISTORY[2].tool_results[1].content},
    ]
    assert req["tool_choice"] == "required"
    assert req["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "show_help",
                "description": "Help.",
                "parameters": TOOLS[0].parameters,
            },
        }
    ]
    assert to_openai_request("S", HISTORY, TOOLS, "auto")["tool_choice"] == "auto"
    bare = to_openai_request("S", [Message(role="assistant", text="hi")], [], "auto")
    assert "tools" not in bare and "tool_choice" not in bare
    assert bare["messages"][1] == {"role": "assistant", "content": "hi"}


# ---------- 6, 7: response translation ----------


def test_anthropic_response_translation() -> None:
    sdk = anthropic.types.Message.model_validate(
        {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "m",
            "content": [
                {"type": "text", "text": "Let me help."},
                {"type": "tool_use", "id": "tu_1", "name": "show_help", "input": {"reason": "x"}},
            ],
            "stop_reason": "tool_use",
            "stop_sequence": None,
            "usage": {"input_tokens": 42, "output_tokens": 9},
        }
    )
    assert from_anthropic_response(sdk) == LLMResponse(
        text="Let me help.",
        tool_calls=[ToolCall("tu_1", "show_help", {"reason": "x"})],
        finish_reason="tool_calls",
        usage=Usage(42, 9),
    )
    for stop, finish in [
        ("end_turn", "stop"),
        ("stop_sequence", "stop"),
        ("max_tokens", "length"),
        ("refusal", "other"),
    ]:
        sdk2 = sdk.model_copy(update={"stop_reason": stop, "content": []})
        out = from_anthropic_response(sdk2)
        assert out.finish_reason == finish and out.text is None and out.tool_calls == []


def _openai_with_args(arguments: str) -> ChatCompletion:
    return ChatCompletion.model_validate(
        {
            "id": "gen-1",
            "object": "chat.completion",
            "created": 0,
            "model": "m",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",  # some upstreams send stop with tool calls
                    "message": {
                        "role": "assistant",
                        "content": "ok",
                        "tool_calls": [
                            {
                                "id": "c1",
                                "type": "function",
                                "function": {"name": "show_help", "arguments": arguments},
                            }
                        ],
                    },
                }
            ],
            "usage": {"prompt_tokens": 30, "completion_tokens": 4, "total_tokens": 34},
        }
    )


def test_openai_response_translation() -> None:
    out = from_openai_response(_openai_with_args('{"reason":"greeting"}'))
    assert out.tool_calls == [ToolCall("c1", "show_help", {"reason": "greeting"})]
    assert out.text == "ok" and out.finish_reason == "stop" and out.usage == Usage(30, 4)
    bad = from_openai_response(_openai_with_args("not json"))
    assert bad.tool_calls[0].arguments == {"_invalid_json": True}
    assert from_openai_response(_openai_with_args("[1]")).tool_calls[0].arguments == {
        "_invalid_json": True
    }
    assert from_openai_response(_openai_with_args("")).tool_calls[0].arguments == {}

    sdk = _openai_with_args("{}")
    no_id = ChatCompletionMessageFunctionToolCall.model_construct(
        type="function", function=Function(name="show_balance", arguments="{}")
    )
    sdk.choices[0].message.tool_calls = [no_id]
    assert from_openai_response(sdk).tool_calls[0].id == "call_0"

    for raw, finish in [
        ("tool_calls", "tool_calls"),
        ("function_call", "tool_calls"),
        ("length", "length"),
        ("content_filter", "other"),
    ]:
        sdk.choices[0].finish_reason = raw  # type: ignore[assignment]
        assert from_openai_response(sdk).finish_reason == finish

    with pytest.raises(ChatError) as err:
        from_openai_response(ChatCompletion.model_construct(choices=[]))
    assert (err.value.status, err.value.code) == (502, "AI_PROVIDER_ERROR")


@pytest.mark.anyio
async def test_openrouter_empty_choices_via_client(monkeypatch: pytest.MonkeyPatch) -> None:
    client = get_ai_client(settings("openrouter"), LOG)
    error_body = ChatCompletion.model_construct(choices=[])
    stub_sdk(client, monkeypatch, [error_body])
    with pytest.raises(ChatError) as err:
        await client.chat(system="s", messages=HISTORY, tools=TOOLS)
    assert (err.value.status, err.value.code) == (502, "AI_PROVIDER_ERROR")


@pytest.mark.anyio
async def test_openrouter_invalid_json_fed_back_as_invalid_arguments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = get_ai_client(settings("openrouter"), LOG)
    stub = stub_sdk(
        client,
        monkeypatch,
        [_openai_with_args("not json"), openai_sdk(resp(("show_help", {"reason": "greeting"})))],
    )
    eng = ChatEngine(settings("openrouter"), FakeMfsClient(), client, LOG)
    conv = await eng.start_conversation(CUSTOMER)
    reply = await eng.handle_message(conv["conversation_id"], "hi")
    assert reply["messages"][0]["card"]["type"] == "help"
    fed_back = stub.calls[1]["messages"][-1]
    assert fed_back["role"] == "tool" and fed_back["tool_call_id"] == "c1"
    assert json.loads(fed_back["content"])["error"] == "INVALID_ARGUMENTS"


# ---------- 8: error mapping ----------

_REQ = httpx2.Request("POST", "https://provider.test/v1")


def _errors(provider: str) -> tuple[BaseException, BaseException, BaseException]:
    sdk = anthropic if provider == "anthropic" else openai
    return (
        sdk.APITimeoutError(request=_REQ),
        sdk.InternalServerError("boom", response=httpx2.Response(500, request=_REQ), body=None),
        sdk.APIConnectionError(request=_REQ),
    )


@pytest.mark.anyio
@pytest.mark.parametrize("provider", PROVIDERS)
async def test_sdk_errors_map_to_contract(
    provider: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    timeout, status, connection = _errors(provider)
    client = get_ai_client(settings(provider), LOG)
    greet = sdk_converter(provider)(resp(("show_help", {"reason": "greeting"})))
    stub_sdk(client, monkeypatch, [timeout, status, connection, greet])
    eng = ChatEngine(settings(provider), FakeMfsClient(), client, LOG)
    conv = await eng.start_conversation(CUSTOMER)
    cid = conv["conversation_id"]
    expected = [
        (503, "AI_PROVIDER_TIMEOUT"),
        (502, "AI_PROVIDER_ERROR"),
        (502, "AI_PROVIDER_ERROR"),
    ]
    with caplog.at_level(logging.ERROR, logger="test.llm"):
        for want in expected:
            with pytest.raises(ChatError) as err:
                await eng.handle_message(cid, "hi")
            assert (err.value.status, err.value.code) == want
            stored = (await eng._graph.aget_state({"configurable": {"thread_id": cid}})).values
            assert stored["history"] == [] and stored["phase"] == "idle"
    assert "boom" not in caplog.text  # exception type only
    assert {r.fields["exc_type"] for r in caplog.records} == {
        type(timeout).__name__,
        type(status).__name__,
        type(connection).__name__,
    }
    reply = await eng.handle_message(cid, "hi")  # works after the failures
    assert reply["messages"][0]["card"]["type"] == "help"


# ---------- 9: same engine script on every provider ----------

SCRIPT = [
    resp(("show_transactions", {"limit": "many"})),  # INVALID_ARGUMENTS fed back
    resp(("show_balance", {})),
    resp(("show_help", {"reason": "greeting"})),
    resp(("delete_codebase", {})),  # TOOL_NOT_ALLOWED fed back
    resp(),  # no call: the turn ends with only the rejected call
]


async def _scripted_engine_run(client: Any) -> list[dict[str, Any]]:
    eng = ChatEngine(settings("anthropic"), FakeMfsClient(), client, LOG)
    conv = await eng.start_conversation(CUSTOMER)
    cid = conv["conversation_id"]
    out = [await eng.handle_message(cid, t) for t in ("balance?", "hello", "delete it")]
    for r in out:
        r.pop("conversation_id")
        for m in r["messages"]:
            m["id"] = "-"
            if (m.get("card") or {}).get("checked_at"):
                m["card"]["checked_at"] = "-"
    return out


@pytest.mark.anyio
@pytest.mark.parametrize("provider", PROVIDERS)
async def test_switching_provider_needs_no_code_change(
    provider: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = get_ai_client(settings(provider), LOG)
    stub = stub_sdk(client, monkeypatch, [sdk_converter(provider)(r) for r in SCRIPT])
    via_provider = await _scripted_engine_run(client)
    via_fake = await _scripted_engine_run(FakeLLMClient(SCRIPT))
    assert via_provider == via_fake
    assert [r["messages"][0]["card"]["type"] for r in via_provider] == ["balance", "help", "help"]
    assert via_provider[2]["messages"][0]["text"].startswith("I can't do that.")
    assert len(stub.calls) == 5 and all(c["model"] == client.model for c in stub.calls)
    assert all(c["max_tokens"] == 512 and c["temperature"] == 0 for c in stub.calls)
    first, second = stub.calls[0], stub.calls[1]
    if provider == "anthropic":
        assert first["tool_choice"] == {"type": "any"}
        assert second["tool_choice"] == {"type": "auto"}
        assert second["messages"][-1]["content"][0]["type"] == "tool_result"
    else:
        assert first["tool_choice"] == "required" and second["tool_choice"] == "auto"
        assert second["messages"][-1]["role"] == "tool"


# ---------- 10: import boundary ----------


def _sources() -> list[Path]:
    return [
        p for p in ROOT.rglob("*.py") if not {".venv", "tests"} & set(p.relative_to(ROOT).parts)
    ]


def test_import_boundary() -> None:
    anthropic_file = ROOT / "ai/llm/anthropic_provider.py"
    openai_file = ROOT / "ai/llm/openrouter_provider.py"
    llm_dir = ROOT / "ai/llm"
    sources = _sources()
    assert anthropic_file in sources and openai_file in sources
    imports_openai = re.compile(r"^\s*(import|from)\s+openai\b", re.MULTILINE)
    for path in sources:
        text = path.read_text()
        if path != anthropic_file:
            assert "import anthropic" not in text and "from anthropic" not in text, path
        if path != openai_file:
            assert not imports_openai.search(text), path
        if llm_dir not in path.parents:
            # Whole words: the neutral field `Message.tool_results` is allowed (spec, ai/graph/nodes_input.py).
            for word in ("tool_use", "tool_result", "input_schema"):
                assert not re.search(rf"\b{word}\b", text), (path, word)


# ---------- 11: logs ----------


@pytest.mark.anyio
@pytest.mark.parametrize("provider", PROVIDERS)
async def test_call_logs_usage_only(
    provider: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    key = "sk-secret-key-98765"
    user_text = "zebra-quartz-7731 send money"
    arg_secret = "Walrus Plinth"
    client = get_ai_client(settings(provider, key=key), LOG)
    step = resp(
        ("start_action", {"action": "send_money", "phrasing": "request", "receiver": arg_secret}),
        usage=Usage(123, 45),
    )
    stub_sdk(client, monkeypatch, [sdk_converter(provider)(r) for r in (step, resp())])
    eng = ChatEngine(settings(provider, key=key), FakeMfsClient(), client, LOG)
    with caplog.at_level(logging.DEBUG):
        conv = await eng.start_conversation(CUSTOMER)
        await eng.handle_message(conv["conversation_id"], user_text)
    calls = [r for r in caplog.records if r.getMessage() == "llm_call"]
    assert len(calls) == 1  # the accepted start_action ends the interpret loop (T-18)
    fields = calls[0].fields
    assert fields["provider"] == provider and fields["model"] == client.model
    assert (fields["input_tokens"], fields["output_tokens"]) == (123, 45)
    assert fields["finish_reason"] == "tool_calls" and "duration_ms" in fields
    formatter = JsonFormatter()
    dump = "\n".join(formatter.format(r) for r in caplog.records)
    for secret in (key, "zebra-quartz-7731", arg_secret):
        assert secret not in dump
    assert key not in repr(settings(provider, key=key))


def test_default_provider_is_openrouter(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("LLM_PROVIDER", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    s = AISettings(_env_file=None)
    assert s.llm_provider == "openrouter"
    client = get_ai_client(s, LOG)
    assert isinstance(client, OpenRouterClient) and client.model == "openrouter/free"


# ---------- 12: local models: tool calls written as JSON text ----------

NAMES = {"show_balance", "start_action", "show_help"}


@pytest.mark.parametrize(
    "text",
    [
        '{"name": "show_balance", "arguments": {}}',
        '```json\n{"name": "show_balance", "parameters": {}}\n```',
        '<tool_call>\n{"name": "show_balance", "arguments": "{}"}\n</tool_call>',
        '{"type": "function", "function": {"name": "show_balance", "arguments": {}}}',
    ],
)
def test_text_tool_call_recovered(text: str) -> None:
    calls = tool_calls_from_text(text, NAMES)
    assert [(c.name, c.arguments) for c in calls] == [("show_balance", {})]


def test_text_tool_calls_several_and_rejections() -> None:
    two = (
        '[{"name": "show_balance", "arguments": {}}, '
        '{"name": "start_action", "arguments": {"action": "send_money"}}]'
    )
    assert [c.name for c in tool_calls_from_text(two, NAMES)] == ["show_balance", "start_action"]
    lines = '{"name": "show_balance", "arguments": {}}\n{"name": "show_help", "arguments": {}}'
    assert len(tool_calls_from_text(lines, NAMES)) == 2
    for text in (
        None,
        "Your balance is 500 taka.",
        '{"name": "delete_codebase", "arguments": {}}',  # not an offered tool
        '[{"name": "show_balance"}, {"name": "rm_rf"}]',  # one unknown name: none recovered
        '{"answer": 42}',
        "[1, 2]",
    ):
        assert tool_calls_from_text(text, NAMES) == []


@pytest.mark.anyio
@pytest.mark.parametrize("provider", ["ollama", "openai_compatible"])
async def test_local_text_tool_call_drives_engine(
    provider: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = get_ai_client(settings(provider), LOG)
    as_text = openai_sdk(
        LLMResponse(
            text='{"name": "show_balance", "arguments": {}}',
            tool_calls=[],
            finish_reason="stop",
            usage=None,
        )
    )
    stub_sdk(client, monkeypatch, [as_text, openai_sdk(resp())])
    eng = ChatEngine(settings(provider), FakeMfsClient(), client, LOG)
    conv = await eng.start_conversation(CUSTOMER)
    reply = await eng.handle_message(conv["conversation_id"], "balance?")
    assert reply["messages"][0]["card"]["type"] == "balance"


@pytest.mark.anyio
async def test_hosted_providers_keep_text_as_text(monkeypatch: pytest.MonkeyPatch) -> None:
    client = get_ai_client(settings("openrouter"), LOG)
    as_text = openai_sdk(
        LLMResponse(
            text='{"name": "show_balance", "arguments": {}}',
            tool_calls=[],
            finish_reason="stop",
            usage=None,
        )
    )
    stub_sdk(client, monkeypatch, [as_text])
    out = await client.chat(system="s", messages=HISTORY, tools=TOOLS)
    assert out.tool_calls == [] and out.text is not None


@pytest.mark.anyio
async def test_error_log_has_status_code(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    client = get_ai_client(settings("xai"), LOG)
    bad_key = openai.BadRequestError(
        "Incorrect API key", response=httpx2.Response(400, request=_REQ), body=None
    )
    stub_sdk(client, monkeypatch, [bad_key])
    with caplog.at_level(logging.ERROR, logger="test.llm"), pytest.raises(ChatError):
        await client.chat(system="s", messages=HISTORY, tools=TOOLS)
    record = next(r for r in caplog.records if r.getMessage() == "AI_PROVIDER_ERROR")
    assert record.fields == {"provider": "xai", "exc_type": "BadRequestError", "status_code": 400}
    assert "Incorrect API key" not in caplog.text
