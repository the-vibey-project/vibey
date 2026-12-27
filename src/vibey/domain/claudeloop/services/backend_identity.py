# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.backend_profile_error import BackendProfileError
from vibey.domain.claudeloop.models.backend_support import BackendSupport
from vibey.domain.claudeloop.services.interfaces.backend_identity_interface import (
    BackendIdentityInterface,
)


@dataclass(frozen=True, slots=True)
class BackendIdentity(BackendIdentityInterface):
    """Where a run's transcript lives, recorded in run meta so a session is never
    resumed against a backend that did not produce it.

    ``anthropic`` — the default endpoint. ``gateway:<url>`` — the default profile
    with an ambient ``ANTHROPIC_BASE_URL`` the operator set themselves.
    ``local:<url>`` — a profile with ``base_url``.
    """

    kind: BackendSupport.IdentityKind = "anthropic"
    url: str = ""

    def __str__(self) -> str:
        return self.kind if not self.url else f"{self.kind}:{self.url}"

    @property
    def is_local(self) -> bool:
        return self.kind == "local"

    @staticmethod
    def normalise_url(url: str) -> str:
        """Whitespace and trailing slashes are not part of an endpoint's identity."""
        return url.strip().rstrip("/")

    @classmethod
    def parse(cls, text: str) -> BackendIdentity:
        """Inverse of ``str()``. Raises BackendProfileError on anything else."""
        kind, separator, url = text.strip().partition(":")
        if kind == "anthropic" and not separator:
            return cls()
        if kind == "gateway" and url:
            return cls(kind="gateway", url=cls.normalise_url(url))
        if kind == "local" and url:
            return cls(kind="local", url=cls.normalise_url(url))
        raise BackendProfileError(f"unrecognised backend identity {text!r}")

    def check_model(self, model: str) -> None:
        """Refuse switching a live run on this backend to a model it cannot serve —
        a ``claude-*`` id on a local backend would end the run on its next turn."""
        if self.is_local and model.strip().lower().startswith(
            BackendSupport._ANTHROPIC_MODEL_PREFIX
        ):
            raise BackendProfileError(
                f"this run talks to {self}, which does not serve the Anthropic model "
                f"{model.strip()!r}; use low|medium|high or a model that backend has"
            )

    def check_server_tools(self) -> None:
        """Refuse enabling web search / deep research on a live local run."""
        if self.is_local:
            raise BackendProfileError(
                f"this run talks to {self}; web search and deep research need "
                "Anthropic's server-side tools, which a local backend cannot serve"
            )

    def resume_refusal(self, previous: BackendIdentityInterface | None) -> str | None:
        """Why this backend must not resume a session last run on ``previous``, or
        None when it may. Unknown history (``None``) never refuses: runs recorded
        before backends were tracked carry no identity."""
        if previous is None or (previous.kind, previous.url) == (self.kind, self.url):
            return None
        return (
            f"this session was last run against {previous}, but this run would use "
            f"{self}. A transcript does not move between backends: select the profile "
            "it was started with (--profile / CLAUDELOOP_PROFILE), or start a fresh "
            "`claudeloop run`."
        )
