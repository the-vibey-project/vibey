# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sub-doctrine 8.g made mechanical: nothing runs unmeasured (vibey#659).

Static AST checks over the tree, the way `tests/domain/test_domain_purity.py` enforces domain
purity. Module-level functions because pytest collects `test_*` functions, and the
class-and-interface rule is about production code (ADR-0016). Each checker takes source text
and returns what is missing, so a planted violation can prove it bites.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.infrastructure.gh.services.command_meter import CommandMeter

SRC = Path(__file__).resolve().parents[2] / "src" / "vibey"
RULE = "8.g: nothing runs unmeasured"
APP_RESOURCES = SRC / "bootstrap/engine/models/app_resources.py"
WIRING = SRC / "bootstrap/engine/services/bootstrap_support.py"
HARNESS = SRC / "bootstrap/engine/services/harness_composition.py"
ENGINE_CLI = SRC / "cli/engine/controllers/main.py"
GH_CLI = SRC / "cli/gh/services/cli.py"
UNMEASURED = {
    "application/engine/services/conformance.py": (
        "a doctor probe runs no job; its verdict is recorded as engine health"
    ),
}
# Port-typed fields that are not surfaces, each with the reason it goes unwrapped.
NOT_A_SURFACE = {
    "web_audit": "a writer into vibey's own event ledger, not a service the operator selects",
}
# The one place that drains an engine's event stream and records what it measured.
MEASURED_TAIL = "application/engine/services/run_outcome.py"


def _calls(source: str) -> Iterator[ast.Call]:
    return (node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Call))


def _name(node: ast.expr) -> str:
    return ast.unparse(node).rsplit(".", 1)[-1]


def _keywords(call: ast.Call) -> dict[str, ast.expr]:
    return {word.arg: word.value for word in call.keywords if word.arg is not None}


def _surface_fields(source: str) -> list[str]:
    (resources,) = [
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ClassDef) and node.name == "AppResources"
    ]
    return [
        node.target.id
        for node in resources.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and _name(node.annotation).removesuffix("Interface").endswith("Port")
        and _name(node.annotation).removesuffix("Interface") != "MeasurementPort"
    ]


def _unwrapped_surfaces(fields: list[str], wiring: str) -> list[str]:
    built = [call for call in _calls(wiring) if _name(call.func) == "AppResources"]
    if not built:
        return ["no AppResources( call"]
    problems = []
    for call in built:
        words = _keywords(call)
        for field in fields:
            value = words.get(field)
            wrapped = (
                isinstance(value, ast.Call)
                and ast.unparse(value.func) == "surfaces.wrap"
                and bool(value.args)
                and isinstance(value.args[0], ast.Constant)
                and value.args[0].value == field
            )
            if not wrapped:
                problems.append(f"{field} is not surfaces.wrap({field!r}, ...)")
    return problems


def _uncomposed_measurement(wiring: str) -> list[str]:
    problems = []
    for call in _calls(wiring):
        if _name(call.func) == "AppResources":
            value = _keywords(call).get("measurements")
            if not (isinstance(value, ast.Call) and _name(value.func) == "compose_measurements"):
                problems.append("AppResources( takes no composed measurements=")
    built = {_name(call.func) for call in _calls(wiring)}
    needed = {"LedgerMeasurementSink", "MeasurementFanOut", "FamilyTelemetryMeasurementSink"}
    problems += [f"{name}( is never built" for name in sorted(needed - built)]
    return problems


def _runs_without_measurements(source: str) -> list[str]:
    return [
        f"line {call.lineno}: run_and_record without measurements="
        for call in _calls(source)
        if _name(call.func) == "run_and_record" and "measurements" not in _keywords(call)
    ]


def _handlers_without_measurements(wiring: str) -> list[str]:
    wanted = {"BuildImplementHandler", "BuildVerifyHandler"}
    seen: set[str] = set()
    problems = []
    for call in _calls(wiring):
        handler = _name(call.func)
        if handler not in wanted:
            continue
        seen.add(handler)
        value = _keywords(call).get("measurements")
        if value is None or ast.unparse(value) != "resources.measurements":
            problems.append(f"{handler}( without measurements=resources.measurements")
    return problems + [f"{handler}( is never built" for handler in sorted(wanted - seen)]


def _tails(source: str) -> list[int]:
    return [
        call.lineno
        for call in _calls(source)
        if isinstance(call.func, ast.Attribute) and call.func.attr == "tail"
    ]


def _unmeasured_model_clients(source: str) -> list[str]:
    return [
        f"line {call.lineno}: {ast.unparse(call.func)} without transport="
        for call in _calls(source)
        if ast.unparse(call.func).endswith(
            ("OllamaChatClient", "OllamaChatClient.from_environment")
        )
        and "transport" not in _keywords(call)
    ]


def _uncomposed_classes(defined: dict[str, str], used: set[str]) -> list[str]:
    return [
        f"{where}: {name} is never composed" for name, where in defined.items() if name not in used
    ]


def _unhosted_ticker(source: str) -> list[str]:
    workers = [
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == "worker"
    ]
    calls = [c for w in workers for c in ast.walk(w) if isinstance(c, ast.Call)]
    problems = []
    if not any(_name(c.func) == "MeasurementTicker" for c in calls):
        problems.append("worker builds no MeasurementTicker(")
    if not any(
        _name(c.func) == "create_task"
        and c.args
        and isinstance(c.args[0], ast.Call)
        and ast.unparse(c.args[0].func) == "ticker.run"
        for c in calls
    ):
        problems.append("worker never starts ticker.run(")
    return problems


def _unmeasured_harness(source: str) -> list[str]:
    if any(_name(call.func) == "MeasuringHarnessInstance" for call in _calls(source)):
        return []
    return ["no MeasuringHarnessInstance( around the harness instance"]


def _unmetered_dispatch(source: str) -> list[str]:
    mains = [
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    ]
    for main in mains:
        gates = [
            node.lineno
            for node in ast.walk(main)
            if isinstance(node, ast.If) and "MEASURED_COMMANDS" in ast.unparse(node.test)
        ]
        dispatched = [
            node.lineno
            for node in ast.walk(main)
            if isinstance(node, ast.Call) and ast.unparse(node.func) == "args.func"
        ]
        if gates and dispatched and min(gates) < min(dispatched):
            return []
    return ["main dispatches args.func without branching on MEASURED_COMMANDS first"]


def _measuring_classes() -> dict[str, str]:
    """The engine's sinks, samplers and surface meter, by class name."""
    found = {}
    for path in sorted((SRC / "infrastructure/engine").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.ClassDef) or "interfaces" in path.parts:
                continue
            if node.name.endswith(("MeasurementSink", "Sampler", "SurfaceMeter")):
                found[node.name] = str(path.relative_to(SRC))
    return found


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_every_surface_port_is_wrapped() -> None:
    ports = _surface_fields(_read(APP_RESOURCES))
    assert set(NOT_A_SURFACE) <= set(ports), "an exemption names a field that is gone"
    fields = [name for name in ports if name not in NOT_A_SURFACE]
    assert "cache" in fields and len(fields) >= 12
    assert _unwrapped_surfaces(fields, _read(WIRING)) == [], RULE


def test_the_process_has_one_composed_measurement_port() -> None:
    assert _uncomposed_measurement(_read(WIRING)) == [], RULE


def test_every_engine_run_is_measured() -> None:
    problems = {
        str(path.relative_to(SRC)): found
        for path in (SRC / "application").rglob("*.py")
        if (found := _runs_without_measurements(_read(path)))
    }
    assert problems == {}, RULE
    assert _handlers_without_measurements(_read(WIRING)) == [], RULE


def test_only_conformance_tails_an_engine_unmeasured() -> None:
    tailing = {
        str(path.relative_to(SRC))
        for path in (SRC / "application").rglob("*.py")
        if _tails(_read(path))
    }
    assert tailing == {MEASURED_TAIL, *UNMEASURED}, f"{RULE}: {tailing}"


def test_every_local_model_client_is_measured() -> None:
    problems = {
        str(path.relative_to(SRC)): found
        for layer in ("cli", "bootstrap")
        for path in (SRC / layer).rglob("*.py")
        if (found := _unmeasured_model_clients(_read(path)))
    }
    assert problems == {}, RULE


def test_every_sampler_and_sink_is_composed() -> None:
    defined = _measuring_classes()
    assert {"LedgerMeasurementSink", "JobQueueSampler", "SurfaceMeter"} <= set(defined)
    used = {
        node.id
        for path in (WIRING, HARNESS, ENGINE_CLI)
        for node in ast.walk(ast.parse(_read(path)))
        if isinstance(node, ast.Name)
    }
    assert _uncomposed_classes(defined, used) == [], RULE


def test_the_worker_hosts_the_ticker() -> None:
    assert _unhosted_ticker(_read(ENGINE_CLI)) == [], RULE


def test_the_test_harness_is_measured() -> None:
    assert _unmeasured_harness(_read(HARNESS)) == [], RULE


def test_vibey_gh_measures_its_delivery_commands() -> None:
    assert _unmetered_dispatch(_read(GH_CLI)) == [], RULE
    assert {"merge-train", "local-review", "pr-automation", "promote"} <= (
        CommandMeter.MEASURED_COMMANDS
    ), RULE


def test_measurement_is_a_known_published_kind() -> None:
    assert EventKind.MEASUREMENT_RECORDED in PublicationPolicy.DEFAULT_ALLOWLIST, RULE


@pytest.mark.parametrize(
    "found",
    [
        _unwrapped_surfaces(["cache"], "AppResources(cache=selected.cache)"),
        _unwrapped_surfaces(["cache"], "AppResources(cache=surfaces.wrap('bus', c, P))"),
        _uncomposed_measurement("AppResources(measurements=sink)"),
        _runs_without_measurements("RunOutcome.run_and_record(engine)"),
        _handlers_without_measurements("BuildImplementHandler(measurements=None)"),
        _tails("engine.tail(handle)"),
        _unmeasured_model_clients("OllamaChatClient.from_environment(env)"),
        _unmeasured_model_clients("OllamaChatClient()"),
        _uncomposed_classes({"NewSampler": "x.py"}, {"Other"}),
        _unhosted_ticker("async def worker():\n    pass"),
        _unmeasured_harness("LocalHarnessInstance()"),
        _unmetered_dispatch("def main():\n    args.func(args)"),
    ],
)
def test_each_checker_catches_a_planted_violation(found: list[object]) -> None:
    assert found
