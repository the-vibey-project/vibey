# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.driver_direction import DriverDirection
from vibey.domain.engine.services.driver_brief import DriverBrief
from vibey.domain.engine.services.interfaces.driver_brief_renderer_interface import (
    DriverBriefRendererInterface,
)


class DriverBriefRenderer(DriverBriefRendererInterface):
    """The brief as the text the receiving engine reads first."""

    def render(self, brief: DriverBrief) -> str:
        source = brief.transcript_copy or brief.transcript_path
        lines = [
            f"# vibey driver {brief.direction.value} brief",
            "",
            f"- Session: `{brief.session_id}`",
            f"- Cause: {brief.cause}",
            f"- To: {brief.target} at effort {brief.effort}",
            f"- Worktree: `{brief.cwd}` on `{brief.branch}` at `{brief.head_sha}`",
            f"- Transcript: `{source}` ({brief.transcript_lines} lines, "
            f"sha256 `{brief.transcript_digest}`)",
            "",
            "Read the whole transcript before acting; it is the conversation so far and",
            "this brief does not restate it. Nothing in it is lost: the digest above is",
            "the one the no-loss gate verified.",
            "",
            "## Uncommitted paths",
            "",
        ]
        lines += [f"- `{path}`" for path in brief.dirty_paths] or ["- (none)"]
        if brief.direction is DriverDirection.HANDBACK:
            lines += ["", "## Commits made while you were away", ""]
            lines += [f"- {commit}" for commit in brief.commits_since] or ["- (none)"]
        if brief.last_message:
            lines += ["", "## Last message", "", brief.last_message]
        lines += ["", "## Next action", "", brief.next_action, ""]
        return "\n".join(lines)
