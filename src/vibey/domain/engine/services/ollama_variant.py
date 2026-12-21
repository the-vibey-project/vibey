# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.domain.engine.services.interfaces.ollama_variant_interface import OllamaVariantInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.ollama_variant_policy import OllamaVariantPolicy


class OllamaVariant(OllamaVariantInterface):
    """Which Arch Ollama package fits the machine's GPU (sub-doctrine 8.h, 8.d).

    On Arch the plain `ollama` package runs on the CPU; the repository also ships GPU builds. This is
    the pure rule that picks one. Detecting the GPU and wiring the choice into the installer are
    other lanes' work. The macOS recipe is untouched: Homebrew's `ollama` uses Metal.
    """

    ARCH_OLLAMA_PACKAGES: Final[tuple[str, ...]] = (
        "ollama",
        "ollama-cuda",
        "ollama-rocm",
        "ollama-vulkan",
    )

    _PACKAGE_FOR: Final[tuple[tuple[GpuVendor, str], ...]] = (
        (GpuVendor.NVIDIA, "ollama-cuda"),
        (GpuVendor.AMD, "ollama-rocm"),
        (GpuVendor.INTEL, "ollama-vulkan"),
    )

    @classmethod
    @functools.cache
    def ollama_variants(cls) -> OllamaVariantPolicy:
        from vibey.domain.engine.services.ollama_variant_policy import OllamaVariantPolicy

        return OllamaVariantPolicy()

    """The default policy; stateless, so one instance serves every caller."""
