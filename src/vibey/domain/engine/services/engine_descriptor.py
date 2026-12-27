# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.models.capability import Capability
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_controls import EngineControls
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_invocation import EngineInvocation
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.event_log import EventLog
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.services.engine_affordances import EngineAffordances
from vibey.domain.engine.services.interfaces.engine_descriptor_interface import (
    EngineDescriptorInterface,
)


@dataclass(frozen=True, slots=True)
class EngineDescriptor(EngineDescriptorInterface):
    engine_id: EngineId
    binary: str
    min_version: str
    state_dir: str
    done_marker: str
    auth_env: tuple[str, ...]
    capabilities: frozenset[Capability]
    effort_projection: Mapping[Effort, EngineInvocation]
    session_verb: str
    isolation_flags: Mapping[IsolationLevel, tuple[str, ...]]
    cost_per_mtok_in: float
    cost_per_mtok_out: float
    context_window: int
    base_weight: int = 1
    # Whether the engine's own `run`/`resume` CLI accepts a `--cwd` flag.
    # False for an engine that doesn't have it yet (verified against the
    # real installed binary, not assumed) -- build_argv() must not append a
    # flag the binary would reject at argument parsing, before it ever gets
    # a chance to run.
    supports_cwd_flag: bool = True
    # How the engine's `run` verb takes the plan file. None means a bare
    # positional path (claudeloop, codexloop); a string is the flag the binary
    # requires instead (one engine ADR-0078 retired took `--plan`). Verified against
    # each installed binary's own --help, never assumed -- passing a
    # positional to a binary that wants a flag fails at argument parsing,
    # before the session ever starts.
    plan_flag: str | None = None
    # Optional flag that lets an adapter keep the orchestration run id when
    # resuming a provider session. Most runners derive their state path from
    # the session id; a runner that keeps the provider's session id and vibey's
    # run id apart accepts this explicit value instead.
    resume_run_id_flag: str | None = None
    # Which side of TIER_PREFERENCE the engine sits on. PAID unless the
    # engine runs on the operator's own hardware.
    tier: EngineTier = EngineTier.PAID
    # Flags vibey passes to every new `run` so the lane has what its runner can be handed and
    # would otherwise leave off (#1666): claudeloop's web search is off unless asked for. Each
    # is checked against the runner's own `--help` by conformance, and an engine that cannot
    # serve one (claudeloop-local refuses web search) simply does not list it.
    launch_flags: tuple[str, ...] = ()
    # The `run` flag that takes the run's capability document (SP-LOOPS Phase 4, R1): the
    # person's locked plugins, skills and MCP servers, written by vibey into the run's own 0700
    # snapshot folder. None for a runner that takes no document; BUILD then gives it no snapshot
    # and records none. Checked against the runner's own `--help` by conformance.
    capabilities_flag: str | None = None
    # Whether a BUILD run that holds a web grant is given the `vibey-web` MCP connector in its
    # capability snapshot (SP-LOOPS Phase 6, Task 6; R3): true for a loop whose only way to the
    # hub's web tools is an MCP server (claudeloop, whose own web tools stay disallowed); false
    # for one with web tools of its own (the local runner runs `vibey search`) or no snapshot.
    web_connector: bool = False
    # Extra arguments for `<binary> doctor` in preflight. claudeloop-local
    # passes its profile, so the health check probes the local backend the
    # run will use rather than the Anthropic login a profile never touches.
    doctor_args: tuple[str, ...] = ()
    # The environment variables the engine's own process reads -- its runner's
    # configuration and its vendor CLI's -- passed through to its sessions on top of
    # the system basics. A trailing `*` names a prefix (`CLAUDELOOP_*`); `auth_env`
    # always passes too. Nothing else in the worker's environment reaches a session
    # unless the project declares it, and vibey's own variables never can
    # (infrastructure/engines/engine_environment.py).
    env_passthrough: tuple[str, ...] = ()
    # What a person can hand this loop besides its plan (images, files, pasted text or
    # images, plugins, MCP), each proven from the runner's own code or `--help` and the
    # proof named in `evidence`; unknown until then. `vibey loops` reports them.
    affordances: EngineAffordances = EngineAffordances()
    # The runner's own CLI verbs for a run in flight, from its CLI definition; unverified
    # until then. vibey's adapter itself steers a run through files in its run directory.
    controls: EngineControls = EngineControls()
    # Where the runner writes a run's events and how each line is shaped, from its writer.
    events: EventLog = EventLog()

    def invoke(self, effort: Effort) -> EngineInvocation:
        try:
            return self.effort_projection[effort]
        except KeyError:
            # Fall back to the highest projection at or below the requested
            # effort -- the descriptor's own saturation point.
            candidates = sorted((e for e in self.effort_projection if e <= effort), reverse=True)
            if not candidates:
                raise
            return self.effort_projection[candidates[0]]

    def saturates_at(self, effort: Effort) -> bool:
        return self.invoke(effort).achieved < effort
