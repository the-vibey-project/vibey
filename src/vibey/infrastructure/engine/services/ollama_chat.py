# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import contextlib
import json
import pathlib
import socket
from typing import Any

from vibey.domain.engine.services.sovereign_model import SovereignModel
from vibey.infrastructure.engine.services.interfaces.ollama_chat_interface import (
    OllamaChatInterface,
)


class OllamaChat(OllamaChatInterface):
    """The one client every sovereign provider talks to the local model through.

    Ollama's chat API, with `format` either a JSON schema (compiled to a grammar, so
    malformed JSON is unreachable) or the string ``"json"`` (JSON mode: well-formed JSON,
    any shape). The sovereign DESIGN and DECOMPOSE producers use JSON mode -- a grammar
    compiled from their larger schemas stalled GPT-OSS on the reference host -- and validate
    the decoded object themselves (`validated_ask.ValidatedAsk`), so a caller asking in JSON
    mode gets a JSON object back and nothing more is promised.

    Two replies are retried, once each, and never both:

    - **Out of output budget.** gpt-oss reasons before it answers, and when the reasoning
      spends the whole `num_predict` Ollama returns ``done_reason == "length"`` with empty
      content and a full `thinking` channel. At temperature 0 the same request fails the
      same way, so the retry asks again with a larger budget (bounded by the context
      ceiling, which the retry may raise to `VIBEY_OLLAMA_RETRY_CONTEXT`) and lighter reasoning
      (`VIBEY_OLLAMA_RETRY_THINK`). `VIBEY_OLLAMA_THINK` sets the reasoning level of the first
      request too, so a run need not spend its first attempt reasoning at length. If that is still cut
      short, `OutputBudgetExhausted` says so -- a CAPACITY failure naming the knobs, not an
      anonymous "empty content".
    - **Empty for any other reason** (a grammar the build could not satisfy): one retry in
      JSON mode, as before.

    It exists as one class because there are two callers -- the DESIGN provider and the
    DECOMPOSE producer -- and the endpoint, the model and the request shape were a private
    copy inside the first. Two copies of a hard-coded endpoint is how the second one gets
    pointed somewhere the first is not.

    The family has no public client to reuse (ADR-0017): `vibey.infrastructure.gh.services.local_review` makes the
    same kind of call, but only through private helpers bound to its own review schema.
    This is the general form; that one can converge on it.
    """

    MODEL_VOICE_CONTRACT = (
        "Voice contract (mandatory, with no exceptions): in every model-authored response, "
        "refer to yourself only in the first-person singular (I, me, my, mine, myself), and "
        "address the operator only in the second person (you, your, yours, yourself). Never "
        "refer to yourself as the agent, assistant, model, reviewer, triager, or any other "
        "third-person label. You may use we, us, our, ours, or ourselves only in direct speech "
        "to the operator while explicitly meaning yourself and the operator together. "
        "Never use those plural forms for yourself alone, in self-talk or reasoning, or for a "
        "group of AIs or agents. "
        "The same rule governs your hidden thinking and reasoning channel: it is model-authored "
        "self-talk, not direct speech to the operator, so it never uses we, us, our, ours, or "
        "ourselves."
    )

    OLLAMA_URL_ENV = "VIBEY_OLLAMA_URL"

    OLLAMA_MODEL_ENV = "VIBEY_OLLAMA_MODEL"

    OLLAMA_TIMEOUT_ENV = "VIBEY_OLLAMA_TIMEOUT"

    OLLAMA_CONTEXT_ENV = "VIBEY_OLLAMA_CONTEXT"

    OLLAMA_OUTPUT_ENV = "VIBEY_OLLAMA_OUTPUT"

    OLLAMA_FIT_ENV = "VIBEY_OLLAMA_FIT"

    OLLAMA_RETRY_THINK_ENV = "VIBEY_OLLAMA_RETRY_THINK"

    OLLAMA_THINK_ENV = "VIBEY_OLLAMA_THINK"

    OLLAMA_TEMPERATURE_ENV = "VIBEY_OLLAMA_TEMPERATURE"

    DEFAULT_OLLAMA_TEMPERATURE = 0.0

    MAX_OLLAMA_TEMPERATURE = 2.0

    OLLAMA_RETRY_CONTEXT_ENV = "VIBEY_OLLAMA_RETRY_CONTEXT"

    VIBEY_REVISION_ENV = "VIBEY_REVISION"

    DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"

    DEFAULT_OLLAMA_MODEL = SovereignModel.default_sovereign_tag()

    DEFAULT_OLLAMA_TIMEOUT = 900

    DEFAULT_OLLAMA_CONTEXT = 8192

    DEFAULT_OLLAMA_OUTPUT = 2048

    DEFAULT_OLLAMA_RETRY_CONTEXT = 32768

    DEFAULT_OLLAMA_RETRY_THINK = "low"

    THINK_LEVELS: dict[str, str | bool | None] = {
        "low": "low",
        "medium": "medium",
        "high": "high",
        "max": "max",
        "true": True,
        "false": False,
        "none": None,
    }

    _HTTP_SCHEMES = ("http", "https")

    @staticmethod
    def _load_fit(
        path: str | None, url: str, model: str, revision: str | None
    ) -> dict[str, int] | None:
        if not path:
            return None
        try:
            record = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
            if record.get("url") != url or record.get("model") != model:
                return None
            if revision and record.get("revision") != revision:
                return None
            fit = record.get("selected_fit")
            if not isinstance(fit, dict) or not fit.get("valid"):
                return None
            context = int(fit["context"])
            output = int(fit["output"])
            if context < 4096 or output <= 0:
                return None
            shape = record.get("prompt_shape")
            max_prompt_chars = int(shape["system_chars"]) + int(shape["user_chars"])
            return {"context": context, "output": output, "max_prompt_chars": max_prompt_chars}
        except (OSError, ValueError, TypeError, KeyError):
            return None

    @staticmethod
    def _abort(response: Any) -> None:
        """End a blocked read on `response` from another thread.

        `close()` alone can leave a thread blocked in `recv`, so the socket is shut down first;
        both are best effort, because the response may already be done or be a test double."""
        sock = getattr(getattr(getattr(response, "fp", None), "raw", None), "_sock", None)
        if sock is not None:
            with contextlib.suppress(Exception):
                sock.shutdown(socket.SHUT_RDWR)
        with contextlib.suppress(Exception):
            response.close()
