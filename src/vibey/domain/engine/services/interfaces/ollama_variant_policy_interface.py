# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for choosing the Arch Ollama package that matches the machine's GPU.

Mirrors `vibey/domain/ollama_variant.py` (ADR-0016). Interfaces declare; they never consume.
The domain types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.gpu_vendor import GpuVendor


@runtime_checkable
class OllamaVariantPolicyInterface(Protocol):
    def arch_package(self, vendors: tuple[GpuVendor, ...], override: str | None = ...) -> str:
        """The Arch package to install; raises ValueError for an override that is not one."""
        ...

    def reason(self, vendors: tuple[GpuVendor, ...], override: str | None = ...) -> str:
        """One line saying why that package, for the installer's report."""
        ...
