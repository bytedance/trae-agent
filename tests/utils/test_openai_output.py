# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

from unittest.mock import patch

import httpx
import openai
import pytest

from trae_agent.tools.base import ToolCall
from trae_agent.utils.config import ModelConfig, ModelProvider
from trae_agent.utils.llm_clients.llm_basics import LLMMessage, LLMResponse
from trae_agent.utils.llm_clients.openai_client import OpenAIClient


def chat_with_response(payload: dict[str, object]) -> LLMResponse:
    """Exercise the SDK's response parsing without contacting a provider."""
    config = ModelConfig(
        model="test-model",
        model_provider=ModelProvider(provider="openai", api_key="test"),
        temperature=0,
        top_p=1,
        top_k=1,
        parallel_tool_calls=False,
        max_retries=0,
    )

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/responses"
        return httpx.Response(200, json={"model": config.model, "status": "completed", **payload})

    with (
        openai.OpenAI(
            api_key="test",
            base_url="https://example.invalid/v1",
            http_client=httpx.Client(transport=httpx.MockTransport(respond)),
        ) as sdk,
        patch("openai.OpenAI", return_value=sdk),
    ):
        return OpenAIClient(config).chat([LLMMessage(role="user", content="Hello")], config)


@pytest.mark.parametrize("payload", [{"choices": []}, {"output": None}], ids=["missing", "null"])
def test_missing_output_explains_responses_api_requirement(payload: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="output.*Responses API"):
        chat_with_response(payload)


def test_empty_output_list_is_valid() -> None:
    response = chat_with_response({"output": []})
    assert response.content == ""
    assert response.tool_calls is None


def test_text_output() -> None:
    message = {
        "type": "message",
        "role": "assistant",
        "content": [{"type": "output_text", "text": "Hello!"}],
    }
    response = chat_with_response({"output": [message]})
    assert response.content == "Hello!"
    assert response.tool_calls is None


def test_tool_only_output() -> None:
    call = {
        "type": "function_call",
        "name": "read_file",
        "call_id": "call_1",
        "arguments": '{"path":"hello.py"}',
    }
    response = chat_with_response({"output": [call]})
    assert response.content == ""
    assert response.tool_calls == [
        ToolCall(name="read_file", call_id="call_1", arguments={"path": "hello.py"})
    ]
