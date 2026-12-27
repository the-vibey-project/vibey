# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import argparse
import dataclasses
import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.announce_records import AnnounceRecords
from vibey.infrastructure.gh.models.announcement import Announcement
from vibey.infrastructure.gh.models.change_set import ChangeSet
from vibey.infrastructure.gh.models.commit_range import CommitRange
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.release_notes import ReleaseNotes
from vibey.infrastructure.gh.models.surface import Surface
from vibey.infrastructure.gh.services.announce import Announce
from vibey.infrastructure.gh.services.announce_request import AnnounceRequest
from vibey.infrastructure.gh.services.changelog_composer import ChangelogComposer
from vibey.infrastructure.gh.services.discord_webhook import DiscordWebhook
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.announcer_interface import AnnouncerInterface
from vibey.infrastructure.gh.services.interfaces.changelog_composer_interface import (
    ChangelogComposerInterface,
)
from vibey.infrastructure.gh.services.interfaces.release_history_interface import (
    ReleaseHistoryInterface,
)
from vibey.infrastructure.gh.services.interfaces.webhook_poster_interface import (
    WebhookPosterInterface,
)
from vibey.infrastructure.gh.services.release_history import ReleaseHistory
from vibey.infrastructure.gh.services.versioning import Versioning


class Announcer(AnnouncerInterface):
    """Implements `AnnouncerInterface`. Every collaborator is a seam; the defaults are real."""

    def __init__(
        self,
        cfg: GhConfig,
        history: ReleaseHistoryInterface,
        *,
        composer: ChangelogComposerInterface | None = None,
        poster: WebhookPosterInterface | None = None,
        out: Callable[[str], None] = print,
    ) -> None:
        self._cfg = cfg
        self._history = history
        self._composer = composer
        self._poster = poster or DiscordWebhook()
        self._out = out

    def _composer_for(self, request: AnnounceRequest) -> ChangelogComposerInterface:
        return self._composer or ChangelogComposer(
            self._cfg.announce, request.repository, request.server_url
        )

    @staticmethod
    def surfaces(request: AnnounceRequest) -> tuple[Surface, ...]:
        """The channel site, then every surface this deploy actually produced."""
        owner, name = request.repository.split("/", 1)
        root = f"https://{owner}.github.io/{name}/{request.channel}/"
        found = [Surface("site", root)]
        for path, label in Announce._SURFACES:
            if (request.site_dir / path).is_file():
                found.append(Surface(label, root + path.removesuffix("index.html")))
        return tuple(found)

    def compose(self, request: AnnounceRequest) -> Announcement:
        composer = self._composer_for(request)
        surfaces = self.surfaces(request)
        repo = f"**{composer.escape(request.repository)}**"
        link = f"{request.server_url.rstrip('/')}/{request.repository}"
        if request.branch == self._cfg.release_branch:
            return self._release(request, composer, repo, link, surfaces)
        lead = f"{repo} published `{request.channel}` from `{request.sha[:12]}`"
        position = self._history.previous_position(request.branch, request.sha)
        why, structural = position.reason, position.structural
        base = position.sha
        if base is not None and base.startswith(request.sha):
            announcement = composer.render(
                f"{lead} · already announced", ChangeSet(), surfaces=surfaces
            )
            return dataclasses.replace(announcement, duplicate=True)
        if base is not None:
            found, problem = self._history.compare(base, request.sha)
            if found is not None and found.status in ("ahead", "identical"):
                return composer.render(
                    f"{lead} · changes since `{base[:12]}`:",
                    composer.from_commits(found.commits, found.total - len(found.commits)),
                    more_url=found.html_url,
                    more_label=f"compare {base[:7]}…{request.sha[:7]}",
                    surfaces=surfaces,
                )
            # A compare that answered "diverged" or "behind" is structural (history was
            # rewritten under the last position); one that did not answer is not.
            structural = found is not None
            why = problem or (
                f"the last announced commit {base[:12]} is not behind this one "
                f"({found.status if found is not None else ''}; history was rewritten)"
            )
        return self._one_commit(request, composer, lead, link, surfaces, why, structural)

    def _one_commit(
        self,
        request: AnnounceRequest,
        composer: ChangelogComposerInterface,
        lead: str,
        link: str,
        surfaces: Sequence[Surface],
        why: str,
        structural: bool,
    ) -> Announcement:
        """The fallback when the range is not known: this commit, and what that means.

        Structural: re-anchored here, recorded, and said. Otherwise: said to be unknown, and
        NOT recorded, so the next announcement reads the same span again (10.g).
        """
        reason = composer.escape(why[:160])
        if structural:
            header = f"{lead} · re-anchored here ({reason}) — this commit only:"
        else:
            header = (
                f"{lead} · changes since: unknown ({reason}) — this commit only; "
                "the next announcement covers the span again:"
            )
        record, _problem = self._history.commit(request.sha)
        changes = composer.from_commits([record]) if record is not None else ChangeSet(unread=1)
        announcement = composer.render(
            header,
            changes,
            more_url=f"{link}/commit/{request.sha}",
            more_label="this commit",
            surfaces=surfaces,
        )
        return dataclasses.replace(
            announcement,
            position=AnnounceRecords.REANCHORED if structural else AnnounceRecords.UNKNOWN,
        )

    def _release(
        self,
        request: AnnounceRequest,
        composer: ChangelogComposerInterface,
        repo: str,
        link: str,
        surfaces: Sequence[Surface],
    ) -> Announcement:
        """A release announces its own notes, and the tag range when one resolves."""
        cfg = self._cfg
        version = request.version
        if not version:
            try:
                version = Versioning.read_version(cfg)
            except (RuntimeError, OSError, ValueError):
                version = ""
        notes: ReleaseNotes | None = None
        changelog = cfg.root / cfg.announce.changelog_path
        if version and changelog.is_file():
            notes = composer.from_changelog(changelog.read_text(encoding="utf-8"), version)
        found: CommitRange | None = None
        why = f"no earlier version in {cfg.announce.changelog_path}"
        tag = ""
        if notes is not None and notes.previous_version:
            tag = f"{cfg.github_release.tag_prefix}{notes.previous_version}"
            found, why = self._history.compare(tag, request.sha)
            if found is not None and found.status not in ("ahead", "identical"):
                why, found = f"{tag} is not behind this commit ({found.status})", None
        titled = f"**{composer.escape(version)}**" if version else "a release"
        lead = f"{repo} released {titled} on `{request.channel}` from `{request.sha[:12]}`"
        compare = f"compare {tag}…{request.sha[:7]}"
        if notes is not None:
            if found is not None:
                since = f"{Announce._plural(found.total, 'commit')} since `{tag}`"
                more_url, more_label = found.html_url, compare
            else:
                since = f"tag range unavailable ({composer.escape(why[:160])})"
                more_url = f"{link}/blob/{request.sha}/{cfg.announce.changelog_path}"
                more_label = "full changelog"
            return composer.render(
                f"{lead} · release notes, {since}:",
                notes.changes,
                more_url=more_url,
                more_label=more_label,
                surfaces=surfaces,
            )
        # A release is not ranged by the Actions history, so this is the one case that is
        # neither: the release has no notes to announce, which reading again will not change.
        missing = f"no {cfg.announce.changelog_path} section for {version or 'this version'}"
        return self._one_commit(request, composer, lead, link, surfaces, missing, True)

    def payload(self, announcement: Announcement) -> dict[str, Any]:
        """The webhook body: the message, and the switches that keep it inert."""
        body: dict[str, Any] = {
            "username": self._cfg.announce.username,
            "content": announcement.content,
            "allowed_mentions": {"parse": []},
        }
        if self._cfg.announce.suppress_embeds:
            body["flags"] = Announce._SUPPRESS_EMBEDS
        return body

    def run(
        self,
        request: AnnounceRequest,
        webhook_url: str,
        *,
        dry_run: bool = False,
        github_output: str = "",
    ) -> int:
        settings = self._cfg.announce
        posted = False
        position = AnnounceRecords.UNKNOWN
        if not settings.enabled:
            self._out("announce: [announce] enabled = false; nothing posted")
        elif not webhook_url and not dry_run:
            self._out(f"announce: no {settings.webhook_secret} secret is set; nothing posted")
        else:
            announcement = self.compose(request)
            position = announcement.position
            if dry_run:
                self._out(announcement.content)
            elif announcement.duplicate:
                # De-duplicated by identity: this commit's announcement was already accepted
                # for this branch (a re-run, or a replayed deploy), so it is not posted twice.
                self._out(
                    f"announce: {request.sha[:12]} was already announced for {request.branch}; "
                    "nothing posted"
                )
            else:
                posted, detail = self._poster.post(webhook_url, self.payload(announcement))
                if posted:
                    self._out(
                        f"announce: posted {Announce._plural(announcement.listed, 'change')} and "
                        f"{Announce._plural(announcement.surfaces, 'surface link')} to Discord "
                        f"({detail}); position {position}"
                    )
                else:
                    self._out(
                        "::warning::announce: the Discord webhook post failed and the deploy "
                        f"stands: {DiscordWebhook.redact(detail, webhook_url)}"
                    )
        if github_output:
            with open(github_output, "a", encoding="utf-8") as handle:
                handle.write(f"posted={'true' if posted else 'false'}\nposition={position}\n")
        return 0

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        """Add the command's arguments to `parser`."""
        parser.add_argument("--channel", required=True, help="the published channel, e.g. develop")
        parser.add_argument("--branch", required=True, help="the branch that released it")
        parser.add_argument("--sha", required=True, help="the release commit it was built from")
        parser.add_argument(
            "--site-dir", default="channel-site", help="the built site, to find its surfaces"
        )
        parser.add_argument(
            "--version", default="", help="the released version (default: the version files)"
        )
        parser.add_argument(
            "--repository",
            default=os.environ.get("GITHUB_REPOSITORY", ""),
            help="owner/name (default: $GITHUB_REPOSITORY)",
        )
        parser.add_argument(
            "--server-url",
            default=os.environ.get("GITHUB_SERVER_URL", "https://github.com"),
            help="the forge's web root (default: $GITHUB_SERVER_URL)",
        )
        parser.add_argument(
            "--run-id",
            default=os.environ.get("GITHUB_RUN_ID", ""),
            help="this workflow run (default: $GITHUB_RUN_ID)",
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="print the message and post nothing"
        )
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        """Run parsed arguments with the production collaborators; the exit status."""
        cfg = InfrastructureGhConfig.load_config()
        request = AnnounceRequest(
            channel=args.channel,
            branch=args.branch,
            sha=args.sha,
            repository=args.repository,
            server_url=args.server_url,
            site_dir=Path(args.site_dir),
            version=args.version,
        )
        history = ReleaseHistory(
            request.repository,
            args.run_id,
            pages=cfg.announce.max_history_pages,
            candidates=cfg.announce.max_history_candidates,
        )
        return cls(cfg, history).run(
            request,
            os.environ.get(Announce.WEBHOOK_ENV, ""),
            dry_run=args.dry_run,
            github_output=os.environ.get("GITHUB_OUTPUT", ""),
        )
