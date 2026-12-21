# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.domain.engine.models.capability import Capability
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_invocation import EngineInvocation
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor


def _descriptor(effort_projection: dict[Effort, EngineInvocation]) -> EngineDescriptor:
    return EngineDescriptor(
        engine_id=EngineId.CODEXLOOP,
        binary="codexloop",
        min_version="1.0.0",
        state_dir=".codexloop",
        done_marker="CODEXLOOP_TASK_FULLY_COMPLETE",
        auth_env=("OPENAI_API_KEY",),
        capabilities=frozenset({Capability.STRUCTURED_VERDICT}),
        effort_projection=effort_projection,
        session_verb="resume",
        isolation_flags={IsolationLevel.WORKTREE: ()},
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=2.0,
        context_window=128_000,
    )


def test_invoke_returns_exact_projection_when_present() -> None:
    descriptor = _descriptor(
        {
            Effort.LOW: EngineInvocation(("--effort", "low"), achieved=Effort.LOW),
            Effort.HIGH: EngineInvocation(("--effort", "high"), achieved=Effort.HIGH),
        }
    )

    assert descriptor.invoke(Effort.LOW).achieved is Effort.LOW
    assert descriptor.invoke(Effort.HIGH).achieved is Effort.HIGH


def test_invoke_falls_back_to_highest_projection_at_or_below_requested() -> None:
    descriptor = _descriptor(
        {
            Effort.TRIVIAL: EngineInvocation((), achieved=Effort.TRIVIAL),
            Effort.HIGH: EngineInvocation(("--effort", "high"), achieved=Effort.HIGH),
        }
    )

    invocation = descriptor.invoke(Effort.MAX)

    assert invocation.achieved is Effort.HIGH


def test_invoke_raises_when_no_projection_at_or_below_requested() -> None:
    descriptor = _descriptor(
        {Effort.HIGH: EngineInvocation(("--effort", "high"), achieved=Effort.HIGH)}
    )

    with pytest.raises(KeyError):
        descriptor.invoke(Effort.LOW)


@pytest.mark.parametrize(
    ("requested", "achieved", "expected_saturated"),
    [
        (Effort.HIGH, Effort.HIGH, False),
        (Effort.MAX, Effort.HIGH, True),
        (Effort.LOW, Effort.LOW, False),
        (Effort.STANDARD, Effort.HIGH, False),
    ],
)
def test_saturates_at_truth_table(
    requested: Effort, achieved: Effort, expected_saturated: bool
) -> None:
    descriptor = _descriptor({requested: EngineInvocation((), achieved=achieved)})

    assert descriptor.saturates_at(requested) is expected_saturated


def test_job_requirement_defaults() -> None:
    requirement = JobRequirement(effort=Effort.STANDARD)

    assert requirement.capabilities == frozenset()
    assert requirement.excluded == frozenset()


def test_job_requirement_excluded_carries_the_must_differ_constraint() -> None:
    requirement = JobRequirement(effort=Effort.HIGH, excluded=frozenset({EngineId.CLAUDELOOP}))

    assert EngineId.CLAUDELOOP in requirement.excluded


def test_local_engines_are_preferred_before_paid_ones() -> None:
    """Sub-doctrine 8.a, as data: the sovereign tier is tried first (ADR-0038)."""
    from vibey.domain.engine.models.engine_tier import EngineTier
    from vibey.domain.engine.services.engine import Engine

    assert Engine.TIER_PREFERENCE == (EngineTier.LOCAL, EngineTier.PAID)


def test_claudeloop_local_is_its_own_engine_id_not_a_flag() -> None:
    from vibey.domain.engine.models.engine_id import EngineId

    assert EngineId("claudeloop-local") is EngineId.CLAUDELOOP_LOCAL


def test_a_misconfigured_backend_exits_ex_config() -> None:
    from vibey.domain.engine.services.engine import Engine

    assert Engine.EXIT_CODE_BACKEND_MISCONFIGURED == 78
    assert Engine.EXIT_CODE_BACKEND_MISCONFIGURED != Engine.EXIT_CODE_WIND_DOWN


# -- the two loops and what a descriptor declares about running one ----------------------------


def test_the_family_runs_exactly_two_loops_one_per_tier() -> None:
    from vibey.domain.engine.models.engine_tier import EngineTier
    from vibey.domain.engine.models.loop import Loop
    from vibey.domain.engine.services.engine import Engine

    assert [loop.value for loop in Loop] == ["sovereignloop", "paidloop"]
    assert dict(Engine.LOOP_BY_TIER) == {
        EngineTier.LOCAL: Loop.SOVEREIGNLOOP,
        EngineTier.PAID: Loop.PAIDLOOP,
    }


def test_sovereign_is_the_default_and_claude_the_paid_default() -> None:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.loop import Loop
    from vibey.domain.engine.services.engine import Engine

    assert Engine.DEFAULT_LOOP is Loop.PAIDLOOP
    assert Engine.paid_default_engine() is EngineId.CLAUDELOOP


def test_the_repealed_opencode_engine_is_deleted_and_nothing_is_left_repealed() -> None:
    """Canon 8.b repealed OpenCode; its engine and runner are now deleted, so no engine
    waits between repeal and deletion."""
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.services.engine import Engine

    assert "opencode" not in {engine.value for engine in EngineId}
    assert frozenset() == Engine.REPEALED_FROM_LOOPS


def test_a_stored_opencode_engine_id_still_reads_verbatim() -> None:
    """Rows written while opencode was an engine stay in the append-only ledger and the
    shared tables; a reader keeps the text instead of raising on it."""
    from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
    from vibey.domain.engine.services.engine import Engine

    assert Engine.engine_id_parser().parse("opencode") == UnrecognizedEngineId("opencode")


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
def test_an_engine_retired_by_adr_0078_is_gone_and_refused_by_name(retired: str) -> None:
    """ADR-0078 deleted cursorloop and agyloop with their runners. Naming one where an
    operator's word becomes an `EngineId` -- a flag, an allow-list, an engine environment --
    is refused saying so, never read as a typo (12.e)."""
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.services.engine import Engine

    assert retired not in {engine.value for engine in EngineId}
    assert "ADR-0078" in Engine.RETIRED_ENGINES[retired]
    with pytest.raises(ValueError, match=rf"'{retired}' is not a valid EngineId -- .*ADR-0078"):
        EngineId(retired)


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
def test_a_stored_row_naming_a_retired_engine_still_reads_verbatim(retired: str) -> None:
    """The ledger is append-only: rows written while the engine existed stay valid history,
    read as the text they hold rather than raising."""
    from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
    from vibey.domain.engine.services.engine import Engine

    assert Engine.engine_id_parser().parse(retired) == UnrecognizedEngineId(retired)


def test_an_engine_id_never_known_keeps_the_enums_own_refusal() -> None:
    from vibey.domain.engine.models.engine_id import EngineId

    with pytest.raises(ValueError, match=r"^'nosuchloop' is not a valid EngineId$"):
        EngineId("nosuchloop")
    with pytest.raises(ValueError, match=r"is not a valid EngineId$"):
        EngineId(7)  # type: ignore[arg-type]


def test_a_descriptor_declares_nothing_it_has_not_shown() -> None:
    """Every new fact defaults to unknown, so an engine nobody has checked shows no menu,
    no control and no event log."""
    from vibey.domain.engine.models.engine_controls import EngineControls
    from vibey.domain.engine.models.event_log import EventLog
    from vibey.domain.engine.services.engine_affordances import EngineAffordances

    unknown = _descriptor({})
    assert unknown.affordances == EngineAffordances()
    assert unknown.controls == EngineControls()
    assert unknown.events == EventLog()
    affordances = EngineAffordances()
    assert (
        affordances.images,
        affordances.files,
        affordances.paste_text,
        affordances.paste_images,
        affordances.plugins,
        affordances.mcp,
        affordances.skills,
        affordances.web_search,
    ) == (None, None, None, None, None, None, None, None)
    assert affordances.evidence == {}
    assert (EventLog().path, EventLog().envelope) == (None, None)
    controls = EngineControls()
    assert (controls.stop, controls.wind_down, controls.prompt) == (None, None, None)


def test_plugin_systems_are_skills_context_claude_plugins_and_vibey_bundle() -> None:
    """SP-LOOPS Phase 5 (design Decision 8): a loop that cannot run Claude Code's own plugins
    takes the person's locked snapshot as the vibey bundle."""
    from vibey.domain.engine.models.plugin_system import PluginSystem

    assert [system.value for system in PluginSystem] == [
        "skills-context",
        "claude-plugins",
        "vibey-bundle",
    ]
    assert PluginSystem.VIBEY_BUNDLE.value == "vibey-bundle"


def test_vibey_bundle_grants_plugins_and_skills_context_does_not() -> None:
    """Claude's own plugins or vibey's bundle grant plugins; a context packet in the plan does
    not, and neither does an unknown."""
    from vibey.domain.engine.models.plugin_system import PluginSystem
    from vibey.domain.engine.services.engine_affordances import EngineAffordances

    def gaps(plugins: PluginSystem | None) -> tuple[str, ...]:
        return EngineAffordances(
            skills=True, plugins=plugins, mcp=True, web_search=True
        ).full_access_gaps()

    assert gaps(PluginSystem.VIBEY_BUNDLE) == ()
    assert gaps(PluginSystem.CLAUDE_PLUGINS) == ()
    assert gaps(PluginSystem.SKILLS_CONTEXT) == ("plugins",)
    assert gaps(None) == ("plugins",)


def test_the_event_envelopes_are_named_as_the_contract_names_them() -> None:
    from vibey.domain.engine.contracts.event_envelope import EventEnvelope

    assert [envelope.value for envelope in EventEnvelope] == [
        "type",
        "event_type+payload",
        "event_type",
    ]


def test_unknown_is_a_gap_not_a_grant() -> None:
    from vibey.domain.engine.services.engine_affordances import EngineAffordances

    assert EngineAffordances().full_access_gaps() == ("skills", "plugins", "mcp", "web_search")


def test_a_lane_with_all_four_has_no_gap() -> None:
    from vibey.domain.engine.models.plugin_system import PluginSystem
    from vibey.domain.engine.services.engine_affordances import EngineAffordances

    full = EngineAffordances(
        skills=True, plugins=PluginSystem.CLAUDE_PLUGINS, mcp=True, web_search=True
    )
    assert full.full_access_gaps() == ()


def test_each_capability_is_its_own_gap() -> None:
    from dataclasses import replace

    from vibey.domain.engine.models.plugin_system import PluginSystem
    from vibey.domain.engine.services.engine_affordances import EngineAffordances

    full = EngineAffordances(
        skills=True, plugins=PluginSystem.CLAUDE_PLUGINS, mcp=True, web_search=True
    )
    assert replace(full, skills=False).full_access_gaps() == ("skills",)
    assert replace(full, plugins=PluginSystem.SKILLS_CONTEXT).full_access_gaps() == ("plugins",)
    assert replace(full, mcp=False).full_access_gaps() == ("mcp",)
    assert replace(full, web_search=None).full_access_gaps() == ("web_search",)
