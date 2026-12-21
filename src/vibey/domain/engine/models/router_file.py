# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class RouterFile(StrEnum):
    """Agent guidance surfaces, including qwenloop's local-agent router."""

    CLAUDE = "CLAUDE.md"
    AGENTS = "AGENTS.md"
    CURSOR = "CURSOR.md"
    GEMINI = "GEMINI.md"
    QWEN = "QWEN.md"
