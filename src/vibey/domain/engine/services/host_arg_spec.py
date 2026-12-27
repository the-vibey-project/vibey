# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.services.host_tools import HostTools
from vibey.domain.engine.services.interfaces.host_arg_spec_interface import HostArgSpecInterface


@dataclass(frozen=True, slots=True)
class HostArgSpec(HostArgSpecInterface):
    name: str
    kind: HostTools.ArgKind
    location: HostTools.ArgLocation
    description: str
    required: bool = False
    default: Any = None
    max_length: int = HostTools.MAX_STRING_CHARS
    min_value: int = 1
    max_value: int = HostTools.MAX_LEDGER_LIMIT

    def json_schema(self) -> dict[str, Any]:
        schema: dict[str, Any]
        if self.kind == "uuid":
            schema = {
                "type": "string",
                "format": "uuid",
                "pattern": HostTools.UUID_RE.pattern,
                "description": self.description,
            }
        elif self.kind == "str":
            schema = {
                "type": "string",
                "maxLength": self.max_length,
                "description": self.description,
            }
        elif self.kind == "str_list":
            schema = {
                "type": "array",
                "items": {"type": "string", "maxLength": HostTools.MAX_NAME_CHARS},
                "description": self.description,
            }
        elif self.kind == "int":
            schema = {
                "type": "integer",
                "minimum": self.min_value,
                "maximum": self.max_value,
                "description": self.description,
            }
        elif self.kind == "bool":
            schema = {
                "type": "boolean",
                "description": self.description,
            }
        else:
            schema = {
                "type": "object",
                "description": self.description,
            }
        if self.default is not None:
            schema["default"] = self.default
        return schema
