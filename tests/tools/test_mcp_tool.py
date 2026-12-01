import json
import unittest
from unittest.mock import AsyncMock, MagicMock

import pytest
from mcp.server import Server
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import TextContent
from mcp.types import Tool as MCPToolDefinition
from trae_agent.tools.base import ToolCallArguments, ToolExecResult
from trae_agent.tools.mcp_tool import MCPTool


class TestMCPTool(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # simulate a tool schema
        self.mock_tool = MagicMock()
        self.mock_tool.name = "test_tool"
        self.mock_tool.description = "A test tool"
        self.mock_tool.inputSchema = {
            "required": ["param1"],
            "properties": {
                "param1": {"type": "string", "description": "First parameter"},
                "param2": {"type": "integer", "description": "Second parameter"},
            },
        }

        # simulate client side
        self.mock_client = MagicMock()
        self.tool = MCPTool(self.mock_client, self.mock_tool, model_provider="test_provider")

    def test_get_name(self):
        self.assertEqual(self.tool.get_name(), "test_tool")

    def test_get_description(self):
        self.assertEqual(self.tool.get_description(), "A test tool")

    def test_get_model_provider(self):
        self.assertEqual(self.tool.get_model_provider(), "test_provider")

    def test_get_parameters(self):
        params = self.tool.get_parameters()
        self.assertEqual(len(params), 2)
        self.assertTrue(any(p.name == "param1" and p.required for p in params))
        self.assertTrue(any(p.name == "param2" and not p.required for p in params))

    async def test_execute_success(self):
        mock_response = MagicMock()
        mock_response.isError = False
        mock_response.content = [MagicMock(text="Execution successful")]
        self.mock_client.call_tool = AsyncMock(return_value=mock_response)

        arguments = ToolCallArguments(arguments={"param1": "value", "param2": 123})
        result: ToolExecResult = await self.tool.execute(arguments)

        self.assertIsNone(result.error)
        self.assertEqual(result.output, "Execution successful")

    async def test_execute_failure(self):
        mock_response = MagicMock()
        mock_response.isError = True
        mock_response.content = [MagicMock(text="Something went wrong")]
        self.mock_client.call_tool = AsyncMock(return_value=mock_response)

        arguments = ToolCallArguments(arguments={"param1": "value"})
        result: ToolExecResult = await self.tool.execute(arguments)

        self.assertIsNone(result.output)
        self.assertEqual(result.error, "Something went wrong")

    async def test_execute_exception(self):
        self.mock_client.call_tool = AsyncMock(side_effect=RuntimeError("Tool crashed"))

        arguments = ToolCallArguments(arguments={"param1": "value"})
        result: ToolExecResult = await self.tool.execute(arguments)

        self.assertIn("Error running mcp tool", result.error)
        self.assertEqual(result.error_code, -1)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provider,limit_type,required,value,should_error,expected",
    [
        ("openai", "integer", False, None, False, {"query": "lesson"}),
        ("openai", ["integer", "null"], False, None, False, {"query": "lesson", "limit": None}),
        ("openai", "integer", True, None, True, None),
        ("test_provider", "integer", False, None, True, None),
        ("openai", "integer", False, 0, False, {"query": "lesson", "limit": 0}),
    ],
)
async def test_openai_optional_null_placeholders_use_server_defaults(
    provider, limit_type, required, value, should_error, expected
):
    server = Server("lesson-search")
    seen = []
    definition = MCPToolDefinition(
        name="search_lessons",
        description="Search lesson material",
        inputSchema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Query"},
                "limit": {"type": limit_type, "description": "Maximum results", "default": 3},
            },
            "required": ["query", "limit"] if required else ["query"],
        },
    )

    @server.list_tools()
    async def list_tools():
        return [definition]

    @server.call_tool()
    async def call_tool(name, arguments):
        seen.append(arguments)
        return [TextContent(type="text", text=json.dumps({"limit": arguments.get("limit", 3)}))]

    arguments = {"query": "lesson", "limit": value}
    original = arguments.copy()
    async with create_connected_server_and_client_session(server) as client:
        discovered = (await client.list_tools()).tools[0]
        result = await MCPTool(client, discovered, model_provider=provider).execute(arguments)
    assert arguments == original
    if should_error:
        assert result.error is not None
        assert seen == []
    else:
        assert result.error is None
        assert seen == [expected]
        assert json.loads(result.output)["limit"] == expected.get("limit", 3)


if __name__ == "__main__":
    unittest.main()
