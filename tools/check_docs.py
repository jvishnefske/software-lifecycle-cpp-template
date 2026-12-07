#!/usr/bin/env python3
"""Structural checks for the agent prompt documents.

Each agent document wraps a whole system prompt in one fenced block, and that
prompt contains its own ```yaml and ```cpp examples. CommonMark cannot nest
fences of the same length, so the wrapper has to be longer than anything it
contains. When it is not, the wrapper closes at the first inner fence: the
prompt's own headings leak out as document headings and the trailing section is
swallowed by a fence that never closes. These checks pin that failure down so a
renderer-visible regression cannot land again.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Iterator
from pathlib import Path

FENCE = re.compile(r"^(?P<indent> {0,3})(?P<marker>`{3,}|~{3,})(?P<info>.*)$")
HEADING = re.compile(r"^(?P<hashes>#{1,6})\s+(?P<title>.*?)\s*#*\s*$")

#: Heading that introduces the wrapped system prompt.
SYSTEM_PROMPT = "System Prompt"

#: The only ``##`` headings an agent document may expose at document level.
#: Everything else belongs inside the wrapped prompt.
ALLOWED_SECTIONS = frozenset({SYSTEM_PROMPT, "Usage", "Multi-Agent Invocation Pattern"})

#: Paths named in the README's file listing are checked against the repo.
FILES_SECTION = "Files"
BACKTICKED = re.compile(r"`([^`]+)`")


class Fence:
    """An open fenced code block."""

    def __init__(self, line_no: int, marker: str) -> None:
        self.line_no = line_no
        self.char = marker[0]
        self.length = len(marker)

    def closed_by(self, marker: str, info: str) -> bool:
        """A closing fence matches the char, is at least as long, has no info."""
        return (
            marker[0] == self.char and len(marker) >= self.length and not info.strip()
        )


def _opens_fence(match: re.Match[str]) -> bool:
    """A backtick fence's info string may not itself contain a backtick.

    This is what keeps an inline code span such as ``` ```yaml``` ``` from
    being read as the start of a code block.
    """
    return not (match["marker"][0] == "`" and "`" in match["info"])


def walk(text: str) -> Iterator[tuple[int, str, Fence | None]]:
    """Yield ``(line_no, line, fence)`` for every line of *text*.

    *fence* is ``None`` for lines CommonMark treats as markdown and the open
    :class:`Fence` for lines that are literal code content; the fence delimiter
    lines themselves are reported as markdown. A fence that is never closed
    runs to the end of the document, which is what a renderer does -- use
    :func:`find_unterminated_fence` to detect that case.
    """
    open_fence: Fence | None = None
    for line_no, line in enumerate(text.split("\n"), start=1):
        match = FENCE.match(line)
        if open_fence is None:
            if match and _opens_fence(match):
                open_fence = Fence(line_no, match["marker"])
            yield line_no, line, None
        elif match and open_fence.closed_by(match["marker"], match["info"]):
            open_fence = None
            yield line_no, line, None
        else:
            yield line_no, line, open_fence


def find_unterminated_fence(text: str) -> Fence | None:
    """Return the fence left open at the end of *text*, if any."""
    last: Fence | None = None
    for _, _, fence in walk(text):
        last = fence
    return last


def document_headings(text: str) -> list[tuple[int, int, str]]:
    """Return ``(line_no, level, title)`` for headings outside code blocks."""
    headings = []
    for line_no, line, fence in walk(text):
        if fence is not None:
            continue
        match = HEADING.match(line)
        if match:
            headings.append((line_no, len(match["hashes"]), match["title"]))
    return headings


def check_fences(name: str, text: str) -> list[str]:
    """Every fenced block must be closed before the end of the document."""
    fence = find_unterminated_fence(text)
    if fence is None:
        return []
    return [
        f"{name}:{fence.line_no}: code fence opened here is never closed, so "
        f"everything below it is swallowed by the code block"
    ]


def check_prompt_wrapper(name: str, text: str) -> list[str]:
    """An agent document exposes only its title and the allowed sections.

    A wrapper fence too short to hold the prompt's own code blocks shows up
    here as the prompt's internal headings appearing at document level.
    """
    headings = document_headings(text)
    if not any(title == SYSTEM_PROMPT for _, level, title in headings if level >= 2):
        return []

    problems = []
    h1s = [title for _, level, title in headings if level == 1]
    if len(h1s) != 1:
        problems.append(f"{name}: expected exactly one H1, found {len(h1s)}")

    problems += [
        f"{name}:{line_no}: heading {title!r} leaked out of the system prompt "
        f"block; the wrapping fence is too short to contain the prompt's own "
        f"code fences"
        for line_no, level, title in headings
        if level >= 2 and title not in ALLOWED_SECTIONS
    ]
    return problems


def check_file_listing(name: str, text: str, root: Path) -> list[str]:
    """Paths named in the README's file listing must exist."""
    problems = []
    in_section = False
    for line_no, line, fence in walk(text):
        if fence is not None:
            continue
        heading = HEADING.match(line)
        if heading:
            in_section = heading["title"] == FILES_SECTION
            continue
        if not in_section:
            continue
        problems += [
            f"{name}:{line_no}: file listing names {path!r}, which does not exist"
            for path in BACKTICKED.findall(line)
            if not (root / path.rstrip("/")).exists()
        ]
    return problems


def check_repo(root: Path) -> list[str]:
    """Run every check over the documents in *root*."""
    docs = sorted(root.glob("*.md"))
    if not docs:
        return [f"{root}: no markdown documents found"]

    problems = []
    for doc in docs:
        name = doc.name
        text = doc.read_text(encoding="utf-8")
        problems += check_fences(name, text)
        problems += check_prompt_wrapper(name, text)
        if name == "README.md":
            problems += check_file_listing(name, text, root)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root",
        nargs="?",
        default=Path(__file__).resolve().parent.parent,
        type=Path,
        help="repository root to check (default: the repository this lives in)",
    )
    args = parser.parse_args(argv)

    problems = check_repo(args.root)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        print(f"\n{len(problems)} problem(s) found", file=sys.stderr)
        return 1
    print(f"documents in {args.root} are structurally sound")
    return 0


if __name__ == "__main__":
    sys.exit(main())
