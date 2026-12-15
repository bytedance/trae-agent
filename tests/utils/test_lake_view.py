# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import asyncio
import unittest
from unittest.mock import MagicMock, patch

from trae_agent.agent.agent_basics import AgentStep, AgentStepState
from trae_agent.utils.config import LakeviewConfig, ModelConfig, ModelProvider
from trae_agent.utils.lake_view import LakeView
from trae_agent.utils.llm_clients.llm_basics import LLMResponse


def make_lake_view() -> tuple[LakeView, MagicMock]:
    model_config = ModelConfig(
        model="test-model",
        model_provider=ModelProvider(api_key="test-key", provider="openai"),
        temperature=0.5,
        top_p=1,
        top_k=0,
        parallel_tool_calls=False,
        max_retries=1,
    )
    with patch("trae_agent.utils.lake_view.LLMClient") as mock_client_cls:
        lake_view = LakeView(LakeviewConfig(model=model_config))
    mock_client = mock_client_cls.return_value

    def fake_chat(*, model_config, messages, reuse_history):
        prompt = "\n".join(message.content for message in messages)
        if "trajectory" in prompt:
            return LLMResponse(content="THINK</tags>")
        return LLMResponse(content="<task>Working.</task><details>Details.</details>")

    mock_client.chat.side_effect = fake_chat
    return lake_view, mock_client


def make_step(number: int, content: str) -> AgentStep:
    return AgentStep(
        step_number=number,
        state=AgentStepState.COMPLETED,
        llm_response=LLMResponse(content=content),
    )


class TestLakeViewStepHistory(unittest.TestCase):
    def test_second_step_sees_first_as_previous_and_in_trajectory(self):
        lake_view, mock_client = make_lake_view()

        asyncio.run(lake_view.create_lakeview_step(make_step(1, "first step content")))
        asyncio.run(lake_view.create_lakeview_step(make_step(2, "second step content")))

        self.assertEqual(lake_view.steps, ["first step content", "second step content"])

        prompts = [
            "\n".join(message.content for message in call.kwargs["messages"])
            for call in mock_client.chat.call_args_list
        ]
        # Calls alternate extract-task / extract-tag per step.
        self.assertIn("<previous_step>(none)</previous_step>", prompts[0])
        self.assertIn("<previous_step>first step content</previous_step>", prompts[2])
        self.assertIn("first step content", prompts[3])


if __name__ == "__main__":
    unittest.main()
