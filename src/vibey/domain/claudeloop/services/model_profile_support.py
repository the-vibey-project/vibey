# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from vibey.domain.claudeloop.services.interfaces.model_profile_support_interface import (
    ModelProfileSupportInterface,
)

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile
    from vibey.domain.claudeloop.services.model_aliases import ModelAliases


class ModelProfileSupport(ModelProfileSupportInterface):
    """Model + effort profile resolution — pure, no I/O.

    Preset tiers map through configurable aliases named ``low`` / ``medium`` /
    ``high`` to concrete Anthropic model ids."""

    EffortLevel = Literal["low", "medium", "high", "xhigh", "max"]

    PresetName = Literal["low", "medium", "high"]

    EFFORT_LEVELS: tuple[EffortLevel, ...] = ("low", "medium", "high", "xhigh", "max")

    PRESET_NAMES: tuple[PresetName, ...] = ("low", "medium", "high")

    DEFAULT_MODEL_LOW = "claude-sonnet-5-6"

    DEFAULT_MODEL_MEDIUM = "claude-opus-5-6"

    DEFAULT_MODEL_HIGH = "claude-fable-5-2"

    PRESET_DEFAULT_EFFORT: dict[PresetName, EffortLevel] = {
        "low": "medium",
        "medium": "high",
        "high": "max",
    }

    @staticmethod
    def parse_effort(value: str) -> ModelProfileSupport.EffortLevel:
        key = value.strip().lower()
        if key not in ModelProfileSupport.EFFORT_LEVELS:
            raise ValueError(
                f"invalid effort {value!r}; expected one of {ModelProfileSupport.EFFORT_LEVELS}"
            )
        return key

    @staticmethod
    def parse_preset(value: str) -> ModelProfileSupport.PresetName:
        key = value.strip().lower()
        if key not in ModelProfileSupport.PRESET_NAMES:
            raise ValueError(
                f"invalid preset {value!r}; expected one of {ModelProfileSupport.PRESET_NAMES}"
            )
        return key

    @staticmethod
    def profile_for_preset(
        preset: ModelProfileSupport.PresetName, aliases: ModelAliases
    ) -> ModelEffortProfile:
        from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile

        model = aliases.resolve_alias(preset)
        # Precondition, not a security gate: PresetName is the closed union
        # {low, medium, high} and resolve_alias handles every member, so this
        # is exhaustive by construction — asserted here to fail loudly if a
        # future preset is added without a matching alias branch.
        assert model is not None  # nosec B101
        return ModelEffortProfile(
            model=model,
            effort=ModelProfileSupport.PRESET_DEFAULT_EFFORT[preset],
            preset=preset,
        )

    @staticmethod
    def resolve_model_ref(model: str | None, aliases: ModelAliases) -> str:
        if model is None or not model.strip():
            return aliases.low
        aliased = aliases.resolve_alias(model)
        return aliased if aliased is not None else model.strip()

    @staticmethod
    def resolve_profile(
        *,
        preset: str | None = None,
        model: str | None = None,
        effort: str | None = None,
        aliases: ModelAliases | None = None,
    ) -> ModelEffortProfile:
        """Resolve CLI/config inputs to a concrete profile.

        Preset sets model+effort first; ``--model`` / ``--effort`` then override
        individually. Unset model defaults to alias ``low``; unset effort defaults
        to ``medium`` (or the preset's effort when a preset was applied).
        """
        from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile
        from vibey.domain.claudeloop.services.model_aliases import ModelAliases

        table = aliases or ModelAliases()
        applied_preset: ModelProfileSupport.PresetName | None = None
        resolved_model = table.low
        resolved_effort: ModelProfileSupport.EffortLevel = "medium"

        if preset is not None and str(preset).strip():
            applied_preset = ModelProfileSupport.parse_preset(str(preset))
            base = ModelProfileSupport.profile_for_preset(applied_preset, table)
            resolved_model = base.model
            resolved_effort = base.effort

        if model is not None and str(model).strip():
            resolved_model = ModelProfileSupport.resolve_model_ref(str(model), table)
            # Raw model override clears preset tag unless it still matches an alias.
            applied_preset = table.preset_for_model(resolved_model)

        if effort is not None and str(effort).strip():
            resolved_effort = ModelProfileSupport.parse_effort(str(effort))

        if applied_preset is None:
            applied_preset = table.preset_for_model(resolved_model)

        return ModelEffortProfile(
            model=resolved_model,
            effort=resolved_effort,
            preset=applied_preset,
        )

    @staticmethod
    def escalate_profile(current: ModelEffortProfile, aliases: ModelAliases) -> ModelEffortProfile:
        """Move one step up: low→medium→high preset, then effort toward max."""
        from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile

        preset = current.preset or aliases.preset_for_model(current.model)
        if preset == "low":
            return ModelProfileSupport.profile_for_preset("medium", aliases)
        if preset == "medium":
            return ModelProfileSupport.profile_for_preset("high", aliases)
        # high or custom: bump effort
        idx = ModelProfileSupport.EFFORT_LEVELS.index(current.effort)
        if idx >= len(ModelProfileSupport.EFFORT_LEVELS) - 1:
            return current
        return ModelEffortProfile(
            model=current.model if preset == "high" else aliases.high,
            effort=ModelProfileSupport.EFFORT_LEVELS[idx + 1],
            preset="high" if preset == "high" else current.preset,
        )

    @staticmethod
    def downgrade_profile(current: ModelEffortProfile, aliases: ModelAliases) -> ModelEffortProfile:
        """Move one step down: high→medium→low preset; at low, effort floor is medium."""
        from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile

        preset = current.preset or aliases.preset_for_model(current.model)
        if preset == "high":
            return ModelProfileSupport.profile_for_preset("medium", aliases)
        if preset == "medium":
            return ModelProfileSupport.profile_for_preset("low", aliases)
        # low or custom: lower effort but not below medium for low preset
        idx = ModelProfileSupport.EFFORT_LEVELS.index(current.effort)
        floor_idx = ModelProfileSupport.EFFORT_LEVELS.index("medium")
        if idx <= floor_idx:
            return ModelProfileSupport.profile_for_preset("low", aliases)
        return ModelEffortProfile(
            model=aliases.low if preset == "low" else current.model,
            effort=ModelProfileSupport.EFFORT_LEVELS[idx - 1],
            preset="low" if preset == "low" else current.preset,
        )
