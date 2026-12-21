# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class HubTls:
    """The certificate and key files `uvicorn` serves with, and the pinned fingerprint."""

    cert_path: Path
    key_path: Path
    fingerprint: str
