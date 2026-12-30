# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a project declares about how its own tests run (`[gates]`)."""

import posixpath
import shlex
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DeclaredRunner:
    test_command: str = ""
    working_directory: str = ""
    services: tuple[str, ...] = ()
    env_allow: tuple[str, ...] = ()

    @property
    def declared(self) -> bool:
        return bool(self.test_command or self.working_directory or self.services)

    @classmethod
    def from_config(cls, config: Mapping[str, object]) -> "DeclaredRunner":
        """Read `gates` from a parsed document or a project's stored config. A value that
        cannot be used raises `ValueError` naming its key; nothing is silently dropped."""
        gates = config.get("gates")
        if not isinstance(gates, Mapping):
            return cls()
        for key in ("test_command", "working_directory"):
            if not isinstance(gates.get(key, ""), str):
                raise ValueError(f"gates.{key} must be a string")
        command = str(gates.get("test_command", "")).strip()
        if command:
            try:
                shlex.split(command)
            except ValueError as exc:
                raise ValueError(f"gates.test_command cannot be split: {exc}") from exc
        elif "test_command" in gates:
            raise ValueError("gates.test_command must not be empty")
        directory = posixpath.normpath(str(gates.get("working_directory", "")).strip() or ".")
        if directory.startswith("/") or directory == ".." or directory.startswith("../"):
            raise ValueError("gates.working_directory must be a path inside the repository")
        services = gates.get("services", ())
        if not isinstance(services, (list, tuple)) or not all(
            isinstance(name, str) and name.strip() for name in services
        ):
            raise ValueError("gates.services must be a list of service names")
        env_allow = gates.get("env_allow", ())
        return cls(
            test_command=command,
            working_directory="" if directory == "." else directory,
            services=tuple(services),
            env_allow=tuple(str(name) for name in env_allow)
            if isinstance(env_allow, (list, tuple))
            else (),
        )
