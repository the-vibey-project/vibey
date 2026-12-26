# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The model catalogue as data: entries, lookups, and constraints."""

from __future__ import annotations

import re

import pytest

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.model_entry import ModelEntry
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.ollama_artifact import OllamaArtifact
from vibey.domain.qwenloop.services.catalogue import Catalogue
from vibey.domain.qwenloop.services.interfaces.model_catalogue_interface import (
    ModelCatalogueInterface,
)
from vibey.domain.qwenloop.services.model_catalogue import ModelCatalogue
from vibey.infrastructure.qwenloop.models.profiles import Profiles


def test_every_entry_is_complete_and_dated() -> None:
    expected_names = {"qwen2.5-coder-14b", "gpt-oss-20b"}
    assert expected_names <= {e.name for e in Catalogue.catalogue()}
    for entry in Catalogue.catalogue():
        assert entry.license_spdx
        assert re.fullmatch(r"^\d{4}-\d{2}-\d{2}$", entry.recorded)
        assert entry.min_ram_gib > 0
        assert entry.context_window > 0
        assert set(entry.unverified) <= {"llama.cpp", "ollama"}


def test_pinned_ggufs_carry_a_sha256_and_size() -> None:
    for entry in Catalogue.catalogue():
        if entry.gguf is not None:
            gguf = entry.gguf
            assert gguf.sha256 is not None
            assert re.fullmatch(r"[0-9a-f]{64}", gguf.sha256)
            assert gguf.size is not None and gguf.size > 0
            assert re.fullmatch(r"[0-9a-f]{40}", gguf.revision)
            assert gguf.filename is not None and gguf.filename.endswith(".gguf")
            assert gguf.backend is Backend.LLAMA_CPP
            assert not gguf.filename.startswith("eagle3-")


def test_catalogue_rejects_duplicates_and_empty_entries() -> None:
    entry_a = ModelEntry(
        name="test-model",
        family="test",
        total_params_b=7.0,
        active_params_b=7.0,
        license_spdx="Apache-2.0",
        license_osi=True,
        min_ram_gib=8,
        context_window=8192,
        ollama=OllamaArtifact("test:tag"),
        gguf=None,
        evidence="test",
        recorded="2026-09-22",
    )
    entry_dup_name = ModelEntry(
        name="test-model",
        family="test",
        total_params_b=7.0,
        active_params_b=7.0,
        license_spdx="Apache-2.0",
        license_osi=True,
        min_ram_gib=8,
        context_window=8192,
        ollama=OllamaArtifact("other:tag"),
        gguf=None,
        evidence="test",
        recorded="2026-09-22",
    )
    with pytest.raises(ValueError, match="duplicate catalogue entry name: test-model"):
        ModelCatalogue((entry_a, entry_dup_name))

    entry_dup_tag = ModelEntry(
        name="other-model",
        family="test",
        total_params_b=7.0,
        active_params_b=7.0,
        license_spdx="Apache-2.0",
        license_osi=True,
        min_ram_gib=8,
        context_window=8192,
        ollama=OllamaArtifact("test:tag"),
        gguf=None,
        evidence="test",
        recorded="2026-09-22",
    )
    with pytest.raises(
        ValueError, match=re.escape("duplicate Ollama tag in the catalogue: test:tag")
    ):
        ModelCatalogue((entry_a, entry_dup_tag))

    entry_empty = ModelEntry(
        name="empty-model",
        family="test",
        total_params_b=7.0,
        active_params_b=7.0,
        license_spdx="Apache-2.0",
        license_osi=True,
        min_ram_gib=8,
        context_window=8192,
        ollama=None,
        gguf=None,
        evidence="test",
        recorded="2026-09-22",
    )
    with pytest.raises(
        ValueError, match="catalogue entry empty-model pins neither an Ollama tag nor a GGUF"
    ):
        ModelCatalogue((entry_empty,))


def test_lookup_by_name_and_ollama_tag() -> None:
    cat = ModelCatalogue()
    assert cat.get("gpt-oss-20b").family == "gpt-oss"
    gpt = cat.by_ollama_tag("gpt-oss:20b")
    assert gpt is not None
    assert gpt.name == "gpt-oss-20b"
    assert cat.by_ollama_tag("nope:1b") is None
    with pytest.raises(KeyError, match=r"unknown catalogue entry 'nope'; known: .*gpt-oss-20b"):
        cat.get("nope")
    assert cat.entries() == Catalogue.catalogue()


def test_the_endpoint_default_is_a_catalogued_ollama_tag() -> None:
    # Under ADR-0099, the sovereign endpoint model may be the Heretic build or stock tag
    cat = ModelCatalogue()
    assert cat.get("gpt-oss-20b").ollama is not None
    assert cat.get("gpt-oss-20b").ollama.tag == "gpt-oss:20b"
    assert cat.by_ollama_tag("gpt-oss:20b") is not None


def test_existing_profiles_are_unchanged() -> None:
    assert set(Profiles.PROFILES) == {"qwen2.5-coder-14b-q5-k-m", "qwen2.5-coder-14b-bf16"}
    expected_portable = ModelProfile(
        name="qwen2.5-coder-14b-q5-k-m",
        backend=Backend.LLAMA_CPP,
        repository="Qwen/Qwen2.5-Coder-14B-Instruct-GGUF",
        revision="d0a692ef765eefbf2fabb130b3cb2e8917e3d225",
        filename="qwen2.5-coder-14b-instruct-q5_k_m.gguf",
        sha256="98ab25e0132e3f1e6d3554e1b64de2b5021908819b740d9c208430117e49a775",
        size=10_508_873_152,
        quantization="Q5_K_M",
    )
    assert expected_portable == Profiles.PORTABLE
    assert Profiles.QWEN_GGUF_REVISION == "d0a692ef765eefbf2fabb130b3cb2e8917e3d225"
    assert ModelCatalogue().get("qwen2.5-coder-14b").gguf is Profiles.PORTABLE
    assert Profiles.CATALOGUE_PROFILES[Profiles.PORTABLE.name] is Profiles.PORTABLE
    assert Profiles.NVIDIA_BF16.name not in Profiles.CATALOGUE_PROFILES


def test_catalogue_satisfies_its_interface() -> None:
    assert isinstance(ModelCatalogue(), ModelCatalogueInterface)


NEW_QWEN = ("qwen3.6-27b", "qwen3.6-35b-a3b", "qwen3.8-27b")


def test_the_new_qwen_entries_follow_the_pinning_rules() -> None:
    expected_ram = {"qwen3.6-27b": 24, "qwen3.6-35b-a3b": 48, "qwen3.8-27b": 24}
    catalogue = ModelCatalogue()
    for name in NEW_QWEN:
        entry = catalogue.get(name)
        assert entry.min_ram_gib == expected_ram[name]
        assert entry.ollama is not None or entry.gguf is not None
        if entry.gguf:
            assert entry.gguf.repository.startswith("unsloth/")
            assert entry.gguf.quantization in {"Q4_K_M", "UD-Q4_K_M"}
            assert entry.gguf.filename.endswith(f"-{entry.gguf.quantization}.gguf")
            assert "/" not in entry.gguf.filename
            assert not entry.gguf.filename.startswith("mmproj")
            expected_gguf_name = f"{name}-{entry.gguf.quantization.lower().replace('_', '-')}"
            assert entry.gguf.name == expected_gguf_name
            assert Profiles.CATALOGUE_PROFILES[entry.gguf.name] is entry.gguf
        if entry.ollama:
            assert entry.ollama.tag.startswith(entry.family + ":")
        assert entry.total_params_b >= entry.active_params_b > 0


def test_the_new_qwen_entries_are_never_claimed_as_loaded() -> None:
    catalogue = ModelCatalogue()
    for name in NEW_QWEN:
        entry = catalogue.get(name)
        assert set(entry.unverified) == {"llama.cpp", "ollama"}
        assert "not load-tested" in entry.evidence
        assert "opt-in alternative" in entry.evidence


# (revision, filename, size, sha256) as the Hugging Face API listed them on 2026-12-26.
QWEN_GGUF_PINS = {
    "qwen3.6-27b": (
        "82d411acf4a06cfb8d9b073a5211bf410bfc29bf",
        "Qwen3.6-27B-Q4_K_M.gguf",
        16_817_244_384,
        "5ed60d0af4650a854b1755bd392f9aef4872643dc25a254bc68043fa638392a0",
    ),
    "qwen3.6-35b-a3b": (
        "a483e9e6cbd595906af30beda3187c2663a1118c",
        "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf",
        22_134_528_992,
        "ac0e2c1189e055faa36eff361580e79c5bd6f8e76bffb4ce547f167d53e31a61",
    ),
    "qwen3.8-27b": (
        "4af51b3542f775b0a8e4b310bfb3f17e01c306c9",
        "Qwen3.8-27B-UD-Q4_K_M.gguf",
        16_564_259_744,
        "1bce504dfecd84153666928a41d8a66706f0158d3a317bc5196b72819d7dc529",
    ),
}


def test_each_new_qwen_entry_pins_a_gguf_beside_its_ollama_tag() -> None:
    catalogue = ModelCatalogue()
    for name, pin in QWEN_GGUF_PINS.items():
        entry = catalogue.get(name)
        assert entry.ollama is not None
        assert entry.gguf is not None
        assert (
            entry.gguf.revision,
            entry.gguf.filename,
            entry.gguf.size,
            entry.gguf.sha256,
        ) == pin
        assert f"{entry.gguf.repository}@{pin[0][:12]} {pin[1]}" in entry.evidence


def test_the_new_qwen_entries_state_what_the_base_models_publish() -> None:
    catalogue = ModelCatalogue()
    stated = {
        name: (entry.total_params_b, entry.active_params_b, entry.context_window)
        for name, entry in ((name, catalogue.get(name)) for name in NEW_QWEN)
    }

    assert stated == {
        "qwen3.6-27b": (27.8, 27.8, 262_144),
        "qwen3.6-35b-a3b": (36.0, 3.0, 262_144),
        "qwen3.8-27b": (27.8, 27.8, 262_144),
    }
