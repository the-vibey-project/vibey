# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class LocalToken:
    """The host's own key to the hub, and the file that says where a running hub listens.

    **The local token.** A process on the host -- the CLI, a client, the desktop
    app -- reaches the hub with `Authorization: Bearer <token>`, where the token is the
    content of `<state_dir>/token`. The file is created on first run with 32 random bytes,
    mode 0600 in a 0700 directory, so only the account that runs vibey can read it: holding
    it proves the caller is that account, which is exactly who may already run every
    `vibey` command. It grants the host principal every scope, and nothing that
    `NEVER_FROM_THE_HUB` names, since no route offers those at all. A device on the network
    never sees it; devices pair instead (ADR-0067).

    **The run key.** `<state_dir>/run.key` holds 32 random bytes, created once the same way
    and under the same checks as the token. The hub mints the request ids of the commands it
    sends to the workflows under it, so a device may read back only the runs it started
    (`vibey/domain/run_ownership.py`, ADR-0085). It never leaves the host.

    **The runtime file.** `<state_dir>/serving.json` records the address and port a running
    hub is bound to and its process id, so `vibey doctor` can say whether a running hub's
    exposure is declared. It is removed when the hub stops cleanly; a stale one (no such
    process) is reported as stale, never as a running hub.
    """

    TOKEN_FILE: Final = "token"

    RUN_KEY_FILE: Final = "run.key"

    AGENT_TOKEN_FILE: Final = "agent.token"

    RUNTIME_FILE: Final = "serving.json"

    TOKEN_BYTES: Final = 32

    RUN_KEY_BYTES: Final = 32
