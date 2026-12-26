# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.github_state import GithubState
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.promotion_interface import PromotionInterface
from vibey.infrastructure.gh.services.interfaces.promotion_pull_request_interface import (
    PromotionPullRequestInterface,
)


class PromotionPullRequest(PromotionPullRequestInterface):
    """Implements `PromotionPullRequestInterface` through the forge adapter for the
    repository at `cfg.root`."""

    def __init__(self, cfg: GhConfig, forge: ForgeAdapterInterface | None = None) -> None:
        self._cfg = cfg
        self._forge = forge

    def title(self, version: str) -> str:
        return f"chore(release): {version}"

    def body(self, result: PromotionInterface) -> str:
        from vibey.infrastructure.gh.services.promote import Promote

        release = self._cfg.release_branch
        # The version the pull request was first opened at is carried forward, not
        # overwritten: it is how long the promotion has been open, and a record holding
        # only the current version would forget it the run after it was first said.
        opened = result.previous or result.version
        # "Written", not "opened": a promotion a human opened is rewritten all the same.
        intro = (
            "Written by `vibey-gh promote`, and rewritten from the current derivation every "
            "time it runs while this pull request is open."
        )
        differ = f"{result.changed_files} file(s) differ from `{release}`."
        paragraphs = [intro, f"{differ} {self._publishes(result)}"]
        if opened != result.version:
            derivation = f" (version derivation: {result.reason})" if result.reason else ""
            paragraphs.append(f"Opened as `{opened}`; now `{result.version}`{derivation}.")
        paragraphs.append(
            f"Merged with `--{Promote.DEFAULT_METHOD}`, which is the only method consistent with a "
            "linear-history rule."
        )
        return GithubState.render_body(
            Promote.PROMOTION_MARKER,
            {"opened": opened, "version": result.version},
            f"Promote `{self._cfg.integration_branch}` to `{release}`",
            "\n\n".join(paragraphs),
        )

    def _publishes(self, result: PromotionInterface) -> str:
        release = self._cfg.release_branch
        if result.released is None:
            # Unreadable is not the same as unbumped: say what is known, and no more.
            return (
                f"The package version is `{result.version}`; the version on `{release}` "
                "could not be read, so whether merging publishes it depends on whether "
                "the index already holds it."
            )
        if result.version == result.released:
            return (
                f"The package version is `{result.version}`, the same as `{release}`'s, "
                "and an upload skips a version the index already holds — so merging this "
                "promotion publishes nothing."
            )
        return f"Merging publishes `{result.version}` (`{release}` is at `{result.released}`)."

    def recorded_version(self, title: str, body: str) -> str | None:
        from vibey.infrastructure.gh.services.promote import Promote

        pattern = GithubState.marker_pattern(Promote.PROMOTION_MARKER)
        payload = GithubState.parse_payload([body], pattern) or {}
        for key in ("opened", "version"):
            value = payload.get(key)
            if isinstance(value, str) and Promote._VERSION.fullmatch(value):
                return value
        match = Promote._TITLE_VERSION.match(title.strip())
        return match.group(1) if match else None

    def read(self, number: int) -> tuple[str, str]:
        # Its own call, never a wider listing: the listing answers "is there one", and
        # folding the words into it would make every caller of that question pay for them.
        text, problem = self._adapter().change_request_text(number)
        if text is None:
            raise RuntimeError(problem)
        return text

    def write(self, number: int, title: str, body: str) -> None:
        ok, problem = self._adapter().update_change_request(number, title=title, body=body)
        if not ok:
            raise RuntimeError(problem)

    def refresh(self, number: int, result: PromotionInterface) -> None:
        current: tuple[str, str] | None
        try:
            current = self.read(number)
        except RuntimeError as exc:
            # Refreshed anyway: a stale title is the defect, and not knowing what the pull
            # request says now is no reason to leave it saying it.
            current = None
            result.say(
                f"could not read #{number}'s title and body, so the version it was opened "
                f"at is unknown — {exc}"
            )
        if current is not None:
            result.previous = self.recorded_version(*current)
        title, body = self.title(result.version), self.body(result)
        if current is not None and self._same(current, (title, body)):
            result.say(f"reusing #{number}; its title and body are already current")
            return
        try:
            self.write(number, title, body)
        except RuntimeError as exc:
            # A note, not a crash: the pull request is still the promotion, and the merge
            # gate still judges its exact head. Its words are what could not be fixed.
            result.say(f"reusing #{number}; could not refresh its title/body — {exc}")
            return
        moved = ""
        if result.previous is not None and result.previous != result.version:
            moved = f" (opened as {result.previous}, now {result.version})"
        result.say(f"reusing #{number}; refreshed its title and body{moved}")

    def _adapter(self) -> ForgeAdapterInterface:
        return ForgeSelector().resolve(self._forge, self._cfg)

    @staticmethod
    def _same(current: tuple[str, str], wanted: tuple[str, str]) -> bool:
        # The forge may hand a body back with CRLF line ends or without its final newline;
        # neither is a difference worth an edit.
        def norm(text: str) -> str:
            return text.replace("\r\n", "\n").strip()

        return all(norm(a) == norm(b) for a, b in zip(current, wanted, strict=True))
