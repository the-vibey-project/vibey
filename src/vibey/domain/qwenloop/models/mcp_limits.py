# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class McpLimits:
    """How the MCP client treats the servers a run reaches (SP-LOOPS Phase 5, R5, R6, R13).
    Declared here with defaults and overridable from the config file's `[mcp]` table
    (sub-doctrine 12.c)."""

    # Seconds any one MCP request may take before its session is ended.
    request_timeout_seconds: float = 60.0
    # How many times a session that died is started again in one run; after that the server
    # answers that it is unavailable for the rest of the run. 0 never restarts one.
    restarts: int = 1
    # Seconds a stdio server is given to exit once its stdin is closed, before its process
    # group is killed.
    close_grace_seconds: float = 2.0
    # `tools/call` requests each remote server may take in one run. 0 calls none.
    remote_calls_per_session: int = 64
    # Tools read from one server's listing, `nextCursor` pages included; the listing says when
    # a server reaches it.
    max_tools: int = 1024
