# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class VmConfig:
    template: str
    cpus: int = 2
    memory_gib: int = 4
    disk_gib: int = 20
    limactl: str = "limactl"
