# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Pure qwenloop configuration parsing."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, fields
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit

from vibey.domain.qwenloop.model import Backend, ToolProtocol

#: Where `--backend openai-compat` attaches when no `base_url` is configured: Ollama's
#: own default listen address, with the `/v1` prefix its OpenAI-compatible API lives under.
DEFAULT_ENDPOINT_BASE_URL = "http://127.0.0.1:11434/v1"
#: This era's default free model (sub-doctrine 8.d): GPT-OSS 20B, under the name Ollama
#: gives it -- the model `gptossloop` asks an endpoint for. The pinned llama.cpp profiles
#: are a separate choice and keep their own model.
#: The sovereign default build (Heretic v2 of GPT-OSS 20B, ADR-0099). The same name as vibey's
#: `domain/sovereign_model.py`; this tenant cannot import vibey, so a test pins the two together.
DEFAULT_ENDPOINT_MODEL = "hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE"
#: The Qwen model `qwenloop` asks an endpoint for (ADR-0064): Qwen3 14B, under the name
#: Ollama gives it. Qwen3 rather than Qwen2.5-Coder because this runner drives the model
#: through native tool calls, and Qwen2.5-Coder 14B on Ollama writes its calls out as text.
DEFAULT_QWEN_ENDPOINT_MODEL = "qwen3:14b"
#: How many consecutive empty model replies (no tool call, no text) a run retries before it
#: fails. One empty reply is a bad turn, not a dead run: 27 of 60 failed QwenStorm runs
#: ended on the first one. Each retry is a new model call and spends a turn of `max_turns`,
#: so the turn cap still bounds the run. 0 restores fail-on-first-empty.
DEFAULT_MAX_EMPTY_REPLY_RETRIES = 2
#: How many characters of each tool-call argument value `events.jsonl` keeps. Argument names
#: are always recorded; a value longer than this (a write_file body, a long argv) is cut to
#: it and marked, so a run's evidence never carries a whole file. 0 keeps names only.
DEFAULT_MAX_RECORDED_ARGUMENT_CHARS = 200
#: How many characters from the start of an empty reply's reasoning a `turn.empty` event
#: keeps, beside the reasoning's full length. 0 records no excerpt at all.
DEFAULT_EMPTY_REPLY_REASONING_EXCERPT_CHARS = 400
#: How many characters of one tool result the model is shown; the rest is cut and the cut
#: named, with how to read what was cut. Was a fixed 8,000: on vibey #963 (2026-09-30) a
#: whole-file read of a 435-line README (8,730 characters of content) lost its tail and its
#: line count on every read, and gpt-oss:20b opened it 19 times over four attempts. 24,000
#: is about 6,000 tokens, under a fifth of the default 32,768-token context window. Must be
#: positive.
DEFAULT_MAX_TOOL_RESULT_CHARS = 12_000

#: Estimated tokens of conversation (a quarter of a character each) after which a run replaces
#: its older turns with a summary of what it did, keeping the plan and the newest messages. A
#: local model's answers degrade long before its window is full: gpt-oss:20b was reading ninety
#: thousand tokens of its own history on turn 100 and had begun writing "Cannot finish". 0
#: never renews.
DEFAULT_CONTEXT_RENEWAL_TOKENS = 24_000
#: How many consecutive turns without one tool call it has not made recently (only text, or the
#: same calls again) a run allows before it fails as stalled, so a session that has run out of
#: ideas stops instead of spending the rest of its turns. 0 never stalls.
DEFAULT_MAX_STALLED_TURNS = 8


class Effort(StrEnum):
    """Bounded execution policies for autonomous runs.

    EXTREME has ULTRA's budget, but is explicitly finite: the runner still stops when
    the plan reaches its stabilization verdict or the turn budget is exhausted.
    """

    STANDARD = "standard"
    ULTRA = "ultra"
    EXTREME = "extreme"

    @property
    def default_max_turns(self) -> int:
        return 40 if self is Effort.STANDARD else 120

    @classmethod
    def parse(cls, value: str) -> "Effort":
        try:
            return cls(value.strip().lower())
        except ValueError as exc:
            allowed = ", ".join(item.value for item in cls)
            raise ValueError(f"unknown effort {value!r}; expected one of: {allowed}") from exc


#: Directories no search or find descends into unless the operator says otherwise:
#: version-control internals, virtual environments, dependency trees, tool caches, and
#: qwenloop's own run records.
DEFAULT_SKIP_DIRS: tuple[str, ...] = (
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".qwenloop",
)


@dataclass(frozen=True, slots=True)
class ToolLimits:
    """How much any one tool call may read or return. Declared here with defaults and
    overridable from the config file's `[tools]` table (sub-doctrine 12.h). A limit the
    model passes in a call may narrow these, never widen them."""

    # read_file / open_file: characters of file content one call returns.
    max_read_chars: int = 200_000
    # search: matching lines one call returns.
    max_search_matches: int = 40
    # find: file paths one call returns.
    max_find_results: int = 60
    # search: characters kept of any one matching line.
    max_line_chars: int = 160
    # search: a file larger than this is skipped rather than read.
    max_file_bytes: int = 2_000_000
    # search: skipped files named in an answer; the answer always counts all of them.
    max_skipped_examples: int = 5
    # search with regex=true: wall-clock seconds the isolated matcher may run before it is
    # killed. A model-supplied pattern can backtrack catastrophically; this bounds one call.
    search_timeout_seconds: float = 10.0
    # search / find: directory names never descended into.
    skip_dirs: tuple[str, ...] = DEFAULT_SKIP_DIRS


_TOOL_LIMIT_KEYS = frozenset(item.name for item in fields(ToolLimits))


@dataclass(frozen=True, slots=True)
class McpLimits:
    """How the MCP client treats the servers a run reaches (SP-LOOPS Phase 5, R5, R6, R13).
    Declared here with defaults and overridable from the config file's `[mcp]` table
    (sub-doctrine 12.c)."""

    # Seconds any one MCP request may take before its session is ended.
    request_timeout_seconds: float = 60.0
    # How many times a session that died is started again in one run; after that the server
    # answers that it is unavailable for the rest of the run. 0 never restarts one.
    restarts: int = 1
    # Seconds a stdio server is given to exit once its stdin is closed, before its process
    # group is killed.
    close_grace_seconds: float = 2.0
    # `tools/call` requests each remote server may take in one run. 0 calls none.
    remote_calls_per_session: int = 64
    # Tools read from one server's listing, `nextCursor` pages included; the listing says when
    # a server reaches it.
    max_tools: int = 1024


_MCP_LIMIT_KEYS = frozenset(item.name for item in fields(McpLimits))


@dataclass(frozen=True, slots=True)
class RunnerIdentity:
    """Which engine this process runs as (ADR-0064).

    One runner package carries two engines that differ only in the model they ask for:
    `gptossloop`, the sovereign default on GPT-OSS, and `qwenloop`, on a Qwen model. Each
    reads its own settings -- its own config file and its own environment variables -- so
    naming a model for one never changes the model the other runs.
    """

    #: The command and the engine id vibey knows it by.
    name: str
    #: The prefix of every environment variable it reads: `<PREFIX>_CONFIG`, and so on.
    env_prefix: str
    #: The model an OpenAI-compatible endpoint is asked for when nothing names one.
    default_model: str

    @property
    def env_config(self) -> str:
        """Names a config file. Unset: `<user config dir>/<name>/config.toml`."""
        return f"{self.env_prefix}_CONFIG"

    @property
    def env_base_url(self) -> str:
        """The OpenAI-compatible base URL to attach to (`base_url`), `/v1` included."""
        return f"{self.env_prefix}_BASE_URL"

    @property
    def env_model(self) -> str:
        """The model name the endpoint serves (`model`)."""
        return f"{self.env_prefix}_MODEL"

    @property
    def env_api_key(self) -> str:
        """The endpoint's API key: environment only, never a file or a flag."""
        return f"{self.env_prefix}_API_KEY"


#: The sovereign default engine (sub-doctrines 8.b, 8.d): this runner on GPT-OSS 20B.
GPTOSSLOOP = RunnerIdentity(
    name="gptossloop", env_prefix="GPTOSSLOOP", default_model=DEFAULT_ENDPOINT_MODEL
)
#: The same runner on a Qwen model, the engine its name promises; opt-in in vibey.
QWENLOOP = RunnerIdentity(
    name="qwenloop", env_prefix="QWENLOOP", default_model=DEFAULT_QWEN_ENDPOINT_MODEL
)


@dataclass(frozen=True, slots=True)
class QwenConfig:
    backend: Backend = Backend.AUTO
    portable_profile: str = "qwen2.5-coder-14b-q5-k-m"
    nvidia_profile: str = "qwen2.5-coder-14b-bf16"
    idle_timeout_seconds: int = 900
    startup_timeout_seconds: int = 180
    context_window: int = 32_768
    max_turns: int = 40
    max_empty_reply_retries: int = DEFAULT_MAX_EMPTY_REPLY_RETRIES
    tool_protocol: ToolProtocol = ToolProtocol.AUTO
    max_recorded_argument_chars: int = DEFAULT_MAX_RECORDED_ARGUMENT_CHARS
    empty_reply_reasoning_excerpt_chars: int = DEFAULT_EMPTY_REPLY_REASONING_EXCERPT_CHARS
    max_tool_result_chars: int = DEFAULT_MAX_TOOL_RESULT_CHARS
    # The OpenAI-compatible base URL to attach to, `/v1` included. Empty means none is
    # configured, and `auto` selection then never picks the openai-compat backend.
    base_url: str = ""
    # The model name sent to an openai-compat endpoint. Managed servers ignore it.
    model: str = DEFAULT_ENDPOINT_MODEL
    # How long doctor, health, and start wait for an endpoint's model list.
    endpoint_timeout_seconds: int = 5
    turn_dispatch_mode: str = "auto"
    hybrid_concurrency: int = 2
    turn_queue_url: str = ""
    turn_queue_name: str = "vibey.llm.turns"
    # What one tool call may read or return: the config file's `[tools]` table.
    tools: ToolLimits = ToolLimits()
    # How the MCP client treats the servers a run reaches: the config file's `[mcp]` table.
    mcp: McpLimits = McpLimits()

    @property
    def endpoint_configured(self) -> bool:
        """Whether an operator named an endpoint, rather than qwenloop assuming one."""
        return bool(self.base_url)

    @property
    def endpoint_url(self) -> str:
        """The base URL openai-compat attaches to: the configured one, else Ollama's default."""
        return self.base_url or DEFAULT_ENDPOINT_BASE_URL


_KEYS = frozenset(item.name for item in fields(QwenConfig))


class QwenConfigParser:
    """Validates one flat mapping of settings into a `QwenConfig`.

    The mapping is whatever the caller layered together (a config file, then environment,
    then flags); precedence is the caller's business, validity is this class's. An unknown
    key is refused rather than ignored, so a typo like `base-url` fails loudly instead of
    silently leaving the endpoint unconfigured.
    """

    def __init__(self, *, default_model: str = DEFAULT_ENDPOINT_MODEL) -> None:
        # The model a mapping that names none is given: each engine's own (ADR-0064).
        self._default_model = default_model

    def parse(self, data: Mapping[str, Any]) -> QwenConfig:
        unknown = sorted(set(data) - _KEYS)
        if unknown:
            raise ValueError(f"unknown qwenloop config key(s): {', '.join(unknown)}")
        defaults = QwenConfig(model=self._default_model)
        config = QwenConfig(
            backend=Backend(str(data.get("backend", defaults.backend.value))),
            tool_protocol=ToolProtocol(
                str(data.get("tool_protocol", defaults.tool_protocol.value))
            ),
            portable_profile=str(data.get("portable_profile", defaults.portable_profile)),
            nvidia_profile=str(data.get("nvidia_profile", defaults.nvidia_profile)),
            idle_timeout_seconds=int(
                data.get("idle_timeout_seconds", defaults.idle_timeout_seconds)
            ),
            startup_timeout_seconds=int(
                data.get("startup_timeout_seconds", defaults.startup_timeout_seconds)
            ),
            context_window=int(data.get("context_window", defaults.context_window)),
            max_turns=int(data.get("max_turns", defaults.max_turns)),
            max_empty_reply_retries=self._bound(
                data, "max_empty_reply_retries", defaults.max_empty_reply_retries
            ),
            max_recorded_argument_chars=self._bound(
                data, "max_recorded_argument_chars", defaults.max_recorded_argument_chars
            ),
            empty_reply_reasoning_excerpt_chars=self._bound(
                data,
                "empty_reply_reasoning_excerpt_chars",
                defaults.empty_reply_reasoning_excerpt_chars,
            ),
            max_tool_result_chars=self._bound(
                data, "max_tool_result_chars", defaults.max_tool_result_chars
            ),
            base_url=self._base_url(str(data.get("base_url", defaults.base_url))),
            model=str(data.get("model", defaults.model)).strip(),
            endpoint_timeout_seconds=int(
                data.get("endpoint_timeout_seconds", defaults.endpoint_timeout_seconds)
            ),
            turn_dispatch_mode=str(data.get("turn_dispatch_mode", defaults.turn_dispatch_mode)),
            hybrid_concurrency=int(data.get("hybrid_concurrency", defaults.hybrid_concurrency)),
            turn_queue_url=str(data.get("turn_queue_url", defaults.turn_queue_url)),
            turn_queue_name=str(data.get("turn_queue_name", defaults.turn_queue_name)),
            tools=self._tool_limits(data.get("tools", {})),
            mcp=self._mcp_limits(data.get("mcp", {})),
        )
        if config.idle_timeout_seconds < 0:
            raise ValueError("idle_timeout_seconds must be non-negative")
        if (
            config.startup_timeout_seconds <= 0
            or config.context_window <= 0
            or config.max_turns <= 0
            or config.endpoint_timeout_seconds <= 0
        ):
            raise ValueError("timeouts, context_window, and max_turns must be positive")
        if config.max_tool_result_chars == 0:
            # 0 would show the model an empty result for every tool call.
            raise ValueError("max_tool_result_chars must be positive")
        if not config.model:
            raise ValueError("model must name the model the endpoint serves")
        if config.turn_dispatch_mode not in {"auto", "direct", "hybrid", "rabbitmq"}:
            raise ValueError("turn_dispatch_mode must be 'auto', 'direct', 'hybrid', or 'rabbitmq'")
        if config.hybrid_concurrency <= 0:
            raise ValueError("hybrid_concurrency must be positive")
        if config.turn_dispatch_mode == "rabbitmq" and not config.turn_queue_url.strip():
            raise ValueError("turn_queue_url is required when turn_dispatch_mode is 'rabbitmq'")
        if not config.turn_queue_name.strip():
            raise ValueError("turn_queue_name must not be empty")
        return config

    @staticmethod
    def _tool_limits(data: object) -> ToolLimits:
        """The `[tools]` table: every bound a positive integer, `skip_dirs` a list of names.
        An unknown key is refused for the same reason as at the top level."""
        if not isinstance(data, Mapping):
            raise ValueError("tools must be a table of tool limits")
        unknown = sorted(set(data) - _TOOL_LIMIT_KEYS)
        if unknown:
            raise ValueError(f"unknown qwenloop tools key(s): {', '.join(unknown)}")
        defaults = ToolLimits()
        bounds = {
            item.name: int(data.get(item.name, getattr(defaults, item.name)))
            for item in fields(ToolLimits)
            if item.name not in {"skip_dirs", "search_timeout_seconds"}
        }
        for name, value in bounds.items():
            if value <= 0:
                raise ValueError(f"tools.{name} must be positive")
        skip_dirs = data.get("skip_dirs", defaults.skip_dirs)
        if not isinstance(skip_dirs, list | tuple) or not all(
            isinstance(item, str) and item for item in skip_dirs
        ):
            raise ValueError("tools.skip_dirs must be a list of directory names")
        timeout = data.get("search_timeout_seconds", defaults.search_timeout_seconds)
        try:
            seconds = float(timeout)
        except (TypeError, ValueError):
            seconds = math.nan
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError(
                "tools.search_timeout_seconds must be a positive, finite number of seconds"
            )
        return ToolLimits(**bounds, search_timeout_seconds=seconds, skip_dirs=tuple(skip_dirs))

    @classmethod
    def _mcp_limits(cls, data: object) -> McpLimits:
        """The `[mcp]` table: each value of its own kind, named `mcp.<key>` when it is refused.
        An unknown key is refused for the same reason as at the top level."""
        if not isinstance(data, Mapping):
            raise ValueError("mcp must be a table of MCP limits")
        unknown = sorted(set(data) - _MCP_LIMIT_KEYS)
        if unknown:
            raise ValueError(f"unknown qwenloop mcp key(s): {', '.join(unknown)}")
        defaults = McpLimits()
        return McpLimits(
            request_timeout_seconds=cls._seconds(
                data, "request_timeout_seconds", defaults.request_timeout_seconds, positive=True
            ),
            restarts=cls._count(data, "restarts", defaults.restarts, positive=False),
            close_grace_seconds=cls._seconds(
                data, "close_grace_seconds", defaults.close_grace_seconds, positive=False
            ),
            remote_calls_per_session=cls._count(
                data, "remote_calls_per_session", defaults.remote_calls_per_session, positive=False
            ),
            max_tools=cls._count(data, "max_tools", defaults.max_tools, positive=True),
        )

    @staticmethod
    def _seconds(data: Mapping[str, Any], key: str, default: float, *, positive: bool) -> float:
        """A number of seconds in `[mcp]`: an int or a float, finite, and positive or
        non-negative. `true` is an int to Python and is refused like any other non-number."""
        value = data.get(key, default)
        number = (
            float(value)
            if isinstance(value, int | float) and not isinstance(value, bool)
            else math.nan
        )
        if not math.isfinite(number) or number < 0 or (positive and number == 0):
            kind = "a positive" if positive else "a non-negative"
            raise ValueError(f"mcp.{key} must be {kind}, finite number of seconds")
        return number

    @staticmethod
    def _count(data: Mapping[str, Any], key: str, default: int, *, positive: bool) -> int:
        """A count in `[mcp]`: an integer (never a bool or a float), positive or non-negative."""
        value = data.get(key, default)
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 0
            or (positive and value == 0)
        ):
            kind = "a positive" if positive else "a non-negative"
            raise ValueError(f"mcp.{key} must be {kind} integer, got {value!r}")
        return value

    @staticmethod
    def _bound(data: Mapping[str, Any], key: str, default: int) -> int:
        """A count or cap: a finite, non-negative integer, or ValueError naming the key.

        Strict on purpose. TOML can spell `inf`, `nan` and `1.5`, and `int()` would turn the
        first into an OverflowError and quietly floor the last; `true` is an int to Python.
        None of those is a bound anybody meant to set.
        """
        value = data.get(key, default)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{key} must be a non-negative integer, got {value!r}")
        return value

    @staticmethod
    def _base_url(value: str) -> str:
        """Normalise a base URL, refusing anything urllib could open that is not HTTP(S)."""
        text = value.strip().rstrip("/")
        if not text:
            return ""
        parts = urlsplit(text)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ValueError(f"base_url must be an http:// or https:// URL, got {text!r}")
        if parts.username is not None or parts.password is not None:
            raise ValueError("base_url must not include credentials; use QWENLOOP_API_KEY")
        return text
