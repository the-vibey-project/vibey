# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Any

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.model_entry import ModelEntry
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.ollama_artifact import OllamaArtifact
from vibey.domain.qwenloop.services.interfaces.catalogue_interface import CatalogueInterface


class Catalogue(CatalogueInterface):
    """The model catalogue as data: pinned models, parameter counts, and licences."""

    QWEN25_CODER_14B_Q5_K_M = ModelProfile(
        name="qwen2.5-coder-14b-q5-k-m",
        backend=Backend.LLAMA_CPP,
        repository="Qwen/Qwen2.5-Coder-14B-Instruct-GGUF",
        revision="d0a692ef765eefbf2fabb130b3cb2e8917e3d225",
        filename="qwen2.5-coder-14b-instruct-q5_k_m.gguf",
        sha256="98ab25e0132e3f1e6d3554e1b64de2b5021908819b740d9c208430117e49a775",
        size=10_508_873_152,
        quantization="Q5_K_M",
    )

    @classmethod
    @functools.cache
    def qwen36_27b(cls) -> ModelEntry:
        return ModelEntry(
            name="qwen3.6-27b",
            family="qwen3.6",
            total_params_b=27.0,
            active_params_b=27.0,
            license_spdx="Apache-2.0",
            license_osi=True,
            min_ram_gib=24,
            context_window=131_072,
            ollama=OllamaArtifact("qwen3.6:27b"),
            gguf=None,
            evidence=(
                "named in operator's tier table of 2026-09-22 (24–32 GB); opt-in alternative to gpt-oss-20b"
                " under the operator's ruling of 2026-09-22; GGUF from unsloth/Qwen3.6-27B-GGUF to be pinned"
                " in follow-up; not load-tested"
            ),
            recorded="2026-09-22",
            unverified=("llama.cpp", "ollama"),
        )

    @classmethod
    @functools.cache
    def qwen36_35b_a3b(cls) -> ModelEntry:
        return ModelEntry(
            name="qwen3.6-35b-a3b",
            family="qwen3.6",
            total_params_b=35.0,
            active_params_b=3.0,
            license_spdx="Apache-2.0",
            license_osi=True,
            min_ram_gib=48,
            context_window=131_072,
            ollama=OllamaArtifact("qwen3.6:35b-a3b"),
            gguf=None,
            evidence=(
                "named in operator's tier table of 2026-09-22 (48–64 GB); active params 3.0B from A3B in"
                " name; opt-in alternative to gpt-oss-20b under the operator's ruling of 2026-09-22; GGUF"
                " from unsloth/Qwen3.6-35B-A3B-GGUF to be pinned in follow-up; not load-tested"
            ),
            recorded="2026-09-22",
            unverified=("llama.cpp", "ollama"),
        )

    @classmethod
    @functools.cache
    def qwen38_27b(cls) -> ModelEntry:
        return ModelEntry(
            name="qwen3.8-27b",
            family="qwen3.8",
            total_params_b=27.0,
            active_params_b=27.0,
            license_spdx="Apache-2.0",
            license_osi=True,
            min_ram_gib=24,
            context_window=131_072,
            ollama=OllamaArtifact("qwen3.8:27b"),
            gguf=None,
            evidence=(
                "takes sibling Qwen3.6-27B's tier (24 GB) per 2026-09-22 table; opt-in alternative to"
                " gpt-oss-20b under the operator's ruling of 2026-09-22; GGUF from"
                " unsloth/Qwen3.8-27B-GGUF to be pinned in follow-up; not load-tested"
            ),
            recorded="2026-09-22",
            unverified=("llama.cpp", "ollama"),
        )

    @classmethod
    @functools.cache
    def catalogue(cls) -> Any:
        return (
            ModelEntry(
                name="qwen2.5-coder-14b",
                family="qwen2.5-coder",
                total_params_b=14.7,
                active_params_b=14.7,
                license_spdx="Apache-2.0",
                license_osi=True,
                min_ram_gib=16,
                context_window=32_768,
                ollama=OllamaArtifact("qwen2.5-coder:14b"),
                gguf=Catalogue.QWEN25_CODER_14B_Q5_K_M,
                evidence=(
                    "previous default; 215 s for a ten-turn session at 32,768 tokens on an M5 24 GB"
                    " (llama.cpp); loaded on Ollama as qwen2.5-coder:14b at 9.7 GB resident on a 24 GB machine"
                    " (vibey_gh/fit.py:15)"
                ),
                recorded="2026-09-22",
                unverified=(),
            ),
            ModelEntry(
                name="gpt-oss-20b",
                family="gpt-oss",
                total_params_b=20.9,
                active_params_b=3.6,
                license_spdx="Apache-2.0",
                license_osi=True,
                min_ram_gib=16,
                context_window=131_072,
                ollama=OllamaArtifact("gpt-oss:20b"),
                gguf=None,
                evidence=(
                    "the 8.d designated default: 86 s for a ten-turn session at 131,072 tokens in 13.1 GB"
                    " resident on an M5 24 GB (Ollama); its llama.cpp GGUF is pinned from"
                    " ggml-org/gpt-oss-20b-GGUF but never load-tested"
                ),
                recorded="2026-09-22",
                unverified=("llama.cpp",),
            ),
            Catalogue.qwen36_27b(),
            Catalogue.qwen36_35b_a3b(),
            Catalogue.qwen38_27b(),
        )
