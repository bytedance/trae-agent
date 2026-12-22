# SPDX-License-Identifier: MIT

from unittest.mock import patch

import pytest
from ollama import ChatResponse, Message

from trae_agent.utils.config import ModelConfig, ModelProvider
from trae_agent.utils.llm_clients.llm_basics import LLMMessage, LLMUsage
from trae_agent.utils.llm_clients.ollama_client import OllamaClient


def model_config(provider: str) -> ModelConfig:
    return ModelConfig(
        model="test-model",
        model_provider=ModelProvider(api_key="unused", provider=provider),
        max_tokens=128,
        temperature=0.0,
        top_p=1.0,
        top_k=1,
        parallel_tool_calls=False,
        max_retries=1,
    )


@pytest.mark.parametrize(
    ("prompt", "generated", "expected"),
    [
        (12, 7, LLMUsage(12, 7)),
        (None, 0, LLMUsage(0, 0)),
        (4, None, LLMUsage(4, 0)),
        (None, None, None),
    ],
)
def test_ollama_usage(prompt, generated, expected):
    config = model_config("ollama")
    response = ChatResponse(
        message=Message(role="assistant", content="ok"),
        prompt_eval_count=prompt,
        eval_count=generated,
    )
    client = OllamaClient(config)
    with patch("trae_agent.utils.llm_clients.ollama_client.ollama_chat", return_value=response):
        result = client.chat([LLMMessage(role="user", content="hello")], config)
    assert result.usage == expected
