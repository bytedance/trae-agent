# Copyright (c) 2026 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import asyncio
import os
import shlex
from pathlib import Path

import pytest

from trae_agent.tools.base import ToolCall, ToolExecutor
from trae_agent.tools.bash_tool import BashTool


async def wait_for_file(path: Path):
    async with asyncio.timeout(5):
        while not path.exists():
            await asyncio.sleep(0.01)


@pytest.mark.skipif(os.name == "nt", reason="Uses POSIX shell syntax")
@pytest.mark.parametrize("cancel_at", ["output", "drain"])
async def test_cancelled_command_requires_restart(tmp_path, monkeypatch, cancel_at):
    tool = BashTool()
    executor = ToolExecutor([tool])
    started, release, finished = (tmp_path / name for name in ("started", "release", "finished"))
    command = (
        f"touch {shlex.quote(str(started))}; "
        f"for i in {{1..100}}; do [ -f {shlex.quote(str(release))} ] && break; sleep 0.05; done; "
        f"printf 'FIRST\\n'; touch {shlex.quote(str(finished))}"
    )
    entered_drain = asyncio.Event()

    async def call(call_id, arguments):
        return await executor.execute_tool_call(ToolCall("bash", call_id, arguments))

    try:
        assert (await call("START", {"command": "true"})).success
        session = tool._session
        assert session is not None and session._process is not None
        writer = session._process.stdin
        assert writer is not None
        if cancel_at == "drain":
            original_drain = writer.drain

            async def paused_drain():
                await original_drain()
                entered_drain.set()
                await asyncio.Future()

            monkeypatch.setattr(writer, "drain", paused_drain)
        active = asyncio.create_task(call("FIRST", {"command": command}))
        try:
            await wait_for_file(started)
            if cancel_at == "drain":
                async with asyncio.timeout(5):
                    await entered_drain.wait()
        finally:
            active.cancel()
            with pytest.raises(asyncio.CancelledError):
                await active
            if cancel_at == "drain":
                monkeypatch.setattr(writer, "drain", original_drain)
            release.touch()
        await wait_for_file(finished)
        # Ensure the old command's completion banner has arrived before the
        # next invocation. The caller need not be concurrent to see stale data.
        async with asyncio.timeout(5):
            while b"bash-command-exit-0-banner" not in session._process.stdout._buffer:
                await asyncio.sleep(0.01)
        result = await call("SECOND", {"command": "sleep 0.5; printf 'SECOND\\n'"})
        assert result.call_id == "SECOND"
        assert not result.success, result
        assert "restart" in result.error
        assert (await call("RESTART", {"restart": True})).success
        third = await call("THIRD", {"command": "printf 'THIRD\\n'"})
        assert third.success and third.result == "THIRD"
    finally:
        release.touch(exist_ok=True)
        if started.exists():
            await wait_for_file(finished)
        await executor.close_tools()


@pytest.mark.skipif(os.name == "nt", reason="Uses POSIX shell syntax")
async def test_timeout_still_requires_restart(monkeypatch):
    tool = BashTool()
    try:
        assert (await tool.execute({"command": "true"})).error_code == 0
        assert tool._session is not None
        monkeypatch.setattr(tool._session, "_timeout", 0.01)
        result = await tool.execute({"command": "sleep 0.05"})
        assert result.error_code != 0 and "timed out" in result.error
        result = await tool.execute({"command": "true"})
        assert result.error_code != 0 and "restart" in result.error
        await asyncio.sleep(0.1)
        assert (await tool.execute({"restart": True})).error_code == 0
        assert (await tool.execute({"command": "echo fresh"})).output == "fresh"
    finally:
        await tool.close()
