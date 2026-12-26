# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import asyncio

import pytest

from trae_agent.agent.agent_basics import AgentExecution, AgentState, AgentStep, AgentStepState
from trae_agent.utils.cli.cli_console import ConsoleMode
from trae_agent.utils.cli.rich_console import RichCLIConsole, RichConsoleApp


def _make_app(mode: ConsoleMode) -> tuple[RichCLIConsole, RichConsoleApp]:
    console = RichCLIConsole(mode=mode)
    app = RichConsoleApp(console)
    console.app = app
    return console, app


@pytest.mark.parametrize(
    ("agent_state", "step_state"),
    [
        (AgentState.COMPLETED, AgentStepState.COMPLETED),
        (AgentState.ERROR, AgentStepState.ERROR),
    ],
)
async def test_run_mode_rich_console_exits_when_execution_finishes(
    agent_state: AgentState, step_state: AgentStepState
):
    console, app = _make_app(ConsoleMode.RUN)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.is_running

        execution = AgentExecution(
            task="test",
            steps=[],
            success=agent_state == AgentState.COMPLETED,
            agent_state=agent_state,
        )
        console.update_status(AgentStep(step_number=1, state=step_state), execution)
        await pilot.pause()

        assert not app.is_running


async def test_run_mode_rich_console_does_not_start_after_execution_finished():
    console = RichCLIConsole(mode=ConsoleMode.RUN)
    execution = AgentExecution(
        task="test", steps=[], success=True, agent_state=AgentState.COMPLETED
    )

    console.update_status(None, execution)
    await asyncio.wait_for(console.start(), timeout=1)

    assert console.should_exit


async def test_run_mode_rich_console_stays_open_while_execution_is_running():
    console, app = _make_app(ConsoleMode.RUN)
    async with app.run_test() as pilot:
        await pilot.pause()

        execution = AgentExecution(task="test", steps=[], agent_state=AgentState.RUNNING)
        console.update_status(AgentStep(step_number=1, state=AgentStepState.THINKING), execution)
        await pilot.pause()

        assert app.is_running


async def test_interactive_rich_console_stays_open_when_execution_finishes():
    console, app = _make_app(ConsoleMode.INTERACTIVE)
    async with app.run_test() as pilot:
        await pilot.pause()

        execution = AgentExecution(
            task="test", steps=[], success=True, agent_state=AgentState.COMPLETED
        )
        console.update_status(AgentStep(step_number=1, state=AgentStepState.COMPLETED), execution)
        await pilot.pause()

        assert app.is_running
