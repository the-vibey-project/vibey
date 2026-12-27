# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PromptShield` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.shielded_prompt import ShieldedPrompt


@runtime_checkable
class PromptShieldInterface(Protocol):
    def sanitize_text(self, text: str) -> str:
        """Strips ANSI sequences and dangerous non-whitespace control characters."""
        ...

    def is_suspicious_injection(self, text: str) -> bool:
        """Returns True if the text contains common prompt injection patterns."""
        ...

    def frame_untrusted_input(
        self, text: str, label: str = ..., nonce: str | None = ...
    ) -> ShieldedPrompt:
        """Frames untrusted content with nonce-tagged delimiters and instructions."""
        ...
