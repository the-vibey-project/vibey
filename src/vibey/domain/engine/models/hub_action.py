# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class HubAction(StrEnum):
    """Everything the hub can be asked to do. Each needs one scope (`REQUIRED_SCOPE`)."""

    READ = "read"
    ANSWER_GATE = "answer_gate"
    ANSWER_SPEND_GATE = "answer_spend_gate"
    RUN_WORK = "run_work"
    BUMP_JOB = "bump_job"
    RUN_ON_WORKFLOWS = "run_on_workflows"
    READ_ACP_SESSIONS = "read_acp_sessions"
    """List the principal's own ACP sessions and read a session's log back (SP-ACP)."""
    RECORD_ACP_SESSION = "record_acp_session"
    """Create an ACP session, or append to its log (a close is an append). Only the principal
    that created a session reads or writes it."""
    WEB_SEARCH = "web_search"
    """Search the web through the hub's local-first search (SearXNG first, Brave only as its
    backup)."""
    WEB_FETCH = "web_fetch"
    """Read one public page through the hub's guarded fetch."""
