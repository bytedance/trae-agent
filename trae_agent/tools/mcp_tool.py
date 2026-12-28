from typing import override

import mcp

from .base import Tool, ToolCallArguments, ToolExecResult, ToolParameter


class MCPTool(Tool):
    def __init__(self, client, tool: mcp.types.Tool, model_provider: str | None = None):
        super().__init__(model_provider)
        self.client = client
        self.tool = tool

    @override
    def get_model_provider(self) -> str | None:
        return self._model_provider

    @override
    def get_name(self) -> str:
        return self.tool.name

    @override
    def get_description(self) -> str:
        # The MCP SDK models the tool description as optional.
        return self.tool.description or ""

    @override
    def get_parameters(self) -> list[ToolParameter]:
        # For OpenAI models, all parameters must be required=True
        # For other providers, optional parameters can have required=False
        def schema_type(prop: dict) -> str | list[str]:
            # "type" is optional in JSON Schema: a property may be {}, carry
            # only a description/enum, or express its type through a union.
            declared = prop.get("type")
            if isinstance(declared, (str, list)):
                return declared
            for key in ("anyOf", "oneOf", "allOf"):
                for variant in prop.get(key) or []:
                    if isinstance(variant, dict):
                        variant_type = variant.get("type")
                        if isinstance(variant_type, str) and variant_type != "null":
                            return variant_type
            return "string"

        def properties_to_parameter():
            parameters = []
            inputSchema = self.tool.inputSchema or {}
            required = inputSchema.get("required", [])
            properties = inputSchema.get("properties", {})
            for name, prop in properties.items():
                if not isinstance(prop, dict):
                    prop = {}
                tool_para = ToolParameter(
                    name=name,
                    type=schema_type(prop),
                    items=prop.get("items"),
                    description=prop.get("description") or "",
                    enum=prop.get("enum"),
                    required=name in required,
                )
                parameters.append(tool_para)
            return parameters

        return properties_to_parameter()

    @override
    async def execute(self, arguments: ToolCallArguments) -> ToolExecResult:
        try:
            output = await self.client.call_tool(self.get_name(), arguments)
            if output.isError:
                return ToolExecResult(output=None, error=output.content[0].text)
            else:
                return ToolExecResult(output=output.content[0].text)

        except Exception as e:
            return ToolExecResult(error=f"Error running mcp tool: {e}", error_code=-1)
