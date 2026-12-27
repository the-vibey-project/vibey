# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.qwenloop.models.backend import Backend


@dataclass(frozen=True, slots=True)
class ServerInfo:
    backend: Backend
    profile: str
    endpoint: str
    owned: bool
    healthy: bool
    pid: int | None = None
    # Kept out of repr: for an attached endpoint this is the operator's own API key.
    token: str = field(default="", repr=False)
    # The model name every request sends. Explicit rather than derived from `profile`,
    # because an attached endpoint names its models its own way (Ollama: `qwen2.5-coder:14b`).
    # Empty means "send the profile name", which is what a managed server serves.
    model: str = ""
    # What a managed server was started with, its API key already redacted, and where its
    # own output goes -- so a run records the settings it measured (#382). Both stay empty
    # for an attached endpoint, which qwenloop never starts.
    argv: tuple[str, ...] = ()
    log_path: str = ""
