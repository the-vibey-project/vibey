# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CliSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import argparse
from typing import Protocol, runtime_checkable


@runtime_checkable
class CliSupportInterface(Protocol):
    @staticmethod
    def cmd_list(args: argparse.Namespace) -> int: ...

    @staticmethod
    def cmd_install(args: argparse.Namespace) -> int: ...

    @staticmethod
    def cmd_path(_args: argparse.Namespace) -> int: ...

    @staticmethod
    def cmd_marketplace(_args: argparse.Namespace) -> int: ...

    @staticmethod
    def cmd_index_build(args: argparse.Namespace) -> int: ...

    @staticmethod
    def cmd_index_inspect(args: argparse.Namespace) -> int: ...

    @staticmethod
    def cmd_search(args: argparse.Namespace) -> int: ...

    @staticmethod
    def cmd_packet(args: argparse.Namespace) -> int: ...

    @staticmethod
    def cmd_evaluate(args: argparse.Namespace) -> int: ...

    @staticmethod
    def build_parser() -> argparse.ArgumentParser: ...

    @staticmethod
    def main(argv: list[str] | None = ...) -> int: ...

    @staticmethod
    def deprecated_alias_main(argv: list[str] | None = ...) -> int:
        """Entry point for the legacy ``vibe-skills`` console script."""
        ...
