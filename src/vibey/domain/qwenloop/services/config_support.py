# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from dataclasses import fields

from vibey.domain.qwenloop.models.mcp_limits import McpLimits
from vibey.domain.qwenloop.models.runner_identity import RunnerIdentity
from vibey.domain.qwenloop.services.interfaces.config_support_interface import (
    ConfigSupportInterface,
)


class ConfigSupport(ConfigSupportInterface):
    """Pure qwenloop configuration parsing."""

    DEFAULT_ENDPOINT_BASE_URL = "http://127.0.0.1:11434/v1"

    DEFAULT_ENDPOINT_MODEL = "hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE"

    DEFAULT_QWEN_ENDPOINT_MODEL = "qwen3:14b"

    DEFAULT_MAX_EMPTY_REPLY_RETRIES = 2

    DEFAULT_MAX_RECORDED_ARGUMENT_CHARS = 200

    DEFAULT_EMPTY_REPLY_REASONING_EXCERPT_CHARS = 400

    DEFAULT_MAX_TOOL_RESULT_CHARS = 12_000

    DEFAULT_CONTEXT_RENEWAL_TOKENS = 24_000

    DEFAULT_MAX_STALLED_TURNS = 8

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

    @classmethod
    @functools.cache
    def _tool_limit_keys(cls) -> frozenset[str]:
        from vibey.domain.qwenloop.models.tool_limits import ToolLimits

        return frozenset(item.name for item in fields(ToolLimits))

    _MCP_LIMIT_KEYS = frozenset(item.name for item in fields(McpLimits))

    @classmethod
    @functools.cache
    def gptossloop(cls) -> RunnerIdentity:
        return RunnerIdentity(
            name="gptossloop",
            env_prefix="GPTOSSLOOP",
            default_model=ConfigSupport.DEFAULT_ENDPOINT_MODEL,
        )

    @classmethod
    @functools.cache
    def qwenloop(cls) -> RunnerIdentity:
        return RunnerIdentity(
            name="qwenloop",
            env_prefix="QWENLOOP",
            default_model=ConfigSupport.DEFAULT_QWEN_ENDPOINT_MODEL,
        )

    @classmethod
    @functools.cache
    def _keys(cls) -> frozenset[str]:
        from vibey.domain.qwenloop.models.qwen_config import QwenConfig

        derived = {"model_configured", "model_reason"}
        return frozenset(item.name for item in fields(QwenConfig)) - derived
