# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any, Literal

from vibey.infrastructure.claudeloop.services.interfaces.tool_approval_interface import (
    ToolApprovalInterface,
)


class ToolApproval(ToolApprovalInterface):
    """Tool approval gate for Manual permission mode — never blocks on stdin."""

    Decision = Literal["allow", "deny"]

    @staticmethod
    def _summarize_input(tool_input: dict[str, Any]) -> str:
        text = str(tool_input)
        if len(text) > 200:
            return text[:197] + "..."
        return text
