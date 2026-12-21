# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey loops`: the document a client reads, and the table a person reads.

Everything here runs with no database: `VIBEY_PG_URL` is removed for every call, and the
command must not notice.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from vibey.application.engine.contracts.engine_context import EngineContext
from vibey.application.engine.services.loop_catalog import LoopCatalog
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.interfaces.loops_command_interface import LoopsCommandInterface
from vibey.cli.engine.services.interfaces.loops_presenter_interface import LoopsPresenterInterface
from vibey.cli.engine.services.loops import Loops
from vibey.cli.engine.services.loops_command import LoopsCommand
from vibey.cli.engine.services.loops_presenter import LoopsPresenter
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_invocation import EngineInvocation
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.sovereign_model import SovereignModel
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.local_endpoint_environment import LocalEndpointEnvironment
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})

# Every variable the command reads, cleared, so the machine running the suite cannot leak
# into what it reports. `None` unsets it for the call.
CLEAN: dict[str, str | None] = {
    "VIBEY_PG_URL": None,
    "VIBEY_FEATURE_GPTOSSLOOP": None,
    "VIBEY_FEATURE_QWENLOOP": None,
    "VIBEY_FEATURE_CLAUDELOOP_LOCAL": None,
    "VIBEY_CLAUDELOOP_LOCAL_PROFILE": None,
    "VIBEY_OLLAMA_URL": None,
    "VIBEY_OLLAMA_MODEL": None,
    "VIBEY_OLLAMA_TIMEOUT": None,
    "GPTOSSLOOP_MODEL": None,
    "GPTOSSLOOP_BASE_URL": None,
    "QWENLOOP_MODEL": None,
    "QWENLOOP_BASE_URL": None,
}
ENGINE_KEYS = [
    "engine_id",
    "binary",
    "state_dir",
    "enabled",
    "switch",
    "on_by_default",
    "repealed",
    "cost_per_mtok_in",
    "cost_per_mtok_out",
    "default_model",
    "efforts",
    "capabilities",
    "done_marker",
    "plan_flag",
    "supports_cwd_flag",
    "base_weight",
    "run",
    "controls",
    "events",
    "env",
    "notes",
]
EFFORTS = ["TRIVIAL", "LOW", "STANDARD", "HIGH", "MAX", "ULTRA"]
OWN_CHOICE = "gptossloop's own configuration chooses the model"
QWEN_OWN_CHOICE = "qwenloop's own configuration chooses the model"
ENDPOINT = {"VIBEY_OLLAMA_URL": "http://127.0.0.1:11434"}

# The golden: the document in one fixed environment -- every variable above cleared, then
# pointed at a local endpoint, so gptossloop (on by default) runs vibey's model and
# qwenloop (off) its own -- committed so a client's parser is tested against
# exactly what this command prints (amendment 7).
GOLDEN = Path(__file__).parent / "golden" / "vibey-loops.json"
GOLDEN_ENVIRONMENT = {**ENDPOINT}
UPDATE_GOLDENS = "VIBEY_UPDATE_GOLDENS"


@pytest.fixture(autouse=True)
def _in_a_directory_without_vibey_toml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


def _document(**env: str) -> dict[str, Any]:
    result = runner.invoke(Main.app, ["loops", "--json"], env={**CLEAN, **env})
    assert result.exit_code == 0, result.output
    document: dict[str, Any] = json.loads(result.stdout)
    return document


def _engine(document: dict[str, Any], engine_id: str) -> dict[str, Any]:
    engines = [e for loop in document["loops"] for e in loop["engines"]]
    (engine,) = [e for e in engines if e["engine_id"] == engine_id]
    return engine


def test_the_shared_instances_satisfy_their_interfaces() -> None:
    assert isinstance(Loops.loops(), LoopsCommandInterface)
    assert isinstance(Loops.loops_presenter(), LoopsPresenterInterface)


def test_the_document_has_the_contracts_shape_without_a_database() -> None:
    document = _document()

    assert list(document) == [
        "efforts",
        "default_loop",
        "paid_default_engine",
        "paid_default",
        "ladder",
        "loops",
    ]
    assert document["efforts"] == EFFORTS
    assert (document["default_loop"], document["paid_default_engine"]) == (
        "paidloop",
        "claudeloop",
    )
    assert document["paid_default"] == "claudeloop"
    assert document["ladder"] == {
        "phase_base": {
            "DESIGN": "HIGH",
            "VISUAL_DESIGN": "HIGH",
            "BUILD": "LOW",
            "REVIEW": "HIGH",
            "DEPLOY_DESIGN": "HIGH",
            "DEPLOY_EXECUTE": "LOW",
            "DEPLOY_REVIEW": "HIGH",
            "DEPLOY": "LOW",
        },
        "build_attempts": ["LOW", "LOW", "STANDARD", "STANDARD", "HIGH", "HIGH"],
        "exhausted_after": 6,
        "rotates_when_effort_rises": True,
    }
    paid, sovereign = document["loops"]
    assert list(sovereign) == ["loop", "tier", "default", "declared_only", "engines", "by_effort"]
    assert (sovereign["loop"], sovereign["tier"], sovereign["default"]) == (
        "sovereignloop",
        "local",
        False,
    )
    assert sovereign["declared_only"] is False
    assert (paid["loop"], paid["tier"], paid["default"], paid["declared_only"]) == (
        "paidloop",
        "paid",
        True,
        False,
    )
    assert [e["engine_id"] for e in sovereign["engines"]] == [
        "gptossloop",
        "qwenloop",
        "claudeloop-local",
    ]
    assert [e["engine_id"] for e in paid["engines"]] == [
        "claudeloop",
        "codexloop",
    ]
    for loop in document["loops"]:
        assert list(loop["by_effort"]) == EFFORTS
        for engine in loop["engines"]:
            assert list(engine) == ENGINE_KEYS, engine["engine_id"]
            assert [run["effort"] for run in engine["efforts"]] == EFFORTS
            assert list(engine["efforts"][0]) == ["effort", "argv", "achieved", "model", "notes"]
            assert list(engine["capabilities"]) == [
                "images",
                "files",
                "paste_text",
                "paste_images",
                "plugins",
                "mcp",
                "skills",
                "web_search",
                "evidence",
            ]
            assert list(engine["controls"]) == ["stop", "wind_down", "prompt"]
            assert list(engine["events"]) == ["path", "envelope"]
            assert list(engine["env"]) == ["auth", "passthrough"]


def test_gptossloop_is_off_by_default_and_switched_on_only_by_saying_so() -> None:
    """ADR-0064: every local engine is opt-in; the default engine is claudeloop."""
    gptossloop = _engine(_document(), "gptossloop")

    assert (gptossloop["binary"], gptossloop["state_dir"]) == ("gptossloop", ".qwenloop")
    assert (gptossloop["enabled"], gptossloop["switch"], gptossloop["on_by_default"]) == (
        False,
        "VIBEY_FEATURE_GPTOSSLOOP",
        False,
    )
    assert gptossloop["env"] == {"auth": [], "passthrough": ["GPTOSSLOOP_*"]}
    assert gptossloop["done_marker"] == "QWENLOOP_TASK_FULLY_COMPLETE"
    assert gptossloop["notes"] == []
    assert _engine(_document(VIBEY_FEATURE_GPTOSSLOOP="1"), "gptossloop")["enabled"] is True


def test_qwenloop_reads_as_the_contract_shows_it() -> None:
    qwenloop = _engine(_document(), "qwenloop")

    assert qwenloop["efforts"][0] == {
        "effort": "TRIVIAL",
        "argv": ["--max-turns", "8"],
        "achieved": "TRIVIAL",
        "model": None,
        "notes": QWEN_OWN_CHOICE,
    }
    assert (qwenloop["binary"], qwenloop["state_dir"]) == ("qwenloop", ".qwenloop")
    assert (qwenloop["enabled"], qwenloop["switch"], qwenloop["on_by_default"]) == (
        False,
        "VIBEY_FEATURE_QWENLOOP",
        False,
    )
    assert qwenloop["notes"] == [Engine.renamed_engines()[EngineId.QWENLOOP]]
    assert qwenloop["repealed"] is False
    assert (qwenloop["cost_per_mtok_in"], qwenloop["cost_per_mtok_out"]) == (0.0, 0.0)
    assert qwenloop["default_model"] is None
    assert qwenloop["capabilities"]["images"] is False
    assert qwenloop["capabilities"]["plugins"] == "vibey-bundle"
    assert "read_file" in qwenloop["capabilities"]["evidence"]["images"]
    assert qwenloop["controls"] == {
        "stop": ["stop", "{run_id}", "--cwd", "{cwd}"],
        "wind_down": ["wind-down", "{run_id}", "--cwd", "{cwd}"],
        "prompt": ["prompt", "{run_id}", "{text}", "--cwd", "{cwd}"],
    }
    assert qwenloop["events"] == {
        "path": "{cwd}/{state_dir}/runs/{run_id}/events.jsonl",
        "envelope": "type",
    }
    assert qwenloop["env"] == {"auth": [], "passthrough": ["QWENLOOP_*"]}
    assert qwenloop["done_marker"] == "QWENLOOP_TASK_FULLY_COMPLETE"
    assert qwenloop["run"] == [
        "{binary}",
        "run",
        "{plan}",
        "--run-id",
        "{run_id}",
        "{effort_argv...}",
        "--cwd",
        "{cwd}",
    ]


def test_a_paid_engine_is_listed_as_on_with_no_switch_and_its_model_chooser_noted() -> None:
    document = _document()
    claudeloop = _engine(document, "claudeloop")

    assert (claudeloop["enabled"], claudeloop["switch"], claudeloop["default_model"]) == (
        True,
        None,
        None,
    )
    assert claudeloop["efforts"][3] == {
        "effort": "HIGH",
        "argv": ["--preset", "high", "--effort", "high"],
        "achieved": "HIGH",
        "model": None,
        "notes": "claudeloop preset high",
    }
    assert claudeloop["capabilities"]["plugins"] == "claude-plugins"
    assert claudeloop["plan_flag"] is None
    assert _engine(document, "codexloop")["supports_cwd_flag"] is False


def test_every_capability_a_descriptor_holds_is_in_the_document() -> None:
    """`skills` and `web_search` are reported beside the rest, and an unknown stays `null`:
    codexloop's MCP is unknown since no codexloop code mounts a server (SP-LOOPS Task 1)."""
    document = _document()
    claudeloop = _engine(document, "claudeloop")["capabilities"]
    codexloop = _engine(document, "codexloop")["capabilities"]

    assert claudeloop["skills"] is True
    # Through the hub, by the `vibey-web` connector in the run's snapshot (SP-LOOPS Phase 6,
    # Task 6); Claude Code's own web tools stay off unless `[loops] builtin_web` says (R4).
    assert claudeloop["web_search"] is True
    assert "`vibey-web`" in claudeloop["evidence"]["web_search"]
    assert "builtin_web" in claudeloop["evidence"]["web_search"]
    assert "--capabilities" in claudeloop["evidence"]["files"]
    local = _engine(document, "claudeloop-local")["capabilities"]
    assert local["web_search"] is True
    assert "`vibey-web`" in local["evidence"]["web_search"]
    assert _engine(document, "gptossloop")["capabilities"]["skills"] is True
    assert (codexloop["mcp"], codexloop["skills"], codexloop["web_search"]) == (None, None, None)
    assert codexloop["evidence"]["mcp"].startswith("unknown: ")
    assert "skills" not in codexloop["evidence"]


@pytest.mark.parametrize("engine_id", ["gptossloop", "qwenloop"])
def test_vibey_loops_reports_vibey_bundle_for_the_local_runner(engine_id: str) -> None:
    """SP-LOOPS Phase 5: the local runner takes the person's snapshot as the vibey bundle, so
    `vibey loops` reports its plugins, skills and MCP as granted, each with evidence that says
    the real-run probe is still pending."""
    capabilities = _engine(_document(), engine_id)["capabilities"]

    assert capabilities["plugins"] == "vibey-bundle"
    assert (capabilities["skills"], capabilities["mcp"], capabilities["web_search"]) == (
        True,
        True,
        True,
    )
    for affordance in ("plugins", "skills", "mcp"):
        evidence = capabilities["evidence"][affordance]
        assert "--capabilities" in evidence, affordance
        assert evidence.endswith("unit-proven; real-run probe pending"), affordance


def test_only_a_runner_that_acts_on_a_mid_run_prompt_offers_a_prompt_control() -> None:
    """A runner offers a `prompt` control only where its runner acts on what the verb writes
    (amendment 3). qwenloop's runner reads one at each turn boundary, since #1133."""
    document = _document()

    prompts = {
        engine["engine_id"]: engine["controls"]["prompt"] is not None
        for loop in document["loops"]
        for engine in loop["engines"]
    }
    assert prompts == {
        "gptossloop": True,
        "qwenloop": True,
        "claudeloop-local": True,
        "claudeloop": True,
        "codexloop": True,
    }


def test_no_engine_is_repealed_since_opencode_was_deleted() -> None:
    """Canon 8.b repealed OpenCode, and its engine and runner are deleted, so every engine
    listed is one that runs, and none carries a note."""
    document = _document()

    engines = [engine for loop in document["loops"] for engine in loop["engines"]]
    assert {engine["repealed"] for engine in engines} == {False}
    assert all(engine["notes"] == [] for engine in engines if engine["engine_id"] != "qwenloop")
    assert "opencode" not in [engine["engine_id"] for engine in engines]


def test_a_repealed_engine_is_reported_with_its_note_and_never_offered_by_effort() -> None:
    """While 8.b repeals an engine whose code is still in the tree, it is listed for
    transparency, with a note, and out of every by-effort view, so neither the extension's
    auto mode nor any other consumer of `by_effort` selects it (amendment 5)."""
    catalog = LoopCatalog(repealed=frozenset({EngineId.QWENLOOP}), renamed={})
    report = catalog.report([EngineContext(descriptor=_unchecked(), enabled=True, run=())])
    note = "sub-doctrine 8.b repeals qwenloop from both loops; reported here as its "
    note += "descriptor says, tier local"

    sovereign = json.loads(LoopsPresenter().json(report))["loops"][1]
    (engine,) = sovereign["engines"]

    assert engine["repealed"] is True
    assert engine["notes"] == [note]
    assert f"  note on qwenloop: {note}" in LoopsPresenter().lines(report)
    assert all(choices == [] for choices in sovereign["by_effort"].values())


def test_by_effort_lists_exact_matches_first() -> None:
    sovereign = _document()["loops"][1]

    assert sovereign["by_effort"]["STANDARD"] == [
        {"engine_id": "claudeloop-local", "model": None, "achieved": "STANDARD"},
        {"engine_id": "gptossloop", "model": None, "achieved": "STANDARD"},
        {"engine_id": "qwenloop", "model": None, "achieved": "STANDARD"},
    ]
    assert sovereign["by_effort"]["MAX"] == [
        {"engine_id": "gptossloop", "model": None, "achieved": "MAX"},
        {"engine_id": "qwenloop", "model": None, "achieved": "MAX"},
        {"engine_id": "claudeloop-local", "model": None, "achieved": "STANDARD"},
    ]


def test_a_local_engine_is_on_as_the_environment_or_vibey_toml_says(tmp_path: Path) -> None:
    assert _engine(_document(VIBEY_FEATURE_QWENLOOP="1"), "qwenloop")["enabled"] is True
    (tmp_path / "vibey.toml").write_text("[features]\nclaudeloop_local = true\n")
    assert _engine(_document(), "claudeloop-local")["enabled"] is True


def test_claudeloop_local_is_listed_on_the_profile_it_would_run() -> None:
    local = _engine(_document(VIBEY_CLAUDELOOP_LOCAL_PROFILE="gpu"), "claudeloop-local")

    assert local["efforts"][0]["argv"] == ["--profile", "gpu", "--preset", "low"]
    assert local["efforts"][0]["notes"] == "claudeloop profile gpu, preset low"
    assert local["switch"] == "VIBEY_FEATURE_CLAUDELOOP_LOCAL"


def _models(
    engine_id: str = "gptossloop", **env: str
) -> tuple[str | None, set[str | None], set[str]]:
    """A local runner's default model, every effort's model, and every effort's notes."""
    engine = _engine(_document(**env), engine_id)
    runs = engine["efforts"]
    return (
        engine["default_model"],
        {run["model"] for run in runs},
        {run["notes"] for run in runs},
    )


def test_gptossloops_model_mirrors_how_the_model_reaches_it() -> None:
    """GPTOSSLOOP_MODEL when set; else vibey's model only while VIBEY_OLLAMA_URL is set,
    the one path by which it reaches the session; else none, and gptossloop's own
    configuration chooses (amendment 4)."""
    nothing = (None, {None}, {OWN_CHOICE})
    assert _models() == nothing
    assert _models(VIBEY_OLLAMA_MODEL="qwen3-coder") == nothing
    assert _models(**ENDPOINT) == (
        SovereignModel.default_sovereign_tag(),
        {SovereignModel.default_sovereign_tag()},
        {""},
    )
    assert _models(**ENDPOINT, VIBEY_OLLAMA_MODEL="qwen3-coder") == (
        "qwen3-coder",
        {"qwen3-coder"},
        {""},
    )
    assert _models(GPTOSSLOOP_MODEL="llama3.3") == ("llama3.3", {"llama3.3"}, {""})
    assert _models(**ENDPOINT, GPTOSSLOOP_MODEL="llama3.3") == ("llama3.3", {"llama3.3"}, {""})
    assert _models(**ENDPOINT, GPTOSSLOOP_MODEL="  ") == nothing


def test_qwenloops_model_is_its_own_unless_qwenloop_model_names_one() -> None:
    """ADR-0064: vibey hands qwenloop the endpoint and never this era's default model, so
    the model reported is QWENLOOP_MODEL when set and otherwise qwenloop's own choice."""
    nothing = (None, {None}, {QWEN_OWN_CHOICE})
    assert _models("qwenloop") == nothing
    assert _models("qwenloop", **ENDPOINT, VIBEY_OLLAMA_MODEL="qwen3-coder") == nothing
    assert _models("qwenloop", QWENLOOP_MODEL="qwen3:32b") == ("qwen3:32b", {"qwen3:32b"}, {""})


def test_environment_names_are_copied_and_never_their_values() -> None:
    result = runner.invoke(
        Main.app, ["loops", "--json"], env={**CLEAN, "ANTHROPIC_API_KEY": "sk-never-printed"}
    )

    assert "sk-never-printed" not in result.stdout
    claudeloop = _engine(json.loads(result.stdout), "claudeloop")
    assert claudeloop["env"] == {
        "auth": ["ANTHROPIC_API_KEY"],
        "passthrough": ["CLAUDELOOP_*", "CLAUDE_CODE_*", "CLAUDE_CONFIG_DIR", "ANTHROPIC_*"],
    }


def test_the_table_says_what_each_effort_passes_and_how_to_switch_a_local_engine_on() -> None:
    result = runner.invoke(Main.app, ["loops"], env=CLEAN)

    assert result.exit_code == 0, result.output
    lines = result.stdout.splitlines()
    assert lines[0] == (
        "paidloop (tier paid): the default loop: the Claude Code CLI; a local engine runs only "
        "while its switch is on"
    )
    assert (
        "sovereignloop (tier local): declared only by canon 8.b; the selector does not read a paid "
        "declaration yet, and picks a paid engine whenever no local engine is eligible"
    ) in lines
    assert any(line.split()[:1] == ["TRIVIAL"] and "max-turns 8" in line for line in lines)
    assert any("(no flags) -> STANDARD" in line for line in lines)
    assert (
        "  qwenloop is switched on by VIBEY_FEATURE_QWENLOOP=1, or by its key under [features] "
        "in vibey.toml"
    ) in lines
    assert (
        "  gptossloop is switched on by VIBEY_FEATURE_GPTOSSLOOP=1, or by its key under "
        "[features] in vibey.toml"
    ) in lines
    assert (
        "  claudeloop capabilities: yes files, paste_text, plugins (claude-plugins), mcp, "
        "skills, web_search; unknown images, paste_images"
    ) in lines
    assert (
        "  codexloop capabilities: yes files, paste_text, plugins (skills-context); unknown "
        "images, paste_images, mcp, skills, web_search"
    ) in lines
    assert (
        "  gptossloop capabilities: yes files, paste_text, plugins (vibey-bundle), mcp, skills, "
        "web_search; no images, paste_images"
    ) in lines
    assert [line for line in lines if line.startswith("  note on ")] == [
        f"  note on qwenloop: {Engine.renamed_engines()[EngineId.QWENLOOP]}"
    ]
    assert lines[-1] == (
        "Canon 8.b names claudeloop the paid default; the selector does not apply it yet, and "
        "rotates paid engines by weight. `vibey loops --json` has every engine's full facts."
    )


# -- the presenter and the command, around engines nobody has checked -------------------------


def _unchecked() -> EngineDescriptor:
    """A local engine whose descriptor declares nothing new: every fact unknown."""
    return EngineDescriptor(
        engine_id=EngineId.QWENLOOP,
        binary="probe",
        min_version="0.1.0",
        state_dir=".probe",
        done_marker="DONE",
        auth_env=(),
        capabilities=frozenset(),
        effort_projection={e: EngineInvocation((), achieved=e) for e in Effort},
        session_verb="sessions",
        isolation_flags={},
        cost_per_mtok_in=0.0,
        cost_per_mtok_out=0.0,
        context_window=1,
        tier=EngineTier.LOCAL,
    )


def test_an_engine_that_declares_nothing_reports_every_fact_as_null() -> None:
    report = LoopCatalog().report([EngineContext(descriptor=_unchecked(), enabled=True, run=())])

    (engine,) = json.loads(LoopsPresenter().json(report))["loops"][1]["engines"]

    assert engine["capabilities"] == {
        "images": None,
        "files": None,
        "paste_text": None,
        "paste_images": None,
        "plugins": None,
        "mcp": None,
        "skills": None,
        "web_search": None,
        "evidence": {},
    }
    assert engine["controls"] == {"stop": None, "wind_down": None, "prompt": None}
    assert engine["events"] == {"path": None, "envelope": None}


def test_a_loop_without_engines_says_so() -> None:
    report = LoopCatalog().report(
        [EngineContext(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, enabled=True, run=())]
    )

    lines = LoopsPresenter().lines(report)

    assert lines[0].startswith("paidloop (tier paid): the default loop: the Claude Code CLI")
    assert "  no engines" in lines


def test_an_engine_that_ships_on_says_it_is_off_unless_its_switch_is_set() -> None:
    """The wording for a local engine that is on by default (LOCAL_ENGINES_ON_BY_DEFAULT).
    None ships on today, so the presenter's branch for it is only reached here."""
    context = EngineContext(
        descriptor=_unchecked(),
        enabled=True,
        run=(),
        switch="VIBEY_FEATURE_QWENLOOP",
        on_by_default=True,
    )

    lines = LoopsPresenter().lines(LoopCatalog().report([context]))

    assert (
        "  qwenloop is off unless switched on by VIBEY_FEATURE_QWENLOOP=1, or by its key under "
        "[features] in vibey.toml"
    ) in lines


def test_the_command_asks_the_resolvers_it_is_given(capsys: pytest.CaptureFixture[str]) -> None:
    """Built from interfaces: with its resolvers handed in, it reads neither the process's
    environment nor `./vibey.toml`."""
    settings = LocalEngineSettings(environ={}, config={"features": {"qwenloop": True}})
    endpoint = LocalEndpointEnvironment({"QWENLOOP_MODEL": "llama3.3"})

    LoopsCommand(settings=settings, endpoint=endpoint).run(as_json=True)

    qwenloop = _engine(json.loads(capsys.readouterr().out), "qwenloop")
    assert (qwenloop["enabled"], qwenloop["default_model"]) == (True, "llama3.3")


SECRET = "s3cret-token"


@pytest.mark.parametrize(
    ("setting", "env", "toml"),
    [
        ("VIBEY_OLLAMA_URL", {"VIBEY_OLLAMA_URL": f"ftp://operator:{SECRET}@nowhere"}, ""),
        ("VIBEY_OLLAMA_TIMEOUT", {**ENDPOINT, "VIBEY_OLLAMA_TIMEOUT": SECRET}, ""),
        ("VIBEY_OLLAMA_TIMEOUT", {**ENDPOINT, "VIBEY_OLLAMA_TIMEOUT": "-424242"}, ""),
        ("engines.claudeloop_local", {}, f'[engines]\nclaudeloop_local = "{SECRET}"\n'),
    ],
    ids=["url", "timeout-word", "timeout-negative", "vibey-toml"],
)
def test_a_malformed_setting_is_named_and_its_value_never_shown(
    setting: str, env: dict[str, str], toml: str, tmp_path: Path
) -> None:
    """Exit 3 names the setting and never prints its value: a URL can carry `user:token@`,
    and this message reaches a terminal, a log and a CI transcript (amendment 6)."""
    if toml:
        (tmp_path / "vibey.toml").write_text(toml)

    result = runner.invoke(Main.app, ["loops", "--json"], env={**CLEAN, **env})

    assert result.exit_code == 3
    assert result.stderr.startswith(f"Error: {setting}: {Loops.MALFORMED_SETTING}")
    for value in (SECRET, "424242"):
        assert value not in result.stdout and value not in result.stderr


# -- the golden ------------------------------------------------------------------------------


def test_the_committed_golden_is_what_the_command_prints_in_its_fixed_environment() -> None:
    """A client's parser is tested against this file, so the producer and the
    consumer cannot drift apart (amendment 7, sub-doctrine 12.e). After an intended change,
    regenerate it and commit the diff with the change:

        VIBEY_UPDATE_GOLDENS=1 uv run pytest tests/cli/test_loops_cli.py -k golden
    """
    result = runner.invoke(Main.app, ["loops", "--json"], env={**CLEAN, **GOLDEN_ENVIRONMENT})
    assert result.exit_code == 0, result.output

    if os.environ.get(UPDATE_GOLDENS) == "1":
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(result.stdout, encoding="utf-8")
    assert GOLDEN.is_file(), f"{GOLDEN} is missing; regenerate it with {UPDATE_GOLDENS}=1"
    assert result.stdout == GOLDEN.read_text(encoding="utf-8"), (
        f"`vibey loops --json` no longer prints {GOLDEN.name}. If that is intended, "
        f"regenerate it with {UPDATE_GOLDENS}=1 and commit it with the change."
    )


def test_the_golden_shows_every_kind_of_value_a_parser_must_read() -> None:
    """The fixed environment is chosen so the file carries each field both ways: an engine
    on and one off, a model and none, a switch and none. `repealed` is false throughout:
    the one engine 8.b repealed, OpenCode, is deleted, and a repealed engine's shape is
    held by `test_a_repealed_engine_is_reported_with_its_note_and_never_offered_by_effort`."""
    engines = [e for loop in json.loads(GOLDEN.read_text())["loops"] for e in loop["engines"]]

    assert {engine["enabled"] for engine in engines} == {True, False}
    assert {engine["repealed"] for engine in engines} == {False}
    for field in ("default_model", "switch"):
        values = {engine[field] for engine in engines}
        assert None in values and values - {None}, field
