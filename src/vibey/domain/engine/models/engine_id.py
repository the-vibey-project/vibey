# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class EngineId(StrEnum):
    CLAUDELOOP = "claudeloop"
    CODEXLOOP = "codexloop"
    # The sovereign default engine (8.b, 8.d): the local runner on GPT-OSS, on unless a
    # project switches it off. What was called qwenloop until ADR-0064, when qwenloop
    # became the same runner on the Qwen model its name promises -- opt-in, below.
    GPTOSSLOOP = "gptossloop"
    QWENLOOP = "qwenloop"
    # The same claudeloop binary, driven through a named backend profile that
    # points Claude Code at a local model (Ollama) instead of Anthropic. A
    # separate engine, not a flag on claudeloop: it has its own health row,
    # its own circuit, its own cost (zero) and its own tier (ADR-0038).
    CLAUDELOOP_LOCAL = "claudeloop-local"

    @classmethod
    def _missing_(cls, value: object) -> "EngineId | None":
        # A retired id gets the enum's own ValueError with the retirement said beside it,
        # so every `EngineId(name)` taking an operator's word -- a flag, an allow-list, a
        # project's engine environment -- refuses it naming ADR-0078. Anything else falls
        # through to the enum's default refusal.
        from vibey.domain.engine.services.engine import Engine

        hint = Engine.RETIRED_ENGINES.get(value) if isinstance(value, str) else None
        if hint is None:
            return None
        raise ValueError(f"{value!r} is not a valid {cls.__name__}{hint}")
