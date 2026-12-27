# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import tomllib
from pathlib import Path

from vibey.infrastructure.gh.models.fallback_pin import FallbackPin
from vibey.infrastructure.gh.models.fallback_pin_support import FallbackPinSupport
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.installed_distributions import InstalledDistributions
from vibey.infrastructure.gh.services.interfaces.fallback_pin_resolver_interface import (
    FallbackPinResolverInterface,
)
from vibey.infrastructure.gh.services.interfaces.installed_distributions_interface import (
    InstalledDistributionsInterface,
)


class FallbackPinResolver(FallbackPinResolverInterface):
    """Resolves `[install] pin_version` in the order this module's docstring gives."""

    def __init__(
        self,
        distributions: InstalledDistributionsInterface | None = None,
        *,
        running: Path = FallbackPinSupport.RUNNING_PACKAGE,
    ) -> None:
        self._distributions = InstalledDistributions() if distributions is None else distributions
        self._running = running

    def resolve(self, cfg: GhConfig) -> FallbackPin:
        if not cfg.pin_version:
            return FallbackPin(None)
        if cfg.pin is not None:
            # Declared, so it outranks both answers below. Not `from_repository`: a version
            # bump does not move it, and the release commit re-renders nothing while it holds.
            return FallbackPin(cfg.pin)
        declared = self._declared_release(cfg)
        if declared is not None:
            return FallbackPin(declared, from_repository=True)
        package = cfg.fallback_package
        installed = self._distributions.version(package)
        if installed is None:
            why = f"no `{package}` distribution is installed"
        elif self._distributions.installed_from_source(package):
            why = (
                f"`{package}` {installed} was installed from a source tree — editable, a"
                " local directory or a VCS checkout — which names no published release"
            )
        elif not self._distributions.installs(package, self._running):
            why = f"it was not installed by `{package}` {installed}"
        else:
            return FallbackPin(installed)
        return FallbackPin(
            None,
            notice=(
                f"[install] pin_version is set, but the running vibey-gh is not an installed"
                f" `{package}` release ({why}); the fallback install stays floating — run"
                " vibey-gh from a published release to pin it"
            ),
        )

    @staticmethod
    def _declared_release(cfg: GhConfig) -> str | None:
        """This repository's own `[project] version`, when it IS the fallback package."""
        try:
            data = tomllib.loads((cfg.root / "pyproject.toml").read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            return None
        project = data.get("project")
        if not isinstance(project, dict) or project.get("name") != cfg.fallback_package:
            return None
        version = project.get("version")
        return str(version) if isinstance(version, str) and version else None
