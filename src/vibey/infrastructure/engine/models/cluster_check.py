# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ClusterCheck:
    name: str
    ok: bool
    detail: str = ""
    # Could not be determined either way. Not a failure, and never printed as a pass.
    unknown: bool = False

    @property
    def mark(self) -> str:
        if not self.ok:
            return "FAIL"
        return "UNKNOWN" if self.unknown else "PASS"
