# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.domain.engine.services.llm_tooling import LlmTooling


@dataclass(frozen=True, slots=True)
class ClientTooling:
    """What the caller found on disk for one client.

    `entry` is the state of its `vibey` entry, `entry_detail` where it is or why it is missing
    or refused (a refusal carries the snippet to paste); `plugin_installed` whether Claude
    Code records `vibey@vibey`; `skill_at` where the skill was found, if anywhere; and
    `skill_install` the exact command that puts the skill in place for a client vibey cannot
    reach through a plugin.
    """

    entry: LlmTooling.EntryState
    entry_detail: str
    plugin_installed: bool = False
    skill_at: str | None = None
    skill_install: str = ""
