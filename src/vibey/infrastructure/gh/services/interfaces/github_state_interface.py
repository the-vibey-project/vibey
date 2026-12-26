# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GithubState` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )


@runtime_checkable
class GithubStateInterface(Protocol):
    @staticmethod
    def gh_json(*args: str) -> Any: ...

    @staticmethod
    def marker_pattern(marker: str) -> re.Pattern[str]:
        """The regex that finds one automation's state payload and nothing else's."""
        ...

    @staticmethod
    def parse_payload(
        comments: Sequence[dict[str, Any] | str], pattern: re.Pattern[str]
    ) -> dict[str, Any] | None:
        """The newest valid payload, ignoring ordinary or malformed comments."""
        ...

    @staticmethod
    def render_body(marker: str, payload: dict[str, Any], heading: str, summary: str) -> str: ...

    @staticmethod
    def repository() -> str:
        """The `owner/name` every `gh` call is given explicitly rather than inferring."""
        ...

    @staticmethod
    def upsert_comment(
        number: int,
        body: str,
        comments: Sequence[dict[str, Any]],
        pattern: re.Pattern[str],
        *,
        subject: str = ...,
        error: str = ...,
        forge: ForgeAdapterInterface | None = ...,
    ) -> None:
        """Create the state comment, or edit the existing one in place."""
        ...
