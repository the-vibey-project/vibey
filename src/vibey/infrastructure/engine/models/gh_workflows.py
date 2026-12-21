# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class GhWorkflows:
    """GhRemoteWorkflowForge: the real `RemoteWorkflowForge`, over the `gh` CLI (ADR-0085).

    `vibey -w <command>` dispatches `.github/workflows/vibey-remote.yml` with the command line as
    JSON and a request id, finds the run by the name that id gives it, and downloads the report
    the run hands back as its `vibey-result` artifact. `gh` must be installed and logged in
    (`gh auth login`), or given `GH_TOKEN`; the token needs `actions: write` on the repository to
    dispatch and `actions: read` to follow.

    `gh` runs with an environment built from its own declaration, never copied from vibey's:
    the worker's database DSN and engine keys never reach a child that talks to the forge.
    """

    GH_CLI_ENV_ALLOW: Final[tuple[str, ...]] = (
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GH_ENTERPRISE_TOKEN",
        "GITHUB_ENTERPRISE_TOKEN",
        "GH_HOST",
        "GH_CONFIG_DIR",
        "GH_PROMPT_DISABLED",
    )

    RESULT_ARTIFACT: Final[str] = "vibey-result"

    RESULT_FILE: Final[str] = "result.json"

    FIND_LIMIT: Final[int] = 50
