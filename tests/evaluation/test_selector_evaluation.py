# SPDX-License-Identifier: MIT

from unittest.mock import patch

import pytest

from evaluation.patch_selection.trae_selector import selector_evaluation


@pytest.mark.parametrize(
    ("num_candidate", "expected_sizes"),
    [
        (6, [4, 2]),  # The final group must not include patches beyond the requested budget.
        (12, [4, 3]),  # A short input must not produce any empty groups.
    ],
)
def test_selector_vote_budget_matches_group_size(
    num_candidate: int, expected_sizes: list[int]
) -> None:
    candidate_log: dict = {
        "instance_id": "example",
        "issue": "Example issue",
        "patches": [f"patch-{i}" for i in range(7)],
        "regressions": [[f"test-{i}"] for i in range(7)],
        "success_id": [i % 2 for i in range(7)],
    }
    with patch.object(selector_evaluation, "run_instance_by_group") as run_group:
        selector_evaluation.run_instance(
            instance={"instance_id": "example"},
            candidate_log=candidate_log,
            output_path="",
            max_retry=1,
            num_candidate=num_candidate,
            tools_path="",
            statistics_path="",
            group_size=4,
            llm_config=None,
            max_turn=1,
            log_path="",
            patches_path="",
            majority_voting=True,
        )

    groups = [call.kwargs for call in run_group.call_args_list]
    assert [group["num_candidate"] for group in groups] == expected_sizes
    for group_id, group in enumerate(groups):
        assert group["group_id"] == group_id
        assert group["num_groups"] == len(expected_sizes)
        start = group_id * 4
        for key in ("patches", "regressions", "success_id"):
            assert (
                group["candidate_log"][key]
                == candidate_log[key][start : start + expected_sizes[group_id]]
            )
