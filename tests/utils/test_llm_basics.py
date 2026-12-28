# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

"""Tests for parse_tool_call_arguments."""

from trae_agent.utils.llm_clients.llm_basics import parse_tool_call_arguments


def test_valid_object_arguments_are_parsed():
    assert parse_tool_call_arguments('{"command": "ls", "restart": false}') == {
        "command": "ls",
        "restart": False,
    }


def test_empty_arguments_become_empty_dict():
    assert parse_tool_call_arguments("") == {}
    assert parse_tool_call_arguments(None) == {}


def test_truncated_json_becomes_empty_dict():
    # Generation stopped at the token limit in the middle of the call.
    assert parse_tool_call_arguments('{"command": "ls -la /very/long/path') == {}


def test_non_object_json_becomes_empty_dict():
    assert parse_tool_call_arguments("[1, 2]") == {}
    assert parse_tool_call_arguments('"just a string"') == {}
    assert parse_tool_call_arguments("123") == {}
    assert parse_tool_call_arguments("null") == {}
