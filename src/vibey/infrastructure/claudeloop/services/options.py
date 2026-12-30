# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from tempfile import gettempdir
from typing import Any, Literal, cast

from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk.types import (
    PermissionResultAllow,
    PermissionResultDeny,
    SdkPluginConfig,
    ToolPermissionContext,
)

from vibey.domain.claudeloop.services.interfaces.applied_capabilities_interface import (
    AppliedCapabilitiesInterface,
)
from vibey.domain.claudeloop.services.permission import Permission
from vibey.infrastructure.claudeloop.services.autonomy import Autonomy
from vibey.infrastructure.claudeloop.services.capability_options_overlay import (
    CapabilityOptionsOverlay,
)
from vibey.infrastructure.claudeloop.services.interfaces.options_interface import OptionsInterface
from vibey.infrastructure.claudeloop.services.turn_accumulator import TurnAccumulator


class Options(OptionsInterface):
    """Builds ClaudeAgentOptions for real turns and for the throwaway capacity probe.

    Key choices, each tied to an ADR:
    - permission_mode defaults to "bypassPermissions" — required for autonomy and so
      mid-run switches can return to bypass (SDK forbids escalating *into* bypass
      unless the session started there). The Python SDK has no
      dangerously_skip_permissions field; this is its equivalent.
    - output_format carries the completion verdict JSON schema (see translate.py).
    - CLAUDE_CODE_RETRY_WATCHDOG is NOT set by default — see ADR 0005.
    - max_buffer_size defaults above the SDK's 1MB floor so large tool results
      (big file reads, base64 blobs) don't abort the run — see
      anthropics/claude-agent-sdk-python#98.
    - ``env`` is the backend profile's overlay (domain/backend.py). The SDK merges
      options.env over the inherited process environment, so it wins — which is
      how a local profile blanks an inherited ANTHROPIC_API_KEY. It is applied to
      the turn AND the probe: a probe without it would still ask Anthropic.
    """

    _OVERLAY = CapabilityOptionsOverlay()

    """Stateless; one instance serves every connect."""

    DEFAULT_MAX_BUFFER_SIZE = 50 * 1024 * 1024

    EffortOpt = Literal["low", "medium", "high", "xhigh", "max"]

    CanUseTool = Callable[
        [str, dict[str, Any], ToolPermissionContext],
        Awaitable[PermissionResultAllow | PermissionResultDeny],
    ]

    @staticmethod
    def build_turn_options(
        *,
        cwd: str,
        session_id: str | None = None,
        resume: str | None = None,
        continue_conversation: bool = False,
        max_turns: int | None = None,
        max_budget_usd: float | None = None,
        retry_watchdog: bool = False,
        model: str | None = None,
        effort: str | None = None,
        max_buffer_size: int | None = None,
        include_partial_messages: bool = False,
        permission_mode: Permission.UserPermissionMode = Permission.DEFAULT_USER_PERMISSION_MODE,
        add_dirs: list[str] | None = None,
        skills: list[str] | Literal["all"] | None = None,
        plugins: list[str] | None = None,
        mcp_servers: dict[str, Any] | None = None,
        can_use_tool: Options.CanUseTool | None = None,
        system_prompt_append: str = "",
        allowed_tools: list[str] | None = None,
        env: Mapping[str, str] | None = None,
        cli_path: str | None = None,
        applied: AppliedCapabilitiesInterface | None = None,
        strict_mcp: bool = False,
        confine_writes: bool = False,
    ) -> ClaudeAgentOptions:
        """``applied`` is the run's capability snapshot, laid over everything else on every
        connect (``capability_overlay.py``). Without one nothing is narrowed: a standalone run keeps
        what the SDK and Claude Code load by default (R5)."""
        merged_env: dict[str, str] = {"CLAUDE_CODE_MAX_RETRIES": "10"}
        if retry_watchdog:
            merged_env["CLAUDE_CODE_RETRY_WATCHDOG"] = "1"
        # The backend overlay last, so a profile's extra_env can tune the defaults above.
        merged_env.update(env or {})

        voice_contract = (
            "Voice contract (mandatory, with no exceptions): in every response, refer to "
            "yourself only as I/me/my/mine/myself; address the operator only as "
            "you/your/yours/yourself; never call yourself the agent, assistant, model, or "
            "another third-person label. Use we/us/our/ours/ourselves only in direct speech "
            "to the operator when explicitly meaning yourself and the operator together, never "
            "for yourself alone or in self-talk. "
            "The same rule governs your hidden thinking and reasoning channel: it is "
            "model-authored self-talk, not direct speech to the operator, so it never uses we, "
            "us, our, ours, or ourselves."
        )
        append = f"{voice_contract}\n\n{Autonomy.AUTONOMY_SYSTEM_PROMPT_FRAGMENT}"
        if system_prompt_append.strip():
            append = f"{append}\n\n{system_prompt_append.strip()}"

        # Every plugin is a local folder to the SDK: a bare name is passed as a path too, and Claude
        # Code resolves it against the session's cwd.
        sdk_plugins: list[SdkPluginConfig] = [
            {"type": "local", "path": plugin} for plugin in plugins or []
        ]

        # ClaudeAgentOptions.session_id pins a *new* conversation id. The CLI
        # rejects combining it with --resume / --continue unless --fork-session
        # is also set (see claude_agent_sdk.types.ClaudeAgentOptions.session_id).
        # claudeloop resume passes the id both for bookkeeping and as resume=;
        # only resume must reach the SDK options.
        effective_session_id = None if (resume or continue_conversation) else session_id

        sdk_mode = Permission.to_sdk_permission_mode(permission_mode)
        roots = (Path(cwd), *(Path(p) for p in add_dirs or ()), Path(gettempdir()))
        kwargs: dict[str, Any] = {
            "cwd": cwd,
            "session_id": effective_session_id,
            "resume": resume,
            "continue_conversation": continue_conversation,
            "permission_mode": sdk_mode,
            "hooks": Autonomy.build_hooks(confine_to=roots if confine_writes else ()),
            "system_prompt": {
                "type": "preset",
                "preset": "claude_code",
                "append": append,
            },
            "output_format": {
                "type": "json_schema",
                "schema": TurnAccumulator.COMPLETION_OUTPUT_SCHEMA,
            },
            "max_turns": max_turns,
            "max_budget_usd": max_budget_usd,
            "model": model,
            "effort": cast(Options.EffortOpt | None, effort),
            "env": merged_env,
            "max_buffer_size": (
                Options.DEFAULT_MAX_BUFFER_SIZE if max_buffer_size is None else max_buffer_size
            ),
            "include_partial_messages": include_partial_messages,
            "add_dirs": [Path(p) if not isinstance(p, Path) else p for p in (add_dirs or [])],
        }
        if skills is not None:
            kwargs["skills"] = skills
        if sdk_plugins:
            kwargs["plugins"] = sdk_plugins
        if mcp_servers:
            kwargs["mcp_servers"] = mcp_servers
        if can_use_tool is not None and permission_mode == "manual":
            kwargs["can_use_tool"] = can_use_tool
        if allowed_tools:
            kwargs["allowed_tools"] = allowed_tools
        if cli_path:
            kwargs["cli_path"] = cli_path
        # Only the servers handed in here: none from the person's settings, plugins or
        # claude.ai connectors. A snapshot (below) asks for the same.
        if strict_mcp:
            kwargs["strict_mcp_config"] = True
        if applied is not None:
            kwargs = Options._OVERLAY.apply(kwargs, applied)

        return ClaudeAgentOptions(**kwargs)

    @staticmethod
    def build_probe_options(
        *,
        cwd: str,
        resume: str | None = None,
        max_buffer_size: int | None = None,
        model: str | None = None,
        env: Mapping[str, str] | None = None,
        cli_path: str | None = None,
    ) -> ClaudeAgentOptions:
        """Deliberately minimal: one throwaway turn purely to re-check capacity.
        No CLAUDE.md, no tools, no persisted transcript. See
        docs/architecture/decisions/0004-adaptive-waiting-with-probes-not-sleep.md.

        ``model`` should match the run's active model so a spend-limit on Fable
        (or similar) is not masked by a default-model probe succeeding. ``env`` is
        the same backend overlay the turns get, so the probe asks the same backend.
        """
        kwargs: dict[str, Any] = {
            "cwd": cwd,
            "resume": resume,
            "permission_mode": "bypassPermissions",
            "hooks": Autonomy.build_hooks(),
            "setting_sources": None,
            "tools": [],
            "strict_mcp_config": True,
            "max_turns": 1,
            "extra_args": {"no-session-persistence": None},
            "max_buffer_size": (
                Options.DEFAULT_MAX_BUFFER_SIZE if max_buffer_size is None else max_buffer_size
            ),
        }
        if model:
            kwargs["model"] = model
        if env:
            kwargs["env"] = dict(env)
        if cli_path:
            kwargs["cli_path"] = cli_path
        return ClaudeAgentOptions(**kwargs)
