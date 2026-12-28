# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT


import json
import logging
from dataclasses import dataclass

from trae_agent.tools.base import ToolCall, ToolCallArguments, ToolResult

logger = logging.getLogger(__name__)


def parse_tool_call_arguments(raw_arguments: str | None) -> ToolCallArguments:
    """Parse the JSON string a model emitted as tool-call arguments.

    Models occasionally emit truncated JSON (e.g. when generation stops at
    the token limit mid-call) or a JSON value that is not an object. Either
    used to crash the whole run: ``json.loads`` raised, or a list/str landed
    in ``ToolCall.arguments`` where every tool expects a dict. Fall back to
    empty arguments instead, so the tool reports its missing parameters and
    the model can retry the call on the next step.
    """
    if not raw_arguments:
        return {}
    try:
        parsed = json.loads(raw_arguments)
    except json.JSONDecodeError:
        logger.warning("Ignoring malformed tool-call arguments: %r", raw_arguments)
        return {}
    if not isinstance(parsed, dict):
        logger.warning("Ignoring non-object tool-call arguments: %r", raw_arguments)
        return {}
    return parsed


@dataclass
class LLMMessage:
    """Standard message format."""

    role: str
    content: str | None = None
    tool_call: ToolCall | None = None
    tool_result: ToolResult | None = None


@dataclass
class LLMUsage:
    """LLM usage format."""

    input_tokens: int
    output_tokens: int
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    reasoning_tokens: int = 0

    def __add__(self, other: "LLMUsage") -> "LLMUsage":
        return LLMUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_creation_input_tokens=self.cache_creation_input_tokens
            + other.cache_creation_input_tokens,
            cache_read_input_tokens=self.cache_read_input_tokens + other.cache_read_input_tokens,
            reasoning_tokens=self.reasoning_tokens + other.reasoning_tokens,
        )

    def __str__(self) -> str:
        return f"LLMUsage(input_tokens={self.input_tokens}, output_tokens={self.output_tokens}, cache_creation_input_tokens={self.cache_creation_input_tokens}, cache_read_input_tokens={self.cache_read_input_tokens}, reasoning_tokens={self.reasoning_tokens})"


@dataclass
class LLMResponse:
    """Standard LLM response format."""

    content: str
    usage: LLMUsage | None = None
    model: str | None = None
    finish_reason: str | None = None
    tool_calls: list[ToolCall] | None = None
