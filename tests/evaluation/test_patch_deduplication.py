# SPDX-License-Identifier: MIT

from evaluation.patch_selection.trae_selector.utils import clean_patch


def test_selector_keeps_identical_edits_at_different_locations() -> None:
    first = "--- a/one.py\n+++ b/one.py\n@@ -2 +2 @@\n-return False\n+return True\n"
    other_file = first.replace("one.py", "two.py")
    other_line = first.replace("-2 +2", "-9 +9")

    assert len({clean_patch(patch) for patch in (first, other_file, other_line)}) == 3


def test_selector_preserves_leading_operators_in_added_code() -> None:
    addition = "--- a/one.py\n+++ b/one.py\n@@ -2 +2 @@\n-old_value\n++value\n"
    plain = addition.replace("\n++value", "\n+value")

    assert clean_patch(addition) != clean_patch(plain)


def test_selector_ignores_context_and_comments_on_the_same_edit() -> None:
    minimal = "--- a/one.py\n+++ b/one.py\n@@ -2 +2 @@\n-return False\n+return True\n"
    with_context = "--- a/one.py\n+++ b/one.py\n@@ -1,2 +1,2 @@\n # comment\n-return False\n+return True  # fixed\n"

    assert clean_patch(minimal) == clean_patch(with_context)
