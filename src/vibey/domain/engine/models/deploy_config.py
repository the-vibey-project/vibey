# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import ClassVar

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.paid_surface import PaidSurface
from vibey.domain.engine.services.interfaces.paid_defaults_interface import PaidDefaultsInterface
from vibey.domain.engine.services.paid_defaults import PaidDefaults


@dataclass(frozen=True, slots=True)
class DeployConfig:
    """The `[deploy]` table: a target with an adapter, an IaC format that adapter runs, and
    whether REVIEW's deployment question is skipped."""

    # Target -> the IaC formats its adapter runs, the first being the default. A cloud with no
    # adapter yet is refused rather than accepted and deployed nowhere (ADR-0042, 8.b).
    IAC_BY_TARGET: ClassVar[dict[str, tuple[str, ...]]] = {
        "openstack": ("heat",),
        "azure": ("bicep", "arm"),
    }
    # The region a synthesized spec uses when the deploy interview names none.
    REGION_BY_TARGET: ClassVar[dict[str, str]] = {"openstack": "RegionOne", "azure": "eastus"}

    enabled: bool = False
    target: str = "openstack"
    iac: str = "heat"
    # Finish locally after REVIEW without asking. It can only decline: nothing here opts in.
    skip: bool = False
    # The word a human wrote when it declared a paid cloud without naming one; empty when
    # `target` was written as-is. Outside equality: both deploy exactly alike.
    declared_target: str = field(default="", compare=False)
    # The catalogue's account of that declaration, so status can show it (ADR-0042).
    declaration_note: str = field(default="", compare=False)

    @classmethod
    def from_mapping(
        cls,
        config: Mapping[str, object],
        paid_defaults: PaidDefaultsInterface | None = None,
    ) -> "DeployConfig":
        """Read `[deploy]` from a parsed vibey.toml or a project's stored config."""
        table = config.get("deploy", {})
        if not isinstance(table, dict):
            raise ConfigError("deploy", f"'deploy' must be a dict, got {type(table).__name__}")

        def typed[V](key: str, kind: type[V], default: V) -> V:
            value = table.get(key, default)
            if not isinstance(value, kind):
                raise ConfigError(
                    f"deploy.{key}",
                    f"{key!r} must be a {kind.__name__}, got {type(value).__name__}",
                )
            return value

        enabled = typed("enabled", bool, False)
        skip = typed("skip", bool, False)
        target = typed("target", str, "openstack")
        catalogue = paid_defaults or PaidDefaults.paid_defaults()
        declared_target = ""
        declaration_note = ""
        if catalogue.is_declaration(target):
            # Resolved once, before validation, so the iac default and check see the cloud.
            declared_target = target
            declaration_note = catalogue.default_for(PaidSurface.CLOUD).explain(target)
            target = catalogue.resolve(PaidSurface.CLOUD, target)
        formats = cls.IAC_BY_TARGET.get(target)
        if formats is None:
            raise ConfigError(
                "deploy.target",
                f"must be one of {', '.join(sorted(cls.IAC_BY_TARGET))} "
                f"(the targets with an adapter), or {catalogue.declaration!r} for 8.b's "
                f"default paid cloud, got {target!r}",
            )
        iac = typed("iac", str, formats[0])
        if iac not in formats:
            raise ConfigError(
                "deploy.iac", f"target {target!r} runs {', '.join(formats)}, got {iac!r}"
            )
        return cls(
            enabled=enabled,
            target=target,
            iac=iac,
            skip=skip,
            declared_target=declared_target,
            declaration_note=declaration_note,
        )
