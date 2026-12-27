# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class RabbitMqUnreachable(RuntimeError):
    """The management API could not be reached at all: no answer, not an HTTP error. The
    message names the kind of failure and never the URL's credentials (#1108 review)."""
