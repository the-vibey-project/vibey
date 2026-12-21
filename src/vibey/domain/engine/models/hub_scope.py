# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class HubScope(StrEnum):
    """One kind of permission a paired device can hold. Stored by value."""

    VIEW = "view"
    """Read projects, status, gates, budgets, the queue, the ledger, loops, lanes, doctor."""
    ANSWER = "answer"
    """Answer a human gate that is not a spending decision."""
    SPEND = "spend"
    """Answer a gate whose answer spends money. Re-verified on every action."""
    RUN = "run"
    """Start, stop or wind down work."""
    BUMP = "bump"
    """Move a queued job to the front of its project's queue."""
    WORKFLOWS = "workflows"
    """Run a vibey command on the repository's GitHub-hosted runners (`vibey -w`, ADR-0085)."""
    ACP_SESSIONS = "acp_sessions"
    """Keep the principal's own ACP sessions on the hub: create one, append to its log (SP-ACP).
    A write, so `view` is not enough; granted by default to the agent principal only."""
    WEB = "web"
    """Search the web and read one public page through the hub (`/api/v1/web/*`, ADR-0102). The
    hub holds the Brave key and the fetch guards, and records each use on the ledger. A query and
    a URL leave the computer, so this is its own grant: the agent principal's by default, never a
    paired device's unless the host offers it."""
