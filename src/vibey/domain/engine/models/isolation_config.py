# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IsolationConfig:
    level: str = "worktree"
    allow_push: bool = False
    egress: tuple[str, ...] = ()
    image: str = ""
    gate_image: str = ""
    vm_template: str = ""
    """The Lima template (a built-in name or a local YAML path) a `vm` job's VM boots from."""
    vm_cpus: int = 2
    vm_memory_gib: int = 4
    vm_disk_gib: int = 20
    vm_limactl: str = "limactl"
    """The Lima command line (a name on PATH or an absolute path). Declared, never searched for."""
