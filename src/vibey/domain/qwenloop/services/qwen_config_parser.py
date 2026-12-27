# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import math
from collections.abc import Mapping
from dataclasses import fields
from typing import Any
from urllib.parse import urlsplit

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.mcp_limits import McpLimits
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.models.tool_limits import ToolLimits
from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol
from vibey.domain.qwenloop.services.config_support import ConfigSupport
from vibey.domain.qwenloop.services.interfaces.qwen_config_parser_interface import (
    QwenConfigParserInterface,
)


class QwenConfigParser(QwenConfigParserInterface):
    """Validates one flat mapping of settings into a `QwenConfig`.

    The mapping is whatever the caller layered together (a config file, then environment,
    then flags); precedence is the caller's business, validity is this class's. An unknown
    key is refused rather than ignored, so a typo like `base-url` fails loudly instead of
    silently leaving the endpoint unconfigured.
    """

    def __init__(self, *, default_model: str = ConfigSupport.DEFAULT_ENDPOINT_MODEL) -> None:
        # The model a mapping that names none is given: each engine's own (ADR-0064).
        self._default_model = default_model

    def parse(self, data: Mapping[str, Any]) -> QwenConfig:
        unknown = sorted(set(data) - ConfigSupport._keys())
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
            model_configured="model" in data,
            model_by_memory=self._bool(
                "model_by_memory", data.get("model_by_memory", defaults.model_by_memory)
            ),
            endpoint_timeout_seconds=int(
                data.get("endpoint_timeout_seconds", defaults.endpoint_timeout_seconds)
            ),
            shell_timeout_seconds=int(
                data.get("shell_timeout_seconds", defaults.shell_timeout_seconds)
            ),
            storm_gutted_min_lines=int(
                data.get("storm_gutted_min_lines", defaults.storm_gutted_min_lines)
            ),
            storm_gutted_loss_fraction=float(
                data.get("storm_gutted_loss_fraction", defaults.storm_gutted_loss_fraction)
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
            or config.shell_timeout_seconds <= 0
        ):
            raise ValueError("timeouts, context_window, and max_turns must be positive")
        if config.storm_gutted_min_lines < 1:
            raise ValueError("storm_gutted_min_lines must be at least 1")
        if not 0 < config.storm_gutted_loss_fraction < 1:
            raise ValueError("storm_gutted_loss_fraction must be between 0 and 1")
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
    def _bool(key: str, value: object) -> bool:
        """An on/off setting: a TOML bool, or the words an environment variable uses."""
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "on"}:
            return True
        if text in {"0", "false", "no", "off"}:
            return False
        raise ValueError(f"{key} must be true or false (1/0, yes/no, on/off), got {value!r}")

    @staticmethod
    def _tool_limits(data: object) -> ToolLimits:
        """The `[tools]` table: every bound a positive integer, `skip_dirs` a list of names.
        An unknown key is refused for the same reason as at the top level."""
        if not isinstance(data, Mapping):
            raise ValueError("tools must be a table of tool limits")
        unknown = sorted(set(data) - ConfigSupport._tool_limit_keys())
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
        unknown = sorted(set(data) - ConfigSupport._MCP_LIMIT_KEYS)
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
