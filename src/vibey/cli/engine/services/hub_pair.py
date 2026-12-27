# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final

import httpx
import typer

from vibey.cli.engine.services.hub_engine import HubEngine
from vibey.cli.engine.services.interfaces.hub_pair_interface import HubPairInterface
from vibey.infrastructure.engine.services.user_config_folder import UserConfigFolder

if TYPE_CHECKING:
    from vibey.cli.engine.services.hub_pair_command import HubPairCommand

type Transport = Callable[..., httpx.Client]


class HubPair(HubPairInterface):
    """`vibey hub pair | devices | revoke`: the host's side of pairing (ADR-0068). `start`,
    `stop` and `status` for the hub itself live in `hub_engine.py` and are registered below.

    These commands talk to the hub `vibey serve` is running, as the host: they read where it
    listens from `<state_dir>/serving.json` and present the host token beside it. `pair`
    asks for a 6-digit offer of the scopes named (at least one; deny by default) and shows
    it as a QR code the device scans, with the code and the URI in text beneath. `devices`
    lists who is paired; `revoke` refuses a device from its next request.

    Over a declared LAN the hub serves its own certificate, and these commands trust exactly
    that certificate (the file in the state directory) and nothing else.

    The host token is the most powerful credential the hub has, so where it goes is never decided by
    a file a project could have written (SP-ACP Task 11a): `[hub]` -- the state folder holding the
    token and the runtime record -- comes from the person's own `vibey.toml`, in their configuration
    folder, never the folder the command runs in. The token goes only to this computer's loopback,
    by the fixed literal `HUB_TARGETS.loopback_address` gives the record's host, unless the person
    names a private-network address literal with `--host` (a hub bound to a LAN address with
    `vibey serve --host 192.168.x.y` listens only there). A LAN address is used only when the
    person's own record says the hub is bound there (or binds every address and this computer holds
    that one) and the hub serves its own certificate: the request is https, verified against that
    certificate alone, and never follows a redirect. Every check comes before the token is read;
    anything else is refused before anything is sent.
    """

    EXIT_NOT_RUNNING: Final = 3

    """The exit code when no hub is running to talk to."""

    WILDCARDS: Final = frozenset({"0.0.0.0", "::"})  # nosec B104 - compared, never bound

    HOST_HELP: Final = (
        "The hub's address on your network, for a hub `vibey serve --host` bound to one: a "
        "private-network address literal (10/8, 172.16/12, 192.168/16, 100.64/10, fc00::/7). "
        "Without it the host token goes only to this computer's loopback."
    )

    @staticmethod
    def own_config() -> Path:
        """The person's own `vibey.toml`, in their configuration folder.

        Module-level by design: the default of `HubPairCommand`'s `config_path` seam, kept here so
        the test suite can stand another in for the developer's own file."""
        return UserConfigFolder().vibey_toml()

    @staticmethod
    def _render_qr(uri: str) -> str | None:
        """The QR code for `uri`, as terminal text, or `None` without `segno` (the `hub`
        extra). Module-level by design: the default of `HubPairCommand`'s `qr` seam."""
        try:
            import segno
        except ImportError:
            return None
        lines: list[str] = []
        for row in segno.make(uri, error="m").matrix_iter(scale=1, border=2):
            lines.append("".join("██" if cell else "  " for cell in row))
        return "\n".join(lines)

    @classmethod
    @functools.cache
    def hub_pair(cls) -> HubPairCommand:
        from vibey.cli.engine.services.hub_pair_command import HubPairCommand

        return HubPairCommand()

    hub_app = typer.Typer(
        help="Start, stop and ask about the hub; pair devices with it, list them, revoke them "
        "(ADR-0068).",
        no_args_is_help=True,
    )

    hub_app.command("status")(HubEngine.status)

    hub_app.command("start")(HubEngine.start)

    hub_app.command("stop")(HubEngine.stop)

    @staticmethod
    @hub_app.command("pair")
    def pair(
        scope: Annotated[
            list[str],
            typer.Option(
                "--scope",
                help="A scope to grant: view, answer, spend, run or bump. Repeat for more; "
                "at least one.",
            ),
        ],
        host: Annotated[str | None, typer.Option("--host", help=HubPair.HOST_HELP)] = None,
    ) -> None:
        """Show a QR code and a 6-digit code a device claims within two minutes."""
        HubPair.hub_pair().pair(scope, host)

    @staticmethod
    @hub_app.command("devices")
    def devices(
        host: Annotated[str | None, typer.Option("--host", help=HubPair.HOST_HELP)] = None,
    ) -> None:
        """List the paired devices."""
        HubPair.hub_pair().devices(host)

    @staticmethod
    @hub_app.command("revoke")
    def revoke(
        device_id: Annotated[str, typer.Argument(help="The device to revoke.")],
        host: Annotated[str | None, typer.Option("--host", help=HubPair.HOST_HELP)] = None,
    ) -> None:
        """Revoke a device: refused from its next request."""
        HubPair.hub_pair().revoke(device_id, host)
