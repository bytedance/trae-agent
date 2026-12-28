import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from trae_agent.agent.agent_basics import AgentStep, AgentStepState
from trae_agent.utils.lake_view import LakeView
from trae_agent.utils.llm_clients.llm_basics import LLMResponse


def make_lake_view(responses: list[str]) -> LakeView:
    lake_view = LakeView.__new__(LakeView)
    lake_view.model_config = SimpleNamespace(temperature=0.0)
    lake_view.steps = []
    lake_view.lakeview_llm_client = MagicMock()
    lake_view.lakeview_llm_client.chat.side_effect = [
        LLMResponse(content=content) for content in responses
    ]
    return lake_view


def make_step(content: str) -> AgentStep:
    return AgentStep(
        step_number=1,
        state=AgentStepState.COMPLETED,
        llm_response=LLMResponse(content=content),
    )


class TestLakeView(unittest.IsolatedAsyncioTestCase):
    async def test_extract_tag_retries_when_response_has_no_tags(self):
        lake_view = make_lake_view(["no tags here", "EXAMINE_CODE</tags>"])
        tags = await lake_view.extract_tag_in_step("step")
        self.assertEqual(tags, ["EXAMINE_CODE"])

    async def test_step_history_is_recorded_and_used_as_previous(self):
        lake_view = make_lake_view(
            [
                "writing a test</task><details>details</details>",
                "WRITE_TEST</tags>",
                "fixing code</task><details>details</details>",
                "WRITE_FIX</tags>",
            ]
        )
        await lake_view.create_lakeview_step(make_step("first step"))
        await lake_view.create_lakeview_step(make_step("second step"))

        self.assertEqual(lake_view.steps, ["first step", "second step"])
        # Third chat call is the second extract_task_in_step; its prompt must
        # carry the first step as <previous_step>, not "(none)".
        third_call_messages = lake_view.lakeview_llm_client.chat.call_args_list[2].kwargs[
            "messages"
        ]
        self.assertIn(
            "<previous_step>first step</previous_step>",
            third_call_messages[0].content,
        )


if __name__ == "__main__":
    unittest.main()
