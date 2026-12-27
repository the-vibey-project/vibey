# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The sovereign default wherever it fits, a RAM tier's default only below its floor (#383)."""

import re

import pytest

from vibey.application.qwenloop.services.default_model_selector import DefaultModelSelector
from vibey.application.qwenloop.services.interfaces.default_model_selector_interface import (
    DefaultModelSelectorInterface,
)
from vibey.domain.qwenloop.models.model_entry import ModelEntry
from vibey.domain.qwenloop.models.ollama_artifact import OllamaArtifact
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.models.ram_tier import RamTier
from vibey.domain.qwenloop.services.catalogue import Catalogue
from vibey.domain.qwenloop.services.config_support import ConfigSupport
from vibey.domain.qwenloop.services.model_catalogue import ModelCatalogue
from vibey.domain.qwenloop.services.qwen_config_parser import QwenConfigParser

GIB = 1024**3
HERETIC = ConfigSupport.DEFAULT_ENDPOINT_MODEL


class Memory:
    """States a fixed total and counts the asks."""

    def __init__(self, total: int | None) -> None:
        self.total = total
        self.asked = 0

    def __call__(self) -> int | None:
        self.asked += 1
        return self.total


def _selector(memory: Memory, **given: object) -> DefaultModelSelector:
    settings: dict[str, object] = {"default_tag": HERETIC, "default_entry": "gpt-oss-20b"}
    settings.update(given)
    catalogue = settings.pop("catalogue", ModelCatalogue())
    return DefaultModelSelector(catalogue, memory, **settings)  # type: ignore[arg-type]


def _config(**data: object) -> QwenConfig:
    return QwenConfigParser().parse(data)


def _entry(name: str, *, ram: int = 8, osi: bool = True, tag: str | None = "x") -> ModelEntry:
    return ModelEntry(
        name=name,
        family="test",
        total_params_b=1.0,
        active_params_b=1.0,
        license_spdx="Apache-2.0" if osi else "LicenseRef-custom",
        license_osi=osi,
        min_ram_gib=ram,
        context_window=1,
        ollama=None if tag is None else OllamaArtifact(f"{name}:1"),
        gguf=None if tag is not None else Catalogue.QWEN25_CODER_14B_Q5_K_M,
        evidence="e",
        recorded="2026-09-22",
    )


@pytest.mark.parametrize(
    ("model", "entry"), [("qwen2.5-coder:14b", "qwen2.5-coder-14b"), ("llama3.1:8b", None)]
)
def test_an_explicit_model_always_wins_and_never_asks(model: str, entry: str | None) -> None:
    memory = Memory(4 * GIB)
    choice = _selector(memory).select(_config(model=model))
    assert (choice.model, choice.entry_name, memory.asked) == (model, entry, 0)
    assert choice.reason.startswith("explicitly configured")


def test_another_engines_default_is_the_same_on_every_machine() -> None:
    memory = Memory(4 * GIB)
    choice = _selector(memory, default_tag="qwen3:14b", default_entry=None).select(_config())
    assert (choice.model, memory.asked) == ("qwen3:14b", 0)
    assert "ADR-0064" in choice.reason


def test_model_by_memory_off_is_the_era_default_without_asking() -> None:
    memory = Memory(4 * GIB)
    choice = _selector(memory).select(_config(model_by_memory=False))
    assert (choice.model, memory.asked) == (HERETIC, 0)
    assert choice.reason == "model_by_memory is off: this era's default (sub-doctrine 8.d)"


def test_an_unreadable_machine_gets_the_era_default() -> None:
    choice = _selector(Memory(None)).select(_config())
    assert choice.model == HERETIC
    assert choice.reason.startswith("this machine did not state its memory")


@pytest.mark.parametrize("total", [16 * GIB, 24 * GIB, 48 * GIB, 128 * GIB, int(15.6 * GIB)])
def test_gpt_oss_is_the_default_wherever_it_fits(total: int) -> None:
    choice = _selector(Memory(total)).select(_config())
    assert (choice.model, choice.entry_name) == (HERETIC, "gpt-oss-20b")
    assert "GiB floor: this era's default" in choice.reason


def test_an_eight_gib_machine_takes_its_tiers_default() -> None:
    choice = _selector(Memory(8 * GIB)).select(_config())
    assert (choice.model, choice.entry_name) == ("gemma4:e2b", "gemma-4-e2b")


@pytest.mark.parametrize(("first_osi", "chosen"), [(False, "open:1"), (True, "first:1")])
def test_an_osi_licence_wins_the_tier_and_otherwise_the_operators_order(
    first_osi: bool, chosen: str
) -> None:
    catalogue = ModelCatalogue(
        entries=(_entry("big", ram=16), _entry("first", osi=first_osi), _entry("open"))
    )
    selector = _selector(
        Memory(8 * GIB),
        catalogue=catalogue,
        default_tag="big:1",
        default_entry="big",
        tiers=(RamTier(8, ("first", "open"), "e", "2026-09-22"),),
    )
    assert selector.select(_config()).model == chosen


@pytest.mark.parametrize("memory_gib", [4, 8])
def test_a_machine_nothing_fits_is_told_so(memory_gib: int) -> None:
    catalogue = ModelCatalogue(
        entries=(_entry("big", ram=16), _entry("gguf", tag=None), _entry("wide", ram=12))
    )
    selector = _selector(
        Memory(memory_gib * GIB),
        catalogue=catalogue,
        default_tag="big:1",
        default_entry="big",
        tiers=(RamTier(8, ("gguf", "wide"), "e", "2026-09-22"),),
    )
    choice = selector.select(_config())
    assert choice.model == "big:1"
    assert choice.reason.endswith("is used and will not fit")


def test_the_tier_table_is_consistent() -> None:
    tiers = Catalogue.ram_tiers()
    floors = [tier.min_ram_gib for tier in tiers]
    assert floors == sorted(set(floors))
    for tier in tiers:
        assert tier.evidence and re.fullmatch(r"\d{4}-\d{2}-\d{2}", tier.recorded)
        for name in tier.candidates:
            assert ModelCatalogue().get(name).min_ram_gib <= tier.min_ram_gib
        if tier.min_ram_gib >= 16:
            assert tier.candidates[0] == "gpt-oss-20b"


def test_the_selector_satisfies_its_interface() -> None:
    assert isinstance(_selector(Memory(None)), DefaultModelSelectorInterface)


def test_the_setting_parses_and_the_derived_fields_are_not_settings() -> None:
    for off in ("0", "off", "No", False):
        assert _config(model_by_memory=off).model_by_memory is False
    assert _config(model_by_memory="yes").model_by_memory is True
    with pytest.raises(ValueError, match="model_by_memory must be true or false"):
        _config(model_by_memory="maybe")
    assert _config().model_configured is False
    assert _config(model="x:1").model_configured is True
    for derived in ("model_reason", "model_configured"):
        with pytest.raises(ValueError, match=f"unknown qwenloop config key\\(s\\): {derived}"):
            _config(**{derived: "x"})
