# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path
from typing import Final

from vibey.infrastructure.engine.services.credential_redactor import CredentialRedactor
from vibey.infrastructure.engine.services.interfaces.wire_log_interface import WireLogInterface


class WireLog(WireLogInterface):
    """The wire log: every request to, and every streamed word from, the local model.

    `-ddd` has always promised "full payloads", and the sovereign providers' traffic to Ollama
    reached no log at all: a DESIGN call that ran for fifteen minutes showed nothing until it
    returned. With the wire log on, the client streams the reply and appends one JSON line per
    event to a file that `vibey llm tail` follows as it grows.

    Records (one JSON object per line, `v` is the format version):

    - `request`  -- `call`, `attempt`, `url`, `payload` (the whole body: model, messages, schema).
    - `chunk`    -- `call`, `attempt`, `content` and/or `thinking`: what the model produced.
    - `response` -- `call`, `attempt`, `elapsed_s`, `body` (the assembled answer and Ollama's
      own counts and timings).
    - `error`    -- `call`, `attempt`, `elapsed_s`, `error_type`, `error`.

    **Redaction.** Every record passes through the ledger's redactor. Streamed text cannot be
    redacted fragment by fragment, since a credential split across two tokens would match no
    pattern in either, so a chunk is held back until a whitespace boundary and redacted whole:
    a credential (which holds no whitespace) always sits inside one emitted piece. The cost is
    that text appears a word at a time, not a token at a time. The file is created readable by
    its owner alone and is never replicated anywhere.
    """

    WIRE_LOG_ENV: Final[str] = "VIBEY_LLM_WIRE_LOG"

    WIRE_LOG_VERSION: Final[int] = 1

    @staticmethod
    def default_wire_log_path() -> Path:
        """Where `-ddd` writes the wire log: beside the sovereign-fit record."""
        return Path.home() / ".local" / "state" / "vibey" / "llm-wire.jsonl"

    @staticmethod
    def _redacted_text(text: str) -> str:
        redacted = CredentialRedactor.redact_payload({"text": text})["text"]
        return str(redacted)
