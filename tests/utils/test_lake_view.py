# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import asyncio
import unittest
from unittest.mock import patch

from trae_agent.utils.config import LakeviewConfig, ModelConfig, ModelProvider
from trae_agent.utils.lake_view import LakeView
from trae_agent.utils.llm_clients.llm_basics import LLMResponse


class TestLakeViewTemperature(unittest.TestCase):
    def test_extraction_does_not_mutate_shared_model_temperature(self):
        # The lakeview model and the agent model can be the same ModelConfig
        # object (Config.create shares config_models entries), so lowering
        # the temperature for extraction must not leak into the agent.
        shared_config = ModelConfig(
            model="test-model",
            model_provider=ModelProvider(api_key="test-key", provider="openai"),
            temperature=0.7,
            top_p=1,
            top_k=0,
            parallel_tool_calls=False,
            max_retries=1,
        )
        with patch("trae_agent.utils.lake_view.LLMClient") as mock_client_cls:
            lake_view = LakeView(LakeviewConfig(model=shared_config))
        mock_client = mock_client_cls.return_value

        seen_temperatures = []

        def fake_chat(*, model_config, messages, reuse_history):
            seen_temperatures.append(model_config.temperature)
            prompt = "\n".join(message.content for message in messages)
            if "trajectory" in prompt:
                return LLMResponse(content="THINK</tags>")
            return LLMResponse(content="<task>Working.</task><details>Details.</details>")

        mock_client.chat.side_effect = fake_chat

        asyncio.run(lake_view.extract_task_in_step("(none)", "a step"))
        asyncio.run(lake_view.extract_tag_in_step("a step"))

        self.assertEqual(shared_config.temperature, 0.7)
        self.assertEqual(seen_temperatures, [0.1, 0.1])


if __name__ == "__main__":
    unittest.main()
