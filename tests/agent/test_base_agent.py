# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import asyncio
import threading
from unittest.mock import patch

import httpx
import openai
import pytest

from trae_agent.agent.base_agent import BaseAgent
from trae_agent.utils.config import AgentConfig, ModelConfig, ModelProvider
from trae_agent.utils.llm_clients.llm_basics import LLMMessage


class _TestAgent(BaseAgent):
    def new_task(self, task, extra_args=None, tool_names=None):
        self.task = task

    async def cleanup_mcp_clients(self):
        pass


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [200, 500])
async def test_model_request_allows_other_async_tasks_to_progress(status_code):
    release_response = threading.Event()
    progressed_during_request = []

    def respond(request):
        progressed_during_request.append(release_response.wait(timeout=1))
        return httpx.Response(
            status_code,
            json={
                "id": "resp_test",
                "object": "response",
                "created_at": 0,
                "model": "test-model",
                "status": "completed",
                "output": [
                    {
                        "id": "msg_test",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": "task completed",
                                "annotations": [],
                            }
                        ],
                    }
                ],
            },
        )

    model = ModelConfig(
        model="test-model",
        model_provider=ModelProvider(api_key="test-key", provider="openai"),
        temperature=0,
        top_p=1,
        top_k=0,
        parallel_tool_calls=False,
        max_retries=0,
    )
    config = AgentConfig([], {}, 1, model, [])
    with patch("trae_agent.agent.base_agent.clear_older_ckg"):
        agent = _TestAgent(config)
    agent.new_task("Generate a lesson")
    agent._initial_messages = [LLMMessage(role="user", content=agent.task)]
    agent.llm_client.client.client.close()
    with httpx.Client(transport=httpx.MockTransport(respond)) as http_client:
        agent.llm_client.client.client = openai.OpenAI(
            api_key="test-key", http_client=http_client, max_retries=0
        )
        execution_task = asyncio.create_task(agent.execute_task())
        asyncio.get_running_loop().call_soon(release_response.set)
        execution = await execution_task

    assert progressed_during_request == [True]
    if status_code == 200:
        assert execution.success
        assert execution.final_result == "task completed"
    else:
        assert not execution.success
        assert "500" in execution.steps[0].error
