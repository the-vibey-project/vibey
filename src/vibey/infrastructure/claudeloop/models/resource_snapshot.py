# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ResourceSnapshot:
    attachments: list[str] = field(default_factory=list)
    folders: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    plugins: list[str] = field(default_factory=list)
    connectors: dict[str, Any] = field(default_factory=dict)
    github: dict[str, Any] = field(default_factory=dict)
    web_search: bool = False
    deep_research: bool = False
    permission_mode: str = "bypass"
    cwd: str | None = None
    cli_system_prompt_append: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "attachments": list(self.attachments),
            "folders": list(self.folders),
            "skills": list(self.skills),
            "plugins": list(self.plugins),
            "connectors": dict(self.connectors),
            "github": dict(self.github),
            "web_search": self.web_search,
            "deep_research": self.deep_research,
            "permission_mode": self.permission_mode,
            "cwd": self.cwd,
            "cli_system_prompt_append": self.cli_system_prompt_append,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ResourceSnapshot:
        return cls(
            attachments=[str(x) for x in data.get("attachments", [])],
            folders=[str(x) for x in data.get("folders", [])],
            skills=[str(x) for x in data.get("skills", [])],
            plugins=[str(x) for x in data.get("plugins", [])],
            connectors=dict(data.get("connectors") or {}),
            github=dict(data.get("github") or {}),
            web_search=bool(data.get("web_search", False)),
            deep_research=bool(data.get("deep_research", False)),
            permission_mode=str(data.get("permission_mode") or "bypass"),
            cwd=data.get("cwd"),
            cli_system_prompt_append=str(data.get("cli_system_prompt_append") or ""),
        )
