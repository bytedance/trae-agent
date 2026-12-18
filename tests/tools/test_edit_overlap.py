import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from trae_agent.tools import edit_tool, edit_tool_cli


class TestOverlappingEdits(unittest.TestCase):
    def test_overlapping_matches_are_ambiguous(self):
        for editor in (edit_tool, edit_tool_cli):
            with self.subTest(editor=editor), TemporaryDirectory() as directory:
                path = Path(directory) / "sample.txt"
                path.write_text("ababa")
                tool = editor.TextEditorTool()
                with self.assertRaisesRegex(editor.ToolError, "Multiple occurrences"):
                    tool.str_replace(path, "aba", "X")
                self.assertEqual(path.read_text(), "ababa")
                tool.str_replace(path, "abab", "X")
                self.assertEqual(path.read_text(), "Xa")

    def test_empty_pattern_cannot_insert_into_empty_file(self):
        for editor in (edit_tool, edit_tool_cli):
            with self.subTest(editor=editor), TemporaryDirectory() as directory:
                path = Path(directory) / "empty.txt"
                path.touch()
                with self.assertRaises(editor.ToolError):
                    editor.TextEditorTool().str_replace(path, "", "X")
                self.assertEqual(path.read_text(), "")
