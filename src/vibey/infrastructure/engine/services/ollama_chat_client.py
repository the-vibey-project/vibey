# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import pathlib
import time
import urllib.parse
import urllib.request
from collections.abc import Mapping
from contextlib import aclosing
from datetime import UTC, datetime
from uuid import uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.output_budget_exhausted import OutputBudgetExhausted
from vibey.domain.engine.services.sovereign_model import SovereignModel
from vibey.infrastructure.engine.models.model_turn_start import ModelTurnStart
from vibey.infrastructure.engine.services.interfaces.model_turn_recorder_interface import (
    ModelTurnRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_chat_client_interface import (
    OllamaChatClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_stream_transport_interface import (
    OllamaStreamTransportInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_transport_interface import (
    OllamaTransportInterface,
)
from vibey.infrastructure.engine.services.interfaces.wire_log_interface import WireLogInterface
from vibey.infrastructure.engine.services.jsonl_wire_log import JsonlWireLog
from vibey.infrastructure.engine.services.model_turn_tally import ModelTurnTally
from vibey.infrastructure.engine.services.null_wire_log import NullWireLog
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat
from vibey.infrastructure.engine.services.urllib_ollama_transport import UrllibOllamaTransport
from vibey.infrastructure.engine.services.wire_log import WireLog


class OllamaChatClient(OllamaChatClientInterface):
    """One schema-constrained question to one model on one Ollama server."""

    #: Ollama's default context window is far smaller than a full ledger or spec, and
    #: overflowing it degrades generation from seconds to never-finishes rather than
    #: erroring. Code tokenises near 3 characters per token; the reserve covers the
    #: schema and the answer; the ceiling makes an enormous request fail visibly rather
    #: than exhaust the host.
    CONTEXT_FLOOR = 4096
    CONTEXT_CEILING = 32768
    CONTEXT_RESERVE = 2048
    CHARS_PER_TOKEN = 3
    #: How much larger the output budget is on the one retry after a reply was cut short.
    OUTPUT_RETRY_FACTOR = 2

    def __init__(
        self,
        *,
        base_url: str = OllamaChat.DEFAULT_OLLAMA_URL,
        model: str = OllamaChat.DEFAULT_OLLAMA_MODEL,
        timeout: int = OllamaChat.DEFAULT_OLLAMA_TIMEOUT,
        context_ceiling: int = OllamaChat.DEFAULT_OLLAMA_CONTEXT,
        output_ceiling: int = OllamaChat.DEFAULT_OLLAMA_OUTPUT,
        fit_prompt_chars: int | None = None,
        retry_think: str | bool | None = OllamaChat.DEFAULT_OLLAMA_RETRY_THINK,
        think: str | bool | None = None,
        retry_context: int = OllamaChat.DEFAULT_OLLAMA_RETRY_CONTEXT,
        temperature: float = OllamaChat.DEFAULT_OLLAMA_TEMPERATURE,
        transport: OllamaTransportInterface | None = None,
        stream_transport: OllamaStreamTransportInterface | None = None,
        wire_log: WireLogInterface | None = None,
        turns: ModelTurnRecorderInterface | None = None,
        clock: ClockInterface | None = None,
    ) -> None:
        self._turns = turns
        self._clock = clock
        self._base_url = self._validated_base_url(base_url)
        if not model.strip():
            raise ConfigError(OllamaChat.OLLAMA_MODEL_ENV, "the local model name is empty")
        if timeout <= 0:
            raise ConfigError(
                OllamaChat.OLLAMA_TIMEOUT_ENV, f"must be a positive number, got {timeout}"
            )
        if context_ceiling < self.CONTEXT_FLOOR:
            raise ConfigError(
                OllamaChat.OLLAMA_CONTEXT_ENV,
                f"must be at least {self.CONTEXT_FLOOR}, got {context_ceiling}",
            )
        if output_ceiling <= 0:
            raise ConfigError(
                OllamaChat.OLLAMA_OUTPUT_ENV, f"must be positive, got {output_ceiling}"
            )
        if retry_think not in OllamaChat.THINK_LEVELS.values():
            raise ConfigError(
                OllamaChat.OLLAMA_RETRY_THINK_ENV,
                f"must be one of {', '.join(OllamaChat.THINK_LEVELS)}, got {retry_think!r}",
            )
        if think not in OllamaChat.THINK_LEVELS.values():
            raise ConfigError(
                OllamaChat.OLLAMA_THINK_ENV,
                f"must be one of {', '.join(OllamaChat.THINK_LEVELS)}, got {think!r}",
            )
        if not 0 <= temperature <= OllamaChat.MAX_OLLAMA_TEMPERATURE:
            raise ConfigError(
                OllamaChat.OLLAMA_TEMPERATURE_ENV,
                f"must be between 0 and {OllamaChat.MAX_OLLAMA_TEMPERATURE:g}, got {temperature}",
            )
        self._temperature = temperature
        if retry_context < self.CONTEXT_FLOOR:
            raise ConfigError(
                OllamaChat.OLLAMA_RETRY_CONTEXT_ENV,
                f"must be at least {self.CONTEXT_FLOOR}, got {retry_context}",
            )
        self._model = model.strip()
        self._timeout = timeout
        self._context_ceiling = context_ceiling
        self._output_ceiling = output_ceiling
        self._fit_prompt_chars = fit_prompt_chars
        self._retry_think = retry_think
        self._think = think
        self._retry_context = retry_context
        self._transport = transport if transport is not None else UrllibOllamaTransport()
        # A wire log is the operator asking to watch: only then is the reply streamed, so a
        # run nobody is watching keeps its one blocking request, exactly as before.
        self._streaming = wire_log is not None
        self._wire_log: WireLogInterface = wire_log if wire_log is not None else NullWireLog()
        self._stream_transport: OllamaStreamTransportInterface = (
            stream_transport if stream_transport is not None else UrllibOllamaTransport()
        )

    @classmethod
    def from_environment(
        cls,
        environ: Mapping[str, str],
        *,
        model: str | None = None,
        transport: OllamaTransportInterface | None = None,
        stream_transport: OllamaStreamTransportInterface | None = None,
        wire_log: WireLogInterface | None = None,
        turns: ModelTurnRecorderInterface | None = None,
        clock: ClockInterface | None = None,
    ) -> "OllamaChatClient":
        """Endpoint, model and timeout from the environment, over today's defaults.

        An explicit `model` -- the CLI's `--ollama-model` -- beats `VIBEY_OLLAMA_MODEL`.
        An empty variable counts as unset, the way `${VIBEY_OLLAMA_URL:-...}` treats it
        in the workflows that already read it.
        """
        raw_timeout = environ.get(OllamaChat.OLLAMA_TIMEOUT_ENV) or str(
            OllamaChat.DEFAULT_OLLAMA_TIMEOUT
        )
        raw_context = environ.get(OllamaChat.OLLAMA_CONTEXT_ENV) or str(
            OllamaChat.DEFAULT_OLLAMA_CONTEXT
        )
        raw_output = environ.get(OllamaChat.OLLAMA_OUTPUT_ENV) or str(
            OllamaChat.DEFAULT_OLLAMA_OUTPUT
        )
        fit_path = environ.get(OllamaChat.OLLAMA_FIT_ENV)
        fit = OllamaChat._load_fit(
            fit_path,
            environ.get(OllamaChat.OLLAMA_URL_ENV) or OllamaChat.DEFAULT_OLLAMA_URL,
            SovereignModel.sovereign_catalog().from_environment(environ, explicit=model),
            environ.get(OllamaChat.VIBEY_REVISION_ENV),
        )
        if fit is not None:
            raw_context = str(fit["context"])
            raw_output = str(fit["output"])
        try:
            timeout = int(raw_timeout)
        except ValueError as exc:
            raise ConfigError(
                OllamaChat.OLLAMA_TIMEOUT_ENV,
                f"must be a whole number of seconds, got {raw_timeout!r}",
            ) from exc
        try:
            context_ceiling = int(raw_context)
        except ValueError as exc:
            raise ConfigError(
                OllamaChat.OLLAMA_CONTEXT_ENV,
                f"must be a whole number of tokens, got {raw_context!r}",
            ) from exc
        try:
            output_ceiling = int(raw_output)
        except ValueError as exc:
            raise ConfigError(
                OllamaChat.OLLAMA_OUTPUT_ENV,
                f"must be a whole number of tokens, got {raw_output!r}",
            ) from exc
        raw_think = (
            environ.get(OllamaChat.OLLAMA_RETRY_THINK_ENV) or OllamaChat.DEFAULT_OLLAMA_RETRY_THINK
        ).strip()
        if raw_think.lower() not in OllamaChat.THINK_LEVELS:
            raise ConfigError(
                OllamaChat.OLLAMA_RETRY_THINK_ENV,
                f"must be one of {', '.join(OllamaChat.THINK_LEVELS)}, got {raw_think!r}",
            )
        raw_first_think = (environ.get(OllamaChat.OLLAMA_THINK_ENV) or "none").strip()
        if raw_first_think.lower() not in OllamaChat.THINK_LEVELS:
            raise ConfigError(
                OllamaChat.OLLAMA_THINK_ENV,
                f"must be one of {', '.join(OllamaChat.THINK_LEVELS)}, got {raw_first_think!r}",
            )
        raw_retry_context = (
            environ.get(OllamaChat.OLLAMA_RETRY_CONTEXT_ENV)
            or str(OllamaChat.DEFAULT_OLLAMA_RETRY_CONTEXT)
        ).strip()
        try:
            retry_context = int(raw_retry_context)
        except ValueError as exc:
            raise ConfigError(
                OllamaChat.OLLAMA_RETRY_CONTEXT_ENV,
                f"must be a whole number of tokens, got {raw_retry_context!r}",
            ) from exc
        raw_temperature = (environ.get(OllamaChat.OLLAMA_TEMPERATURE_ENV) or "").strip()
        try:
            temperature = (
                float(raw_temperature) if raw_temperature else OllamaChat.DEFAULT_OLLAMA_TEMPERATURE
            )
        except ValueError as exc:
            raise ConfigError(
                OllamaChat.OLLAMA_TEMPERATURE_ENV, f"must be a number, got {raw_temperature!r}"
            ) from exc
        return cls(
            base_url=environ.get(OllamaChat.OLLAMA_URL_ENV) or OllamaChat.DEFAULT_OLLAMA_URL,
            model=SovereignModel.sovereign_catalog().from_environment(environ, explicit=model),
            timeout=timeout,
            context_ceiling=context_ceiling,
            output_ceiling=output_ceiling,
            fit_prompt_chars=fit.get("max_prompt_chars") if fit is not None else None,
            retry_think=OllamaChat.THINK_LEVELS[raw_think.lower()],
            think=OllamaChat.THINK_LEVELS[raw_first_think.lower()],
            retry_context=retry_context,
            temperature=temperature,
            transport=transport,
            stream_transport=stream_transport,
            wire_log=wire_log if wire_log is not None else cls._wire_log_from(environ),
            turns=turns,
            clock=clock,
        )

    @staticmethod
    def _wire_log_from(environ: Mapping[str, str]) -> WireLogInterface | None:
        """The wire log `VIBEY_LLM_WIRE_LOG` names (`-ddd` sets it), or none."""
        path = (environ.get(WireLog.WIRE_LOG_ENV) or "").strip()
        return JsonlWireLog(pathlib.Path(path).expanduser()) if path else None

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def model(self) -> str:
        return self._model

    def context_window(self, prompt_chars: int) -> int:
        wanted = prompt_chars // self.CHARS_PER_TOKEN + self.CONTEXT_RESERVE
        return min(self._context_ceiling, max(self.CONTEXT_FLOOR, wanted))

    def _bounded_user(self, user: str) -> str:
        budget = (self._context_ceiling - self.CONTEXT_RESERVE) * self.CHARS_PER_TOKEN
        if len(user) <= budget:
            return user
        head = budget * 2 // 3
        tail = budget - head
        return (
            user[:head]
            + "\n\n[context elided by sovereign client: middle omitted]\n\n"
            + user[-tail:]
        )

    async def ask(
        self, system: str, user: str, schema: Mapping[str, object] | str
    ) -> dict[str, object]:
        call = uuid4().hex[:8]
        system = f"{OllamaChat.MODEL_VOICE_CONTRACT}\n\n{system}"
        bounded_user = self._bounded_user(user)
        prompt_chars = len(system) + len(bounded_user)
        fit_applies = self._fit_prompt_chars is None or prompt_chars <= self._fit_prompt_chars
        context_ceiling = (
            self._context_ceiling if fit_applies else OllamaChat.DEFAULT_OLLAMA_CONTEXT
        )
        num_predict = self._output_ceiling if fit_applies else OllamaChat.DEFAULT_OLLAMA_OUTPUT
        num_ctx = min(
            context_ceiling,
            max(self.CONTEXT_FLOOR, prompt_chars // self.CHARS_PER_TOKEN + self.CONTEXT_RESERVE),
        )
        start = ModelTurnStart(
            turn_id=uuid4(),
            model=self._model,
            endpoint=self._base_url,
            prompt_chars=prompt_chars,
            num_ctx=num_ctx,
            answer_keys=self._answer_keys(schema),
            started_at=self._now(),
        )
        tally = ModelTurnTally()
        if self._turns is not None:
            await self._turns.requested(start)
        try:
            value = await self._converse(
                system,
                bounded_user,
                schema,
                call=call,
                tally=tally,
                prompt_chars=prompt_chars,
                num_ctx=num_ctx,
                num_predict=num_predict,
                context_ceiling=context_ceiling,
            )
        except Exception as exc:
            if self._turns is not None:
                error = f"{type(exc).__name__}: {exc}"
                try:
                    await self._turns.completed(tally.end(start, self._now(), error))
                except Exception as unrecorded:
                    # The model's failure is the one to raise; say the record is missing.
                    exc.add_note(f"the turn was not recorded: {unrecorded}")
            raise
        if self._turns is not None:
            await self._turns.completed(tally.end(start, self._now(), None))
        return value

    def _now(self) -> datetime:
        return self._clock.now() if self._clock is not None else datetime.now(UTC)

    @staticmethod
    def _answer_keys(schema: Mapping[str, object] | str) -> tuple[str, ...]:
        required = schema.get("required") if isinstance(schema, Mapping) else None
        if not isinstance(required, list):
            return ()
        return tuple(sorted(key for key in required if isinstance(key, str)))

    async def _converse(
        self,
        system: str,
        bounded_user: str,
        schema: Mapping[str, object] | str,
        *,
        call: str,
        tally: ModelTurnTally,
        prompt_chars: int,
        num_ctx: int,
        num_predict: int,
        context_ceiling: int,
    ) -> dict[str, object]:
        """The request, its one bounded retry, and the answer parsed out of the reply."""
        endpoint = f"{self._base_url}/api/chat"
        payload = self._payload(
            system,
            bounded_user,
            schema,
            num_ctx,
            num_predict,
            think=self._think,
            stream=self._streaming,
        )
        body = await self._post(endpoint, payload, call, 1, tally)
        message = body.get("message")
        if self._cut_short(body):
            # The reasoning spent the budget before the answer began. At temperature 0 the
            # same request fails the same way, so ask once more with room to finish: a
            # larger budget, bounded by the retry ceiling, and lighter reasoning. The retry
            # may open a larger window than the first request did: when the prompt left
            # too little of the configured one, asking again inside it only fails again.
            retry_ceiling = max(context_ceiling, self._retry_context)
            prompt_tokens = body.get("prompt_eval_count")
            if not isinstance(prompt_tokens, int) or prompt_tokens <= 0:
                prompt_tokens = prompt_chars // self.CHARS_PER_TOKEN
            num_predict = min(
                num_predict * self.OUTPUT_RETRY_FACTOR,
                max(num_predict, retry_ceiling - prompt_tokens),
            )
            num_ctx = min(retry_ceiling, max(num_ctx, prompt_tokens + num_predict))
            payload = self._payload(
                system,
                bounded_user,
                schema,
                num_ctx,
                num_predict,
                think=self._retry_think,
                stream=self._streaming,
            )
            body = await self._post(endpoint, payload, call, 2, tally)
            if self._cut_short(body):
                raise OutputBudgetExhausted(
                    self._model, output_tokens=num_predict, context_tokens=num_ctx
                )
            message = body.get("message")
        elif isinstance(message, dict) and message.get("content") == "":
            # Local model builds can emit an empty message when generation is interrupted
            # or grammar compilation cannot satisfy it. One bounded JSON-mode retry keeps
            # the transport live; callers still validate the decoded object.
            payload["format"] = "json"
            body = await self._post(endpoint, payload, call, 2, tally)
            message = body.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ValueError("Ollama response carried no message content")
        if not message["content"].strip():
            raise ValueError("Ollama response carried empty message content")
        value = json.loads(message["content"])
        # Neither a grammar nor JSON mode is trusted across a process boundary: assert the
        # top-level shape, so a gateway that is not actually Ollama cannot hand back
        # something that is not an answer.
        if not isinstance(value, dict):
            raise ValueError(f"expected a JSON object, got {type(value).__name__}")
        return value

    async def _post(
        self,
        endpoint: str,
        payload: Mapping[str, object],
        call: str,
        attempt: int,
        tally: ModelTurnTally,
    ) -> dict[str, object]:
        """One request, recorded on the wire log whichever way it ends."""
        started = time.monotonic()
        self._wire_log.request(call, attempt, endpoint, payload)
        tally.sent()
        try:
            if self._streaming:
                body = await self._streamed_body(endpoint, payload, call, attempt)
            else:
                body = await self._transport.post_json(endpoint, payload, timeout=self._timeout)
        except Exception as exc:
            self._wire_log.error(call, attempt, exc, time.monotonic() - started)
            raise
        self._wire_log.response(call, attempt, body, time.monotonic() - started)
        tally.add(body)
        return body

    async def _streamed_body(
        self, endpoint: str, payload: Mapping[str, object], call: str, attempt: int
    ) -> dict[str, object]:
        """A `stream: true` reply put back together as the one body `stream: false` returns:
        the final line's counts and timings, with the message the chunks spelled out."""
        content: list[str] = []
        thinking: list[str] = []
        final: dict[str, object] | None = None
        async with aclosing(
            self._stream_transport.stream_json(endpoint, payload, timeout=self._timeout)
        ) as lines:
            async for line in lines:
                if "error" in line:
                    raise ValueError(f"Ollama stream error: {line['error']}")
                message = line.get("message")
                if isinstance(message, dict):
                    said = message.get("content")
                    reasoned = message.get("thinking")
                    said = said if isinstance(said, str) else ""
                    reasoned = reasoned if isinstance(reasoned, str) else ""
                    if said or reasoned:
                        content.append(said)
                        thinking.append(reasoned)
                        self._wire_log.chunk(call, attempt, content=said, thinking=reasoned)
                if line.get("done") is True:
                    final = line
                    break
        if final is None:
            raise ValueError("Ollama stream ended before the answer was complete")
        body = {key: value for key, value in final.items() if key != "message"}
        assembled: dict[str, object] = {"role": "assistant", "content": "".join(content)}
        if any(thinking):
            assembled["thinking"] = "".join(thinking)
        body["message"] = assembled
        return body

    def _payload(
        self,
        system: str,
        user: str,
        schema: Mapping[str, object] | str,
        num_ctx: int,
        num_predict: int,
        *,
        think: str | bool | None = None,
        stream: bool = False,
    ) -> dict[str, object]:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            # A schema is compiled to a grammar; "json" asks only for well-formed JSON.
            "format": dict(schema) if isinstance(schema, Mapping) else schema,
            "stream": stream,
            # temperature 0 by default because an answer that changes on unchanged input
            # cannot be reasoned about by the phase that consumes it. The cost is that a
            # job's retries are the same request and fail the same way: an operator whose
            # plan keeps being rejected raises VIBEY_OLLAMA_TEMPERATURE to make them differ.
            "options": {
                "temperature": self._temperature,
                "num_ctx": num_ctx,
                "num_predict": num_predict,
            },
        }
        if think is not None:
            payload["think"] = think
        return payload

    @staticmethod
    def _cut_short(body: Mapping[str, object]) -> bool:
        """Generation stopped at the output limit before a whole JSON answer was written.

        Only `done_reason == "length"` counts: an empty reply that stopped for another
        reason is not a budget problem, and more budget would not help it.
        """
        if body.get("done_reason") != "length":
            return False
        message = body.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            return True
        try:
            json.loads(content)
        except ValueError:
            return True
        return False

    @staticmethod
    def _validated_base_url(base_url: str) -> str:
        cleaned = base_url.strip().rstrip("/")
        parts = urllib.parse.urlsplit(cleaned)
        if parts.scheme not in OllamaChat._HTTP_SCHEMES or not parts.netloc:
            # The value is never echoed: a URL can carry `user:token@`, and this message
            # reaches a terminal, a log and a CI transcript.
            raise ConfigError(
                OllamaChat.OLLAMA_URL_ENV,
                "the local model endpoint must be an http(s) URL with a host "
                "(the value is not shown: a URL can carry credentials)",
            )
        return cleaned
