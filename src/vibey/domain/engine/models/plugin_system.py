# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class PluginSystem(StrEnum):
    """How a loop takes extensions beyond its plan."""

    SKILLS_CONTEXT = "skills-context"
    """vibey-skills context packets: text vibey writes into the plan, so any loop takes them."""
    CLAUDE_PLUGINS = "claude-plugins"
    """Claude Code's own plugin system, where a loop runs it."""
    VIBEY_BUNDLE = "vibey-bundle"
    """The person's locked capability snapshot as a loop that cannot run Claude Code's plugins
    takes it: its skills and plugin commands as text the loop retrieves, and its MCP servers; no
    hooks, no agents (design Decision 8; ADR-0092, as amended)."""
