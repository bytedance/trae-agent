# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from trae_agent.agent import Agent
from trae_agent.agent.trae_agent import TraeAgent
from trae_agent.tools.base import ToolCall
from trae_agent.utils.config import Config, ModelConfig, ModelProvider, TraeAgentConfig
from trae_agent.utils.llm_clients.llm_basics import LLMResponse
from trae_agent.utils.trajectory_recorder import TrajectoryRecorder


class TestPatchGeneration(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.llm_client_patcher = patch("trae_agent.agent.base_agent.LLMClient")
        self.mock_llm_client = self.llm_client_patcher.start()
        self.mock_llm_client.return_value.client = MagicMock()
        self.addCleanup(self.llm_client_patcher.stop)

        self.config = TraeAgentConfig(
            allow_mcp_servers=[],
            mcp_servers_config={},
            max_steps=3,
            model=ModelConfig(
                model="test-model",
                model_provider=ModelProvider(api_key="test-key", provider="anthropic"),
                temperature=0,
                top_p=1,
                top_k=0,
                parallel_tool_calls=False,
                max_retries=1,
            ),
            tools=["str_replace_based_edit_tool", "task_done"],
        )
        self.agent = TraeAgent(self.config)

    def _git(self, root: Path, *args: str) -> str:
        return subprocess.check_output(
            [
                "git",
                "-c",
                "core.autocrlf=false",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "user.name=Test User",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                f"core.hooksPath={root / 'hooks'}",
                *args,
            ],
            cwd=root,
            text=True,
        )

    def _create_repository(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self._git(root, "init", "-q")
        (root / "README.md").write_text("base\n")
        self._git(root, "add", "README.md")
        self._git(root, "commit", "-qm", "base")
        return directory, root

    def test_git_diff_includes_untracked_file(self):
        _, root = self._create_repository()
        (root / "README.md").write_text("updated\n")
        (root / "src").mkdir()
        (root / "src" / "new_module.py").write_text("VALUE = 42\n")
        self.agent.project_path = str(root)

        patch_text = self.agent.get_git_diff()

        self.assertIn("diff --git a/README.md b/README.md", patch_text)
        self.assertIn("diff --git a/src/new_module.py b/src/new_module.py", patch_text)
        self.assertIn("new file mode 100644", patch_text)
        self.assertIn("+VALUE = 42", patch_text)

        with tempfile.TemporaryDirectory() as clone_directory:
            clone_root = Path(clone_directory) / "clone"
            self._git(root.parent, "clone", "-q", str(root), str(clone_root))
            patch_file = Path(clone_directory) / "change.patch"
            patch_file.write_bytes(patch_text.encode())
            subprocess.run(
                ["git", "-c", "core.autocrlf=false", "apply", "--check", str(patch_file)],
                cwd=clone_root,
                check=True,
                capture_output=True,
            )

    def test_git_diff_omits_ignored_untracked_file(self):
        _, root = self._create_repository()
        (root / ".gitignore").write_text("ignored.log\n")
        (root / "ignored.log").write_text("do not export\n")
        self.agent.project_path = str(root)

        patch_text = self.agent.get_git_diff()

        self.assertIn("diff --git a/.gitignore b/.gitignore", patch_text)
        self.assertNotIn("diff --git a/ignored.log b/ignored.log", patch_text)
        self.assertNotIn("do not export", patch_text)

    def test_git_diff_excludes_agent_output_artifacts(self):
        _, root = self._create_repository()
        (root / "src.py").write_text("VALUE = 42\n")
        patch_file = root / "result.patch"
        patch_file.write_text("partial patch\n")
        trajectory_file = root / "trajectory.json"
        recorder = TrajectoryRecorder(str(trajectory_file))
        recorder.save_trajectory()
        self.agent.set_trajectory_recorder(recorder)
        self.agent.project_path = str(root)
        self.agent.patch_path = str(patch_file)

        patch_text = self.agent.get_git_diff()

        self.assertIn("diff --git a/src.py b/src.py", patch_text)
        self.assertNotIn("result.patch", patch_text)
        self.assertNotIn("trajectory.json", patch_text)

    async def test_created_file_is_exported_and_satisfies_must_patch(self):
        directory, root = self._create_repository()
        (root / "src").mkdir()
        new_file = root / "src" / "new_module.py"
        patch_path = Path(directory.name) / "result.patch"
        trajectory_path = Path(directory.name) / "trajectory.json"
        self.mock_llm_client.return_value.provider.value = "anthropic"
        agent = Agent(
            "trae_agent",
            Config(trae_agent=self.config),
            trajectory_file=str(trajectory_path),
        )
        agent.agent.llm_client.chat.side_effect = [
            LLMResponse(
                content="",
                tool_calls=[
                    ToolCall(
                        name="str_replace_based_edit_tool",
                        call_id="edit-1",
                        arguments={
                            "command": "create",
                            "path": str(new_file),
                            "file_text": "VALUE = 42\n",
                        },
                    )
                ],
            ),
            LLMResponse(
                content="Created the new module.",
                tool_calls=[ToolCall(name="task_done", call_id="done-1", arguments={})],
            ),
        ]

        execution = await agent.run(
            "Add a new module",
            {
                "project_path": str(root),
                "issue": "Create src/new_module.py",
                "must_patch": "true",
                "patch_path": str(patch_path),
            },
        )

        self.assertTrue(execution.success)
        self.assertEqual(len(execution.steps), 2)
        self.assertTrue(new_file.exists())
        patch_text = patch_path.read_text()
        self.assertIn("diff --git a/src/new_module.py b/src/new_module.py", patch_text)
        self.assertIn("+VALUE = 42", patch_text)
        self.assertNotIn("result.patch", patch_text)
        trajectory = json.loads(trajectory_path.read_text())
        self.assertEqual(trajectory["task"], "Add a new module")
        self.assertTrue(trajectory["success"])
        self.assertEqual(len(trajectory["agent_steps"]), 2)


if __name__ == "__main__":
    unittest.main()
