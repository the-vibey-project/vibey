# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import math
from dataclasses import dataclass

from vibey.domain.engine.models.invalid_acp_settings import InvalidAcpSettings
from vibey.domain.engine.models.settings import Settings
from vibey.domain.engine.services.interfaces.acp_settings_interface import AcpSettingsInterface


@dataclass(frozen=True, slots=True)
class AcpSettings(AcpSettingsInterface):
    """The `[acp]` table, with its defaults (docs/reference/configuration.md#acp)."""

    auto_bootstrap: bool = True
    auto_connect: bool = True
    auto_services: bool = True
    install_postgres: str = "ask"
    searxng: str = "ask"
    """Whether `vibey acp` may offer to download and run the local SearXNG search asks first
    (ADR-0102): `ask` asks once per process, `never` never does. The project may only say never."""
    services: tuple[str, ...] = ("hub", "worker")
    restart: str = "always"
    service_workdir: str = ""
    probe_seconds: int = 30
    prompt_probe_seconds: int = 10
    """The longest a prompt waits for the keep-alive's probe (and a restart it starts) before it
    goes ahead; the probe itself runs on to its end."""
    notice_interval_seconds: int = 3600
    """A unit that keeps stopping and starting is said once per change, twice at most, then
    reminded of at most once per this many seconds."""
    hub_start_seconds: int = 60
    """The least time between two `vibey hub start` attempts when a hub read finds no hub; the
    attempt runs off the event loop, and every read in between hears "the hub is away" at once."""
    modes: tuple[str, ...] = ("observe", "drive")
    default_mode: str = "drive"
    bootstrap_timeout_seconds: int = 120
    install_timeout_seconds: int = 1800
    """The longest one PostgreSQL install command may run before its process group is stopped
    (SIGTERM, then SIGKILL); a package manager's real install takes minutes, not seconds."""
    permission_timeout_seconds: int = 600
    max_gate_prompts_per_turn: int = 3
    reject_words: tuple[str, ...] = ("reject", "decline", "deny", "no", "cancel")
    gate_options_max: int = Settings.DEFAULT_GATE_OPTIONS_MAX
    """The most options a choice or verdict gate may list and still be offered in the editor;
    a gate with more is refused like an ambiguous one and answered on the host (Task 11a)."""
    gate_label_chars_max: int = Settings.DEFAULT_GATE_LABEL_CHARS_MAX
    """The longest an option's label may be and its gate still be offered in the editor."""
    live_poll_seconds: float = 1.0
    live_message_chars: int = 400
    live_between_turns: bool = True
    cancel_grace_seconds: float = 2.0
    max_message_bytes: int = 16_777_216
    pending_events_max: int = 1000
    sessions_max: int = 1000
    """The most ACP sessions the hub keeps for one principal; past it a new one is refused."""
    session_events_max: int = 100_000
    """The most events the hub keeps in one session's log; past it an append is refused."""
    replay_events_max: int = 2000
    """The most of a session's newest events `session/load` shows again; older ones are said to
    be skipped, once."""

    def __post_init__(self) -> None:
        for key, choices in (
            ("install_postgres", Settings.INSTALL_POSTGRES_CHOICES),
            ("searxng", Settings.SEARXNG_CHOICES),
            ("restart", Settings.RESTART_POLICIES),
        ):
            if getattr(self, key) not in choices:
                raise InvalidAcpSettings(f"{key} must be one of {', '.join(choices)}")
        self._subset("services", self.services, Settings.KNOWN_SERVICES)
        self._subset("modes", self.modes, Settings.KNOWN_MODES)
        if not self.modes:
            raise InvalidAcpSettings("modes must not be empty")
        if self.default_mode not in self.modes:
            raise InvalidAcpSettings(
                f"default_mode must be one of modes ({', '.join(self.modes)}), "
                f"not {self.default_mode!r}"
            )
        for key, minimum in {**Settings.INTEGER_MINIMA, **Settings.FLOAT_MINIMA}.items():
            value = getattr(self, key)
            if not math.isfinite(value) or value < minimum:
                raise InvalidAcpSettings(f"{key} must be a finite number of at least {minimum}")
        for key, maximum in Settings.INTEGER_MAXIMA.items():
            if getattr(self, key) > maximum:
                raise InvalidAcpSettings(f"{key} must be at most {maximum}")
        if any(not word or word != word.lower() for word in self.reject_words):
            raise InvalidAcpSettings("reject_words must be non-empty lower-case words")

    @staticmethod
    def _subset(key: str, items: tuple[str, ...], known: tuple[str, ...]) -> None:
        if any(item not in known for item in items) or len(set(items)) != len(items):
            raise InvalidAcpSettings(f"{key} must list each of {', '.join(known)} at most once")
