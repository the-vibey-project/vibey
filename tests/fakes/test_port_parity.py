# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Port parity: every Fake satisfies its Protocol at the structural level.

Modelled after codexloop/tests/application/test_ports.py — a parametrized
table of (name, fake_instance, Protocol) triples so a new fake that forgets
a method fails immediately instead of only when a specific test happens to
call it.
"""

import ast
import importlib
import inspect
import re
from pathlib import Path

import pytest

from tests.fakes import (
    FakeEngineHealthRepository,
    FakeHumanGateRepository,
    FakeJobRepository,
    FakeRotationCursorRepository,
)
from tests.fakes.registry import (
    DRIVER_SEAMS,
    EXEMPT,
    PENDING,
    REGISTRY,
    ExemptReason,
    FakeRegistration,
)
from vibey.application.engine.services.interfaces.engine_health_repository_interface import (
    EngineHealthRepositoryInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.rotation_cursor_repository_interface import (
    RotationCursorRepositoryInterface,
)

_PORT_TABLE: list[tuple[str, object, type]] = [
    ("JobRepository", FakeJobRepository(), JobRepositoryInterface),
    ("HumanGateRepository", FakeHumanGateRepository(), HumanGateRepositoryInterface),
    ("EngineHealthRepository", FakeEngineHealthRepository(), EngineHealthRepositoryInterface),
    ("RotationCursorRepository", FakeRotationCursorRepository(), RotationCursorRepositoryInterface),
]


@pytest.mark.parametrize(
    ("name", "fake", "protocol"),
    _PORT_TABLE,
    ids=[t[0] for t in _PORT_TABLE],
)
def test_fake_satisfies_protocol(name: str, fake: object, protocol: type) -> None:
    assert isinstance(fake, protocol), (
        f"Fake{name} does not satisfy {protocol.__name__} — missing or mismatched methods"
    )


_REPO = Path(__file__).resolve().parents[2]
_SRC = _REPO / "src"
_HOW = "add a fake to tests/fakes and register it, or exempt it with a reason"
_LANE = re.compile(r"^(fakes|harness-T\d\d)-[a-z0-9-]+$")


class _Ports:
    """Every Protocol the application layer declares, keyed `<context>.<name>`."""

    @staticmethod
    def key(port: type) -> str:
        parts = port.__module__.split(".")
        context = parts[2] if parts[1] == "application" else "driver"
        return f"{context}.{port.__qualname__}"

    @classmethod
    def declared(cls) -> dict[str, type]:
        found: dict[str, type] = {}
        for path in sorted((_SRC / "vibey" / "application").rglob("interfaces/*.py")):
            name = ".".join(path.relative_to(_SRC).with_suffix("").parts)
            module = importlib.import_module(name)
            for value in vars(module).values():
                if (
                    isinstance(value, type)
                    and value.__module__ == module.__name__
                    and getattr(value, "_is_protocol", False)
                ):
                    found[cls.key(value)] = value
        return found

    @staticmethod
    def members(port: type) -> dict[str, object]:
        found: dict[str, object] = {}
        for base in reversed(port.__mro__):
            if base.__dict__.get("_is_protocol"):
                found.update({k: v for k, v in vars(base).items() if not k.startswith("_")})
        return found


def _registered() -> list[str]:
    return [_Ports.key(entry.port) for entry in REGISTRY]


def test_every_application_port_is_accounted_for() -> None:
    wrong = {
        key: places
        for key in _Ports.declared()
        if len(places := [w for w, keys in _places() if key in keys]) != 1
    }

    assert wrong == {}, f"each port needs exactly one of REGISTRY, EXEMPT, PENDING: {_HOW}"


def _places() -> list[tuple[str, set[str]]]:
    return [
        ("REGISTRY", set(_registered())),
        ("EXEMPT", set(EXEMPT)),
        ("PENDING", set(PENDING)),
    ]


def test_no_registry_entry_outlives_its_port() -> None:
    known = set(_Ports.declared()) | {_Ports.key(seam) for seam in DRIVER_SEAMS}

    assert (set(EXEMPT) | set(PENDING)) - known == set()


def test_a_class_contract_exemption_names_a_real_application_class() -> None:
    # CLASS_CONTRACT says "tests use the class itself", so that class has to exist.
    classes = {
        f"{path.relative_to(_SRC).parts[2]}.{node.name}"
        for path in (_SRC / "vibey" / "application").rglob("*.py")
        if "interfaces" not in path.parts
        for node in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(node, ast.ClassDef)
    }
    unbacked = [
        key
        for key, reason in EXEMPT.items()
        if reason is ExemptReason.CLASS_CONTRACT and key.removesuffix("Interface") not in classes
    ]

    assert unbacked == []


def test_every_driver_seam_is_registered_or_pending() -> None:
    accounted = set(_registered()) | set(PENDING)

    assert [_Ports.key(s) for s in DRIVER_SEAMS if _Ports.key(s) not in accounted] == []


def test_pending_names_a_lane() -> None:
    assert [(k, v) for k, v in PENDING.items() if not _LANE.match(v)] == []


_IDS = [f"{type(e.build()).__name__}-{e.port.__name__}" for e in REGISTRY]


@pytest.mark.parametrize("entry", REGISTRY, ids=_IDS)
def test_fake_satisfies_its_port(entry: FakeRegistration) -> None:
    assert isinstance(entry.build(), entry.port)


@pytest.mark.parametrize("entry", REGISTRY, ids=_IDS)
def test_fake_signatures_match_the_port(entry: FakeRegistration) -> None:
    fake = type(entry.build())
    problems = []
    for name, declared in _Ports.members(entry.port).items():
        if isinstance(declared, property):
            if not hasattr(entry.build(), name):
                problems.append(f"{name}: missing")
            continue
        if not inspect.isfunction(declared):
            continue
        actual = getattr(fake, name)
        want = inspect.signature(declared).parameters
        have = inspect.signature(actual).parameters
        if [(p.name, p.kind) for p in want.values()] != [(p.name, p.kind) for p in have.values()]:
            problems.append(f"{name}: parameters {list(have)} != {list(want)}")
            continue
        problems += [
            f"{name}: {p} lost its default"
            for p in want
            if want[p].default is not inspect.Parameter.empty
            and have[p].default is inspect.Parameter.empty
        ]
        if inspect.iscoroutinefunction(declared) != inspect.iscoroutinefunction(actual):
            problems.append(f"{name}: sync and async differ")

    assert problems == []


class _Stubs:
    """Finds methods that do nothing, which is what makes a fake a stub."""

    @staticmethod
    def is_empty(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
        body = [
            s
            for s in node.body
            if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
        ]
        if not body:
            return True  # only a docstring or `...`
        if len(body) != 1:
            return False
        only = body[0]
        if isinstance(only, ast.Pass):
            return True
        if isinstance(only, ast.Return):
            return only.value is None or ast.unparse(only.value) == "None"
        return isinstance(only, ast.Raise) and "NotImplementedError" in ast.unparse(only)

    @classmethod
    def in_class(cls, node: ast.ClassDef) -> list[str]:
        return [
            f"{node.name}.{m.name}"
            for m in node.body
            if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and cls.is_empty(m)
        ]


def test_fakes_are_not_stubs() -> None:
    mocking = []
    stubs: list[str] = []
    for path in sorted((_REPO / "tests" / "fakes").glob("*.py")):
        if path.name.startswith("test_"):
            continue
        source = path.read_text(encoding="utf-8")
        if "unittest.mock" in source:
            mocking.append(path.name)
    for fake in {type(entry.build()) for entry in REGISTRY}:
        for node in ast.parse(inspect.getsource(fake)).body:
            assert isinstance(node, ast.ClassDef)
            stubs += _Stubs.in_class(node)

    assert mocking == []
    assert sorted(stubs) == []
