# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.model_entry import ModelEntry
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.ollama_artifact import OllamaArtifact
from vibey.domain.qwenloop.models.ram_tier import RamTier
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

    QWEN36_27B_GGUF = ModelProfile(
        name="qwen3.6-27b-q4-k-m",
        backend=Backend.LLAMA_CPP,
        repository="unsloth/Qwen3.6-27B-GGUF",
        revision="82d411acf4a06cfb8d9b073a5211bf410bfc29bf",
        filename="Qwen3.6-27B-Q4_K_M.gguf",
        sha256="5ed60d0af4650a854b1755bd392f9aef4872643dc25a254bc68043fa638392a0",
        size=16_817_244_384,
        quantization="Q4_K_M",
    )

    QWEN36_35B_A3B_GGUF = ModelProfile(
        name="qwen3.6-35b-a3b-ud-q4-k-m",
        backend=Backend.LLAMA_CPP,
        repository="unsloth/Qwen3.6-35B-A3B-GGUF",
        revision="a483e9e6cbd595906af30beda3187c2663a1118c",
        filename="Qwen3.6-35B-A3B-UD-Q4_K_M.gguf",
        sha256="ac0e2c1189e055faa36eff361580e79c5bd6f8e76bffb4ce547f167d53e31a61",
        size=22_134_528_992,
        quantization="UD-Q4_K_M",
    )

    QWEN38_27B_GGUF = ModelProfile(
        name="qwen3.8-27b-ud-q4-k-m",
        backend=Backend.LLAMA_CPP,
        repository="unsloth/Qwen3.8-27B-GGUF",
        revision="4af51b3542f775b0a8e4b310bfb3f17e01c306c9",
        filename="Qwen3.8-27B-UD-Q4_K_M.gguf",
        sha256="1bce504dfecd84153666928a41d8a66706f0158d3a317bc5196b72819d7dc529",
        size=16_564_259_744,
        quantization="UD-Q4_K_M",
    )

    @classmethod
    @functools.cache
    def qwen36_27b(cls) -> ModelEntry:
        return ModelEntry(
            name="qwen3.6-27b",
            family="qwen3.6",
            total_params_b=27.8,
            active_params_b=27.8,
            license_spdx="Apache-2.0",
            license_osi=True,
            min_ram_gib=24,
            context_window=262_144,
            ollama=OllamaArtifact("qwen3.6:27b"),
            gguf=Catalogue.QWEN36_27B_GGUF,
            evidence=(
                "named in operator's tier table of 2026-09-22 (24–32 GB); opt-in alternative to"
                " gpt-oss-20b under the operator's ruling of 2026-09-22; GGUF"
                " unsloth/Qwen3.6-27B-GGUF@82d411acf4a0"
                " Qwen3.6-27B-Q4_K_M.gguf; not load-tested"
            ),
            recorded="2026-12-26",
            unverified=("llama.cpp", "ollama"),
        )

    @classmethod
    @functools.cache
    def qwen36_35b_a3b(cls) -> ModelEntry:
        return ModelEntry(
            name="qwen3.6-35b-a3b",
            family="qwen3.6",
            total_params_b=36.0,
            active_params_b=3.0,
            license_spdx="Apache-2.0",
            license_osi=True,
            min_ram_gib=48,
            context_window=262_144,
            ollama=OllamaArtifact("qwen3.6:35b-a3b"),
            gguf=Catalogue.QWEN36_35B_A3B_GGUF,
            evidence=(
                "named in operator's tier table of 2026-09-22 (48–64 GB); the model card states 3B"
                " activated; opt-in alternative to gpt-oss-20b under the operator's ruling of"
                " 2026-09-22; GGUF"
                " unsloth/Qwen3.6-35B-A3B-GGUF@a483e9e6cbd5"
                " Qwen3.6-35B-A3B-UD-Q4_K_M.gguf; not load-tested"
            ),
            recorded="2026-12-26",
            unverified=("llama.cpp", "ollama"),
        )

    @classmethod
    @functools.cache
    def qwen38_27b(cls) -> ModelEntry:
        return ModelEntry(
            name="qwen3.8-27b",
            family="qwen3.8",
            total_params_b=27.8,
            active_params_b=27.8,
            license_spdx="Apache-2.0",
            license_osi=True,
            min_ram_gib=24,
            context_window=262_144,
            ollama=OllamaArtifact("qwen3.8:27b"),
            gguf=Catalogue.QWEN38_27B_GGUF,
            evidence=(
                "takes sibling Qwen3.6-27B's tier (24 GB) per 2026-09-22 table; opt-in alternative"
                " to gpt-oss-20b under the operator's ruling of 2026-09-22; GGUF"
                " unsloth/Qwen3.8-27B-GGUF@4af51b3542f7"
                " Qwen3.8-27B-UD-Q4_K_M.gguf; not load-tested"
            ),
            recorded="2026-12-26",
            unverified=("llama.cpp", "ollama"),
        )

    @classmethod
    @functools.cache
    def gemma_4_e2b(cls) -> ModelEntry:
        return ModelEntry(
            name="gemma-4-e2b",
            family="gemma4",
            total_params_b=5.1,
            active_params_b=2.3,
            license_spdx="Apache-2.0",
            license_osi=True,
            min_ram_gib=8,
            context_window=131072,
            ollama=OllamaArtifact("gemma4:e2b"),
            gguf=None,
            evidence=(
                "Operator's tier table (2026-09-22), 8 GB tier; licence read from the Hugging"
                " Face API; Ollama tag read from ollama.com; not load-tested; its llama.cpp GGUF"
                " is not pinned yet"
            ),
            recorded="2026-12-27",
            unverified=("llama.cpp", "ollama"),
        )

    @classmethod
    @functools.cache
    def qwen35_4b(cls) -> ModelEntry:
        return ModelEntry(
            name="qwen3.5-4b",
            family="qwen3.5",
            total_params_b=4.7,
            active_params_b=4.7,
            license_spdx="Apache-2.0",
            license_osi=True,
            min_ram_gib=8,
            context_window=262144,
            ollama=OllamaArtifact("qwen3.5:4b"),
            gguf=None,
            evidence=(
                "Operator's tier table (2026-09-22), 8 GB tier; licence read from the Hugging"
                " Face API; Ollama tag read from ollama.com; not load-tested; its llama.cpp GGUF"
                " is not pinned yet"
            ),
            recorded="2026-12-27",
            unverified=("llama.cpp", "ollama"),
        )

    @classmethod
    @functools.cache
    def ram_tiers(cls) -> tuple[RamTier, ...]:
        """The operator's RAM-tier table, ascending; only catalogued names are candidates."""
        return (
            RamTier(
                8,
                ("gemma-4-e2b", "qwen3.5-4b"),
                (
                    "Operator's tier table (2026-09-22), 8 GB (base M1-M4): Gemma 4 E2B, then Qwen "
                    "3.5 4B, 25-45 tok/s for chat and summarization (operator guidance, not a vibey "
                    "measurement). gpt-oss-20b does not fit, so the tier's own default applies, and "
                    "an OSI licence wins a tie (operator ruling 2026-09-22)."
                ),
                "2026-09-22",
            ),
            RamTier(
                16,
                ("gpt-oss-20b", "qwen2.5-coder-14b"),
                (
                    "Operator's tier table (2026-09-22), 16 GB (M2-M4 Pro/Max): Qwen 3.5 9B Q4 and "
                    "Llama 3.1 8B Q4, ~25-40 tok/s (guidance; not yet catalogued). gpt-oss-20b fits "
                    "at its 16 GiB floor, so it is the default (8.d); the rest are opt-in "
                    "alternatives."
                ),
                "2026-09-22",
            ),
            RamTier(
                24,
                ("gpt-oss-20b",),
                (
                    "Operator's tier table (2026-09-22), 24-32 GB (M4 Pro / M5 Pro): GPT-OSS 20B, "
                    "then Qwen3.6-27B (an opt-in alternative). 8.d's measurement: 86 s for a ten-turn"
                    " session at 131,072 tokens in 13.1 GB on an M5 24 GB."
                ),
                "2026-09-22",
            ),
            RamTier(
                48,
                ("gpt-oss-20b",),
                (
                    "Operator's tier table (2026-09-22), 48-64 GB (M4 Max / M5 Max) named "
                    "Qwen3.6-35B-A3B and Llama 3.3 70B Q4; under the operator's ruling of 2026-09-22 "
                    "gpt-oss-20b stays the default wherever it fits (8.d) and those are opt-in "
                    "alternatives."
                ),
                "2026-09-22",
            ),
            RamTier(
                128,
                ("gpt-oss-20b",),
                (
                    "Operator's tier table (2026-09-22), 128 GB (M5 Max / Studio) named DeepSeek V4 "
                    "Flash (284B) and Qwen3 235B-A22B; under the operator's ruling of 2026-09-22 they"
                    " are opt-in alternatives and gpt-oss-20b is the default (8.d)."
                ),
                "2026-09-22",
            ),
        )

    @classmethod
    @functools.cache
    def catalogue(cls) -> tuple[ModelEntry, ...]:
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
            Catalogue.gemma_4_e2b(),
            Catalogue.qwen35_4b(),
        )
