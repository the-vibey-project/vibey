# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh gates`: read the graduated gate ladder (`[gates]` in .vibey-gh.toml).

`level` prints `$GITHUB_OUTPUT` lines for a CI job: the level an event earns and the shards the
suite is split into. Each shard is self-describing (`2/4`), so a matrix can never run a count
that disagrees with its rows. `list` prints the ladder for a person.

The integration and release branch names come from `[branches]`, the one place they are
declared. Exit status 2 when the declaration cannot be read or used, never a guess.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.gate_ladder_service import GateLadderService
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.gates_command_interface import (
    GatesCommandInterface,
)


class GatesCommand(GatesCommandInterface):
    """Implements `GatesCommandInterface`."""

    def level(self, root: Path, *, event: str, base_ref: str) -> int:
        ladder, declared = self._read(root)
        branches = declared.get("branches", {})
        level = ladder.level_for(
            event,
            base_ref,
            integration=str(branches.get("integration", "develop")),
            release=str(branches.get("release", "main")),
        )
        print(f"level={level}")
        for name, count in (
            ("test", ladder.ladder.test_shards),
            ("compat", ladder.ladder.compatibility_shards),
        ):
            specs = [f"{index}/{count}" for index in range(1, count + 1)]
            print(f"{name}_shards={json.dumps(specs, separators=(',', ':'))}")
        return 0

    def list_levels(self, root: Path, *, level: str) -> int:
        ladder, _ = self._read(root)
        if level:
            print("\n".join(ladder.check_ids(level)))
            return 0
        for declared in ladder.ladder.levels:
            print(f"{declared.name}: {', '.join(declared.adds)}")
        return 0

    @staticmethod
    def _read(root: Path) -> tuple[GateLadderService, dict[str, Any]]:
        with (root / GateLadderService.FILE).open("rb") as handle:
            declared = tomllib.load(handle)
        return GateLadderService.parse(declared), declared

    # ------------------------------------------------------------------ the command line

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument("action", choices=("level", "list"), help="what to read")
        parser.add_argument("--event", default="", help="the GitHub event, or a git hook name")
        parser.add_argument("--base-ref", default="", help="the branch a pull request merges into")
        parser.add_argument("--level", default="", help="`list` one level with all it runs")
        parser.add_argument("--checkout", type=Path, help="the repository root (default: here)")
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        root = (args.checkout or InfrastructureGhConfig.find_root()).resolve()
        command = cls()
        try:
            if args.action == "level":
                return command.level(root, event=args.event, base_ref=args.base_ref)
            return command.list_levels(root, level=args.level)
        except (OSError, ValueError) as exc:
            print(f"vibey-gh: gates: {exc}", file=sys.stderr)
            return 2
