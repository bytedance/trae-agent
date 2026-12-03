# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

from unittest.mock import patch

import pytest
from google.genai import types

from trae_agent.utils.config import ModelConfig, ModelProvider
from trae_agent.utils.llm_clients.google_client import GoogleClient
from trae_agent.utils.llm_clients.llm_basics import LLMMessage


@pytest.mark.parametrize("new_instruction", [None, "Use numbered steps."])
def test_google_chat_resets_system_instruction_with_history(new_instruction: str | None) -> None:
    model_config = ModelConfig(
        model="gemini-2.5-flash",
        model_provider=ModelProvider(api_key="test-key", provider="google"),
        temperature=0.8,
        top_p=1.0,
        top_k=1,
        parallel_tool_calls=False,
        max_retries=0,
    )
    old_instruction = "Answer in rhyme."
    new_messages = [LLMMessage("user", "Start a new answer.")]
    if new_instruction is not None:
        new_messages.insert(0, LLMMessage("system", new_instruction))

    with patch("trae_agent.utils.llm_clients.google_client.genai.Client") as mock_client:
        generate_content = mock_client.return_value.models.generate_content
        generate_content.return_value = types.GenerateContentResponse()
        client = GoogleClient(model_config)
        client.set_chat_history([LLMMessage("system", old_instruction)])

        client.chat([LLMMessage("user", "Continue the first answer.")], model_config)
        client.chat(new_messages, model_config, reuse_history=False)
        client.chat([LLMMessage("user", "Continue the new answer.")], model_config)

    assert [
        call.kwargs["config"].system_instruction for call in generate_content.call_args_list
    ] == [
        old_instruction,
        new_instruction,
        new_instruction,
    ]
