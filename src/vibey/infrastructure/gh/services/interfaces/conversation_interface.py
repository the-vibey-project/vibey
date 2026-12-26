# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Conversation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.conversation_config import ConversationConfig
    from vibey.infrastructure.gh.models.conversation_state import ConversationState
    from vibey.infrastructure.gh.models.evaluation import Evaluation
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.github_state_interface import (
        GithubStateInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.interaction_policy_interface import (
        InteractionPolicyInterface,
    )


@runtime_checkable
class ConversationInterface(Protocol):
    @staticmethod
    def parse_state(comments: list[dict[str, Any]]) -> ConversationState | None: ...

    @staticmethod
    def state_body(state: ConversationState, summary: str) -> str: ...

    @staticmethod
    def mentions(body: str, trigger: str) -> bool:
        """Whether a comment addresses the automation."""
        ...

    @staticmethod
    def matched_trigger(body: str, policy: ConversationConfig) -> str:
        """The handle the comment addressed: the trigger, else the first legacy handle, else ""."""
        ...

    @staticmethod
    def request_of(body: str, trigger: str) -> str:
        """The text after the mention, bounded and flattened, for logging and summaries."""
        ...

    @staticmethod
    def comment_identity(comment: dict[str, Any]) -> str:
        """One stable identity for a comment, whichever API produced it."""
        ...

    @staticmethod
    def matches_comment(comment: dict[str, Any], wanted: str) -> bool:
        """Whether `wanted` names this comment, in either spelling."""
        ...

    @staticmethod
    def evaluate(
        comment: dict[str, Any],
        subject: dict[str, Any],
        cfg: GhConfig,
        *,
        stored: ConversationState | None = ...,
        interaction: InteractionPolicyInterface | None = ...,
    ) -> Evaluation:
        """Decide whether one comment gets a response, and how far that response may reach."""
        ...

    @staticmethod
    def context(
        subject: dict[str, Any], comment: dict[str, Any], cfg: GhConfig, *, max_bytes: int = ...
    ) -> str:
        """Render the thread as a bounded, explicitly untrusted briefing."""
        ...

    @staticmethod
    def fetch_subject(number: int, *, github: type[GithubStateInterface] = ...) -> dict[str, Any]:
        """One issue or pull request, with its thread. `gh issue view` serves both."""
        ...

    @staticmethod
    def updated_state(subject: dict[str, Any], payload: dict[str, Any]) -> ConversationState: ...

    @classmethod
    def record(
        cls, number: int, payload: dict[str, Any], *, github: type[GithubStateInterface] = ...
    ) -> ConversationState: ...

    @staticmethod
    def reply(
        number: int,
        body: str,
        cfg: GhConfig,
        *,
        process: Callable[..., subprocess.CompletedProcess[str]] | None = ...,
    ) -> bool:
        """Post the answer. A trusted step does this; the agent is never given the tool."""
        ...
