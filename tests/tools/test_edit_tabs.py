from pathlib import Path

import pytest

from trae_agent.tools.edit_tool import TextEditorTool
from trae_agent.tools.edit_tool_cli import TextEditorTool as CliTextEditorTool


@pytest.mark.parametrize("editor", [TextEditorTool, CliTextEditorTool])
async def test_edit_preserves_makefile_recipes(editor, tmp_path: Path):
    path = tmp_path / "Makefile"
    path.write_text("build:\n\t@echo first\n\t@echo second\n")
    tool = editor()

    result = await tool.execute(
        {"command": "str_replace", "path": str(path), "old_str": "first", "new_str": "changed"}
    )
    assert not result.error
    assert path.read_text() == "build:\n\t@echo changed\n\t@echo second\n"

    result = await tool.execute(
        {"command": "insert", "path": str(path), "insert_line": 2, "new_str": "\t@echo added"}
    )
    assert not result.error
    assert path.read_text() == "build:\n\t@echo changed\n\t@echo added\n\t@echo second\n"


@pytest.mark.parametrize("editor", [TextEditorTool, CliTextEditorTool])
async def test_replace_distinguishes_tabs_from_spaces(editor, tmp_path: Path):
    path = tmp_path / "mixed.txt"
    path.write_text("\titem\n        item\n")
    tool = editor()
    view = await tool.execute({"command": "view", "path": str(path)})
    assert "\t\titem\n" in view.output

    result = await tool.execute(
        {
            "command": "str_replace",
            "path": str(path),
            "old_str": "\titem",
            "new_str": "\tupdated",
        }
    )
    assert not result.error
    assert path.read_text() == "\tupdated\n        item\n"
