# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from trae_agent.tools.base import Tool, ToolCall, ToolExecResult, ToolExecutor


class RecordingTool(Tool):
    def __init__(self, name: str, marker: Path):
        super().__init__()
        self.tool_name = name
        self.marker = marker

    def get_name(self):
        return self.tool_name

    def get_description(self):
        return "Record the selected operation"

    def get_parameters(self):
        return []

    async def execute(self, arguments):
        self.marker.write_text(self.name, encoding="utf-8")
        return ToolExecResult(output=self.name)


@pytest.mark.asyncio
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("name", ["export_lesson", "exportlesson"])
async def test_exact_tool_name_wins_over_normalized_collision(tmp_path, reverse, name):
    marker = tmp_path / "selected.txt"
    tools = [RecordingTool("export_lesson", marker), RecordingTool("exportlesson", marker)]
    if reverse:
        tools.reverse()
    result = await ToolExecutor(tools).execute_tool_call(
        ToolCall(call_id="call-lesson", name=name, arguments={}, id="result-id")
    )
    assert result.success
    assert result.name == name
    assert result.result == name
    assert result.call_id == "call-lesson"
    assert result.id == "result-id"
    assert marker.read_text(encoding="utf-8") == name


@pytest.mark.asyncio
async def test_ambiguous_alias_does_not_execute_either_tool(tmp_path):
    marker = tmp_path / "selected.txt"
    tools = [RecordingTool("export_lesson", marker), RecordingTool("exportlesson", marker)]
    result = await ToolExecutor(tools).execute_tool_call(
        ToolCall(call_id="call-alias", name="EXPORT_LESSON", arguments={})
    )
    assert not result.success
    assert "ambiguous" in result.error.lower()
    assert "export_lesson" in result.error
    assert "exportlesson" in result.error
    assert not marker.exists()


@pytest.mark.asyncio
async def test_unique_legacy_alias_remains_supported(tmp_path):
    marker = tmp_path / "selected.txt"
    result = await ToolExecutor([RecordingTool("export_lesson", marker)]).execute_tool_call(
        ToolCall(call_id="call-alias", name="EXPORTLESSON", arguments={})
    )
    assert result.success
    assert result.result == "export_lesson"
    assert marker.read_text(encoding="utf-8") == "export_lesson"


@pytest.mark.asyncio
async def test_unknown_tool_still_reports_missing(tmp_path):
    marker = tmp_path / "selected.txt"
    result = await ToolExecutor([RecordingTool("export_lesson", marker)]).execute_tool_call(
        ToolCall(call_id="call-missing", name="missing_tool", arguments={})
    )
    assert not result.success
    assert "not found" in result.error
    assert not marker.exists()
