# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
import json
import os
import signal
import urllib.error
import urllib.request
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path
from typing import Any

from platformdirs import user_cache_path

from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.domain.qwenloop.models.tool_call_parse_error import ToolCallParseError
from vibey.domain.qwenloop.services.reasoning_splitter import ReasoningSplitter
from vibey.infrastructure.qwenloop.controllers.interfaces.open_ai_server_interface import (
    OpenAiServerInterface,
)
from vibey.infrastructure.qwenloop.services.inference import Inference
from vibey.infrastructure.qwenloop.services.interfaces.loopback_port_allocator_interface import (
    LoopbackPortAllocatorInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.server_process_group_interface import (
    ServerProcessGroupInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.server_process_spawner_interface import (
    ServerProcessSpawnerInterface,
)
from vibey.infrastructure.qwenloop.services.loopback_port_allocator import (
    LoopbackPortAllocator,
)
from vibey.infrastructure.qwenloop.services.server_process_group import (
    ServerProcessGroup,
)
from vibey.infrastructure.qwenloop.services.server_process_spawner import (
    ServerProcessSpawner,
)
from vibey.infrastructure.qwenloop.services.text_tool_protocol import TextToolProtocol


class OpenAIServer(OpenAiServerInterface):
    binary: str
    backend: Backend
    #: How long one model request may take, in seconds; None waits indefinitely. The
    #: CLI sets it from `idle_timeout_seconds` (#345); 900 matches that key's default.
    request_timeout_seconds: float | None = 900
    #: Carry tool calls as text (see `text_tool_protocol`) instead of sending the model a
    #: `tools` list. Set by the CLI for a model whose server reports no native tool-calling.
    text_tools: bool = False
    #: The HTTP seam for model calls; None means `urllib.request.urlopen`, looked up when a
    #: request is made.
    opener: Callable[..., Any] | None = None

    def __init__(
        self,
        cache_dir: Path | None = None,
        *,
        opener: Callable[..., Any] | None = None,
        spawner: ServerProcessSpawnerInterface | None = None,
        processes: ServerProcessGroupInterface | None = None,
        ports: LoopbackPortAllocatorInterface | None = None,
        sleep: Callable[[float], Awaitable[object]] = asyncio.sleep,
    ) -> None:
        self.cache_dir = cache_dir or user_cache_path("qwenloop")
        self.opener = opener
        self._spawner = spawner if spawner is not None else ServerProcessSpawner()
        self._processes = processes if processes is not None else ServerProcessGroup()
        self._ports = ports if ports is not None else LoopbackPortAllocator()
        self._sleep = sleep

    def _open(self, request: urllib.request.Request, *, timeout: float | None) -> Any:
        """One HTTP exchange through the injected opener, else the standard library's."""
        opener = self.opener or urllib.request.urlopen
        return opener(request, timeout=timeout)

    def inspect(self, profile: ModelProfile) -> ServerInfo | None:
        state = self.cache_dir / "servers" / f"{profile.name}.json"
        if not state.is_file():
            return None
        try:
            data = json.loads(state.read_text(encoding="utf-8"))
            return ServerInfo(
                backend=Backend(data["backend"]),
                profile=str(data["profile"]),
                endpoint=str(data["endpoint"]),
                owned=bool(data["owned"]),
                healthy=False,
                pid=int(data["pid"]),
                token=str(data.get("token", "")),
                model=str(data.get("model", "")),
                argv=tuple(str(item) for item in data.get("argv", ())),
                log_path=str(data.get("log_path", "")),
            )
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            return None

    async def install(self, profile: ModelProfile) -> Path:
        raise RuntimeError(
            "model installation is explicit but network transfer is delegated to the runtime; "
            f"install {profile.repository}@{profile.revision} ({profile.filename or 'safetensors'})"
        )

    async def start(self, profile: ModelProfile) -> ServerInfo:
        lock = await asyncio.to_thread(
            Inference._acquire_profile_lock, self.cache_dir, profile.name
        )
        try:
            existing = self.inspect(profile)
            if (
                existing is not None
                and existing.pid is not None
                and self._processes.alive(existing.pid)
            ):
                return existing
            port = self._ports.free_port()
            token = os.urandom(24).hex()
            argv = self._argv(profile, port, token)
            # The server's own load, memory and slot messages are evidence for tuning it
            # (#382); they go to a log beside its state instead of to /dev/null. The child
            # keeps its own descriptor, so ours closes as soon as it has started.
            log_path = self.cache_dir / "servers" / profile.name / "server.log"
            log_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with log_path.open("ab") as log:
                pid = await self._spawner.spawn(argv, log=log)
            info = ServerInfo(
                backend=self.backend,
                profile=profile.name,
                endpoint=f"http://127.0.0.1:{port}/v1",
                owned=True,
                healthy=False,
                pid=pid,
                token=token,
                model=profile.name,
                argv=self._redacted(argv, token),
                log_path=str(log_path),
            )
            state = self.cache_dir / "servers" / f"{profile.name}.json"
            state.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            state.write_text(
                json.dumps({**asdict(info), "backend": info.backend.value}),
                encoding="utf-8",
            )
            return info
        finally:
            await asyncio.to_thread(Inference._release_profile_lock, lock)

    async def health(self, info: ServerInfo) -> bool:
        request = urllib.request.Request(f"{info.endpoint}/models", headers=self._auth(info.token))
        try:
            response = await asyncio.to_thread(self._open, request, timeout=2)
            return bool(response.status == 200)
        except (OSError, urllib.error.URLError):
            return False

    async def chat_stream(
        self, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[ChatChunk]:
        body: dict[str, object] = {"model": info.model or info.profile, "stream": False}
        if self.text_tools:
            body["messages"] = TextToolProtocol(Inference._CODING_TOOLS).messages(messages)
        else:
            body["messages"] = [Inference._message_payload(item) for item in messages]
            body["tools"] = Inference._CODING_TOOLS
            body["tool_choice"] = "auto"
        payload = json.dumps(body).encode()
        request = urllib.request.Request(
            f"{info.endpoint}/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json", **self._auth(info.token)},
        )
        try:
            response = await asyncio.to_thread(
                self._open, request, timeout=self.request_timeout_seconds
            )
        except urllib.error.HTTPError as exc:
            detail = Inference._http_error_detail(exc)
            # A reply the server could not parse as a tool call is one bad turn, which the
            # runner retries (#386); every other HTTP error ends the run as before.
            if exc.code == 500 and Inference._TOOL_CALL_PARSE_FAILURE.search(detail):
                raise ToolCallParseError(detail) from exc
            raise RuntimeError(detail) from exc
        data = json.loads(response.read())
        choice = data["choices"][0]
        message = choice["message"]
        calls = message.get("tool_calls", [])
        # Reasoning never reaches tool-call or marker parsing (#897): only the answer does.
        content, thought = ReasoningSplitter().split(message.get("content") or "")
        if not calls:
            parsed, content = Inference._parse_text_tool_calls(content)
            calls = [
                {"function": {"name": call["name"], "arguments": call["arguments"]}}
                for call in parsed
            ]
        for call in calls:
            function = call.get("function", {})
            arguments = function.get("arguments", {})
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    arguments = {}
            tool_call = {"name": function.get("name", ""), "arguments": arguments}
            if call.get("id"):
                tool_call["id"] = str(call["id"])
            yield ChatChunk(tool_call=tool_call)
        usage = data.get("usage", {})
        yield ChatChunk(
            text=content,
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
            timings=self._server_timings(data.get("timings")),
            finish_reason=self._finish_reason(choice.get("finish_reason")),
            reasoning="\n\n".join(p for p in (self._reasoning(message), thought) if p) or None,
        )

    async def stop(self, info: ServerInfo) -> None:
        if not info.owned or info.pid is None:
            return
        try:
            self._processes.signal(info.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        else:
            for _ in range(100):
                if not self._processes.alive(info.pid):
                    break
                await self._sleep(0.1)
            else:
                with suppress(ProcessLookupError):
                    self._processes.signal(info.pid, signal.SIGKILL)
        state = self.cache_dir / "servers" / f"{info.profile}.json"
        current = self.inspect(
            ModelProfile(info.profile, info.backend, "", "", None, None, None, "")
        )
        if current is not None and current.pid == info.pid:
            state.unlink(missing_ok=True)

    def _argv(self, profile: ModelProfile, port: int, token: str) -> tuple[str, ...]:
        raise NotImplementedError

    @staticmethod
    def _redacted(argv: Sequence[str], token: str) -> tuple[str, ...]:
        """The argv as it may be recorded: the per-launch API key never leaves the process."""
        return tuple("<redacted>" if token and item == token else item for item in argv)

    @staticmethod
    def _server_timings(timings: object) -> dict[str, float] | None:
        """llama-server's own timings for one request, exactly as it reported them.

        Only the keys a run is tuned by pass through, and a key the server did not send is
        left out rather than invented. Anything that is not a mapping of numbers is no
        timing at all.
        """
        if not isinstance(timings, dict):
            return None
        kept = {
            key: float(timings[key])
            for key in Inference._SERVER_TIMING_KEYS
            if isinstance(timings.get(key), int | float) and not isinstance(timings[key], bool)
        }
        return kept or None

    @staticmethod
    def _finish_reason(value: object) -> str | None:
        """Why the model stopped, as the server said it; nothing when it said nothing."""
        return value if isinstance(value, str) and value else None

    @staticmethod
    def _reasoning(message: dict[str, object]) -> str | None:
        """The reply's separate reasoning text, or None when it carried none.

        Reasoning models answer with it beside `content`: Ollama's OpenAI API names it
        `reasoning`, vLLM and DeepSeek-style servers `reasoning_content`, Ollama's native
        API `thinking`. It is passed on untouched; how much of it a run records is the
        runner's declared cap, and it never re-enters the transcript.
        """
        for key in Inference._REASONING_KEYS:
            value = message.get(key)
            if isinstance(value, str):
                return value
        return None

    @staticmethod
    def _auth(token: str) -> dict[str, str]:
        """A bearer header when there is a token; none at all when there is not.

        Ollama needs no key, and `Authorization: Bearer ` with nothing after it is a
        malformed credential some gateways reject outright rather than ignore.
        """
        return {"Authorization": f"Bearer {token}"} if token else {}
