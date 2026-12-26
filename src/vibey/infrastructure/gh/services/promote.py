# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import subprocess
from datetime import UTC, datetime

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.changelog import Changelog
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.promote_interface import PromoteInterface
from vibey.infrastructure.gh.services.promotion import Promotion
from vibey.infrastructure.gh.services.versioning import Versioning


class Promote(PromoteInterface):
    """Promote the integration branch to the release branch.

    This is the half of the flow that was missing. The merge train fills the integration
    branch; something has to move it to the release branch, and doing that by hand is how a
    release ends up on the wrong branch — or how an unbumped version publishes nothing.

    Four things it gets right that a hand-written workflow usually does not:

    **It compares by CONTENT, not by commit count.** The release branch is rebase-merged, so
    its commits are rewritten copies with different SHAs; the integration branch will always
    look "ahead" by some number of commits even when the two trees are identical. A diff
    between them is the only honest test of whether there is anything to release.

    **It derives the version before opening anything.** A PyPI upload with `skip-existing`
    turns an unbumped promotion into a green run that publishes nothing, silently. `none` is a
    legitimate answer — docs and CI changes reach no installed user — and the promotion still
    proceeds; it just does not publish.

    **It waits for the checks.** A pull request opened seconds ago has no results yet, and
    merging blind is how a red build reaches the release branch.

    **It keeps the pull request's words current.** A promotion that stays open across runs is
    reused, and its title and body are rewritten from the current derivation every time — a
    reviewer approving a release reads the version it will publish, not the one it was opened
    at (#235). The version it was opened at is kept, and said, when the two differ.
    """

    DEFAULT_METHOD = "rebase"

    CHECK_TIMEOUT_SECONDS = 1800

    PROMOTION_MARKER = "vibey-gh-promotion"

    _TITLE_VERSION = re.compile(r"^chore\(release\): (\S+)$")

    _VERSION = re.compile(r"\S+")

    @staticmethod
    def _git(cfg: GhConfig, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args], cwd=cfg.root, capture_output=True, text=True, check=False
        )

    @staticmethod
    def open_pull_request(
        cfg: GhConfig, *, forge: ForgeAdapterInterface | None = None
    ) -> int | None:
        """The open promotion pull request, if there already is one.

        Module-level for `promote`, which sequences it with the three below (ADR-0016). A
        failed listing reads as none open; the create that follows reports its own failure.
        """
        number, _ = (
            ForgeSelector()
            .resolve(forge, cfg)
            .open_change_request_between(base=cfg.release_branch, head=cfg.integration_branch)
        )
        return number

    @staticmethod
    def create_pull_request(
        cfg: GhConfig, body: str, *, forge: ForgeAdapterInterface | None = None
    ) -> int | None:
        """Open the promotion pull request, titled by the one spelling an edit also uses.

        Module-level beside `open_pull_request`, `checks_pass` and `merge` (ADR-0016's method
        of last resort, and the reason): the four are the forge verbs `promote` sequences, and
        moving one of them alone into `PromotionPullRequest` would split a set that converges
        together. The title is not spelled here; it is asked of the class that also edits it.
        """
        from vibey.infrastructure.gh.services.promotion_pull_request import PromotionPullRequest

        forge = ForgeSelector().resolve(forge, cfg)
        number, _ = forge.create_change_request(
            base=cfg.release_branch,
            head=cfg.integration_branch,
            title=PromotionPullRequest(cfg, forge).title(Versioning.read_version(cfg)),
            body=body,
        )
        return number

    @staticmethod
    def checks_pass(
        cfg: GhConfig, number: int, *, forge: ForgeAdapterInterface | None = None
    ) -> tuple[bool, str]:
        """Block until the checks settle: (all passed, the forge's reason when not).

        Module-level beside `promote`, its one caller (ADR-0016).
        """
        return (
            ForgeSelector()
            .resolve(forge, cfg)
            .wait_for_checks(
                number, interval_seconds=30, timeout_seconds=Promote.CHECK_TIMEOUT_SECONDS
            )
        )

    @staticmethod
    def merge(
        cfg: GhConfig,
        number: int,
        method: str = DEFAULT_METHOD,
        admin_fallback: bool = False,
        *,
        forge: ForgeAdapterInterface | None = None,
    ) -> tuple[bool, bool, str]:
        """(merged, bypassed, error). A plain merge, and by default nothing else: a ruleset's
        approving-review requirement refuses it, and that refusal is the gate working. Only
        with `admin_fallback` -- `vibey-gh promote --wait --admin-fallback`, a person's choice
        for one run and never a configuration default (vibey ADR-0053, sub-doctrine 12.d) --
        is it retried bypassing the rules. `error` is the forge's own reason, "" on success.

        Module-level beside `promote`, its one caller: callers and tests substitute it by name.
        """
        forge = ForgeSelector().resolve(forge, cfg)
        ok, detail = forge.merge_change_request(number, method=method)
        if ok:
            return True, False, ""
        if admin_fallback:
            ok, second = forge.merge_change_request(number, method=method, bypass_rules=True)
            if ok:
                return True, True, ""
            detail = second or detail
        reason = " ".join((detail or "the forge refused the merge").split())[:300]
        return False, admin_fallback, reason

    @staticmethod
    def promote(
        cfg: GhConfig | None = None,
        *,
        dry_run: bool = False,
        method: str = DEFAULT_METHOD,
        wait: bool = False,
        admin_fallback: bool = False,
        forge: ForgeAdapterInterface | None = None,
    ) -> Promotion:
        """Promote the integration branch, opening a pull request or refreshing the open one.

        Module-level under ADR-0016 because it is this module's published entry point: `cli`
        dispatches to it by name and callers substitute it by name.
        """
        from vibey.infrastructure.gh.services.promotion_pull_request import PromotionPullRequest

        cfg = cfg or InfrastructureGhConfig.load_config()
        result = Promotion()
        integration, release = cfg.integration_branch, cfg.release_branch

        Promote._git(cfg, "fetch", "--quiet", "origin", integration, release)
        if (
            Promote._git(
                cfg, "diff", "--quiet", f"origin/{release}", f"origin/{integration}"
            ).returncode
            == 0
        ):
            result.say(f"{integration} and {release} have identical trees; nothing to promote")
            return result

        changed = Promote._git(
            cfg, "diff", "--name-only", f"origin/{release}", f"origin/{integration}"
        )
        result.changed_files = len([line for line in changed.stdout.splitlines() if line])
        # What the release branch already carries — the version an upload would find on the
        # index. The pull request's body says whether merging publishes from THIS comparison,
        # not from a caveat printed on every promotion whatever it proposes.
        result.released = Versioning.read_version_at(cfg, f"origin/{release}")

        # Derive the version on the integration branch, where the release will be cut from.
        Promote._git(cfg, "checkout", "--quiet", "-B", integration, f"origin/{integration}")
        new, why = Versioning.decide(cfg, f"origin/{release}")
        result.bumped, result.reason = new, why
        result.say(f"version: {why}")
        # Nothing derived is ever above `[version] max_major`, but a version written by hand
        # can be, and merging the promotion would publish it. Refused like an unpushed bump:
        # loudly, before a pull request exists that could carry it to the release branch.
        if new is None and Versioning.exceeds_cap(Versioning.read_version(cfg), cfg.max_major):
            raise RuntimeError(f"refusing to promote: {why}")

        if new and not dry_run:
            written = Versioning.apply_version(cfg, new)
            # The changelog is part of the release commit: its fragments are folded in and
            # deleted, and each versioned changelog's unreleased section becomes the version's
            # own (`[changelog]`). `-A` so a deleted fragment is staged as deleted.
            written.extend(Changelog().release(cfg, new, datetime.now(UTC).date()))
            Promote._git(cfg, "add", "-A", "--", *written)
            Promote._git(
                cfg,
                "commit",
                "--quiet",
                "-m",
                # A Conventional Commit, because this subject does not stay on the release
                # branch: any topic branch that later merges the integration branch in pulls it
                # into its own commit range, where the provenance gate reads it like any other
                # commit and rejects it. `Release 1.23.0` blocked a pull request that way, and
                # the repair could not fix it by editing files because the problem was history.
                f"chore(release): {new}",
                "-m",
                "Version derived from what changed since the last release, so the "
                "promotion actually publishes.",
                "-m",
                cfg.trailer,
            )
            push = Promote._git(cfg, "push", "--quiet", "origin", integration)
            if push.returncode != 0:
                # Not a warning. An unpushed bump means the promotion publishes nothing. The
                # stderr goes into the message because git names the actual refusal — hiding
                # it once turned a token-scope problem into an afternoon of guessing.
                detail = " ".join(((push.stderr or push.stdout) or "").split())[:300]
                raise RuntimeError(
                    f"could not push the version bump to {integration}; promoting it would "
                    "publish nothing" + (f" — {detail}" if detail else "")
                )
            result.say(f"bumped to {new} and pushed to {integration}")
            Promote._git(cfg, "fetch", "--quiet", "origin", integration)
        elif new:
            result.say(f"dry run — would bump to {new}")
            Promote._git(cfg, "checkout", "--quiet", "--", *cfg.version_files)

        result.version = Versioning.read_version(cfg)

        if dry_run:
            result.say("dry run — stopping before opening the pull request")
            return result

        # Resolved after the dry-run return: a dry run asks the forge nothing.
        forge = ForgeSelector().resolve(forge, cfg)
        pull_request = PromotionPullRequest(cfg, forge)
        number = Promote.open_pull_request(cfg, forge=forge)
        if number is None:
            number = Promote.create_pull_request(cfg, pull_request.body(result), forge=forge)
            if number is None:
                raise RuntimeError("could not open the promotion pull request")
            result.say(f"opened #{number}")
        else:
            # Reused, so its words were written by an earlier run about an earlier state.
            pull_request.refresh(number, result)
        result.pull_request = number

        if not wait:
            result.say(f"#{number} will be merged by the event-driven PR automation gate")
            return result

        passed, problem = Promote.checks_pass(cfg, number, forge=forge)
        if not passed:
            why = f" — {problem}" if problem else ""
            result.say(f"checks did not pass on #{number}; leaving it open{why}")
            return result

        merged, bypassed, error = Promote.merge(cfg, number, method, admin_fallback, forge=forge)
        result.merged, result.bypassed = merged, bypassed
        if merged:
            result.say(
                f"#{number} {method}-merged into {release}"
                + (" (review requirement bypassed)" if bypassed else "")
            )
        else:
            # Open and green, waiting on a person: the refusal is the gate, not a fault.
            result.say(f"#{number} needs a human merge: {error}")
        return result
