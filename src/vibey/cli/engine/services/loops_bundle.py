# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Annotated, Final

import typer

from vibey.cli.engine.services.interfaces.loops_bundle_interface import LoopsBundleInterface
from vibey.infrastructure.engine.services.snapshot_pruner import SnapshotPruner

if TYPE_CHECKING:
    from vibey.cli.engine.services.loops_bundle_commands import LoopsBundleCommands


class LoopsBundle(LoopsBundleInterface):
    """`vibey loops marketplace | plugin | mcp | skills | snapshots`: what every loop is given
    (SP-LOOPS Task 7; design Decisions 1, 3 and 9; ADR-0103).

    - `marketplace add NAME SOURCE [--ref REF]` declares a marketplace in `[loops]`; nothing is
      fetched. `marketplace update [NAME]` fetches, checks and locks it (`vibey` re-hashes the one that
      ships in the wheel), and with no name does the shipped one and every declared one.
      `marketplace list` says what the lock holds of each, fetching and hashing nothing.
    - `plugin add NAME@MARKETPLACE` and `plugin remove NAME` change `[loops] plugins` (the research
      default, `currency-research@vibey`, is written out the first time).
    - `mcp add NAME --local -- CMD...` (the argv stored exactly, never through a shell) or
      `--remote URL` (`https://` only) adds an MCP server; `mcp list` prints them.
    - `skills list` resolves the bundle as a run would, from the lock, with no network, and removes
      the listing's own snapshot afterwards; on a fresh install it lists the research skills.
    - `snapshots prune` removes finished runs' snapshots older than an age.

    **Whose files.** Every command reads and writes only the person's own `vibey.toml`
    (`bootstrap.acp_user_config`, the one `UserConfigFolder.vibey_toml()`) and the store beside it
    (`<their configuration folder>/loops`), never the folder it runs in, which may be a cloned
    repository's. Only `marketplace update` of a git source reaches the network. A change is checked
    whole with the bundle's own rule (`BundleSpec.from_mapping`, the reader every run uses) before it
    is written, through the one table writer (`TomlTrustedTableWriter`: every byte outside `[loops]`
    kept, 0600, atomic); a source and a ref are checked with `MarketplaceSourceRule` first.

    **What a terminal sees.** Text that came from a marketplace or a remote -- skill names and
    descriptions, skipped rows, git's last words -- is made one safe line with the resolver's own
    cleaner (`SafeText`) before it is printed; `--json` prints the values as they are, typed.

    Exit codes: 0 done; 1 a fetch, lock or run check failed, or nothing to act on; 2 a name, source,
    ref, URL or command vibey refuses; 78 the person's `vibey.toml` cannot be read or rewritten (a
    rewrite that would drop a comment prints the table to paste instead).
    Declared by `interfaces/loops_bundle_interface.py::LoopsBundleCommandsInterface`.
    """

    TABLE: Final = "loops"

    EXIT_FAILED: Final = 1

    EXIT_USAGE: Final = 2

    EXIT_CONFIG: Final = 78

    LINE_CHARS: Final = 300

    """The most of one marketplace- or remote-supplied text a printed line carries."""

    DESCRIPTION_CHARS: Final = 120

    """The most of a skill description `skills list` prints (`--json` has all the run carries)."""

    DAY_SECONDS: Final = 86_400

    LOCKED: Final = "locked"

    NOT_LOCKED: Final = "not locked"

    STALE: Final = "lock pins another source or ref"

    SHIPPED_FIRST: Final = "locks itself at first use"

    SHIPPED_AGAIN: Final = "locks itself again at next use (a new release)"

    @classmethod
    @functools.cache
    def loops_bundle(cls) -> LoopsBundleCommands:
        from vibey.cli.engine.services.loops_bundle_commands import LoopsBundleCommands

        return LoopsBundleCommands()

    """What the commands below run. Annotated with the interface so `mypy --strict` checks the class
against its declared seam."""

    AsJson = Annotated[bool, typer.Option("--json", help="Print JSON for a program instead.")]

    marketplace_app = typer.Typer(
        help="Marketplaces a loop's plugins come from: add, update (fetch and lock), list."
    )

    plugin_app = typer.Typer(help="Plugins every loop is given, written name@marketplace.")

    mcp_app = typer.Typer(help="MCP servers every loop is given: local (stdio) or remote (https).")

    skills_app = typer.Typer(help="The skills a run would get, from the lock, with no network.")

    snapshots_app = typer.Typer(help="Each run's verified copy of its plugins.")

    @staticmethod
    @marketplace_app.command("add")
    def marketplace_add_cmd(
        name: Annotated[str, typer.Argument(help="A plain name: letters, digits, '.', '_', '-'.")],
        source: Annotated[
            str,
            typer.Argument(
                help="An https:// or ssh:// URL, user@host:path, or an absolute folder."
            ),
        ],
        ref: Annotated[
            str | None, typer.Option("--ref", help="The branch, tag or commit to pin (git only).")
        ] = None,
    ) -> None:
        """Declare a marketplace in your own vibey.toml; nothing is fetched until `update`."""
        raise typer.Exit(LoopsBundle.loops_bundle().marketplace_add(name, source, ref))

    @staticmethod
    @marketplace_app.command("update")
    def marketplace_update_cmd(
        name: Annotated[
            str | None,
            typer.Argument(help="One marketplace (`vibey` is the shipped one); none for all."),
        ] = None,
    ) -> None:
        """Fetch, check and lock a marketplace: the only command that reaches the network."""
        raise typer.Exit(LoopsBundle.loops_bundle().marketplace_update(name))

    @staticmethod
    @marketplace_app.command("list")
    def marketplace_list_cmd(as_json: LoopsBundle.AsJson = False) -> None:
        """Each marketplace and what the lock holds of it; fetches and hashes nothing."""
        raise typer.Exit(LoopsBundle.loops_bundle().marketplace_list(as_json=as_json))

    @staticmethod
    @plugin_app.command("add")
    def plugin_add_cmd(
        spec: Annotated[str, typer.Argument(metavar="NAME@MARKETPLACE", help="The plugin to add.")],
    ) -> None:
        """Give every loop a plugin from a declared marketplace."""
        raise typer.Exit(LoopsBundle.loops_bundle().plugin_add(spec))

    @staticmethod
    @plugin_app.command("remove")
    def plugin_remove_cmd(
        name: Annotated[str, typer.Argument(help="The plugin's name, without @marketplace.")],
    ) -> None:
        """Stop giving every loop a plugin (the research default included)."""
        raise typer.Exit(LoopsBundle.loops_bundle().plugin_remove(name))

    @staticmethod
    @mcp_app.command("add")
    def mcp_add_cmd(
        name: Annotated[str, typer.Argument(help="A plain name for the server.")],
        command: Annotated[
            list[str] | None,
            typer.Argument(help="After --, the local server's command and arguments, as given."),
        ] = None,
        local: Annotated[
            bool, typer.Option("--local", help="A stdio server run from the command after --.")
        ] = False,
        remote: Annotated[
            str | None, typer.Option("--remote", help="An https:// URL of a remote server.")
        ] = None,
        env_allow: Annotated[
            list[str] | None,
            typer.Option("--env-allow", help="A variable a local server keeps (repeatable)."),
        ] = None,
    ) -> None:
        """Give every loop an MCP server: --local -- CMD ARG... or --remote URL."""
        raise typer.Exit(
            LoopsBundle.loops_bundle().mcp_add(
                name, local=local, remote=remote, command=command or [], env_allow=env_allow or []
            )
        )

    @staticmethod
    @mcp_app.command("list")
    def mcp_list_cmd(as_json: LoopsBundle.AsJson = False) -> None:
        """The MCP servers in your own vibey.toml."""
        raise typer.Exit(LoopsBundle.loops_bundle().mcp_list(as_json=as_json))

    @staticmethod
    @skills_app.command("list")
    def skills_list_cmd(as_json: LoopsBundle.AsJson = False) -> None:
        """The skills a run would get, resolved from the lock with no network."""
        raise typer.Exit(LoopsBundle.loops_bundle().skills_list(as_json=as_json))

    @staticmethod
    @snapshots_app.command("prune")
    def snapshots_prune_cmd(
        older_than_days: Annotated[
            int,
            typer.Option("--older-than-days", min=1, help="Remove run snapshots older than this."),
        ] = SnapshotPruner.DEFAULT_AGE_DAYS,
    ) -> None:
        """Remove finished runs' snapshots past an age, under your own store only."""
        raise typer.Exit(LoopsBundle.loops_bundle().snapshots_prune(older_than_days))
