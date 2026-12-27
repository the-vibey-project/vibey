# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class ClaudeloopBackend:
    """Backend profiles, read from TOML and resolved against the process environment.

    The decisions live in ``domain/backend.py``; this module does the three things
    the domain may not: parse ``[profiles.<name>]`` tables out of config files, read
    environment variables (``auth_token_env``, an ambient ``ANTHROPIC_BASE_URL``),
    and read run meta back from ``.claudeloop/runs/`` to learn which backend a
    session last ran against. See docs/guides/local-backend.md.
    """

    _STR_KEYS = frozenset(
        {
            "base_url",
            "auth_token",
            "auth_token_env",
            "model_low",
            "model_medium",
            "model_high",
            "small_fast_model",
            "subagent_model",
            "cost_mode",
            "cli_path",
        }
    )

    _INT_KEYS = frozenset({"context_window", "max_output_tokens"})

    _BOOL_KEYS = frozenset({"pass_effort", "disable_nonessential_traffic", "done_marker_fallback"})

    _TABLE_KEYS = frozenset({"extra_env"})

    _KNOWN_KEYS = _STR_KEYS | _INT_KEYS | _BOOL_KEYS | _TABLE_KEYS
