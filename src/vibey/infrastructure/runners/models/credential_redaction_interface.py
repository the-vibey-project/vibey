# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Callable

from vibey.infrastructure.runners.services.interfaces.run_cursor_interface import RunCursorInterface


class CredentialRedactionInterface:
    """The seams of the family's one credential redactor (`secret_text_redactor.py`)."""

    RunCursorFactory = Callable[[str, re.Pattern[str]], RunCursorInterface]

    """Makes a cursor over a text for one run pattern (a compiled `[class]*`)."""
