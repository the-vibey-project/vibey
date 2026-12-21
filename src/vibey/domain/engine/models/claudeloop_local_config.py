# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.config import Config


@dataclass(frozen=True, slots=True)
class ClaudeloopLocalConfig:
    """`[engines.claudeloop_local]`: which claudeloop backend profile the
    claudeloop-local engine runs, and what vibey may claim about it (ADR-0038).

    - ``profile`` names a `[profiles.NAME]` table in claudeloop's own config; the
      profile, not vibey, carries the local server's ``base_url`` and the model tiers.
    - ``context_window`` is the descriptor's context window; keep it equal to the
      profile's own ``context_window`` and the server's ``OLLAMA_CONTEXT_LENGTH``.
    - ``structured_verdict`` claims the capability. Off by default: a local model
      earns it only when ``vibey doctor --conformance`` proves it for the model the
      profile configures, and a claim conformance cannot prove makes the engine
      ineligible rather than trusted.
    """

    profile: str = Config.DEFAULT_CLAUDELOOP_LOCAL_PROFILE
    context_window: int = Config.DEFAULT_LOCAL_CONTEXT_WINDOW
    structured_verdict: bool = False

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "ClaudeloopLocalConfig":
        """Validate one already-parsed table; `path` names it in any error."""
        profile = Config._optional(
            table, "profile", f"{path}.profile", str, Config.DEFAULT_CLAUDELOOP_LOCAL_PROFILE
        )
        if not profile.strip():
            raise ConfigError(f"{path}.profile", "must name a claudeloop backend profile")
        context_window = Config._optional(
            table,
            "context_window",
            f"{path}.context_window",
            int,
            Config.DEFAULT_LOCAL_CONTEXT_WINDOW,
        )
        if isinstance(context_window, bool) or context_window <= 0:
            raise ConfigError(f"{path}.context_window", "must be a positive integer")
        return cls(
            profile=profile.strip(),
            context_window=context_window,
            structured_verdict=Config._optional(
                table, "structured_verdict", f"{path}.structured_verdict", bool, False
            ),
        )
