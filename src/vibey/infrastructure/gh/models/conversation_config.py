# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConversationConfig:
    """Answering a mention in a comment, and how far that answer may reach.

    Comments are the least guarded input a repository has, so the defaults are closed:
    outside commenters get no response at all, because answering everyone is a spending
    decision rather than something to inherit. `ignore_actors` is the loop guard — the
    automation must never answer its own reply, which would run and bill forever.
    """

    enabled: bool = True
    trigger: str = "@vibey"
    # Handles that still address the automation, answered with a warning that names `trigger`.
    # `@vibey-gh` was the default before `@vibey`; an adopter whose people still type it keeps
    # working, and sets this empty to stop answering it.
    legacy_triggers: tuple[str, ...] = ("@vibey-gh",)
    # The first line of every reply, so no reader takes it for a person's (Constitution III.4).
    machine_label: str = "> Machine reply from vibey (automated, not a person)."
    model: str = "claude-sonnet-5"
    max_interactions: int = 10
    respond_to_untrusted: bool = False
    allow_changes: bool = True
    ignore_actors: tuple[str, ...] = ("vibey[bot]", "github-actions[bot]", "claude[bot]")

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        InfrastructureGhConfig._unique_nonempty("conversation.ignore_actors", self.ignore_actors)
        if not self.trigger.strip() or any(char.isspace() for char in self.trigger):
            raise ValueError("conversation.trigger must be non-empty and contain no whitespace")
        InfrastructureGhConfig._unique_nonempty(
            "conversation.legacy_triggers", self.legacy_triggers
        )
        if any(any(char.isspace() for char in handle) for handle in self.legacy_triggers):
            raise ValueError("conversation.legacy_triggers must contain no whitespace")
        if self.trigger in self.legacy_triggers:
            raise ValueError("conversation.legacy_triggers must not repeat conversation.trigger")
        if not self.machine_label.strip() or "\n" in self.machine_label:
            raise ValueError("conversation.machine_label must be one non-empty line")
        if not 1 <= self.max_interactions <= 100:
            raise ValueError("conversation.max_interactions must be between 1 and 100")
        if not self.model.strip():
            raise ValueError("conversation.model must not be empty")
        if self.enabled and not self.ignore_actors:
            raise ValueError(
                "conversation.ignore_actors must name the automation's own identities, "
                "or it will answer its own replies forever"
            )
