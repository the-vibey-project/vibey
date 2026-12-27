# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of `domain/capabilities.py`: what a run's locked capability snapshot gives one
session (SP-LOOPS Phase 4, Task 4)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class AppliedCapabilitiesInterface(Protocol):
    digest: str

    plugin_dirs: tuple[str, ...]

    skills: tuple[str, ...]

    mcp_servers: Mapping[str, Mapping[str, object]]

    disallowed_tools: tuple[str, ...]

    add_dirs: tuple[str, ...]

    system_prompt_append: str

    notices: tuple[str, ...]

    instruction_files: tuple[str, ...]

    def event_payload(self) -> dict[str, object]:
        """The `capabilities.applied` event: the digest, counts and names only."""
        ...
