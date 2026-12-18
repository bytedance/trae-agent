# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import json
from pathlib import Path

import pytest

from evaluation.patch_selection.analysis import analyze_group


@pytest.mark.parametrize("invalid_first", [True, False])
def test_analyze_group_skips_truncated_statistics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, invalid_first: bool
) -> None:
    record = {"is_all_success": False, "is_all_failed": False, "is_success": 1}
    (tmp_path / "valid.json").write_text(json.dumps(record))
    (tmp_path / "partial.json").write_text("{")
    names = ["partial.json", "valid.json"]
    monkeypatch.setattr("os.listdir", lambda _: names if invalid_first else names[::-1])

    result = analyze_group(tmp_path, total_num_instances=2)

    assert result["total"] == 1
    assert result["completion_rate"] == 0.5
    assert result["success_selection"] == 1
    assert result["success_selection_in_need_to_select"] == 1
