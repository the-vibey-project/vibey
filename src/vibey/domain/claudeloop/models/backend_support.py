# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Literal


class BackendSupport:
    """Backend profiles — which Anthropic-compatible endpoint a run talks to, and
    what that choice implies for models, cost accounting, and the environment
    Claude Code is started with. Pure: no I/O, no clock, no environment reads.

    The default profile is Anthropic itself and changes nothing. A profile with a
    ``base_url`` is *local* (Ollama, or any server speaking the Anthropic Messages
    API): Claude Code is pointed at it, the paid ``ANTHROPIC_API_KEY`` is blanked so
    it can never leave the machine, every model tier must be named explicitly (the
    ``claude-*`` defaults do not exist there), and cost is recorded as zero because
    Claude Code prices an unknown model at the default model's rate — a guess that
    would otherwise feed ``--max-budget-usd``, the 80% budget downgrade, and a
    supervisor's spend brake with dollars nobody spent.

    See docs/guides/local-backend.md.
    """

    CostMode = Literal["reported", "zero"]

    COST_MODES: tuple[CostMode, ...] = ("reported", "zero")

    IdentityKind = Literal["anthropic", "gateway", "local"]

    DEFAULT_PROFILE_NAME = "anthropic"

    DEFAULT_LOCAL_AUTH_TOKEN = "ollama"  # nosec B105

    EXIT_BACKEND_MISCONFIGURED = 78

    BACKEND_MISCONFIGURED_PREFIX = "backend misconfigured"

    PROFILE_OWNED_ENV_KEYS: frozenset[str] = frozenset(
        {"ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY"}
    )

    _ENV_NAME = re.compile(r"\A[A-Za-z_][A-Za-z0-9_]*\Z")

    _ANTHROPIC_MODEL_PREFIX = "claude-"

    _MODEL_TIERS = ("model_low", "model_medium", "model_high")

    _LOCAL_MODEL_FIELDS = (*_MODEL_TIERS, "small_fast_model", "subagent_model")

    SUBSCRIPTION_FIRST_BLANKS: dict[str, str] = {
        "ANTHROPIC_API_KEY": "",
        "ANTHROPIC_AUTH_TOKEN": "",  # nosec B105 -- an empty override that clears a key, not a password
    }
