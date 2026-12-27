# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WebPage:
    """One fetched page as plain text: untrusted, cleaned of terminal control, at most the bound."""

    url: str
    """Where the page was read from, after any redirect."""
    hosts: tuple[str, ...]
    """Every host the fetch reached, in order: the first, then each redirect's."""
    title: str
    text: str
    truncated: bool
    content_type: str
