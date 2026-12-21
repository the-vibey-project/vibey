# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.config_error import ConfigError


@dataclass(frozen=True, slots=True)
class DeployConfig:
    """The `[deploy]` table: a target with an adapter, and an IaC format that adapter runs."""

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

    @classmethod
    def from_mapping(cls, config: Mapping[str, object]) -> "DeployConfig":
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
        target = typed("target", str, "openstack")
        formats = cls.IAC_BY_TARGET.get(target)
        if formats is None:
            raise ConfigError(
                "deploy.target",
                f"must be one of {', '.join(sorted(cls.IAC_BY_TARGET))} "
                f"(the targets with an adapter), got {target!r}",
            )
        iac = typed("iac", str, formats[0])
        if iac not in formats:
            raise ConfigError(
                "deploy.iac", f"target {target!r} runs {', '.join(formats)}, got {iac!r}"
            )
        return cls(enabled=enabled, target=target, iac=iac)
