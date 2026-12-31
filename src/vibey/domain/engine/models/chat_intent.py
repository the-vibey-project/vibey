# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.hub_chat import HubChat


@dataclass(frozen=True, slots=True)
class ChatIntent:
    kind: HubChat.IntentKind
    tool_name: str | None = None
    project_id: UUID | None = None
    gate_id: UUID | None = None
    answer: Mapping[str, Any] | None = None
    raw_answer: str | None = None
    name: str | None = None
    intake: str = ""
    text: str | None = None
    reason: str = ""
    dry_run: bool = True
    build: bool = False
    no_deploy: bool = False
