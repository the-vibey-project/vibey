# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`conversation.yml` is installed here, or `.vibey-gh.toml` says why not (#145, #1590).

vibey-gh ships a mention-answering workflow. This repository may run it or decline it, but
a silent absence reads as an oversight and gets "fixed" by the next pass, so the decline is
written beside the `workflows` list it is left out of and names a record that exists.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / ".vibey-gh.toml"
WORKFLOW = "conversation.yml"
RECORD = re.compile(r"docs/[\w./-]+\.md")


class ConversationDecision:
    """What is wrong with the way a configuration treats the conversation workflow."""

    def __init__(self, config: str, exists: Callable[[str], bool]) -> None:
        self.config = config
        self.exists = exists

    def comments(self) -> str:
        """The comment lines of the `[install]` table, joined."""
        lines: list[str] = []
        inside = False
        for line in self.config.splitlines():
            if line.startswith("["):
                inside = line.strip() == "[install]"
            elif inside and line.startswith("#"):
                lines.append(line)
        return "\n".join(lines)

    def problem(self) -> str:
        """Empty when the workflow is installed, or declined with a record that exists."""
        workflows = tomllib.loads(self.config).get("install", {}).get("workflows", [])
        if WORKFLOW in workflows:
            if self.exists(f".github/workflows/{WORKFLOW}"):
                return ""
            return "it is declared and has not been rendered"
        comments = self.comments()
        if WORKFLOW not in comments:
            return "it is absent from [install] workflows and no comment there says why"
        # Only the paragraph that names the workflow may supply its record.
        paragraphs = re.split(r"(?m)^#\s*$", comments)
        declined = "\n".join(text for text in paragraphs if WORKFLOW in text)
        if not any(self.exists(path) for path in RECORD.findall(declined)):
            return "the reason for its absence names no record that exists"
        return ""


def in_repository(path: str) -> bool:
    return (REPO / path).is_file()


def test_the_conversation_workflow_is_installed_or_declined() -> None:
    decision = ConversationDecision(CONFIG.read_text(encoding="utf-8"), in_repository)
    assert decision.problem() == "", f"{WORKFLOW}: {decision.problem()}"


def test_a_silent_absence_is_caught() -> None:
    config = '[install]\n# about merge-train.yml\nworkflows = ["merge-train.yml"]\n'
    assert "no comment" in ConversationDecision(config, lambda path: True).problem()


def test_a_comment_in_another_table_does_not_decline_it() -> None:
    config = "[other]\n# conversation.yml: docs/a.md\n[install]\nworkflows = []\n"
    assert "no comment" in ConversationDecision(config, lambda path: True).problem()


def test_a_decline_needs_a_record_that_exists() -> None:
    config = "[install]\n# conversation.yml is left out: docs/a.md\n#\n# see docs/b.md\n"
    assert ConversationDecision(config, {"docs/a.md"}.__contains__).problem() == ""
    assert "no record" in ConversationDecision(config, {"docs/b.md"}.__contains__).problem()


def test_a_declared_workflow_must_be_rendered() -> None:
    config = f'[install]\nworkflows = ["{WORKFLOW}"]\n'
    assert ConversationDecision(config, lambda path: True).problem() == ""
    assert "not been rendered" in ConversationDecision(config, lambda path: False).problem()
