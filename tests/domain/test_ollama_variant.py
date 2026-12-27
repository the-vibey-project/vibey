# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Arch Ollama package follows the GPU (sub-doctrine 8.h)."""

import pytest

from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.domain.engine.services.interfaces.ollama_variant_policy_interface import (
    OllamaVariantPolicyInterface,
)
from vibey.domain.engine.services.ollama_variant import OllamaVariant
from vibey.domain.engine.services.ollama_variant_policy import OllamaVariantPolicy

POLICY = OllamaVariantPolicy()
N, A, INTEL, NO, U = (
    GpuVendor.NVIDIA,
    GpuVendor.AMD,
    GpuVendor.INTEL,
    GpuVendor.NONE,
    GpuVendor.UNKNOWN,
)


@pytest.mark.parametrize(
    ("vendors", "package"),
    [
        ((N,), "ollama-cuda"),
        ((A,), "ollama-rocm"),
        ((INTEL,), "ollama-vulkan"),
        ((NO,), "ollama"),
        ((), "ollama"),
        ((U,), "ollama"),
    ],
)
def test_vendor_to_package(vendors: tuple[GpuVendor, ...], package: str) -> None:
    assert POLICY.arch_package(vendors) == package


def test_nvidia_wins_on_a_mixed_machine() -> None:
    assert POLICY.arch_package((A, N)) == "ollama-cuda"
    assert POLICY.arch_package((INTEL, A)) == "ollama-rocm"
    assert POLICY.arch_package((INTEL, N, A)) == "ollama-cuda"


def test_override_wins_and_is_validated() -> None:
    assert POLICY.arch_package((N,), "ollama") == "ollama"
    for package in OllamaVariant.ARCH_OLLAMA_PACKAGES:
        assert POLICY.arch_package((), package) == package
    assert POLICY.arch_package((N,), "") == "ollama-cuda"
    assert POLICY.arch_package((N,), None) == "ollama-cuda"
    message = (
        "ollama variant 'ollama-metal' is not one of ollama, ollama-cuda, ollama-rocm, "
        "ollama-vulkan"
    )
    with pytest.raises(ValueError) as caught:
        POLICY.arch_package((N,), "ollama-metal")
    assert str(caught.value) == message
    with pytest.raises(ValueError, match="ollama-metal"):
        POLICY.reason((N,), "ollama-metal")


def test_reason_lines() -> None:
    assert POLICY.reason((N,), "ollama") == "override VIBEY_OLLAMA_VARIANT=ollama"
    assert POLICY.reason((A, N), None) == "detected nvidia GPU"
    assert POLICY.reason((A,), None) == "detected amd GPU"
    assert POLICY.reason((INTEL,), "") == "detected intel GPU"
    for vendors in ((), (NO,), (U,)):
        assert POLICY.reason(vendors, None) == "no supported GPU detected; CPU build"


def test_policy_satisfies_its_interface() -> None:
    assert isinstance(OllamaVariant.ollama_variants(), OllamaVariantPolicyInterface)
    assert isinstance(POLICY, OllamaVariantPolicyInterface)
