"""Tests for the document structure checks.

The ``BROKEN_WRAPPER`` fixture reproduces the shape the agent documents had
before the wrapping fences were widened: a three-backtick wrapper around a
prompt that contains its own ```yaml block. It exists so the checker is known
to catch that regression rather than merely passing on documents that happen to
be fine.
"""

from __future__ import annotations

from pathlib import Path

from tools.check_docs import (
    check_fences,
    check_file_listing,
    check_prompt_wrapper,
    check_repo,
    document_headings,
    find_unterminated_fence,
    main,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

# A prompt wrapper that is too short: the wrapper opened on line 5 is closed by
# the inner block's ``` on line 11, so "## Your Role" becomes a document
# heading and the ``` on line 16 swallows the "## Usage" section.
BROKEN_WRAPPER = """# Requirements Agent

## System Prompt

```
You are the REQUIREMENTS AGENT.

```yaml
requirement:
  id: REQ-001
```

## Your Role

You validate requirements.
```

## Usage

Invoke this agent when starting work.
"""

# The same document with a four-backtick wrapper, which is what the agent
# documents now use.
FIXED_WRAPPER = BROKEN_WRAPPER.replace("\n```\nYou are", "\n````text\nYou are").replace(
    "You validate requirements.\n```\n", "You validate requirements.\n````\n"
)


def test_real_documents_are_sound():
    """The documents in this repository satisfy every structural check."""
    assert check_repo(REPO_ROOT) == []


def test_main_accepts_the_real_repository(capsys):
    assert main([str(REPO_ROOT)]) == 0
    assert "structurally sound" in capsys.readouterr().out


def test_main_defaults_to_its_own_repository(capsys):
    assert main([]) == 0
    assert "structurally sound" in capsys.readouterr().out


def test_main_reports_problems(tmp_path, capsys):
    (tmp_path / "doc.md").write_text(BROKEN_WRAPPER, encoding="utf-8")
    assert main([str(tmp_path)]) == 1
    assert "problem(s) found" in capsys.readouterr().err


def test_main_reports_a_directory_with_no_documents(tmp_path, capsys):
    assert main([str(tmp_path)]) == 1
    assert "no markdown documents found" in capsys.readouterr().err


def test_short_wrapper_leaks_prompt_headings():
    problems = check_prompt_wrapper("doc.md", BROKEN_WRAPPER)
    assert any("'Your Role'" in problem for problem in problems)
    assert any("too short" in problem for problem in problems)


def test_short_wrapper_swallows_the_trailing_section():
    """The "## Usage" heading is not a heading at all while the fence is short."""
    titles = [title for _, _, title in document_headings(BROKEN_WRAPPER)]
    assert "Usage" not in titles
    assert "Your Role" in titles


def test_wide_wrapper_keeps_prompt_headings_inside():
    assert check_prompt_wrapper("doc.md", FIXED_WRAPPER) == []
    titles = [title for _, _, title in document_headings(FIXED_WRAPPER)]
    assert titles == ["Requirements Agent", "System Prompt", "Usage"]


def test_short_wrapper_leaves_an_unterminated_fence():
    problems = check_fences("doc.md", BROKEN_WRAPPER)
    assert len(problems) == 1
    assert "doc.md:16" in problems[0]
    assert "never closed" in problems[0]


def test_wide_wrapper_closes_every_fence():
    assert check_fences("doc.md", FIXED_WRAPPER) == []
    assert find_unterminated_fence(FIXED_WRAPPER) is None


def test_check_repo_reports_both_failures_for_a_broken_document(tmp_path):
    (tmp_path / "a.md").write_text(BROKEN_WRAPPER, encoding="utf-8")
    problems = check_repo(tmp_path)
    assert any("never closed" in problem for problem in problems)
    assert any("leaked out" in problem for problem in problems)


def test_documents_without_a_system_prompt_are_not_constrained():
    text = "# Templates\n\n## Anything At All\n\nProse.\n"
    assert check_prompt_wrapper("templates.md", text) == []


def test_a_single_h1_is_required():
    text = "# One\n\n# Two\n\n## System Prompt\n\n````text\nx\n````\n"
    problems = check_prompt_wrapper("doc.md", text)
    assert any("exactly one H1" in problem for problem in problems)


def test_headings_inside_code_blocks_are_not_document_headings():
    text = "# Title\n\n```\n## Not A Heading\n```\n\n## Usage\n\nx\n"
    assert [title for _, _, title in document_headings(text)] == ["Title", "Usage"]


def test_closing_fence_may_be_longer_than_the_opening_fence():
    assert check_fences("doc.md", "```\ncode\n`````\n") == []


def test_tilde_fences_are_not_closed_by_backticks():
    fence = find_unterminated_fence("~~~\ncode\n```\n")
    assert fence is not None
    assert fence.line_no == 1


def test_a_closing_fence_may_not_carry_an_info_string():
    fence = find_unterminated_fence("```\ncode\n```yaml\n")
    assert fence is not None
    assert fence.line_no == 1


def test_an_inline_code_span_does_not_open_a_fence():
    assert check_fences("doc.md", "Use ```yaml``` for examples.\n") == []


def test_file_listing_accepts_paths_that_exist(tmp_path):
    (tmp_path / "orchestrator.md").write_text("x", encoding="utf-8")
    (tmp_path / "agents").mkdir()
    text = "# R\n\n## Files\n\n- `orchestrator.md` - the workflow\n- `agents/`\n"
    assert check_file_listing("README.md", text, tmp_path) == []


def test_file_listing_rejects_paths_that_do_not_exist(tmp_path):
    text = "# R\n\n## Files\n\n- `artifacts/` - templates\n"
    problems = check_file_listing("README.md", text, tmp_path)
    assert len(problems) == 1
    assert "'artifacts/'" in problems[0]


def test_file_listing_ignores_backticks_outside_the_files_section(tmp_path):
    text = "# R\n\n## Quick Start\n\nRun `nope.md`.\n\n## Files\n\nNothing.\n"
    assert check_file_listing("README.md", text, tmp_path) == []


def test_file_listing_ignores_paths_inside_code_blocks(tmp_path):
    text = "# R\n\n## Files\n\n```\n- `artifacts/`\n```\n"
    assert check_file_listing("README.md", text, tmp_path) == []
