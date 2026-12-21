# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class RuntimeProblem(StrEnum):
    """Why `ContainerRuntime.vet` refuses a runtime; each value is how a refusal says it."""

    UNTRUSTED_PLACE = "is not podman or docker in one of vibey's trusted folders"
    LEADS_OUTSIDE = "leads outside vibey's trusted folders"
    GONE = "is not there"
    NOT_EXECUTABLE = "is not an executable file"
    SHARED_WRITE = "is writable by anyone but its owner"
    FOREIGN_OWNER = "belongs to someone else"
