# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a project declares about how its own tests run (`[gates]`)."""

import posixpath
import shlex
from collections.abc import Mapping
from dataclasses import dataclass, replace


@dataclass(frozen=True, slots=True)
class DeclaredRunner:
    test_command: str = ""
    working_directory: str = ""
    services: tuple[str, ...] = ()
    env_allow: tuple[str, ...] = ()
    usage: str = ""
    """What the test command accepts, told to the planner."""
    accepts: tuple[str, ...] = ()
    """When not empty, the only words that may follow the test command."""
    setup: str = ""
    """Run once in each clean checkout before this runner's gates."""
    area: str = ""
    services_up: str = ""
    """Starts this checkout's own services; run once per commit, so it must be idempotent."""
    services_health: str = ""
    """Exits zero when those services answer; run before the gates each time."""
    services_down: str = ""
    """Removes them, before an integrated item's checkout is deleted."""
    review_command: str = ""
    """The whole suite, run on the integration branch before REVIEW."""
    reconcile: tuple[str, ...] = ()
    """Run on the integration branch after each merge; what they change is committed with it."""
    generated: tuple[str, ...] = ()
    """Path patterns `reconcile` regenerates: a merge conflicting only in these needs no agent."""
    others: tuple["DeclaredRunner", ...] = ()
    """`[[gates.runners]]`: further runners, each for its own part of the repository."""

    @property
    def declared(self) -> bool:
        return bool(self.test_command or self.working_directory or self.services or self.others)

    @property
    def every(self) -> tuple["DeclaredRunner", ...]:
        return (self, *self.others)

    @classmethod
    def from_config(cls, config: Mapping[str, object]) -> "DeclaredRunner":
        """Read `gates` from a parsed document or a project's stored config. A value that
        cannot be used raises `ValueError` naming its key; nothing is silently dropped."""
        gates = config.get("gates")
        if not isinstance(gates, Mapping):
            return cls()
        base = cls.from_table(gates, "gates")
        services = gates.get("services", ())
        if not isinstance(services, (list, tuple)) or not all(
            isinstance(name, str) and name.strip() for name in services
        ):
            raise ValueError("gates.services must be a list of service names")
        env_allow = gates.get("env_allow", ())
        tables = gates.get("runners", ())
        if not isinstance(tables, (list, tuple)) or not all(
            isinstance(table, Mapping) for table in tables
        ):
            raise ValueError("gates.runners must be a list of tables")
        others = tuple(
            cls.from_table(table, f"gates.runners[{index}]", required=True)
            for index, table in enumerate(tables)
        )
        commands = [r.test_command for r in (base, *others) if r.test_command]
        if len(commands) != len(set(commands)):
            raise ValueError(
                "gates.runners: two runners share a test_command, so a command "
                "could not be matched to one"
            )
        commands_for_services = {}
        for key in ("services_up", "services_health", "services_down"):
            value = gates.get(key, "")
            if not isinstance(value, str):
                raise ValueError(f"gates.{key} must be a string")
            try:
                shlex.split(value)
            except ValueError as exc:
                raise ValueError(f"gates.{key} cannot be split: {exc}") from exc
            commands_for_services[key] = value.strip()
        review = gates.get("review_command", "")
        if not isinstance(review, str):
            raise ValueError("gates.review_command must be a string")
        try:
            shlex.split(review)
        except ValueError as exc:
            raise ValueError(f"gates.review_command cannot be split: {exc}") from exc
        reconcile = gates.get("reconcile", ())
        if not isinstance(reconcile, (list, tuple)) or not all(
            isinstance(command, str) and command.strip() for command in reconcile
        ):
            raise ValueError("gates.reconcile must be a list of commands")
        for command in reconcile:
            try:
                shlex.split(command)
            except ValueError as exc:
                raise ValueError(f"gates.reconcile cannot be split: {exc}") from exc
        generated = gates.get("generated", ())
        if not isinstance(generated, (list, tuple)) or not all(
            isinstance(pattern, str) and pattern.strip() for pattern in generated
        ):
            raise ValueError("gates.generated must be a list of path patterns")
        if generated and not reconcile:
            raise ValueError(
                "gates.generated needs a gates.reconcile command that regenerates those paths"
            )
        return replace(
            base,
            generated=tuple(pattern.strip() for pattern in generated),
            reconcile=tuple(command.strip() for command in reconcile),
            review_command=review.strip(),
            services_up=commands_for_services["services_up"],
            services_health=commands_for_services["services_health"],
            services_down=commands_for_services["services_down"],
            services=tuple(services),
            env_allow=tuple(str(name) for name in env_allow)
            if isinstance(env_allow, (list, tuple))
            else (),
            others=others,
        )

    @classmethod
    def from_table(
        cls, table: Mapping[str, object], where: str, *, required: bool = False
    ) -> "DeclaredRunner":
        """One runner's own keys: `[gates]` itself, or one `[[gates.runners]]`."""
        keys = ("test_command", "working_directory", "usage", "setup", "area")
        for key in keys:
            if not isinstance(table.get(key, ""), str):
                raise ValueError(f"{where}.{key} must be a string")
        text = {key: str(table.get(key, "")).strip() for key in keys}
        if required and not (text["area"] and text["test_command"]):
            raise ValueError(f"{where} needs an area and a test_command")
        for key in ("test_command", "setup"):
            try:
                shlex.split(text[key])
            except ValueError as exc:
                raise ValueError(f"{where}.{key} cannot be split: {exc}") from exc
        if "test_command" in table and not text["test_command"]:
            raise ValueError(f"{where}.test_command must not be empty")
        directory = posixpath.normpath(text["working_directory"] or ".")
        if directory.startswith("/") or directory == ".." or directory.startswith("../"):
            raise ValueError(f"{where}.working_directory must be a path inside the repository")
        accepts = table.get("accepts", ())
        if not isinstance(accepts, (list, tuple)) or not all(
            isinstance(word, str) and word.strip() for word in accepts
        ):
            raise ValueError(f"{where}.accepts must be a list of words")
        if accepts and not text["test_command"]:
            raise ValueError(f"{where}.accepts needs a test_command")
        return cls(
            test_command=text["test_command"],
            working_directory="" if directory == "." else directory,
            usage=text["usage"],
            accepts=tuple(accepts),
            setup=text["setup"],
            area=text["area"],
        )
