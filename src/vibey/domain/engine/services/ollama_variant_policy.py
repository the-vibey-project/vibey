# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.domain.engine.services.interfaces.ollama_variant_policy_interface import (
    OllamaVariantPolicyInterface,
)


class OllamaVariantPolicy(OllamaVariantPolicyInterface):
    """Picks the Arch package for the GPUs found.

    NVIDIA wins over AMD, and AMD over Intel, on a machine with several: CUDA is Ollama's most
    mature backend, and ROCm's is more mature than Vulkan's. A non-empty `override` names the
    package outright, and must be one the repository carries.
    """

    def arch_package(self, vendors: tuple[GpuVendor, ...], override: str | None = None) -> str:
        from vibey.domain.engine.services.ollama_variant import OllamaVariant

        if override:
            if override not in OllamaVariant.ARCH_OLLAMA_PACKAGES:
                raise ValueError(
                    f"ollama variant {override!r} is not one of {', '.join(OllamaVariant.ARCH_OLLAMA_PACKAGES)}"
                )
            return override
        for vendor, package in OllamaVariant._PACKAGE_FOR:
            if vendor in vendors:
                return package
        return "ollama"

    def reason(self, vendors: tuple[GpuVendor, ...], override: str | None = None) -> str:
        from vibey.domain.engine.services.ollama_variant import OllamaVariant

        package = self.arch_package(vendors, override)
        if override:
            return f"override VIBEY_OLLAMA_VARIANT={package}"
        for vendor, chosen in OllamaVariant._PACKAGE_FOR:
            if chosen == package:
                return f"detected {vendor.value} GPU"
        return "no supported GPU detected; CPU build"
