# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Final


class Settings:
    """`[acp]` in `vibey.toml`: what `vibey acp` may do on its own and how it behaves (SP-ACP).

    Every value a reasonable adopter could want different is a key here (ADR-0018); nothing in
    the ACP code reads a literal where a key exists. `infrastructure/acp/acp_settings_loader.py`
    reads and bounds the table; this module holds its shape, its defaults and the closed sets a
    key may name. Pure: no I/O.
    """

    KNOWN_SERVICES: Final = ("hub", "worker")

    """The user-level services `services` may name."""

    KNOWN_MODES: Final = ("observe", "drive")

    """The session modes `modes` may name."""

    INSTALL_POSTGRES_CHOICES: Final = ("ask", "never")

    """`install_postgres`: ask through `session/request_permission`, or never install."""

    SEARXNG_CHOICES: Final = ("ask", "never")

    """`searxng`: ask through `session/request_permission` to install the local SearXNG, or never."""

    RESTART_POLICIES: Final = ("always", "on-failure")

    """`restart`: the service manager's policy for the units `vibey acp` loads."""

    INTEGER_MINIMA: Final[Mapping[str, int]] = {
        "probe_seconds": 5,
        "prompt_probe_seconds": 1,
        "notice_interval_seconds": 60,
        "hub_start_seconds": 1,
        "bootstrap_timeout_seconds": 1,
        "install_timeout_seconds": 1,
        "permission_timeout_seconds": 1,
        "max_gate_prompts_per_turn": 0,
        "live_message_chars": 40,
        "max_message_bytes": 65_536,
        "pending_events_max": 1,
        "sessions_max": 1,
        "session_events_max": 1,
        "replay_events_max": 1,
        "gate_options_max": 1,
        "gate_label_chars_max": 1,
    }

    """The least each integer key may be."""

    INTEGER_MAXIMA: Final[Mapping[str, int]] = {
        "replay_events_max": 10_000,
        "gate_options_max": 1_000,
        "gate_label_chars_max": 10_000,
    }

    """The most each bounded integer key may be. A load reads the replayed tail in pages of 200, one
request each, so 10000 events is 51 requests: inside the hub's per-principal burst of 120, with
room left for the turns and `vibey mcp` that share it."""

    DEFAULT_GATE_OPTIONS_MAX: Final = 20

    """`gate_options_max` unset: a gate listing more options than this is answered on the host."""

    DEFAULT_GATE_LABEL_CHARS_MAX: Final = 200

    """`gate_label_chars_max` unset: the longest option label a gate offered in the editor has."""

    HUB_KEYS: Final = ("sessions_max", "session_events_max")

    """The `[acp]` keys the hub (`vibey serve`) reads: the bounds on what it keeps of ACP sessions.
Every other key is the editor's, and a mistake in one never stops the hub."""

    FLOAT_MINIMA: Final[Mapping[str, float]] = {
        "live_poll_seconds": 0.2,
        "cancel_grace_seconds": 0.0,
    }

    """The least each number key may be; a number must also be finite."""
