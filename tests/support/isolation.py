# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fails a default-tier test at the moment it reaches for an outside service (#402).

Python's audit hooks (PEP 578) see every `socket.connect` and `subprocess.Popen` without
patching any module. What is forbidden is `[tool.vibey.test_isolation]` in pyproject.toml.
Loopback stays open: the fake servers live in this process. So does a program under the
temporary directory, whatever its name: a test wrote it there, so it is a fake.
"""

from __future__ import annotations

import contextlib
import ipaddress
import os
import shutil
import socket
import sys
import tempfile
import tomllib
from collections.abc import Iterator
from pathlib import Path


class OutsideServiceBlocked(RuntimeError):
    """A test without the `integration` or `paid` marker reached outside the process."""


class OutsideServiceGuard:
    def __init__(
        self,
        *,
        forbidden_executables: frozenset[str],
        forbidden_unix_socket_names: tuple[str, ...],
    ) -> None:
        self.forbidden_executables = forbidden_executables
        self.forbidden_unix_socket_names = forbidden_unix_socket_names
        self._armed_for: str | None = None
        self._installed = False

    @classmethod
    def from_pyproject(cls) -> OutsideServiceGuard:
        path = Path(__file__).resolve().parents[2] / "pyproject.toml"
        table = tomllib.loads(path.read_text(encoding="utf-8"))["tool"]["vibey"]["test_isolation"]
        return cls(
            forbidden_executables=frozenset(table["forbidden_executables"]),
            forbidden_unix_socket_names=tuple(table["forbidden_unix_socket_names"]),
        )

    def install(self) -> None:
        if not self._installed:
            sys.addaudithook(self._hook)
            self._installed = True

    @contextlib.contextmanager
    def armed(self, nodeid: str) -> Iterator[None]:
        self._armed_for = nodeid
        try:
            yield
        finally:
            self._armed_for = None

    def _hook(self, event: str, args: tuple[object, ...]) -> None:
        # Runs for every audited event in the process, so it leaves at once when it can.
        if self._armed_for is None:
            return
        if event == "socket.connect":
            self._check_connect(args[0], args[1])
        elif event == "subprocess.Popen":
            executable, argv = args[0], args[1]
            if executable is None:
                executable = argv if isinstance(argv, str | bytes) else argv[0]  # type: ignore[index]
            name = Path(os.fsdecode(executable)).name  # type: ignore[arg-type]
            if name in self.forbidden_executables and not self._is_written_by_a_test(
                os.fsdecode(executable),  # type: ignore[arg-type]
                args[3],
            ):
                self._block(name)

    def _check_connect(self, sock: object, address: object) -> None:
        family = getattr(sock, "family", None)
        if family in (socket.AF_INET, socket.AF_INET6):
            host = str(address[0])  # type: ignore[index]
            if not self._is_loopback(host):
                self._block(f"{host}:{address[1]}")  # type: ignore[index]
        elif family == socket.AF_UNIX:
            path = os.fsdecode(address)  # type: ignore[arg-type]
            if Path(path).name.startswith(self.forbidden_unix_socket_names):
                self._block(path)

    @staticmethod
    def _is_written_by_a_test(executable: str, env: object) -> bool:
        """Whether the program that would run is one under the temporary directory."""
        variables = os.environ if env is None else env
        path = variables.get("PATH")  # type: ignore[attr-defined]
        found = shutil.which(executable, path=path)
        if found is None:
            return False
        temporary = Path(tempfile.gettempdir()).resolve()
        return Path(found).resolve().is_relative_to(temporary)

    @staticmethod
    def _is_loopback(host: str) -> bool:
        if host == "localhost":
            return True
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:
            return False

    def _block(self, target: str) -> None:
        raise OutsideServiceBlocked(
            f"{self._armed_for} reached {target} in the default tier: use the fake from "
            "tests/fakes (see tests/fakes/registry.py), or mark the test integration"
        )
