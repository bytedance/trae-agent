# SPDX-License-Identifier: MIT

from unittest.mock import patch

import pytest

from trae_agent.tools.base import ToolResult
from trae_agent.utils.config import ModelConfig, ModelProvider
from trae_agent.utils.llm_clients.doubao_client import DoubaoClient, DoubaoProvider
from trae_agent.utils.llm_clients.llm_basics import LLMMessage


@pytest.mark.parametrize(
    ("output", "error", "expected"),
    [
        ("    return value\n", None, "    return value\n"),
        ("\t  ", None, "\t  "),
        (None, None, ""),
        (None, "not found", "Tool call failed with error:\nnot found"),
        ("  line", "failed", "  line\nTool call failed with error:\nfailed"),
    ],
)
def test_tool_result_content(output: str | None, error: str | None, expected: str) -> None:
    config = ModelConfig(
        model="doubao",
        model_provider=ModelProvider(api_key="", provider="doubao"),
        temperature=0,
        top_p=1,
        top_k=1,
        parallel_tool_calls=False,
        max_retries=0,
    )
    with patch.object(DoubaoProvider, "create_client"):
        client = DoubaoClient(config)

    result = ToolResult("call_1", "bash", success=error is None, result=output, error=error)
    client.set_chat_history([LLMMessage(role="user", tool_result=result)])

    assert client.message_history == [
        {"role": "tool", "tool_call_id": "call_1", "content": expected}
    ]
