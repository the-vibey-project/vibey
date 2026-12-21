# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which Arch Ollama package fits the machine's GPU (sub-doctrine 8.h, 8.d).

On Arch the plain `ollama` package runs on the CPU; the repository also ships GPU builds. This is
the pure rule that picks one. Detecting the GPU and wiring the choice into the installer are
other lanes' work. The macOS recipe is untouched: Homebrew's `ollama` uses Metal.
"""

from enum import StrEnum
from typing import Final

from vibey.domain.engine.interfaces.ollama_variant_interface import OllamaVariantPolicyInterface


class GpuVendor(StrEnum):
    NVIDIA = "nvidia"
    AMD = "amd"
    INTEL = "intel"
    NONE = "none"
    UNKNOWN = "unknown"


ARCH_OLLAMA_PACKAGES: Final[tuple[str, ...]] = (
    "ollama",
    "ollama-cuda",
    "ollama-rocm",
    "ollama-vulkan",
)

# In priority order: the first vendor present decides.
_PACKAGE_FOR: Final[tuple[tuple[GpuVendor, str], ...]] = (
    (GpuVendor.NVIDIA, "ollama-cuda"),
    (GpuVendor.AMD, "ollama-rocm"),
    (GpuVendor.INTEL, "ollama-vulkan"),
)


class OllamaVariantPolicy:
    """Picks the Arch package for the GPUs found.

    NVIDIA wins over AMD, and AMD over Intel, on a machine with several: CUDA is Ollama's most
    mature backend, and ROCm's is more mature than Vulkan's. A non-empty `override` names the
    package outright, and must be one the repository carries.
    """

    def arch_package(self, vendors: tuple[GpuVendor, ...], override: str | None = None) -> str:
        if override:
            if override not in ARCH_OLLAMA_PACKAGES:
                raise ValueError(
                    f"ollama variant {override!r} is not one of {', '.join(ARCH_OLLAMA_PACKAGES)}"
                )
            return override
        for vendor, package in _PACKAGE_FOR:
            if vendor in vendors:
                return package
        return "ollama"

    def reason(self, vendors: tuple[GpuVendor, ...], override: str | None = None) -> str:
        package = self.arch_package(vendors, override)
        if override:
            return f"override VIBEY_OLLAMA_VARIANT={package}"
        for vendor, chosen in _PACKAGE_FOR:
            if chosen == package:
                return f"detected {vendor.value} GPU"
        return "no supported GPU detected; CPU build"


OLLAMA_VARIANTS: Final[OllamaVariantPolicyInterface] = OllamaVariantPolicy()
"""The default policy; stateless, so one instance serves every caller."""
