# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.bootstrap.models.field_rule import FieldRule


@dataclass(frozen=True)
class MessageSchema:
    fields: tuple[FieldRule, ...]
    counter_namespace: str = "queue_message"
