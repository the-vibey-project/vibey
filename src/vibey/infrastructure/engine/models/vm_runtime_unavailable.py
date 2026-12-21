# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.engine.models.vm_runtime_error import VmRuntimeError


class VmRuntimeUnavailable(VmRuntimeError, ValueError):
    """`isolation.level = "vm"` was asked for and the hypervisor tooling is not installed.

    A `ValueError` too: at worker start it is a project record the worker cannot honour, and is
    refused the way every other such record is (`ContainerIsolation.from_config`).
    """
