# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.qwenloop.models.capacity_kind import CapacityKind
from vibey.domain.qwenloop.models.run_status import RunStatus
from vibey.domain.qwenloop.services.interfaces.model_support_interface import ModelSupportInterface


class ModelSupport(ModelSupportInterface):
    """Pure model, capacity, and run state."""

    EXIT_CODE_WIND_DOWN = 75

    DONE_MARKER = "QWENLOOP_TASK_FULLY_COMPLETE"

    CODING_TOOL_NAMES: tuple[str, ...] = (
        "read_file",
        "write_file",
        "edit_file",
        "shell",
        "outline",
        "search",
        "find",
        "open_file",
        "web_search",
        "web_fetch",
        "mcp_list",
        "mcp_call",
        "skills_list",
        "skill_read",
    )

    @staticmethod
    def terminal_status(capacity: CapacityKind, completion_claimed: bool) -> RunStatus:
        """Capacity rejection always outranks a completion claim."""
        if capacity is not CapacityKind.AVAILABLE:
            return RunStatus.FAILED
        return RunStatus.COMPLETED if completion_claimed else RunStatus.RUNNING
