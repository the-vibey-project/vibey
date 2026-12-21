# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class UnprocessableReason(StrEnum):
    UNREADABLE = "unreadable"
    NO_PDF_FOUND = "no_pdf_found"
    TOO_LARGE = "too_large"
    TYPE_UNSUPPORTED = "type_unsupported"
