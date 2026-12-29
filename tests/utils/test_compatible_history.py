"""Offline history tests for the shared Chat Completions client."""

from unittest.mock import Mock, patch

import pytest
from openai.types.chat import ChatCompletion

from trae_agent.tools.base import ToolResult
from trae_agent.utils.config import ModelConfig, ModelProvider
from trae_agent.utils.llm_clients.doubao_client import DoubaoClient
from trae_agent.utils.llm_clients.llm_basics import LLMMessage


def make_client() -> tuple[DoubaoClient, ModelConfig, Mock]:
    config = ModelConfig(
        model="test-model",
        model_provider=ModelProvider(api_key="unused", provider="doubao"),
        temperature=0.0,
        top_p=1.0,
        top_k=1,
        parallel_tool_calls=False,
        max_tokens=128,
        max_retries=0,
    )
    with patch("trae_agent.utils.llm_clients.doubao_client.openai.OpenAI") as sdk:
        client = DoubaoClient(config)
    return client, config, sdk.return_value.chat.completions.create


def completion(**fields: object) -> ChatCompletion:
    return ChatCompletion.model_validate(
        {
            "id": "test",
            "created": 1,
            "model": "test-model",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "tool_calls" if "tool_calls" in fields else "stop",
                    "message": {"role": "assistant", **fields},
                }
            ],
        }
    )


def test_resending_tool_result_after_failure_sends_it_once() -> None:
    client, config, create = make_client()
    create.side_effect = [
        completion(
            tool_calls=[
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "lookup", "arguments": "{}"},
                }
            ]
        ),
        TimeoutError("timed out"),
        completion(content="done"),
    ]
    client.chat([LLMMessage(role="user", content="look up")], config)
    result = LLMMessage(
        role="tool",
        tool_result=ToolResult(call_id="call_1", name="lookup", success=True, result="found"),
    )

    with pytest.raises(TimeoutError):
        client.chat([result], config)
    client.chat([result], config)

    history = client.message_history
    assert [m["role"] for m in history] == ["user", "assistant", "tool", "assistant"]
    assert history[2] == {"role": "tool", "tool_call_id": "call_1", "content": "found"}
    assert history[-1] == {"role": "assistant", "content": "done"}


def test_failed_history_reset_keeps_last_successful_turn() -> None:
    client, config, create = make_client()
    client.set_chat_history([LLMMessage(role="user", content="original")])
    create.side_effect = TimeoutError("timed out")

    with pytest.raises(TimeoutError):
        client.chat([LLMMessage(role="user", content="replacement")], config, reuse_history=False)

    assert create.call_args.kwargs["messages"] == [{"role": "user", "content": "replacement"}]
    assert client.message_history == [{"role": "user", "content": "original"}]


def test_successful_retry_commits_the_replacement_once() -> None:
    client, config, create = make_client()
    config.max_retries = 1
    client.set_chat_history([LLMMessage(role="user", content="original")])
    create.side_effect = [TimeoutError("timed out"), completion(content="done")]

    with patch("trae_agent.utils.llm_clients.retry_utils.time.sleep"):
        client.chat([LLMMessage(role="user", content="replacement")], config, reuse_history=False)

    assert create.call_count == 2
    assert client.message_history == [
        {"role": "user", "content": "replacement"},
        {"role": "assistant", "content": "done"},
    ]
