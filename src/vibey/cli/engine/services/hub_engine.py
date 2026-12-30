# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Annotated, Final

import typer

from vibey.cli.engine.services.interfaces.hub_engine_interface import HubEngineInterface
from vibey.infrastructure.engine.services.hub_gateway import HubGateway

if TYPE_CHECKING:
    from vibey.cli.engine.services.hub_engine_command import HubEngineCommand


class HubEngine(HubEngineInterface):
    """`vibey hub start | stop | status`: the one hub on this computer, from a command (#1186).

    Every hub client offers the same three actions -- start, stop, status -- and they all end
    up here, so a client and a terminal agree on one rule:

    - **There is one hub per user.** `vibey serve` refuses to start a second (it holds
      `<state_dir>/serve.lock`), and `start` here is idempotent: a hub that already runs is
      reported, not duplicated.
    - **Closing a UI never stops the hub.** `start` launches it detached, in its own session,
      with its output in `<state_dir>/hub.log`. Only `stop` ends it, and `stop` sends SIGTERM
      so the hub shuts down cleanly and clears its own record. It never sends SIGKILL; a hub
      that is slow to stop is reported as still stopping.

    - **Your own hub, never a folder's** (SP-ACP Task 11a). `[hub]` -- the state folder, so the
      tokens, the record and the lock -- comes from your own `vibey.toml`, in your configuration
      folder (`bootstrap.acp_user_config`), never the folder the command runs in, which may be a
      cloned repository's. `start` launches `vibey serve` in that configuration folder, so the hub
      reads the same `[hub]`.
    - **A signal goes only to the hub's lock holder.** Whether a hub runs is read from
      `<state_dir>/serving.json` (the hub's record) and asked of the hub's own lock,
      `<state_dir>/serve.lock` (`ServeLock.held_by`), never of a pid alone, which may have been
      reused or planted: a record whose lock nobody holds is stale, one whose lock another process
      holds is refused (exit 1), and `stop` signals only the process that holds the lock and wrote
      the pid the record names. A record naming pid -1, 0 or 1, or a port outside 1..65535, is
      malformed (`LocalTokenStore.serving`).
    - **A hub starting over a stale record is starting** (SP-ACP Task 11b). A hub takes its lock
      before it replaces an earlier hub's record, so for a moment the lock's holder and the record
      disagree. When the holder has not written its pid yet, or the record's pid is no longer alive,
      that is a hub starting, not a conflict: `status` says so (exit 3), `stop` signals nothing
      (exit 1), and `start` waits for that hub instead of launching another. A live pid in the
      record and another pid on the lock is still refused as a disagreement (exit 1).
    """

    EXIT_NOT_RUNNING: Final = 3

    """The exit code of `status` when no hub runs, as `vibey hub pair` uses for the same fact."""

    LOG_FILE: Final = HubGateway.HUB_LOG_FILE

    POLL_SECONDS: Final = 0.1

    DEFAULT_TIMEOUT: Final = 15.0

    @classmethod
    @functools.cache
    def hub_engine(cls) -> HubEngineCommand:
        from vibey.cli.engine.services.hub_engine_command import HubEngineCommand

        return HubEngineCommand()

    @staticmethod
    def status(
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help="Print one JSON object for a program: how to reach the hub, never a token.",
            ),
        ] = False,
    ) -> None:
        """Say whether the hub runs on this computer, and where. Exit 3 when it does not."""
        HubEngine.hub_engine().status(as_json)

    @staticmethod
    def start(
        timeout: Annotated[
            float, typer.Option("--timeout", help="Seconds to wait for the hub to come up.")
        ] = DEFAULT_TIMEOUT,
    ) -> None:
        """Start the hub in the background if none runs. Closing a UI never stops it."""
        HubEngine.hub_engine().start(timeout)

    @staticmethod
    def stop(
        timeout: Annotated[
            float, typer.Option("--timeout", help="Seconds to wait for the hub to stop.")
        ] = DEFAULT_TIMEOUT,
    ) -> None:
        """Stop the hub cleanly (SIGTERM). It is never forced."""
        HubEngine.hub_engine().stop(timeout)
