# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import subprocess

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.github_state import GithubState
from vibey.infrastructure.gh.services.interfaces.promotion_interface import PromotionInterface
from vibey.infrastructure.gh.services.interfaces.promotion_pull_request_interface import (
    PromotionPullRequestInterface,
)


class PromotionPullRequest(PromotionPullRequestInterface):
    """Implements `PromotionPullRequestInterface` with `gh`, against the repository at
    `cfg.root` — the same directory every other `gh` call in this module resolves from."""

    def __init__(self, cfg: GhConfig) -> None:
        self._cfg = cfg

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
        # Its own call, never a wider `pr list`: the list answers "is there one", and
        # folding the words into it would make every caller of that question pay for them.
        run = self._gh("pr", "view", str(number), "--json", "title,body")
        if run.returncode:
            raise RuntimeError(self._detail(run, "gh pr view"))
        try:
            data = json.loads(run.stdout or "null")
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            return str(data.get("title") or ""), str(data.get("body") or "")
        raise RuntimeError(f"gh pr view {number} did not return a title and body")

    def write(self, number: int, title: str, body: str) -> None:
        from vibey.infrastructure.gh.services.promote import Promote

        edit = self._gh("pr", "edit", str(number), "--title", title, "--body", body)
        if edit.returncode == 0:
            return
        detail = self._detail(edit, "gh pr edit")
        if not Promote._PROJECTS_CLASSIC.search(detail):
            raise RuntimeError(detail)
        # `{owner}` and `{repo}` are gh's own placeholders, filled from the repository at
        # `cfg.root` exactly as `gh pr edit` would have resolved it. `-f` sends the text
        # as a raw string, so a body that happens to start with `@` is not read as a file.
        patch = self._gh(
            "api",
            f"repos/{{owner}}/{{repo}}/pulls/{number}",
            "--method",
            "PATCH",
            "-f",
            f"title={title}",
            "-f",
            f"body={body}",
        )
        if patch.returncode:
            raise RuntimeError(
                f"{detail}; the REST fallback failed too — {self._detail(patch, 'gh api')}"
            )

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

    def _gh(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["gh", *args], cwd=self._cfg.root, capture_output=True, text=True, check=False
        )

    @staticmethod
    def _detail(run: subprocess.CompletedProcess[str], what: str) -> str:
        # gh names the actual refusal on stderr; hiding it turns a token-scope problem
        # into guessing, which is the lesson the version-bump push above already records.
        text = " ".join(((run.stderr or run.stdout) or "").split())[:300]
        return text or f"{what} exited {run.returncode}"

    @staticmethod
    def _same(current: tuple[str, str], wanted: tuple[str, str]) -> bool:
        # The forge may hand a body back with CRLF line ends or without its final newline;
        # neither is a difference worth an edit.
        def norm(text: str) -> str:
            return text.replace("\r\n", "\n").strip()

        return all(norm(a) == norm(b) for a, b in zip(current, wanted, strict=True))
