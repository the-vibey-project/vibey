# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Engine descriptors: data, not code paths (rotation-and-engines.md §2). A
new engine is a new descriptor plus an adapter, with no change to
domain/rotation.py.

The effort projections for claudeloop and codexloop were originally
transcribed from rotation-and-engines.md §3, never independently checked
against a real `<binary> run --help`. They were verified for the first time
on 2026-08-18 by adding LoopProcessAdapter.help_text and running the
conformance suite's `flags` check for real against the installed binaries --
claudeloop's own effort_projection checked out, but every isolation_flags
entry across claudeloop/codexloop turned out to be fabricated, and
codexloop's entire effort_projection was invalid: `--effort` does not exist
on `codexloop run` at all (confirmed against both --help and
cli/commands/run.py directly -- the real flags are
--run-id/--transport/--model/--max-turns/--max-wait/--stream-ui only;
codexloop has no CLI-level way to set effort/reasoning depth at invocation
time, per domain/model_profile.py it starts at Effort.MEDIUM and can only
change via a runtime SetEffort event, not a flag). Every invocation at any
non-empty effort_projection entry would have failed outright at argument
parsing. Fixed to empty argv (the same behavior codexloop already has by
default) rather than guess at unverified flags -- codexloop wasn't
authenticated in this environment, so a live end-to-end invocation wasn't
possible to confirm a replacement; empty argv is the only change here
guaranteed not to make things worse, since it removes a flag that would
otherwise be rejected outright.

Two more paid engines had descriptors here until ADR-0078 retired them.
"""

from __future__ import annotations

import functools
from dataclasses import replace
from typing import Any

from vibey.domain.engine.contracts.event_envelope import EventEnvelope
from vibey.domain.engine.models.capability import Capability
from vibey.domain.engine.models.claudeloop_local_config import ClaudeloopLocalConfig
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_controls import EngineControls
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_invocation import EngineInvocation
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.event_log import EventLog
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.plugin_system import PluginSystem
from vibey.domain.engine.services.engine_affordances import EngineAffordances
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.services.interfaces.claudeloop_local_descriptors_interface import (
    ClaudeloopLocalDescriptorsInterface,
)


class ClaudeloopLocalDescriptors(ClaudeloopLocalDescriptorsInterface):
    """The claudeloop-local descriptor for one configured backend profile (ADR-0038).

    Declared by `interfaces/descriptors_interface.py`. A class rather than a constant
    because two of its facts are the operator's, not the code's: the claudeloop
    profile it runs (which carries the local server's base_url and model tiers) and
    the context window that profile was sized for.

    - **Same binary, same run layout.** `claudeloop`, `.claudeloop` runs and the
      claudeloop done marker: the profile changes where Claude Code sends requests,
      not how claudeloop writes a run.
    - **Effort is a model tier, never `--effort`.** A local profile does not forward
      `--effort` (claudeloop's `pass_effort` is off there), so every level passes
      `--profile <name>` plus a `--preset` that picks the profile's `model_low`,
      `model_medium` or `model_high`. The honest ceiling is STANDARD: HIGH and MAX
      run the profile's top tier and say they achieved STANDARD, so fidelity scoring
      sees a local model for what it is rather than for what it was asked to be.
    - **No credential, no price.** `auth_env=()` and 0/0 per million tokens: the
      profile scrubs the paid key, and claudeloop records every local turn at $0.
    - **STRUCTURED_VERDICT only when claimed.** A local model has to prove it can
      make the tool call a verdict is (`structured_verdict` in the config, then
      conformance); claimed and unproven, conformance fails and the engine is
      ineligible rather than trusted to report its own completion.
    """

    # claudeloop's own vocabulary: `--preset low|medium|high` selects the model
    # tier, and a local profile maps each tier onto one of its own models.
    _CLAUDELOOP_ENV = ("CLAUDELOOP_*", "CLAUDE_CODE_*", "CLAUDE_CONFIG_DIR", "ANTHROPIC_*")

    _RUN_EVENTS = "{cwd}/{state_dir}/runs/{run_id}/events.jsonl"

    _SKILLS_CONTEXT = (
        "when the project sets skills_context.mode = inject, vibey appends the vibey-skills "
        "context packet to the plan's text before the run starts (vibey "
        "application/build_implement_handler.py), whichever engine runs it"
    )

    _CLAUDELOOP_SNAPSHOT = (
        "a BUILD run is started with `run --capabilities PATH`, the run's locked snapshot document "
        "(claudeloop cli/commands/run.py; unit-proven; real-run probe pending)"
    )

    _CLAUDELOOP_OVERLAY = (
        "`CapabilityOptionsOverlay` sets `setting_sources=[]` and `strict_mcp_config=True`, so no "
        "user, project or local Claude setting loads (claudeloop "
        "infrastructure/agent/capability_overlay.py)"
    )

    _LOCAL_SNAPSHOT = (
        "a BUILD run is started with `run --capabilities PATH`, the run's locked snapshot document "
        "(qwenloop cli/app.py)"
    )

    _LOCAL_PROBE = "unit-proven; real-run probe pending"

    _LOCAL_SKILL_TOOLS = (
        "`skills_list` and `skill_read` page them from a `SkillShelf` "
        "(vibey.capabilities.runners.skill_shelf) within `[loops] capability_answer_tokens` "
        "per answer, never cut (qwenloop infrastructure/tools.py)"
    )

    _CLAUDELOOP_WEB = (
        "when the worker finds a hub running, BUILD mints the run its own web-only grant and adds one "
        "MCP server to the run's snapshot, `vibey-web` (SP-LOOPS Phase 6, Task 6; vibey "
        "application/web_connector.py, application/loop_capabilities_service.py `grant_web`): local, "
        'so `"type": "stdio"`, started through the scrubbed launcher with only `VIBEY_HUB_URL` and '
        "`VIBEY_WEB_TOKEN_FILE` (claudeloop domain/mcp_config.py), running `vibey mcp --scope web "
        "--token-file <the run's token file>`, which serves exactly `vibey_search` and `vibey_fetch` "
        "through the hub with the run's own token (vibey cli/mcp.py). With no hub, or no grant, the "
        "snapshot carries no `vibey-web`, and the run's plan and `VIBEY_WEB_STATE` say search is off "
        "and why. Claude Code's own `WebSearch` and `WebFetch` stay disallowed, "
        "`CLAUDE_BUILTIN_WEB_TOOLS` (claudeloop domain/capabilities.py, "
        "infrastructure/capabilities/snapshot_applier.py)"
    )

    _CLAUDELOOP_AFFORDANCES = EngineAffordances(
        files=True,
        paste_text=True,
        plugins=PluginSystem.CLAUDE_PLUGINS,
        mcp=True,
        skills=True,
        web_search=True,
        evidence={
            "files": f"it runs in the worktree (`run --cwd`); {_CLAUDELOOP_SNAPSHOT}, whose "
            "folders become the session's `add_dirs`; and `--attach` copies reach the agent "
            "through the run's attachments folder, which `gateway_payload` adds to `add_dirs` and "
            "names in the prompt (claudeloop infrastructure/resources/adapter.py `attachments_dir`)",
            "paste_text": "`prompt TEXT --now|--at-break` (claudeloop cli/commands/prompt.py); "
            "the plan itself is text",
            "plugins": f"{_CLAUDELOOP_SNAPSHOT}; {_CLAUDELOOP_OVERLAY}, and each of the snapshot's "
            "plugin folders becomes a local `plugins` entry, which Claude Code loads as "
            "`--plugin-dir`; `run --plugin` adds to them",
            "mcp": f"{_CLAUDELOOP_SNAPSHOT}; `McpConfigTranslator` types each of its MCP servers: "
            'a local one is `"type": "stdio"`, started through the scrubbed launcher, and a remote '
            'one `"type": "http"`, never `sse` (claudeloop domain/mcp_config.py); '
            f"{_CLAUDELOOP_OVERLAY}; `run --connector` adds to them",
            "skills": f"{_CLAUDELOOP_SNAPSHOT}; `CapabilityOptionsOverlay` enables exactly the "
            "catalog's skills by qualified name (`plugin:skill`) as the Claude Agent SDK's `skills` "
            "option (claudeloop infrastructure/agent/capability_overlay.py); `run --skill` adds to "
            "them",
            "web_search": f"{_CLAUDELOOP_WEB} unless the person sets `[loops] builtin_web`, which "
            "is false by default; vibey passes neither `--web-search` nor `--deep-research`; "
            "unit-proven; real-run probe pending",
        },
    )

    _CLAUDELOOP_CONTROLS = EngineControls(
        stop=("stop", "--run-id", "{run_id}", "--cwd", "{cwd}"),
        wind_down=("wind-down", "--run-id", "{run_id}", "--cwd", "{cwd}"),
        prompt=("prompt", "{text}", "--now", "--run-id", "{run_id}", "--cwd", "{cwd}"),
    )

    _CLAUDELOOP_EVENTS = EventLog(path=_RUN_EVENTS, envelope=EventEnvelope.EVENT_TYPE_PAYLOAD)

    CLAUDELOOP = EngineDescriptor(
        engine_id=EngineId.CLAUDELOOP,
        binary="claudeloop",
        min_version="0.1.0",
        state_dir=".claudeloop",
        done_marker="CLAUDELOOP_TASK_FULLY_COMPLETE",
        auth_env=("ANTHROPIC_API_KEY",),
        # claudeloop's own settings, and Claude Code's: its config directory, its
        # CLAUDE_CODE_* switches and the ANTHROPIC_* endpoint, model and credential names.
        env_passthrough=_CLAUDELOOP_ENV,
        capabilities=frozenset(
            {
                Capability.SAVEPOINTS,
                Capability.UNWIND,
                Capability.STRUCTURED_VERDICT,
                Capability.MID_RUN_PROMPT,
                Capability.MID_RUN_MODEL,
                Capability.MID_RUN_EFFORT,
                Capability.SLASH_COMMANDS,
                Capability.SNAPSHOT,
                Capability.SANDBOX,
            }
        ),
        effort_projection={
            Effort.TRIVIAL: EngineInvocation(
                ("--preset", "low", "--effort", "low"), achieved=Effort.TRIVIAL
            ),
            Effort.LOW: EngineInvocation(
                ("--preset", "low", "--effort", "medium"), achieved=Effort.LOW
            ),
            Effort.STANDARD: EngineInvocation(
                ("--preset", "medium", "--effort", "high"), achieved=Effort.STANDARD
            ),
            Effort.HIGH: EngineInvocation(
                ("--preset", "high", "--effort", "high"), achieved=Effort.HIGH
            ),
            Effort.MAX: EngineInvocation(
                ("--preset", "high", "--effort", "max"), achieved=Effort.MAX
            ),
            # ULTRA (ADR-0063): the top tier, and no `--max-turns` -- vibey passes none.
            Effort.ULTRA: EngineInvocation(
                ("--preset", "high", "--effort", "max"), achieved=Effort.ULTRA
            ),
        },
        session_verb="sessions",
        # No `--web-search` or `--deep-research` (SP-LOOPS Phase 4, R4): the snapshot's
        # `[loops] builtin_web` decides the built-in web tools, and claudeloop refuses
        # `--web-search` beside a snapshot that switches them off (R12).
        # `--strict-mcp`: every session vibey starts is unattended with permissions bypassed,
        # so none is offered the person's own connectors (mail, chat, drive, browser).
        launch_flags=("--strict-mcp", "--confine-writes"),
        # `run --capabilities PATH` (claudeloop cli/commands/run.py): the run's locked snapshot
        # document, which BUILD writes before the session starts (SP-LOOPS Phase 4, R1).
        capabilities_flag="--capabilities",
        # Its only way to the hub's web tools is an MCP server: BUILD adds `vibey-web` to the
        # snapshot of a run that holds a web grant (SP-LOOPS Phase 6, Task 6; R3).
        web_connector=True,
        # --permission-mode is real (confirmed via --help), but its actual value
        # vocabulary is Literal["bypass", "manual", "accept-edits", "plan",
        # "auto"] (domain/permission.py in the claudeloop repo) -- "container"
        # and "vm" were never valid values. claudeloop has no verified
        # container/VM isolation mechanism today; empty argv is honest about
        # that rather than passing a value the CLI would reject.
        isolation_flags={
            IsolationLevel.WORKTREE: (),
            IsolationLevel.CONTAINER: (),
            IsolationLevel.VM: (),
        },
        cost_per_mtok_in=3.0,
        cost_per_mtok_out=15.0,
        context_window=200_000,
        base_weight=3,
        affordances=_CLAUDELOOP_AFFORDANCES,
        controls=_CLAUDELOOP_CONTROLS,
        events=_CLAUDELOOP_EVENTS,
    )

    CODEXLOOP = EngineDescriptor(
        engine_id=EngineId.CODEXLOOP,
        binary="codexloop",
        min_version="0.1.0",
        state_dir=".codexloop",
        done_marker="CODEXLOOP_TASK_FULLY_COMPLETE",
        auth_env=("OPENAI_API_KEY",),
        # codexloop's settings and the Codex CLI's (CODEX_HOME, CODEX_API_KEY), the OpenAI
        # endpoint names, and the Azure OpenAI pair codexloop's Azure lane authenticates
        # with -- a model endpoint key, not a cloud-control credential.
        env_passthrough=(
            "CODEXLOOP_*",
            "CODEX_*",
            "OPENAI_*",
            "AZURE_OPENAI_API_KEY",
            "AZURE_OPENAI_ENDPOINT",
        ),
        capabilities=frozenset(
            {
                Capability.SAVEPOINTS,
                Capability.UNWIND,
                Capability.STRUCTURED_VERDICT,
                # Its runner queues a prompt control's text for the next turn
                # (codexloop application/runner.py `_apply_controls`); see `controls`.
                Capability.MID_RUN_PROMPT,
                Capability.SNAPSHOT,
                Capability.SANDBOX,
            }
        ),
        # codexloop's `run` has no --effort flag at all (confirmed via --help
        # and cli/commands/run.py directly) and no other CLI-level way to set
        # effort/reasoning depth at invocation. Per domain/model_profile.py it
        # always starts at its own internal Effort.MEDIUM and can only change
        # via a runtime SetEffort event mid-run, not a launch flag. Empty argv
        # for every level is the honest projection: vibey's effort request
        # doesn't change codexloop's behavior today, whereas the previous
        # ("--effort", ...) argv would have made every real invocation fail
        # outright at argument parsing.
        effort_projection={
            Effort.TRIVIAL: EngineInvocation((), achieved=Effort.STANDARD),
            Effort.LOW: EngineInvocation((), achieved=Effort.STANDARD),
            Effort.STANDARD: EngineInvocation((), achieved=Effort.STANDARD),
            Effort.HIGH: EngineInvocation((), achieved=Effort.STANDARD),
            Effort.MAX: EngineInvocation(
                (), achieved=Effort.STANDARD, notes="codexloop has no CLI-level effort control"
            ),
            Effort.ULTRA: EngineInvocation(
                (), achieved=Effort.STANDARD, notes="codexloop has no CLI-level effort control"
            ),
        },
        session_verb="threads",
        # Same reasoning as claudeloop's isolation_flags above: --sandbox and
        # --approval aren't real codexloop run flags (confirmed via --help),
        # and no verified container/VM mechanism exists for codexloop today.
        isolation_flags={
            IsolationLevel.WORKTREE: (),
            IsolationLevel.CONTAINER: (),
            IsolationLevel.VM: (),
        },
        cost_per_mtok_in=2.0,
        cost_per_mtok_out=8.0,
        context_window=200_000,
        base_weight=2,
        # `codexloop run` doesn't accept --cwd yet -- confirmed directly:
        # `codexloop run <plan> --cwd <dir>` fails at argument parsing with
        # "No such option: --cwd" before the process ever starts. build_argv()
        # appending it unconditionally meant LoopProcessAdapter could never
        # actually drive codexloop; caught by a real subprocess-level
        # conformance test (tests/live/test_scripted_binary_conformance.py),
        # not assumed. Safe without it: LoopProcessAdapter.start() already
        # spawns the subprocess with the OS-level cwd set to the worktree
        # (create_subprocess_exec(..., cwd=spec.worktree_path)), and codexloop's
        # own bootstrap.py falls back to Path.cwd() when --cwd is absent.
        supports_cwd_flag=False,
        affordances=EngineAffordances(
            files=True,
            paste_text=True,
            plugins=PluginSystem.SKILLS_CONTEXT,
            # Unknown, not yes: no code under codexloop passes an MCP server to Codex. Whatever
            # Codex's own configuration mounts is Codex's, unverified from this tree (SP-LOOPS
            # Phase 8 waits on an operator-run check against a real Codex).
            mcp=None,
            evidence={
                "mcp": "unknown: codexloop has no MCP code -- its exec argv carries only approval, "
                "sandbox, network, effort and `--add-dir` (codexloop infrastructure/agent/argv.py), "
                "and its doctor only lists the OAuth MCP servers a caller names "
                "(infrastructure/doctor_env.py); whether Codex's own configuration mounts any is "
                "not shown by this tree",
                "files": "it runs in the worktree as its working directory, and its exec argv "
                "carries `--add-dir` (codexloop infrastructure/agent/argv.py)",
                "paste_text": "`prompt TEXT --now|--next-turn` (codexloop cli/commands/prompt.py); "
                "the plan itself is text",
                "plugins": _SKILLS_CONTEXT,
            },
        ),
        # Like its `run`, none of these takes `--cwd`: each acts on the run under the working
        # directory it is started in (codexloop cli/commands/stop.py, wind_down_cmd.py,
        # prompt.py; `prompt` needs exactly one of `--now` or `--next-turn`).
        controls=EngineControls(
            stop=("stop", "--run-id", "{run_id}"),
            wind_down=("wind-down", "--run-id", "{run_id}"),
            prompt=("prompt", "{text}", "--now", "--run-id", "{run_id}"),
        ),
        # The wrapped Codex CLI's own events, flat and keyed `"type"`, and codexloop's
        # `{"type": "run.verdict", ...}` (codexloop infrastructure/events.py, application/runner.py).
        events=EventLog(path=_RUN_EVENTS, envelope=EventEnvelope.TYPE),
    )

    QWENLOOP = EngineDescriptor(
        engine_id=EngineId.QWENLOOP,
        binary="qwenloop",
        min_version="0.1.0",
        state_dir=".qwenloop",
        done_marker="QWENLOOP_TASK_FULLY_COMPLETE",
        auth_env=(),
        # QWENLOOP_BASE_URL also arrives through the adapter's overlay, derived from
        # VIBEY_OLLAMA_URL -- which itself never reaches the session. Its model does not:
        # qwenloop runs the Qwen model it names itself (ADR-0064) unless QWENLOOP_MODEL says.
        env_passthrough=("QWENLOOP_*",),
        # No attachments or web search: `attach` and `web-search` only echo (qwenloop cli/app.py
        # `_local_equivalent`). A mid-run prompt it does take: the runner adds each pending
        # `prompt` control to the conversation at the next turn boundary (qwenloop
        # application/runner.py, `take_prompts`); see `controls`. The other claims are not
        # re-verified here, and `savepoints`, `unwind`, `effort`, `slash` and `sandbox` are
        # echo-only commands in the same list.
        capabilities=frozenset(Capability) - {Capability.ATTACHMENTS, Capability.WEB_SEARCH},
        effort_projection={
            Effort.TRIVIAL: EngineInvocation(("--max-turns", "8"), achieved=Effort.TRIVIAL),
            Effort.LOW: EngineInvocation(("--max-turns", "16"), achieved=Effort.LOW),
            Effort.STANDARD: EngineInvocation(("--max-turns", "40"), achieved=Effort.STANDARD),
            Effort.HIGH: EngineInvocation(("--max-turns", "64"), achieved=Effort.HIGH),
            Effort.MAX: EngineInvocation(("--max-turns", "96"), achieved=Effort.MAX),
            # ULTRA (ADR-0063): no `--max-turns`. The runner still ends a session at its own
            # configured limit, so the adapter re-invokes it pass after pass (the ULTRA
            # improvement loop, application/build_implement_handler.py) until Stop or a cap.
            Effort.ULTRA: EngineInvocation((), achieved=Effort.ULTRA),
        },
        session_verb="sessions",
        isolation_flags={
            IsolationLevel.WORKTREE: (),
            IsolationLevel.CONTAINER: (),
            IsolationLevel.VM: (),
        },
        cost_per_mtok_in=0.0,
        cost_per_mtok_out=0.0,
        context_window=32_768,
        base_weight=1,
        tier=EngineTier.LOCAL,
        # `run --capabilities PATH` (qwenloop cli/app.py): the run's locked snapshot document, which
        # BUILD writes before the session starts; a refused one exits 78 (SP-LOOPS Phase 5, R3).
        capabilities_flag="--capabilities",
        affordances=EngineAffordances(
            images=False,
            files=True,
            paste_text=True,
            paste_images=False,
            plugins=PluginSystem.VIBEY_BUNDLE,
            mcp=True,
            skills=True,
            # Its own `web_search` and `web_fetch` tools, which reach the hub with the session's own
            # grant (SP-LOOPS Phase 6); it is not given the `vibey-web` connector as well.
            web_search=True,
            evidence={
                "images": "its model-facing tools are read_file, write_file, edit_file, shell, "
                "search, find and open_file (qwenloop domain/model.py `CODING_TOOL_NAMES`), and "
                "every message it sends is text (`ChatMessage.content: str`, same module)",
                "files": "its file tools read and write paths inside the worktree "
                "(qwenloop infrastructure/tools.py)",
                "paste_text": "the plan is text, and is the first message it sends",
                "paste_images": "every message it sends is text (`ChatMessage.content: str`, "
                "qwenloop domain/model.py)",
                "plugins": f"{_LOCAL_SNAPSHOT}, taken as the vibey bundle: its skills and its "
                "plugin commands (`commands/*.md`) as text the model retrieves, where "
                f"{_LOCAL_SKILL_TOOLS}, and its MCP servers (see `mcp`); no plugin hooks or agents. "
                f"The skills-context packet still reaches the plan: {_SKILLS_CONTEXT}; "
                f"{_LOCAL_PROBE}",
                "mcp": f"{_LOCAL_SNAPSHOT}; `mcp_list` and `mcp_call` reach exactly the snapshot's "
                "servers through an `McpSessionPool`, one session per server for the run, closed "
                "when it ends: a local server over `StdioTransport` through the scrubbed launcher, "
                "a remote one over `HttpTransport` (vibey.mcp.runners); one tool's input "
                "schema is fetched when asked for, and each answer is held to `[loops] "
                "capability_answer_tokens`. Without a snapshot they reach the stdio servers the "
                "operator declared in ~/.claude.json and QWENLOOP_MCP_CONFIG; never the worktree's "
                "`.mcp.json`, which the model and a checked-out repository can write (qwenloop "
                f"infrastructure/mcp.py, infrastructure/tools.py); {_LOCAL_PROBE}",
                "skills": f"{_LOCAL_SNAPSHOT}; its system prompt lists the snapshot's skills by name "
                "and description, falling back to names and then to a count, and says so, within "
                "`[loops] capability_prompt_tokens` (vibey.capabilities.runners."
                "capability_listing), and "
                f"{_LOCAL_SKILL_TOOLS}; {_LOCAL_PROBE}",
                "web_search": "`web_search` and `web_fetch` are among its model-facing tools and "
                "run vibey's own `vibey search` and `vibey fetch`, which reach the hub with the "
                "session's own web grant, `VIBEY_HUB_URL` and `VIBEY_WEB_TOKEN_FILE`, when the worker "
                "found one running, and otherwise say search is off and why (qwenloop domain/model.py "
                "`CODING_TOOL_NAMES`; infrastructure/tools.py, infrastructure/web_search.py). `[loops] builtin_web` does not change "
                "them: that key governs Claude Code's own web tools, which this runner does not have, "
                "and qwenloop does not read it",
            },
        ),
        # Each takes the run id positionally, then `prompt` its text, and `--cwd` (qwenloop
        # cli/app.py). The runner reads the prompt at the next turn boundary and moves it to
        # `control/ack`, so it reaches the model once (qwenloop application/runner.py,
        # infrastructure/run_store.py `take_prompts`).
        controls=EngineControls(
            stop=("stop", "{run_id}", "--cwd", "{cwd}"),
            wind_down=("wind-down", "{run_id}", "--cwd", "{cwd}"),
            prompt=("prompt", "{run_id}", "{text}", "--cwd", "{cwd}"),
        ),
        # Flat, keyed `"type"` (qwenloop application/runner.py, infrastructure/run_store.py).
        events=EventLog(path=_RUN_EVENTS, envelope=EventEnvelope.TYPE),
    )

    GPTOSSLOOP = replace(
        QWENLOOP,
        engine_id=EngineId.GPTOSSLOOP,
        binary="gptossloop",
        min_version="0.3.0",
        # GPTOSSLOOP_BASE_URL and GPTOSSLOOP_MODEL also arrive through the adapter's
        # overlay, derived from VIBEY_OLLAMA_URL -- which itself never reaches the session.
        env_passthrough=("GPTOSSLOOP_*",),
    )

    _PRESETS: dict[Effort, tuple[str, Effort]] = {
        Effort.TRIVIAL: ("low", Effort.TRIVIAL),
        Effort.LOW: ("low", Effort.LOW),
        Effort.STANDARD: ("medium", Effort.STANDARD),
        Effort.HIGH: ("high", Effort.STANDARD),
        Effort.MAX: ("high", Effort.STANDARD),
        Effort.ULTRA: ("high", Effort.STANDARD),
    }
    _CAPABILITIES = frozenset(
        {
            Capability.SAVEPOINTS,
            Capability.UNWIND,
            Capability.MID_RUN_PROMPT,
            Capability.MID_RUN_MODEL,
            Capability.SLASH_COMMANDS,
            Capability.SNAPSHOT,
            Capability.SANDBOX,
        }
    )

    def build(self, config: ClaudeloopLocalConfig | None = None) -> EngineDescriptor:
        settings = config if config is not None else ClaudeloopLocalConfig()
        profile = ("--profile", settings.profile)
        capabilities = set(self._CAPABILITIES)
        if settings.structured_verdict:
            capabilities.add(Capability.STRUCTURED_VERDICT)
        return EngineDescriptor(
            engine_id=EngineId.CLAUDELOOP_LOCAL,
            binary=ClaudeloopLocalDescriptors.CLAUDELOOP.binary,
            # The release that shipped claudeloop's `--profile`; the conformance
            # `flags` check is what actually refuses a binary without it.
            min_version="0.8.0",
            state_dir=ClaudeloopLocalDescriptors.CLAUDELOOP.state_dir,
            done_marker=ClaudeloopLocalDescriptors.CLAUDELOOP.done_marker,
            auth_env=(),
            # The same binary reads the same variables; the profile scrubs the paid key.
            env_passthrough=ClaudeloopLocalDescriptors.CLAUDELOOP.env_passthrough,
            capabilities=frozenset(capabilities),
            effort_projection={
                effort: EngineInvocation(
                    (*profile, "--preset", preset),
                    achieved=achieved,
                    notes=""
                    if achieved is effort
                    else "a local model's honest ceiling is STANDARD; runs the top tier",
                )
                for effort, (preset, achieved) in self._PRESETS.items()
            },
            session_verb=ClaudeloopLocalDescriptors.CLAUDELOOP.session_verb,
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=0.0,
            cost_per_mtok_out=0.0,
            context_window=settings.context_window,
            base_weight=1,
            tier=EngineTier.PAID,
            doctor_args=profile,
            launch_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.launch_flags,
            # The same binary takes the same snapshot document (SP-LOOPS Phase 4, R11).
            capabilities_flag=ClaudeloopLocalDescriptors.CLAUDELOOP.capabilities_flag,
            # And so the same `vibey-web` connector: an MCP server is a client-side tool, which a
            # local backend serves as any other (SP-LOOPS Phase 6, Task 6).
            web_connector=ClaudeloopLocalDescriptors.CLAUDELOOP.web_connector,
            # The same binary, so the same verbs, run directory and envelope.
            affordances=replace(
                ClaudeloopLocalDescriptors.CLAUDELOOP.affordances,
                evidence={
                    **ClaudeloopLocalDescriptors.CLAUDELOOP.affordances.evidence,
                    "web_search": f"{ClaudeloopLocalDescriptors._CLAUDELOOP_WEB} always, even when `[loops] builtin_web` "
                    "is true, which is said in a notice: a local backend cannot serve "
                    "Anthropic's server-side tools, and claudeloop refuses `--web-search` and "
                    "`--deep-research` against one (SP-LOOPS Phase 4, R11; claudeloop "
                    "domain/backend.py `check_tools`); unit-proven; real-run probe pending",
                },
            ),
            controls=ClaudeloopLocalDescriptors.CLAUDELOOP.controls,
            events=ClaudeloopLocalDescriptors.CLAUDELOOP.events,
        )

    @classmethod
    @functools.cache
    def claudeloop_local(cls) -> EngineDescriptor:
        return ClaudeloopLocalDescriptors().build()

    DEFAULT_DESCRIPTORS: tuple[EngineDescriptor, ...] = (
        CLAUDELOOP,
        CODEXLOOP,
    )

    @classmethod
    @functools.cache
    def local_descriptors(cls) -> tuple[EngineDescriptor, EngineDescriptor]:
        """The sovereign engines, tier LOCAL: sovereignloop's adapters."""
        return (
            ClaudeloopLocalDescriptors.GPTOSSLOOP,
            ClaudeloopLocalDescriptors.QWENLOOP,
        )

    @classmethod
    @functools.cache
    def all_descriptors(cls) -> tuple[Any, ...]:
        return (
            *ClaudeloopLocalDescriptors.DEFAULT_DESCRIPTORS,
            *ClaudeloopLocalDescriptors.local_descriptors(),
            # Paid-side and declared-only (ADR-0137). A project's own descriptor is built
            # from its profile; this default one keys `by_engine_id`.
            ClaudeloopLocalDescriptors.claudeloop_local(),
        )

    @classmethod
    @functools.cache
    def by_engine_id(cls) -> dict[Any, Any]:
        return {d.engine_id: d for d in ClaudeloopLocalDescriptors.all_descriptors()}
