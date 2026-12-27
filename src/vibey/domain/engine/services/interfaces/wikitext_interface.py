# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from typing import Protocol, runtime_checkable


@runtime_checkable
class WikitextInterface(Protocol):
    def plain(self, wikitext: str) -> str:
        """The readable text of one article's wikitext."""
        ...
