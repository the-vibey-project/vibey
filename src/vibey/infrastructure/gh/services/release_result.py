# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Idempotent, immutable tagging and release publication through the repository's forge."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.release_result_interface import (
    ReleaseResultInterface,
)
from vibey.infrastructure.gh.services.versioning import Versioning


@dataclass(frozen=True)
class ReleaseResult(ReleaseResultInterface):
    tag: str
    target: str
    tag_created: bool
    release_created: bool

    @staticmethod
    def publish(
        cfg: GhConfig,
        *,
        target: str,
        version: str | None = None,
        forge: ForgeAdapterInterface | None = None,
    ) -> ReleaseResult:
        """Create, but never move or delete, the version tag and its release.

        A release-branch push that carries no version bump already tags the exact same
        version at an earlier commit. That is a no-op, not a failure, unless
        `require_new_version` opts the adopting repository into treating it as one.
        """
        if not cfg.github_release.enabled:
            raise RuntimeError("releases are disabled by [github_release]")
        version = version or Versioning.read_version(cfg)
        tag = f"{cfg.github_release.tag_prefix}{version}"
        forge = ForgeSelector().resolve(forge, cfg)
        name, problem = forge.repository_name()
        if problem:
            raise RuntimeError(f"could not identify the repository: {problem}")
        bound = forge.for_repository(name)

        # The tag's problem is ignored on purpose: any answer but a SHA leads to `create_tag`,
        # which reports the real failure.
        tagged, _ = bound.tag_target(tag)
        tag_created = False
        if tagged is not None:
            if tagged != target:
                if cfg.github_release.require_new_version:
                    raise RuntimeError(f"refusing to move existing tag {tag}: {tagged} != {target}")
                return ReleaseResult(tag, tagged, False, False)
        else:
            ok, problem = bound.create_tag(tag, target)
            if not ok:
                raise RuntimeError(f"could not create immutable tag {tag}: {problem}")
            tag_created = True

        release, _ = bound.release_by_tag(tag)
        release_created = False
        if release is None:
            created, problem = bound.create_release(
                tag,
                target=target,
                title=tag,
                generate_notes=cfg.github_release.generate_notes,
            )
            if created is None:
                raise RuntimeError(f"tag {tag} exists but release creation failed: {problem}")
            release_created = True
        return ReleaseResult(tag, target, tag_created, release_created)
