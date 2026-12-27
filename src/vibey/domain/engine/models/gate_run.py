# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GateRun:
    """One verification command run against the integration branch."""

    command: str
    returncode: int
    output_tail: str

    def __post_init__(self) -> None:
        if not self.command.strip():
            raise ValueError("a gate run names the command that ran")

    @property
    def passed(self) -> bool:
        return self.returncode == 0

    def to_payload(self) -> dict[str, object]:
        return {
            "command": self.command,
            "returncode": self.returncode,
            "output_tail": self.output_tail,
        }
