# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every sovereign surface port names its production callers, or the lane that owes its first
one (#1014, sub-doctrines 8.b and 10.f).

A surface is either **called** by the modules listed here or **pending** with the slug of the
lane that owes its first caller. A new caller nobody listed fails too, so the list cannot rot.
It also guards 8.f: outside the composition root and the surface machinery, a surface is
reached only through its port.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue

_SRC = Path(__file__).resolve().parents[2] / "src"

CALLED: dict[str, tuple[str, ...]] = {
    "messaging": (
        "vibey.infrastructure.engine.services.messaging_notification_publisher",
        "vibey.infrastructure.engine.services.messaging_responder",
    ),
    "email": ("vibey.infrastructure.engine.services.notification_service",),
    "sms": ("vibey.infrastructure.engine.services.notification_service",),
    "secrets": (
        "vibey.application.engine.services.information_probe",
        "vibey.infrastructure.engine.services.aws_credential_source",
    ),
    "blob": ("vibey.infrastructure.engine.repositories.blob_ledger_archive",),
}

PENDING: dict[str, str] = {
    "tracker": "surfaces-consumer-tracker-work-items",
    "docs": "surfaces-consumer-docs-publish",
    "files": "surfaces-consumer-files-deliveries",
    "configuration": "surfaces-consumer-config-store",
    "cache": "surfaces-consumer-cache",
    "siem": "surfaces-consumer-siem-findings",
}

METHODS: dict[str, tuple[str, ...]] = {
    surface.value: tuple(spec.operation for spec in SurfaceCatalogue().for_surface(surface))
    for surface in SurfaceName
}

# Cache method names are too common to mean anything alone: a call counts when it is made on
# something named `cache`.
_COMMON = frozenset({"get", "set", "delete"})

# May name surface methods without being callers: the ports, the composition roots, and the
# separate vibey-bootstrap library (its own secret and mail clients, not these ports).
EXCLUDED_PACKAGES: tuple[str, ...] = (
    "vibey.application.engine.services.interfaces",
    "vibey.bootstrap",
    "vibey.infrastructure.bootstrap",
)
# The adapters and the lane machinery share `vibey.infrastructure.engine.services` with the
# consumers, so they are named by what their module is called.
_ADAPTERS_AND_LANES = re.compile(
    r"^vibey\.infrastructure\.engine\.services\."
    r"(.+_adapter|in_memory_.+|queued_.+|surface_.+|direct_surface.*|cache_lane_handler)$"
)


class _Calls:
    """The calls to surface methods one module makes, as `(surface, line)`."""

    def __init__(self, path: Path) -> None:
        self._tree = ast.parse(path.read_text(encoding="utf-8"))

    def __iter__(self) -> Iterator[tuple[str, int]]:
        for node in ast.walk(self._tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            name = node.func.attr
            for surface, methods in METHODS.items():
                if name in methods and (name not in _COMMON or self._on_cache(node.func.value)):
                    yield surface, node.lineno

    @staticmethod
    def _on_cache(receiver: ast.expr) -> bool:
        last = receiver.attr if isinstance(receiver, ast.Attribute) else None
        if isinstance(receiver, ast.Name):
            last = receiver.id
        return last is not None and last.lstrip("_") == "cache"


def _path(module: str) -> Path:
    return _SRC / f"{module.replace('.', '/')}.py"


def _scanned() -> Iterator[tuple[str, Path]]:
    for path in sorted((_SRC / "vibey").rglob("*.py")):
        module = ".".join(path.relative_to(_SRC).with_suffix("").parts)
        excluded = any(module == p or module.startswith(f"{p}.") for p in EXCLUDED_PACKAGES)
        if not excluded and not _ADAPTERS_AND_LANES.match(module):
            yield module, path


def test_every_surface_is_called_or_pending():
    every = {surface.value for surface in SurfaceName}
    assert not set(CALLED) & set(PENDING), "a surface is both called and pending"
    assert set(CALLED) | set(PENDING) == every, (
        f"not accounted for: {sorted(every - set(CALLED) - set(PENDING))};"
        f" not a surface: {sorted((set(CALLED) | set(PENDING)) - every)}"
    )


def test_pending_names_a_lane():
    for surface, slug in PENDING.items():
        assert re.match(r"^surfaces-consumer-[a-z0-9-]+$", slug), f"{surface}: {slug!r}"


def test_listed_callers_call_the_port():
    for surface, modules in CALLED.items():
        for module in modules:
            assert _path(module).is_file(), f"{module}, listed for {surface}, does not exist"
            assert surface in {called for called, _line in _Calls(_path(module))}, (
                f"{module} is listed for {surface} and calls none of {METHODS[surface]}"
            )


def test_no_unlisted_caller():
    unlisted = [
        f"{module}:{line} calls the {surface} surface"
        for module, path in _scanned()
        for surface, line in _Calls(path)
        if module not in CALLED.get(surface, ())
    ]
    assert not unlisted, "list it in CALLED, or reach the surface through its port:\n" + "\n".join(
        unlisted
    )


def test_a_pending_surface_has_no_caller_yet():
    callers = {surface for _module, path in _scanned() for surface, _line in _Calls(path)}
    assert not callers & set(PENDING), (
        f"move from PENDING to CALLED: {sorted(callers & set(PENDING))}"
    )
