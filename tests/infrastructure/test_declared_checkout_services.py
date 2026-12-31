# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declared services: started and checked per checkout, under a name of its own."""

from pathlib import Path

import pytest

from vibey.application.engine.models.gate_result import GateResult
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.infrastructure.engine.services.declared_checkout_services import (
    DeclaredCheckoutServices,
)
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner


class _Gates:
    def __init__(self, *failing: str, once: bool = False) -> None:
        self.ran: list[str] = []
        self._failing = set(failing)
        self._once = once

    async def run(self, argv: tuple[str, ...], *, cwd: Path) -> GateResult:
        self.ran.append(" ".join(argv))
        if argv[0] == "git":
            return GateResult(0, "abc\n", "")
        if argv[0] in self._failing:
            if self._once:
                self._failing.discard(argv[0])
            return GateResult(1, "", f"{argv[0]} is down")
        return GateResult(0, "", "")


def _declared() -> DeclaredRunner:
    return DeclaredRunner.from_config(
        {"gates": {"services_up": "up", "services_health": "health", "services_down": "down"}}
    )


def _checkout(tmp_path: Path) -> Path:
    (tmp_path / ".git").write_text("gitdir: elsewhere\n")
    return tmp_path


async def test_services_start_once_per_checkout_and_are_checked_every_time(tmp_path: Path) -> None:
    gates = _Gates()
    services = DeclaredCheckoutServices(gates, _declared())
    directory = _checkout(tmp_path)

    assert await services.ensure(directory) is None
    assert await services.ensure(directory) is None
    assert await services.release(directory) is None

    assert gates.ran.count("up") == 1
    assert gates.ran.count("health") == 2
    assert gates.ran[-1] == "down"


async def test_a_service_that_died_is_started_again(tmp_path: Path) -> None:
    gates = _Gates("health", once=True)
    services = DeclaredCheckoutServices(gates, _declared())

    assert await services.ensure(_checkout(tmp_path)) is None
    assert gates.ran.count("up") == 2


@pytest.mark.parametrize("broken", ["up", "health"])
async def test_a_service_that_cannot_be_made_healthy_is_reported(
    tmp_path: Path, broken: str
) -> None:
    services = DeclaredCheckoutServices(_Gates(broken), _declared())

    failed = await services.ensure(_checkout(tmp_path))

    assert failed is not None and failed.stderr == f"{broken} is down"


async def test_a_failed_teardown_is_reported(tmp_path: Path) -> None:
    services = DeclaredCheckoutServices(_Gates("down"), _declared())

    failed = await services.release(_checkout(tmp_path))

    assert failed is not None and failed.stderr == "down is down"


async def test_nothing_runs_when_no_commands_are_declared(tmp_path: Path) -> None:
    gates = _Gates()
    services = DeclaredCheckoutServices(gates, DeclaredRunner())

    assert await services.ensure(tmp_path) is None
    assert await services.release(tmp_path) is None
    assert gates.ran == []


async def test_health_alone_is_checked_without_starting_anything(tmp_path: Path) -> None:
    gates = _Gates("health")
    declared = DeclaredRunner.from_config({"gates": {"services_health": "health"}})

    assert await DeclaredCheckoutServices(gates, declared).ensure(tmp_path) is not None
    assert gates.ran == ["health"]


async def test_a_gate_is_told_its_checkouts_own_service_scope(tmp_path: Path) -> None:
    """Parallel worktrees shared one database, and saw each other's migrations."""
    scopes = []
    for name in ("one", "two"):
        root = tmp_path / name
        (root / "backend").mkdir(parents=True)
        (root / ".git").write_text("gitdir: elsewhere\n")
        runner = SubprocessGateRunner()
        for cwd in (root, root / "backend"):
            result = await runner.run(("sh", "-c", "echo $VIBEY_SERVICE_SCOPE"), cwd=cwd)
            scopes.append(result.stdout.strip())

    assert scopes[0] == scopes[1] and scopes[2] == scopes[3]
    assert scopes[0] != scopes[2]
    assert scopes[0].isidentifier()


@pytest.mark.parametrize("value", [3, "up 'unclosed"])
def test_a_malformed_service_command_is_refused(value: object) -> None:
    with pytest.raises(ValueError, match="gates.services_up"):
        DeclaredRunner.from_config({"gates": {"services_up": value}})


async def test_a_restart_that_fails_is_what_is_reported(tmp_path: Path) -> None:
    class Gates(_Gates):
        async def run(self, argv: tuple[str, ...], *, cwd: Path) -> GateResult:
            result = await super().run(argv, cwd=cwd)
            if argv == ("up",) and self.ran.count("up") > 1:
                return GateResult(1, "", "cannot restart")
            return result

    failed = await DeclaredCheckoutServices(Gates("health"), _declared()).ensure(
        _checkout(tmp_path)
    )

    assert failed is not None and failed.stderr == "cannot restart"
