# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

"""Offline request-routing tests for Ollama's native chat API."""

import json

import httpx
import pytest

from trae_agent.utils.config import ModelConfig, ModelProvider
from trae_agent.utils.llm_clients.llm_basics import LLMMessage
from trae_agent.utils.llm_clients.ollama_client import OllamaClient


@pytest.mark.parametrize(
    ("base_url", "expected_url"),
    [
        ("http://ollama.test:11435", "http://ollama.test:11435/api/chat"),
        ("http://ollama.test:11435/v1", "http://ollama.test:11435/api/chat"),
        ("https://gateway.test/ollama/v1/", "https://gateway.test/ollama/api/chat"),
        ("https://gateway.test/ollama/", "https://gateway.test/ollama/api/chat"),
        (None, "http://env-ollama.test:12345/api/chat"),
    ],
)
def test_chat_uses_configured_ollama_host(monkeypatch, base_url, expected_url):
    monkeypatch.setenv("OLLAMA_HOST", "http://env-ollama.test:12345")
    requests = []

    def send(_client, request, **_kwargs):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "model": "qwen3:4b",
                "message": {"role": "assistant", "content": "hello"},
                "done": True,
            },
            request=request,
        )

    # Exercise the real SDK request builder without sending HTTP traffic.
    monkeypatch.setattr(httpx.Client, "send", send)

    config = ModelConfig(
        model="qwen3:4b",
        model_provider=ModelProvider(provider="ollama", api_key="ollama", base_url=base_url),
        temperature=0.0,
        top_p=1.0,
        top_k=1,
        parallel_tool_calls=False,
        max_retries=0,
    )
    client = OllamaClient(config)
    response = client.chat([LLMMessage(role="user", content="hello")], config)

    assert response.content == "hello"
    assert len(requests) == 1
    assert str(requests[0].url) == expected_url
    assert json.loads(requests[0].content)["model"] == "qwen3:4b"
    assert config.model_provider.base_url == base_url
