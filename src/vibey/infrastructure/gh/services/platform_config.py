# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.services.interfaces.platform_config_interface import (
    PlatformConfigInterface,
)


@dataclass(frozen=True)
class PlatformConfig(PlatformConfigInterface):
    """Which forge this repository lives on, and where (#138).

    `kind` selects the forge adapter, which is the only code allowed to know what platform
    it is speaking to. The sovereign, self-hosted default is `forgejo` (ADR 0002); `github`,
    `gitlab` and `bitbucket` are declared-only — an adopter writes the kind explicitly. `host` is that
    forge's host. With `forgejo` it defaults to the adapter's own `forgejo.local` (a bare
    self-hosted instance); with `github` the `gh` client's own `github.com` is assumed when
    `host` is empty, so the default changes neither the argv nor the environment of any
    `gh` call. Any other host is handed to the transport it belongs to, so every call the
    adapter makes goes there.

    Only the calls that have moved onto the adapter read this — today the clean-repo
    survey's two forge reads. Every other command still runs `gh` the way it always has,
    which is exactly why a kind without an adapter is refused rather than half-honoured.
    """

    kind: str = ForgeKind.FORGEJO.value
    host: str = ""
    repository: str = ""
    token_env: str = ""
    # Whether `.vibey-gh.toml` wrote `kind` itself. Commands that drove GitHub before there
    # was a platform table stay on GitHub until it did (`ForgeSelector.automation`).
    declared: bool = field(default=False, compare=False)
    # The hosts whose repositories live on a hosted forge: an origin on one of them with no
    # declared `kind` is what `doctor` warns about.
    hosted_origin_hosts: tuple[str, ...] = ("github.com", "gitlab.com", "bitbucket.org")

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if self.kind == InfrastructureGhConfig.PAID_PLATFORM_KIND:
            # Frozen, so this is the only route. Everything after runs on the resolved kind.
            object.__setattr__(self, "kind", InfrastructureGhConfig.PAID_DEFAULT_PLATFORM_KIND)
        kinds = tuple(kind.value for kind in ForgeKind)
        if self.kind not in kinds:
            raise ValueError(
                f"platform.kind must be one of {', '.join(kinds)}, or "
                f"{InfrastructureGhConfig.PAID_PLATFORM_KIND!r} for 8.b's default paid forge: "
                f"{self.kind!r}"
            )
        if (
            self.kind not in InfrastructureGhConfig.ADAPTED_PLATFORM_KINDS
        ):  # pragma: no cover - enum and adapters move together
            raise ValueError(self.not_adapted(self.kind))
        if not isinstance(self.host, str) or not (
            self.host == "" or InfrastructureGhConfig._HOST_RE.fullmatch(self.host)
        ):
            raise ValueError(
                "platform.host must be empty (the adapter's own default) or a bare host name,"
                f" optionally with a port (no scheme or path): {self.host!r}"
            )
        if self.repository and (
            self.repository.startswith("/")
            or self.repository.endswith("/")
            or any(part == "" for part in self.repository.split("/"))
            or any(char.isspace() for char in self.repository)
        ):
            raise ValueError("platform.repository must be a forge namespace such as 'owner/name'")
        if self.token_env and not InfrastructureGhConfig.SECRET_NAME_PATTERN.fullmatch(
            self.token_env
        ):
            raise ValueError(
                "platform.token_env must be an environment variable name, not a secret"
            )
        InfrastructureGhConfig._unique_nonempty(
            "platform.hosted_origin_hosts", self.hosted_origin_hosts
        )
        for value in self.hosted_origin_hosts:
            if not InfrastructureGhConfig._HOST_RE.fullmatch(value):
                raise ValueError(
                    f"platform.hosted_origin_hosts entries must be bare host names: {value!r}"
                )

    @staticmethod
    def declaration_note_for(root: Path) -> str:
        """What `doctor` says when the repository declares a paid forge without naming one;
        empty otherwise. Read from the file: the resolved config no longer remembers it."""
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        path = root / InfrastructureGhConfig.CONFIG_NAME
        if not path.is_file():
            return ""
        table = tomllib.loads(path.read_text(encoding="utf-8")).get("platform")
        word = InfrastructureGhConfig.PAID_PLATFORM_KIND
        if not isinstance(table, dict) or table.get("kind") != word:
            return ""
        return (
            f"platform.kind = {word!r} resolves to "
            f"{InfrastructureGhConfig.PAID_DEFAULT_PLATFORM_KIND!r}: "
            "GitHub is 8.b's default paid forge"
        )

    @staticmethod
    def not_adapted(kind: str) -> str:
        """The one sentence for a forge the standard names but no adapter drives yet."""
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        return (
            f"platform.kind = {kind!r}: the {kind} adapter is not implemented yet; "
            f"vibey-gh drives {', '.join(InfrastructureGhConfig.ADAPTED_PLATFORM_KINDS)} only (#138)"
        )
