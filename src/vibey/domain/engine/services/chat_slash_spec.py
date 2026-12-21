# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.services.interfaces.chat_slash_spec_interface import ChatSlashSpecInterface


@dataclass(frozen=True, slots=True)
class ChatSlashSpec(ChatSlashSpecInterface):
    slash: str
    usage: str
    title: str
    description: str
    tool_name: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "slash": self.slash,
            "usage": self.usage,
            "title": self.title,
            "description": self.description,
            "tool_name": self.tool_name,
        }
