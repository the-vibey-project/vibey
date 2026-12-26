# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Unit coverage for CLI asyncio bridge helpers."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import typer

from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.asyncio_support import AsyncioSupport
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.stop import Stop


def test_request_drain_noop_without_drain() -> None:
    assert AsyncioSupport._request_drain(lambda: None) is None


def test_signal_handler_requests_drain() -> None:
    Bootstrap.clear_drain()
    drain = Bootstrap.register_drain()
    AsyncioSupport._signal_handler(2, None)
    assert list(drain.poll()) == [Stop()]
    Bootstrap.clear_drain()


def test_install_drain_signals_without_running_loop() -> None:
    installed: list[object] = []

    def boom() -> object:
        raise RuntimeError("no loop")

    AsyncioSupport._install_drain_signals(
        running_loop=boom, set_signal=lambda sig, handler: installed.append((sig, handler))
    )
    assert len(installed) == 2


def test_install_drain_signals_falls_back_when_add_handler_fails() -> None:
    installed: list[object] = []

    class _Loop:
        def add_signal_handler(self, *_a: object, **_k: object) -> None:
            raise NotImplementedError

    AsyncioSupport._install_drain_signals(
        running_loop=_Loop, set_signal=lambda sig, handler: installed.append((sig, handler))
    )
    assert len(installed) == 2


def test_async_command_configuration_error() -> None:
    async def boom() -> None:
        raise ConfigurationError("bad config")

    wrapped = AsyncioSupport.async_command(boom, install_signals=lambda: None)
    with pytest.raises(typer.Exit) as exc:
        wrapped()
    assert exc.value.exit_code == 2


def test_async_command_keyboard_interrupt() -> None:
    drained: list[int] = []

    async def quiet() -> None:
        return None

    def interrupted(*_a: object, **_k: object) -> None:
        raise KeyboardInterrupt

    wrapped = AsyncioSupport.async_command(
        quiet,
        run=interrupted,
        install_signals=lambda: None,
        request_drain=lambda: drained.append(1),
    )
    with pytest.raises(typer.Exit) as exc:
        wrapped()
    assert exc.value.exit_code == 130
    assert drained == [1]


def test_raise_for_result_ignores_non_run_result() -> None:
    assert AsyncioSupport._raise_for_result(SimpleNamespace()) is None
