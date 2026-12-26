# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The merge train: review every open pull request into the integration branch and merge
the ones that are ready.

"Ready" is mechanical, and deliberately not a judgement of the code — code review is a
human's job, and a branch ruleset's. This decides only whether a change may merge
UNATTENDED: not a draft, no conflicts, checks green, nobody has asked for changes.

Who may merge unattended is the other half. A pull request from the owner or one of their
own bots (`[merge_train] trusted_authors`) merges on a green build. From anyone else it
never merges unattended, whatever is green and whoever approved it: it is held and reported
"needs a human merge" (ADR-0053, sub-doctrine 12.j). "CI passed" is not a review, a model's
review verdict is not a person's, and an approval may itself be a delegated robot's
(ADR-0049) -- an outside change must not reach the integration branch on a robot's say-so.

Nor does the train route around a gate it was refused by. A merge GitHub refuses is reported
"needs a human merge" with GitHub's own reason; retrying it with `gh pr merge --admin` is a
per-run decision a person makes with `--admin-fallback`, and no configuration key can make
it the default (sub-doctrine 12.d).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import GhTransportInterface
from vibey.infrastructure.gh.services.interfaces.verdict_interface import VerdictInterface
from vibey.infrastructure.gh.services.pr_automation import PrAutomation
from vibey.infrastructure.gh.services.protected_paths_guard import ProtectedPathsGuard
from vibey.infrastructure.gh.services.reconcile import Reconcile
from vibey.infrastructure.gh.services.versioning import Versioning

type PullRequest = dict[
    str, Any
]  # Any: gh JSON, as `GhTransportInterface.json` says; `judge` checks each field


@dataclass
class Verdict(VerdictInterface):
    NEEDS_REVIEW_LABEL = "needs-human-review"

    # Every `gh` call below takes `gh`, and this is what it defaults to (#480).
    _TRANSPORT = GhTransport()

    _PROTECTED_PATHS = ProtectedPathsGuard()

    _NOTIFIED_MARKER = "awaiting your review"

    GATES = ("PR evaluate / gate", "PR review / gate")

    number: int
    title: str
    author: str
    reason: str | None  # None means ready to merge
    # True when the pull request carries code from outside the trusted set -- an author
    # not in `[merge_train] trusted_authors`, or a trusted author's pull request labelled
    # `vibey-gh:external-repair` -- so the train will never merge it unattended and a
    # person has to (ADR-0053). Set whatever state its gates are in and whether or not it
    # is approved; `reason` says which of the two causes holds it. Only such a verdict is
    # labelled and announced: a draft or a failing build is the contributor's to fix and
    # needs no notification, while this one waits on somebody who does not know yet.
    held_for_review: bool = False
    # True when the obstacle is only that the head is conflicting or behind -- a state
    # the train can clear for itself by merging the integration branch forward, rather
    # than one that needs a person. Carried as a flag instead of re-read from `reason`,
    # because a caller matching on that sentence would break the moment it is reworded.
    restackable: bool = False

    @property
    def ready(self) -> bool:
        return self.reason is None

    @staticmethod
    def hold_for_review(
        verdict: Verdict,
        cfg: GhConfig,
        label: str = NEEDS_REVIEW_LABEL,
        *,
        gh: GhTransportInterface = _TRANSPORT,
    ) -> None:
        """Label a held pull request and mention the owner, once.

        Once is the important part. Repeating the mention every week would train the owner to
        ignore it, which is the opposite of the point, so an existing notification is detected
        before another is posted.
        """
        number = str(verdict.number)
        if label:
            ok, _ = gh.probe(
                ["pr", "edit", number, "--add-label", label], strip=False, with_stderr=True
            )
            if not ok:
                # The usual reason is that the label does not exist yet in this repository.
                gh.probe(
                    [
                        "label",
                        "create",
                        label,
                        "--color",
                        "D93F0B",
                        "--description",
                        "Outside contribution awaiting the code owner",
                    ],
                    strip=False,
                    with_stderr=True,
                )
                gh.probe(
                    ["pr", "edit", number, "--add-label", label], strip=False, with_stderr=True
                )

        owner = cfg.owner
        if not owner:
            return
        ok, existing = gh.probe(
            ["pr", "view", number, "--json", "comments", "-q", ".comments[].body"],
            strip=False,
            with_stderr=True,
        )
        if ok and Verdict._NOTIFIED_MARKER in existing:
            return
        gh.probe(
            [
                "pr",
                "comment",
                number,
                "--body",
                # Built from the verdict's own reason, so the owner is told the actual cause: an
                # untrusted author and a trusted author's external-repair label are different
                # things, and naming the wrong one sends the owner looking in the wrong place.
                f"@{owner} this pull request from @{verdict.author} is **{Verdict._NOTIFIED_MARKER}** "
                f"rather than merging automatically — {verdict.reason}. The train never merges "
                f"it unattended, whatever its gates say and approved or not: review it and merge "
                f"it yourself.",
            ],
            strip=False,
            with_stderr=True,
        )

    @staticmethod
    def judge(
        pr: PullRequest, cfg: GhConfig, *, versioning: type[Versioning] | None = None
    ) -> Verdict:
        author = (pr.get("author") or {}).get("login", "")
        # Deduplicated the same way the gate deduplicates, and for the same reason: a rollup
        # carries every check run for the head, so a superseded run's CANCELLED jobs sit beside
        # the successful jobs that replaced them. Judging both would skip a pull request over
        # evidence the gate has already discarded.
        rollup = PrAutomation.newest_per_name(pr.get("statusCheckRollup") or [])
        # The same exclusion set the gate uses, not just `gate`. A superseded PR-automation run
        # leaves CANCELLED check runs behind for every job it did not finish — `Resolve merge
        # conflicts`, `Mirror fork for safe repair`, `Repair failed scans or review findings`,
        # and the rest. Excluding only `gate` meant this counted its own leftovers as failures
        # and skipped a pull request the gate had already certified: "skipped — 7 check(s)
        # failing" beside a green `PR evaluate / gate` + `PR review / gate`, with nothing actually wrong.
        ignored = set(cfg.pr_automation.ignored_checks) | PrAutomation.own_checks()
        policy_rollup = [check for check in rollup if check.get("name") not in ignored]
        review = pr.get("reviewDecision") or ""
        labels = {
            label.get("name", "") if isinstance(label, dict) else str(label)
            for label in pr.get("labels") or []
        }

        pending = [c for c in policy_rollup if c.get("status") not in (None, "COMPLETED")]
        failing = [
            c
            for c in policy_rollup
            if c.get("conclusion") not in (None, "SUCCESS", "NEUTRAL", "SKIPPED")
        ]

        reason = None
        held = False
        restackable = False
        if pr.get("isDraft"):
            reason = "draft"
        elif pr.get("mergeable") == "CONFLICTING":
            reason = f"conflicts with {cfg.integration_branch}"
            # Conflicting AS GITHUB COMPUTES IT, which is not the same question as whether
            # the merge conflicts. GitHub merges without this repository's `.gitattributes`,
            # so a path declared `merge=union` -- the changelog every branch appends to --
            # is called a conflict there and resolves here. Worth attempting before a person
            # is asked to: observed as nine open pull requests, each made unmergeable by the
            # one before it landing, every one of them clearing on a local merge.
            restackable = not pr.get("isCrossRepository", False)
        elif pr.get("mergeStateStatus") == "BEHIND":
            reason = "head branch is behind its target"
            restackable = not pr.get("isCrossRepository", False)
        elif labels & {PrAutomation.BLOCKED_LABEL, PrAutomation.EXHAUSTED_LABEL}:
            reason = "PR automation requires operator action"
        elif review == "CHANGES_REQUESTED":
            reason = "changes requested"
        elif pending:
            reason = f"{len(pending)} check(s) still running"
        elif failing:
            reason = f"{len(failing)} check(s) failing"
        else:
            trusted = {InfrastructureGhConfig.normalise_actor(a) for a in cfg.trusted_authors}
            if cfg.owner:
                trusted.add(InfrastructureGhConfig.normalise_actor(cfg.owner))
            automation_passed = all(
                any(
                    c.get("name") == gate
                    and c.get("status") == "COMPLETED"
                    and c.get("conclusion") == "SUCCESS"
                    for c in rollup
                )
                for gate in Verdict.GATES
            )
            stranger = Verdict._stranger(author, trusted, labels)
            if stranger:
                # ADR-0053: an unattended run admits no stranger. Not "unless PR automation is
                # on" -- that exemption left a model's review verdict as the only thing between
                # a stranger and the integration branch -- and not "unless approved", because
                # the approval may be a delegated robot's (ADR-0049). First, before the gates:
                # whose code it is does not depend on whether they have reported, and a hold
                # decided only once they pass leaves the owner unaware until then.
                reason = f"needs a human merge: {stranger}"
                held = True
            elif cfg.pr_automation.enabled and not automation_passed:
                reason = "PR automation gates have not passed"
            elif pr.get("baseRefName") == cfg.release_branch:
                # The merge-time re-derivation (#254): a promotion opened when everything
                # was bumped can gain bump-deriving merges before it merges, and the
                # release then publishes NOTHING (skip-existing) while looking green. The
                # merger re-asks the version question against the CURRENT head; owing a
                # bump means not ready, loudly, naming the exact release commit owed.
                head = str(pr.get("headRefOid") or "HEAD")
                versions = versioning or Versioning
                owed, why = versions.owed_at(cfg, f"origin/{cfg.release_branch}", head)
                if owed:
                    reason = (
                        f"promotion owes `chore(release): {owed}` before it may merge —"
                        f" {why}; merging unbumped publishes nothing (see #254)"
                    )
                elif cfg.max_major is not None and versions.exceeds_cap(
                    versions.read_version_at(cfg, head) or "", cfg.max_major
                ):
                    # Nothing derived is ever above the ceiling, so a head that is was written
                    # by hand -- and merging it would publish a major the project has not
                    # declared. Held with the deriver's own words, which name the cap.
                    reason = f"promotion would publish a version above the cap — {why}"

        # Last, so it is the reason given only when nothing else stands in the way: a pull
        # request touching a protected path is otherwise ready, and must still not merge
        # unattended -- a run given `--admin-fallback` would bypass the code-owner review the
        # ruleset asks for. A promotion is exempt: everything it carries already merged
        # into the integration branch, where this same check held it for a human.
        promotion = (
            pr.get("baseRefName") == cfg.release_branch
            and pr.get("headRefName") == cfg.integration_branch
        )
        if reason is None and not promotion:
            reason = Verdict._PROTECTED_PATHS.refusal(pr, cfg.protected_paths)

        return Verdict(
            pr["number"],
            pr.get("title", ""),
            author,
            reason,
            held_for_review=held,
            restackable=restackable,
        )

    @staticmethod
    def _stranger(author: str, trusted: set[str], labels: set[str]) -> str:
        """Why this pull request's code is a stranger's, or "" when it is not.

        A module-level function beside `judge`, the function it serves: this module is the
        merge train's functions and has not yet converged on classes (vibey ADR-0016, tenants
        converge module by module). `[unattended_approval] authors` is deliberately not
        consulted -- it answers whom a delegated approver may act for, not whose code the
        train may land unattended.
        """
        if InfrastructureGhConfig.normalise_actor(author) not in trusted:
            return f"author {author} is not in [merge_train] trusted_authors"
        if PrAutomation.EXTERNAL_REPAIR_LABEL in labels:
            return f"it carries the {PrAutomation.EXTERNAL_REPAIR_LABEL} label (outside code under a trusted account)"
        return ""

    _PR_FIELDS = (
        "number,title,state,isDraft,mergeable,mergeStateStatus,reviewDecision,"
        "statusCheckRollup,author,labels,headRefOid,headRefName,baseRefName,isCrossRepository,"
        # body: so the caller can see whether the squash commit will carry the Made-With
        # trailer, and supply one when it will not. A bot's pull request body never has it.
        "body,"
        # changedFiles: GitHub's own count, against which the protected-paths listing is
        # checked for truncation.
        "changedFiles"
    )

    @staticmethod
    def pull_request(
        number: int, cfg: GhConfig | None = None, *, gh: GhTransportInterface = _TRANSPORT
    ) -> PullRequest:
        pr: PullRequest = gh.json(["pr", "view", str(number), "--json", Verdict._PR_FIELDS])
        Verdict._include_exact_head_gate(pr, gh=gh)
        if cfg is not None and cfg.protected_paths:
            Verdict._include_changed_paths(pr, gh=gh)
        return pr

    @staticmethod
    def _include_changed_paths(pr: PullRequest, *, gh: GhTransportInterface = _TRANSPORT) -> None:
        """Every path the pull request changes, for `[merge_train] protected_paths`.

        Paginated REST, because `pr view --json files` is one GraphQL page of at most 100. Left
        absent when the listing fails or cannot be read, and `judge` then refuses the merge
        rather than assuming the files it never saw were clean.

        A module-level function, beside the `_include_exact_head_gate` it mirrors: this module
        is the merge train's functions and has not yet converged on classes (vibey ADR-0016,
        tenants converge module by module), and the decision itself lives in
        `ProtectedPathsGuard`, behind its interface.
        """
        run = gh.run(
            [
                "api",
                "--paginate",
                f"repos/{{owner}}/{{repo}}/pulls/{pr['number']}/files?per_page=100",
            ]
        )
        if run.returncode:
            return
        try:
            paths, listed = Verdict._PROTECTED_PATHS.parse_listing(run.stdout)
        except (TypeError, ValueError):
            return
        pr[ProtectedPathsGuard.CHANGED_PATHS_KEY] = list(paths)
        pr[ProtectedPathsGuard.LISTED_FILES_KEY] = listed

    @staticmethod
    def _include_exact_head_gate(pr: PullRequest, *, gh: GhTransportInterface = _TRANSPORT) -> None:
        """GitHub may omit a freshly API-created check from a PR rollup for a few seconds.

        The checks are already durable on the exact commit. Reading that authoritative endpoint
        closes the event-to-merge race without relaxing any gate: only completed successful
        checks with the exact required names are copied into the rollup.
        """
        rollup = pr.setdefault("statusCheckRollup", [])
        present = {item.get("name") for item in rollup}
        if all(gate in present for gate in Verdict.GATES):
            return
        sha = str(pr.get("headRefOid") or "")
        if not sha:
            return
        repository = gh.json(["repo", "view", "--json", "nameWithOwner"])["nameWithOwner"]
        response = gh.json(["api", f"repos/{repository}/commits/{sha}/check-runs"])
        for item in response.get("check_runs", []):
            name = item.get("name")
            if (
                name in Verdict.GATES
                and item.get("status") == "completed"
                and item.get("conclusion") == "success"
            ):
                rollup.append({"name": name, "status": "COMPLETED", "conclusion": "SUCCESS"})

    @staticmethod
    def open_pull_requests(
        cfg: GhConfig, number: int | None = None, *, gh: GhTransportInterface = _TRANSPORT
    ) -> list[PullRequest]:
        if number is not None:
            return [Verdict.pull_request(number, cfg, gh=gh)]
        numbers = gh.json(
            [
                "pr",
                "list",
                "--base",
                cfg.integration_branch,
                "--state",
                "open",
                "--json",
                "number",
                "--jq",
                "sort_by(.number)",
            ]
        )
        out: list[PullRequest] = []
        for entry in numbers or []:
            out.append(Verdict.pull_request(int(entry["number"]), cfg, gh=gh))
        return out

    @staticmethod
    def method_for(pr: PullRequest, cfg: GhConfig, default: str = "squash") -> str:
        return "rebase" if pr.get("baseRefName") == cfg.release_branch else default

    @staticmethod
    def should_delete_head(pr: PullRequest, cfg: GhConfig) -> bool:
        """Delete merged topic branches, never permanent or contributor-fork branches."""
        return Reconcile.deletable(
            str(pr.get("headRefName") or ""), cfg, fork=bool(pr.get("isCrossRepository", False))
        )

    @staticmethod
    def delete_head_branch(pr: PullRequest, *, gh: GhTransportInterface = _TRANSPORT) -> bool:
        """Best-effort deletion after a successful merge; never called for permanent refs."""
        repository = gh.json(["repo", "view", "--json", "nameWithOwner"])["nameWithOwner"]
        head = str(pr["headRefName"])
        ok, _ = gh.probe(
            ["api", f"repos/{repository}/git/refs/heads/{head}", "--method", "DELETE"],
            strip=False,
            with_stderr=True,
        )
        return ok

    @staticmethod
    def merge(
        number: int,
        method: str = "squash",
        squash_body: str | None = None,
        admin_fallback: bool = False,
        *,
        gh: GhTransportInterface = _TRANSPORT,
    ) -> tuple[bool, bool, str]:
        """(merged, bypassed, error). A plain merge, and by default nothing else: it is refused
        while a ruleset's approving-review requirement is unmet, and that refusal is the gate
        working. Only with `admin_fallback` -- the `--admin-fallback` flag a person passes for
        one run, never a configuration default, because the train runs unattended in CI and in
        the storm tools (ADR-0053, sub-doctrine 12.d) -- is it retried with `--admin`, which
        succeeds only if the token really carries the admin role.

        `error` is the failing attempt's stderr, "" on success. It used to be discarded, and
        every failure surfaced as "the ruleset refused it" — which sent a real token-scope
        problem on a live repository into an hour of ruleset archaeology, because the one
        string that named the actual cause was captured and thrown away.

        `squash_body` replaces the squash commit body when given. The caller uses it to
        guarantee the Made-With trailer: a squash merge takes its body from the pull request,
        a bot's pull request body never carries the trailer, and the provenance check then
        rejects the very commit the train just created — observed as a promotion blocked by
        five trailer-less dependabot commits it could do nothing about.
        """
        # Never ask GitHub to delete the head branch. In particular, the promotion PR's head
        # is `develop`; deleting it after a develop -> main merge would destroy a permanent
        # branch even though the merge itself was correct.
        base = ["pr", "merge", str(number), f"--{method}"]
        if squash_body is not None and method == "squash":
            base += ["--body", squash_body]
        first = gh.run(base)
        if first.returncode == 0:
            merged, error = Verdict._confirm_merged(number, gh=gh)
            return merged, False, error
        if not admin_fallback:
            detail = (first.stderr or first.stdout).strip() or "GitHub refused the merge"
            return False, False, " ".join(detail.split())[:300]
        second = gh.run(base + ["--admin"])
        if second.returncode == 0:
            merged, error = Verdict._confirm_merged(number, gh=gh)
            return merged, True, error
        detail = (second.stderr or second.stdout or first.stderr or first.stdout).strip()
        return False, True, " ".join(detail.split())[:300]

    @staticmethod
    def _confirm_merged(number: int, *, gh: GhTransportInterface = _TRANSPORT) -> tuple[bool, str]:
        """(merged, error) as GitHub reports the pull request now, never as an exit code says.

        `gh pr merge` exits 0 when it only ENABLED AUTO-MERGE, which it does when auto-merge is
        allowed and a requirement -- the approving review -- is still unmet. Read as merged, the
        train then deleted the head branch, and GitHub closed the pull request: #1295 and #1298
        on 2026-10-01, both while the run printed "merged 1" (12.e). Only MERGED is a merge; an
        OPEN pull request is queued and left exactly as it is, branch included, so GitHub can
        merge it itself once the requirement is met.
        """
        ok, out = gh.probe(
            ["pr", "view", str(number), "--json", "state", "--jq", ".state"],
            strip=False,
            with_stderr=True,
        )
        state = out.strip()
        if not ok or not state:
            return False, f"could not confirm #{number} merged: {' '.join(out.split())[:200]}"
        if state == "MERGED":
            return True, ""
        return False, (
            f"GitHub did not merge #{number}: it is {state}, so the merge was only queued "
            "(auto-merge enabled) and waits on the base branch's requirements"
        )
