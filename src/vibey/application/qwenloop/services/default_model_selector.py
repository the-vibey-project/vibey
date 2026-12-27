# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which model a run asks for when nothing names one (#383, sub-doctrine 8.d)."""

import math
from collections.abc import Callable

from vibey.application.qwenloop.services.interfaces.default_model_selector_interface import (
    DefaultModelSelectorInterface,
)
from vibey.domain.qwenloop.models.model_choice import ModelChoice
from vibey.domain.qwenloop.models.model_entry import ModelEntry
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.models.ram_tier import RamTier
from vibey.domain.qwenloop.services.catalogue import Catalogue
from vibey.domain.qwenloop.services.interfaces.model_catalogue_interface import (
    ModelCatalogueInterface,
)


class DefaultModelSelector(DefaultModelSelectorInterface):
    """The era's default wherever it fits; below its floor, the machine's RAM tier's default.

    `default_entry` is the catalogue entry whose memory floor `default_tag` shares (the Heretic
    build has GPT-OSS 20B's). An engine whose own default is not the sovereign one passes None
    and keeps its default on every machine (ADR-0064).
    """

    ERA_DEFAULT = "this era's default (sub-doctrine 8.d)"

    def __init__(
        self,
        catalogue: ModelCatalogueInterface,
        total_memory: Callable[[], int | None],
        *,
        default_tag: str,
        default_entry: str | None,
        tiers: tuple[RamTier, ...] | None = None,
    ) -> None:
        self._catalogue = catalogue
        self._total_memory = total_memory
        self._default_tag = default_tag
        self._default_entry = default_entry
        self._tiers = Catalogue.ram_tiers() if tiers is None else tiers

    def select(self, config: QwenConfig) -> ModelChoice:
        """The model `config` runs and why; an explicit model always wins."""
        if config.model_configured:
            named = self._catalogue.by_ollama_tag(config.model)
            return ModelChoice(
                config.model,
                "explicitly configured (config `model`, the environment or --model)",
                None if named is None else named.name,
            )
        if self._default_entry is None:
            return ModelChoice(
                self._default_tag, "this engine's own default, on every machine (ADR-0064)"
            )
        default = self._catalogue.get(self._default_entry)
        if not config.model_by_memory:
            return self._era_default(f"model_by_memory is off: {self.ERA_DEFAULT}", default)
        total = self._total_memory()
        if total is None:
            return self._era_default(
                f"this machine did not state its memory: {self.ERA_DEFAULT}", default
            )
        # Installed memory in whole GiB: Linux's MemTotal omits what the kernel reserves, so a
        # 16 GiB machine reads a little under 16; macOS states the exact size.
        gib = math.ceil(total / 1024**3)
        if gib >= default.min_ram_gib:
            return self._era_default(
                f"{gib} GiB of memory is at least {default.name}'s "
                f"{default.min_ram_gib} GiB floor: {self.ERA_DEFAULT}",
                default,
            )
        below = f"{gib} GiB of memory is below {default.name}'s {default.min_ram_gib} GiB floor"
        found = self._tier_default(gib)
        if found is None:
            return self._era_default(
                f"{below} and no RAM tier names a model that fits: "
                f"{self.ERA_DEFAULT} is used and will not fit",
                default,
            )
        tier, entry, tag = found
        licence = entry.license_spdx + (", OSI-approved" if entry.license_osi else "")
        return ModelChoice(
            tag,
            f"{below}: the {tier.min_ram_gib} GiB tier's default, {entry.name} ({licence})",
            entry.name,
        )

    def _era_default(self, reason: str, default: ModelEntry) -> ModelChoice:
        return ModelChoice(self._default_tag, reason, default.name)

    def _tier_default(self, gib: int) -> tuple[RamTier, ModelEntry, str] | None:
        reached = [tier for tier in self._tiers if tier.min_ram_gib <= gib]
        if not reached:
            return None
        tier = max(reached, key=lambda item: item.min_ram_gib)
        fitting = [
            (entry, entry.ollama.tag)
            for entry in map(self._catalogue.get, tier.candidates)
            if entry.ollama is not None and entry.min_ram_gib <= gib
        ]
        if not fitting:
            return None
        # A stable sort: an OSI licence wins the tie, otherwise the operator's order stands.
        entry, tag = sorted(fitting, key=lambda pair: not pair[0].license_osi)[0]
        return tier, entry, tag
