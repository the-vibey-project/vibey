# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.web_hit import WebHit


@dataclass(frozen=True, slots=True)
class WebSearchAnswer:
    """One query's results and the backend that answered (`searxng`, or `brave`, the backup);
    `notice` is the once-per-hub-process sentence said when this was the first query to Brave."""

    hits: tuple[WebHit, ...]
    backend: str
    notice: str | None = None
