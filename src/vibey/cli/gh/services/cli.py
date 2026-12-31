# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import os
import sys
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, TextIO, cast

from vibey.cli.gh.contracts.cli_services import CliServices
from vibey.cli.gh.services.interfaces.cli_interface import CliInterface
from vibey.cli.gh.services.surfaces import Surfaces
from vibey.cli.gh.services.webhook_dispatcher import WebhookDispatcher
from vibey.infrastructure.gh.models.flatten_error import FlattenError
from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.advisory_gate import AdvisoryGate
from vibey.infrastructure.gh.services.announcer import Announcer
from vibey.infrastructure.gh.services.approval_check import ApprovalCheck
from vibey.infrastructure.gh.services.approver_run import ApproverRun
from vibey.infrastructure.gh.services.branch_health import BranchHealth
from vibey.infrastructure.gh.services.branch_tracer import BranchTracer
from vibey.infrastructure.gh.services.changelog import Changelog
from vibey.infrastructure.gh.services.ci_areas_command import CiAreasCommand
from vibey.infrastructure.gh.services.ci_nightly import CiNightly
from vibey.infrastructure.gh.services.command_meter import CommandMeter
from vibey.infrastructure.gh.services.conversation import Conversation
from vibey.infrastructure.gh.services.conversation_thread import ConversationThread
from vibey.infrastructure.gh.services.cover_changed_command import CoverChangedCommand
from vibey.infrastructure.gh.services.documentation_report import DocumentationReport
from vibey.infrastructure.gh.services.fallback_pin_resolver import FallbackPinResolver
from vibey.infrastructure.gh.services.flattener import Flattener
from vibey.infrastructure.gh.services.forge_command import ForgeCommand
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.gates_command import GatesCommand
from vibey.infrastructure.gh.services.gh_retry import GhRetry
from vibey.infrastructure.gh.services.impact_command import ImpactCommand
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.contributor_setup_interface import (
    ContributorSetupInterface,
)
from vibey.infrastructure.gh.services.interfaces.fallback_pin_resolver_interface import (
    FallbackPinResolverInterface,
)
from vibey.infrastructure.gh.services.interfaces.flattener_interface import FlattenerInterface
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.marketplace_renderer_interface import (
    MarketplaceRendererInterface,
)
from vibey.infrastructure.gh.services.interfaces.profile_drift_interface import (
    ProfileDriftInterface,
)
from vibey.infrastructure.gh.services.interfaces.revision_reader_interface import (
    RevisionReaderInterface,
)
from vibey.infrastructure.gh.services.issue_automation import IssueAutomation
from vibey.infrastructure.gh.services.operation_estimate import OperationEstimate
from vibey.infrastructure.gh.services.pin_actions import PinActions
from vibey.infrastructure.gh.services.pr_automation import PrAutomation
from vibey.infrastructure.gh.services.promote import Promote
from vibey.infrastructure.gh.services.promotion import Promotion
from vibey.infrastructure.gh.services.report import Report
from vibey.infrastructure.gh.services.review_canary import ReviewCanary
from vibey.infrastructure.gh.services.review_composer import ReviewComposer
from vibey.infrastructure.gh.services.review_timings import ReviewTimings
from vibey.infrastructure.gh.services.skip_marker_guard import SkipMarkerGuard
from vibey.infrastructure.gh.services.tidy_report import TidyReport
from vibey.infrastructure.gh.services.tracking_issue import TrackingIssue
from vibey.infrastructure.gh.services.verdict import Verdict
from vibey.infrastructure.gh.services.versioning import Versioning

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.phi_fit import PhiFit
    from vibey.infrastructure.gh.models.provenance import Provenance
    from vibey.infrastructure.gh.services.heartbeat_timer import HeartbeatTimer
    from vibey.infrastructure.gh.services.interfaces.estimate_probes_interface import (
        EstimateProbesInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.forgejo_forge_interface import (
        ForgejoForgeInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.heartbeat_timer_interface import (
        HeartbeatTimerInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.lane_readiness_interface import (
        LaneReadinessInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.sabbath_guard_interface import (
        SabbathGuardInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.sabbath_lanes_interface import (
        SabbathLanesInterface,
    )
    from vibey.infrastructure.gh.services.sovereign_runner import SovereignRunner
    from vibey.infrastructure.gh.services.state_vector import StateVector
    from vibey.infrastructure.gh.services.superseded_report import SupersededReport


class Cli(CliInterface):
    """`vibey-gh` — the command the hooks and the CI workflows call."""

    @staticmethod
    def _cloud_clutter(
        cfg: GhConfig, surveyed: bool, survey_of: type[TidyReport]
    ) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Sub-doctrine 9.a's cloud clutter classes, named for `check`: merged-and-undeleted
        remote branches (a closed pull request's head among them, once its work landed),
        draft releases, orphan tags. Returns `(clutter, unsurveyable)` — the second is why
        the survey could not judge, which is a notice and never a verdict.

        Reporting only, and read-only twice over. `check` is what a hook and every pull
        request and every promotion run, so it deletes nothing, ever — `vibey-gh tidy
        --apply` is the only thing that removes anything — and it passes `refresh=False`
        so the survey does not `fetch --prune` either. A verification command does not
        mutate the clone it is verifying, not even its remote-tracking refs, and not even
        helpfully: someone's stale `origin/*` landmarks are theirs. The cost is that a
        long-unfetched clone judges the refs it already has, which can only misreport, and
        a misreport here is an advisory line by default.

        Surveyed under `--ci` alone: one survey costs two `gh` calls, which a pre-commit
        hook must not pay, and the local classes need a durable clone to mean anything.
        Module-level to match every other `check` collaborator here, which argparse
        dispatch already makes module-level functions.
        """
        if not surveyed or not cfg.tidy.enabled:
            return (), ()
        report = survey_of.survey(cfg, local=False, refresh=False)
        clutter = tuple(
            f"{label}: {', '.join(items)}"
            for label, items in (
                ("merged remote branches, never deleted", report.remote_merged),
                ("draft releases", report.draft_releases),
                ("orphan tags", report.orphan_tags),
            )
            if items
        )
        return clutter, report.problems

    @staticmethod
    def _settings_drift(
        cfg: GhConfig, surveyed: bool, drift: Callable[[], ProfileDriftInterface]
    ) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """`(drift, not_surveyed)` for the declared repository settings against the live ones.

        Surveyed under `--ci` alone, like the cloud clutter: it costs forge round trips a
        pre-commit hook must not pay. Read-only. Module-level for the same reason as
        `_cloud_clutter`: argparse hands the handler a namespace and `check` has no object.
        """
        if not surveyed:
            return (), ()
        return drift().survey(cfg)

    @staticmethod
    def _check(
        args: argparse.Namespace, resolver: FallbackPinResolverInterface | None = None
    ) -> int:
        cfg = InfrastructureGhConfig.load_config()
        # Resolved once, so the drift verdict and the notice below describe the same pin.
        pin = (resolver or FallbackPinResolver()).resolve(cfg)
        # `--quiet` is how the pre-push hook asks, and it stays fail-open about the framework's own
        # hooks; a person running `check` is told (#1689).
        ok, problems = args.services.action.installed(
            cfg, local=not args.ci, fallback_pin=pin, frameworks=not args.quiet
        )
        report = Report.check(cfg, rev_range=args.commits, apply=args.apply)
        docs = DocumentationReport.check(cfg)
        scan = PrAutomation.check_scan_workflows(cfg)
        # The root marketplace is a rendered file like the workflows: when the repository
        # declares members, the manifest on disk must be what they render to.
        marketplace_ok, marketplace_problem = True, ""
        if cfg.marketplace.members:
            from vibey.infrastructure.gh.services.marketplace_renderer import MarketplaceRenderer

            marketplace_ok, marketplace_problem = MarketplaceRenderer().check(cfg)
        # `--quiet` prints nothing, so two forge round trips are worth paying for only when
        # they can still move the exit code — which is exactly when `[tidy] fail_check` is on.
        clutter, unsurveyable = Cli._cloud_clutter(
            cfg,
            surveyed=args.ci and (not args.quiet or cfg.tidy.fail_check),
            survey_of=args.services.tidy_report,
        )
        clutter_ok = not clutter or not cfg.tidy.fail_check
        # Same reasoning for the settings audit: a `--quiet` run is worth the round trips only
        # when `[repository_profile] fail_check` lets the result move the exit code.
        drift, drift_unsurveyed = Cli._settings_drift(
            cfg,
            surveyed=args.ci and (not args.quiet or cfg.repository_profile.fail_check),
            drift=args.services.profile_drift,
        )
        drift_ok = not drift or not cfg.repository_profile.fail_check
        clean = (
            ok and report.ok and docs.ok and scan.ok and marketplace_ok and clutter_ok and drift_ok
        )

        if args.quiet:
            return 0 if clean else 1

        for problem in problems:
            print(f"  hooks: {problem}", file=sys.stderr)
        for path in report.missing_header:
            print(
                f"  {path.relative_to(cfg.root)}: missing the fingerprint header", file=sys.stderr
            )
        for path in report.superseded_header:
            print(
                f"  {path.relative_to(cfg.root)}: carries a superseded fingerprint header "
                "(`check --apply` replaces it with the current one)",
                file=sys.stderr,
            )
        for path in report.duplicate_header:
            print(
                f"  {path.relative_to(cfg.root)}: fingerprint header appears more than once",
                file=sys.stderr,
            )
        for commit in report.missing_trailer:
            print(f"  commit {commit}: missing the `{cfg.trailer_key}:` trailer", file=sys.stderr)
        for commit in report.invalid_subject:
            print(f"  commit {commit}: subject is not a Conventional Commit", file=sys.stderr)
        for problem in report.branch_logging:
            print(f"  debug logging: {problem}", file=sys.stderr)
        for problem in docs.problems:
            print(f"  documentation: {problem}", file=sys.stderr)
        for problem in scan.problems:
            print(f"  {problem}", file=sys.stderr)
        if not marketplace_ok:
            print(f"  marketplace: {marketplace_problem}", file=sys.stderr)
        for problem in unsurveyable:
            print(f"  clutter: not surveyed — {problem}", file=sys.stderr)
        for item in clutter:
            print(f"  clutter: {item}", file=sys.stderr)
        if clutter:
            print(
                "  clutter: `vibey-gh tidy --apply` removes the provably-lossless classes"
                + ("" if cfg.tidy.fail_check else " (advisory; `[tidy] fail_check = true` fails)"),
                file=sys.stderr,
            )
        for reason in drift_unsurveyed:
            print(f"  settings drift: not surveyed — {reason}", file=sys.stderr)
        for item in drift:
            print(f"  settings drift: {item}", file=sys.stderr)
        if drift:
            print(
                "  settings drift: `repository-profile.yml` restores the declared values on the next "
                "release"
                + (
                    ""
                    if cfg.repository_profile.fail_check
                    else " (advisory; `[repository_profile] fail_check = true` fails)"
                ),
                file=sys.stderr,
            )
        # Advisory, never a verdict: a floating install still resolves. Printed because a pin
        # that cannot resolve renders floating, so a deployed workflow that still carries the
        # pin reads "out of date" above with no cause named, and a drift report with no cause
        # named is how one diagnosis went through three wrong hypotheses (#273).
        if pin.notice:
            print(f"  notice: {pin.notice}", file=sys.stderr)
        for notice in args.services.action.forge_notices(cfg):
            print(f"  notice: {notice}", file=sys.stderr)
        from vibey.infrastructure.gh.services.conversation import Conversation

        if trigger_notice := Conversation.legacy_trigger_notice(cfg.conversation):
            print(f"  notice: {trigger_notice}", file=sys.stderr)

        if clean:
            scope = f"{report.checked_files} source file(s)"
            if args.commits:
                scope += f" and every commit in {args.commits}"
            print(f"vibey-gh: ok — hooks installed; {scope} carry the fingerprint")
            return 0

        print("\nvibey-gh: FAILED", file=sys.stderr)
        print(f"\n  header:  {cfg.header}", file=sys.stderr)
        print(f"  trailer: {cfg.trailer}", file=sys.stderr)
        print(
            "\n  `vibey-gh check --apply` adds missing headers; `vibey-gh install` installs the hooks.",
            file=sys.stderr,
        )
        return 1

    @staticmethod
    def _install(
        args: argparse.Namespace,
        resolver: FallbackPinResolverInterface | None = None,
        forge: ForgeAdapterInterface | None = None,
    ) -> int:
        cfg = InfrastructureGhConfig.load_config()
        pin = (resolver or FallbackPinResolver()).resolve(cfg)
        for action in Action.install(cfg, fallback_pin=pin, hooks_only=args.hooks_only):
            print(f"  {action.hook}: {action.outcome}")
        for notice in (*Action.forge_notices(cfg), *Action.installation_notices(forge=forge)):
            print(f"  notice: {notice}")
        if pin.notice:
            print(f"  notice: {pin.notice}")
        print(f"vibey-gh: installed into {cfg.root}")
        return 0

    @staticmethod
    def _setup(args: argparse.Namespace, setup: ContributorSetupInterface | None = None) -> int:
        # A module function like `_install` beside it: argparse hands a handler the parsed
        # namespace and nothing else, and the work is in `ContributorSetup`.
        cfg = InfrastructureGhConfig.load_config()
        setup = setup or args.services.contributor_setup(cfg)
        report = (
            setup.check()
            if args.check
            else setup.run(postgres=args.postgres, doctor=not args.skip_doctor)
        )
        for line in setup.render(report):
            print(line)
        return 0 if report.ok else 1

    @staticmethod
    def _conventional_message(args: argparse.Namespace) -> int:
        if args.file:
            message = args.file.read_text(encoding="utf-8")
            args.file.write_text(Report.normalize_commit_message(message), encoding="utf-8")
        else:
            print(
                Report.normalize_commit_message((args.services.stdin or sys.stdin).read()), end=""
            )
        return 0

    @staticmethod
    def _provenance_message(args: argparse.Namespace) -> int:
        message = (
            args.file.read_text(encoding="utf-8")
            if args.file
            else (args.services.stdin or sys.stdin).read()
        )
        normalized = Report.normalize_provenance_message(message)
        if args.file:
            args.file.write_text(normalized, encoding="utf-8")
        else:
            print(normalized, end="")
        return 0

    @staticmethod
    def _conventional_check(args: argparse.Namespace) -> int:
        invalid = Report.commits_with_invalid_subject(
            args.commits, InfrastructureGhConfig.load_config()
        )
        for commit in invalid:
            print(commit)
        return 1 if invalid else 0

    @staticmethod
    def _provenance_check(args: argparse.Namespace) -> int:
        cfg = InfrastructureGhConfig.load_config()
        missing = Report.commits_missing_trailer(args.commits, cfg)
        for commit in missing:
            print(commit)
        return 1 if missing else 0

    @staticmethod
    def _version(args: argparse.Namespace) -> int:
        cfg = InfrastructureGhConfig.load_config(config=args.config)
        if args.dev is not None:
            dev = Versioning.dev_version(cfg, args.dev)
            if args.apply:
                Versioning.apply_version(cfg, dev, regenerate=False)
            print(dev)
            return 0
        new, why = Versioning.decide(cfg, args.since)
        if args.explain or not new:
            print(f"vibey-gh: {why}", file=sys.stderr)
        if not new:
            print("none")
            return 0
        if args.apply:
            Versioning.apply_version(cfg, new)
            # A deliberate bump is a release like the one `promote` cuts, so its changelog is
            # folded and cut the same way: the commit it is made into needs no hand edit.
            Changelog().release(cfg, new, datetime.now(UTC).date())
        print(new)
        return 0

    @staticmethod
    def _summary_rows(rows: list[tuple[int, str, str]], merged: int, skipped: int) -> str:
        """A markdown table for the job summary. A run that merged nothing still has to say
        what it looked at, or the only way to find out is to read the log."""
        lines = ["| PR | Title | Outcome |", "|---|---|---|"]
        lines += [f"| #{n} | {t} | {outcome} |" for n, t, outcome in rows]
        lines += ["", f"Merged {merged}, skipped {skipped}."]
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sabbath_guard(cfg: GhConfig) -> SabbathGuardInterface:
        """This host's Sabbath guard. A module function because argparse dispatches to
        functions and every writer below builds the guard the same way."""
        from vibey.infrastructure.gh.services.sabbath_guard import SabbathGuard

        return SabbathGuard(cfg.sabbath, home=Path.home())

    @staticmethod
    def _guard(args: argparse.Namespace, cfg: GhConfig) -> SabbathGuardInterface:
        """The guard the services hand in, else this host's own."""
        build = args.services.sabbath_guard or Cli._sabbath_guard
        return build(cfg)

    @staticmethod
    def _sabbath_lanes(cfg: GhConfig) -> SabbathLanesInterface:
        from vibey.infrastructure.gh.services.sabbath_lanes import SabbathLanes

        declared = cfg.sabbath.lanes_dir
        return SabbathLanes(Path(os.path.expanduser(declared)))

    @staticmethod
    def _sabbath_resume(
        cfg: GhConfig,
        cwd: str | None,
        *,
        ended: bool,
        dispatch: Callable[..., list[str]],
    ) -> list[str]:
        """What the heartbeat re-arms outside the window. `ended` marks the first beat after
        one: that beat writes the SabbathEnded line and re-fires the held workflows."""
        lines: list[str] = []
        if ended:
            lines.append("SabbathEnded: the window has closed; re-arming what it held")
            if cfg.sabbath.resume_dispatch:
                lines += dispatch(cfg, cwd=cwd)
        resumed: list[str] = Cli._sabbath_lanes(cfg).resume()
        return lines + resumed

    @staticmethod
    def _sabbath(args: argparse.Namespace) -> int:
        """`vibey-gh sabbath status|register-lane|resume` (sub-doctrine 8.i)."""
        cfg = InfrastructureGhConfig.load_config()
        if args.action == "status":
            for line in Cli._guard(args, cfg).describe():
                print(line)
            for name, command, _cwd in Cli._sabbath_lanes(cfg).pending():
                print(f"paused lane: {name}: {' '.join(command) or '(unreadable)'}")
            return 0
        if args.action == "register-lane":
            if not args.name or not args.resume_command:
                print(
                    "vibey-gh sabbath: register-lane needs --name and a resume command",
                    file=sys.stderr,
                )
                return 2
            path = Cli._sabbath_lanes(cfg).register(args.name, args.resume_command, args.cwd)
            print(f"vibey-gh sabbath: lane {args.name} paused; resumes at sundown ({path})")
            return 0
        if Cli._guard(args, cfg).hold() is not None:
            print("vibey-gh sabbath: still resting; nothing resumes until the window closes")
            return 0
        for line in Cli._sabbath_resume(
            cfg, None, ended=args.dispatch, dispatch=args.services.resume_dispatch
        ):
            print(f"vibey-gh sabbath: {line}")
        return 0

    @staticmethod
    def _held_for_the_sabbath(args: argparse.Namespace, cfg: GhConfig) -> bool:
        """Sub-doctrine 8.i: stand down, visibly. A held run prints the hold, writes it to the
        job summary and returns 0 -- paused, not failed, not silently skipped (10.f)."""
        held = Cli._guard(args, cfg).hold()
        if held is None:
            return False
        print(f"vibey-gh: {held.report()}")
        Cli._write_summary(args, held.summary())
        return True

    @staticmethod
    def _merge_train(args: argparse.Namespace) -> int:
        train = args.services.merge_train
        cfg = InfrastructureGhConfig.load_config()
        if Cli._held_for_the_sabbath(args, cfg):
            return 0
        prs = (
            train.open_pull_requests(cfg, number=args.pr)
            if args.pr is not None
            else train.open_pull_requests(cfg)
        )
        if not prs:
            print(f"vibey-gh: no open pull requests into {cfg.integration_branch}")
            Cli._write_summary(args, "No open pull requests.\n")
            return 0

        merged = skipped = 0
        rows: list[tuple[int, str, str]] = []
        for pr in prs:
            v = train.judge(pr, cfg)

            if not v.ready:
                # A conflicting or behind head is the one obstacle the train can clear for
                # itself, and the one it used to hand straight back. Every merge into the
                # integration branch puts the NEXT pull request behind it, so a train that
                # refuses to restack merges exactly one change per run and asks a person to
                # unblock every subsequent one by hand -- the conflict is manufactured by the
                # train's own previous merge. `merge_forward` merges locally, where this
                # repository's merge drivers apply, and pushes an ordinary commit.
                #
                # The restacked pull request is NOT merged on this pass. Its tree just
                # changed, so its green checks describe a tree that no longer exists; the
                # next train takes it once they have re-run against what is actually there.
                if v.restackable and cfg.restack_conflicts and not args.dry_run:
                    head = str(pr.get("headRefName") or "")
                    try:
                        moved, detail = args.services.reconcile.merge_forward(cfg, head)
                    except ValueError as exc:
                        # A protected or otherwise unwritable ref. Never a reason to stop the
                        # train; the pull request is simply reported as it was before.
                        moved, detail = False, str(exc)
                    if moved:
                        note = f"restacked — {detail}; merges once its checks re-run"
                        print(f"  #{v.number} {note}")
                        rows.append((v.number, v.title, note))
                        skipped += 1
                        continue
                    v.reason = f"{v.reason} (restack declined: {detail})"
                # Only a pull request holding outside code -- an author not in
                # `trusted_authors`, or the external-repair label -- gets labelled and
                # announced, approved or not and whatever its gates say: the train will never
                # merge it, so a person must. A draft or a red build is the contributor's to
                # fix and needs no notification; this one waits on somebody who does not
                # know yet (ADR-0053).
                if v.held_for_review and not args.dry_run and args.label != "":
                    train.hold_for_review(v, cfg, label=args.label)
                print(f"  #{v.number} skipped — {v.reason}")
                rows.append((v.number, v.title, f"skipped — {v.reason}"))
                skipped += 1
                continue

            if args.dry_run:
                print(f"  #{v.number} would merge ({args.method})")
                rows.append((v.number, v.title, f"would {args.method}-merge"))
                continue

            method = train.method_for(pr, cfg, args.method)
            # A squash commit takes its body from the pull request, and a bot's pull request
            # never carries the Made-With trailer — so supply a body that does, or the
            # provenance check rejects the very commit this train creates. A rebase preserves
            # the branch's own commits, which the push hooks already stamped.
            squash_body = None
            if method == "squash" and cfg.trailer not in (pr.get("body") or ""):
                existing = (pr.get("body") or "").strip()
                squash_body = (existing + "\n\n" if existing else "") + cfg.trailer
            ok, bypassed, error = train.merge(
                v.number, method, squash_body, admin_fallback=args.admin_fallback
            )
            if ok:
                note = " (review requirement bypassed)" if bypassed else ""
                cleanup = ""
                if train.should_delete_head(pr, cfg):
                    cleanup = (
                        "; deleted merged topic branch"
                        if train.delete_head_branch(pr)
                        else "; topic-branch cleanup failed"
                    )
                print(f"  #{v.number} {method}-merged{note}{cleanup}")
                rows.append((v.number, v.title, f"{method}-merged{note}{cleanup}"))
                merged += 1
            else:
                # The stderr is the diagnosis: "refused it" alone once cost an hour of
                # ruleset archaeology when the real cause was a token missing the repository.
                # Without `--admin-fallback` a refusal is the gate working, not a fault: the
                # pull request waits for a person and the pass carries on (ADR-0053, 12.d).
                reason = f"needs a human merge: {error or 'the ruleset refused it'}"
                print(f"  #{v.number} {reason}")
                rows.append((v.number, v.title, reason[:160]))
                skipped += 1

        print(f"vibey-gh: merged {merged}, skipped {skipped}")
        Cli._write_summary(args, Cli._summary_rows(rows, merged, skipped))
        return 0

    @staticmethod
    def _read_json(value: str, stdin: TextIO | None = None) -> dict[str, object]:
        parsed = json.loads(Cli._read_text(value, stdin))
        if not isinstance(parsed, dict):
            raise TypeError("input JSON must be an object")
        return parsed

    @staticmethod
    def _pr_automation(args: argparse.Namespace) -> int:
        automation = args.services.pr_automation
        cfg = InfrastructureGhConfig.load_config()
        try:
            if args.action == "evaluate":
                print(automation.evaluate_pr(args.pr, args.head_sha, cfg).to_json())
            elif args.action == "repair-budget":
                print(json.dumps(automation.repair_budget(args.pr, cfg), sort_keys=True))
            elif args.action == "ready-draft":
                result = automation.ready_draft(args.pr, args.head_sha, cfg)
                print(json.dumps(result, sort_keys=True))
            elif args.action in {"record-review", "record-repair"}:
                kind = args.action.removeprefix("record-")
                state = automation.record(
                    args.pr, Cli._read_json(args.input, args.services.stdin), kind
                )
                print(json.dumps(asdict(state), sort_keys=True))
            elif args.action == "combine":
                # An empty --sovereign is how the workflow says the sovereign lane produced no
                # verdict; the composer then refuses a wider-half-only answer rather than
                # passing a review whose diff half nobody carried. An empty --paid is the paid
                # lane returning nothing -- or, under `--half none`, no paid review declared.
                sovereign = (
                    Cli._read_json(args.sovereign, args.services.stdin) if args.sovereign else None
                )
                paid = Cli._read_json(args.paid, args.services.stdin) if args.paid else None
                composer = dataclasses.replace(
                    ReviewComposer.review_composer(),
                    sovereign_repair=cfg.pr_automation.sovereign_repair.enabled,
                )
                envelope = composer.compose(
                    paid, half=args.half, sovereign=sovereign, head_sha=args.head_sha
                )
                print(json.dumps(envelope, ensure_ascii=False))
            elif args.action == "mirror-fork":
                print(json.dumps(automation.mirror_fork(args.pr, cfg), sort_keys=True))
            elif args.action == "self-heal":
                numbers = [args.pr] if args.pr else automation.exhausted_pull_requests(cfg)
                results = [automation.self_heal(number, cfg) for number in numbers]
                print(json.dumps(results, sort_keys=True))
            elif args.action == "ensure-labels":
                automation.ensure_labels()
                print("vibey-gh: PR automation labels are ready")
            else:  # pragma: no cover - argparse constrains this
                raise ValueError(f"unknown action: {args.action}")
        except (RuntimeError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        return 0

    @staticmethod
    def _issue_automation(args: argparse.Namespace) -> int:
        automation = args.services.issue_automation
        cfg = InfrastructureGhConfig.load_config()
        try:
            if args.action == "evaluate":
                print(automation.evaluate_issue(args.issue, cfg).to_json())
            elif args.action == "context":
                document = automation.context(
                    automation.fetch_issue(args.issue), max_bytes=args.max_bytes
                )
                if args.output:
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    args.output.write_text(document, encoding="utf-8")
                    print(f"vibey-gh: wrote {len(document.encode())} bytes to {args.output}")
                else:
                    print(document, end="")
            elif args.action == "record-solution":
                state = automation.record(
                    args.issue, Cli._read_json(args.input, args.services.stdin)
                )
                print(json.dumps(asdict(state), sort_keys=True))
            elif args.action == "list-eligible":
                print(
                    json.dumps(
                        [json.loads(item.to_json()) for item in automation.eligible_issues(cfg)],
                        sort_keys=True,
                    )
                )
            elif args.action == "ensure-labels":
                automation.ensure_labels()
                print("vibey-gh: issue automation labels are ready")
            else:  # pragma: no cover - argparse constrains this
                raise ValueError(f"unknown action: {args.action}")
        except (OSError, RuntimeError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        return 0

    @staticmethod
    def _issue_triage(args: argparse.Namespace) -> int:
        issue_triage = args.services.issue_triage
        try:
            # Every triage call is a read or a label edit, safe to repeat, so a transient forge
            # failure is asked again (`[forge_retry]`) instead of failing the hourly sweep.
            cfg = InfrastructureGhConfig.load_config()
            forge = args.services.forge_selector().automation(cfg, retry=GhRetry(cfg.forge_retry))
            if args.action == "sweep":
                items = issue_triage.triage(forge=forge)
                print(issue_triage.summary(items), end="")
            elif args.action in {"bump", "unbump"}:
                issue_triage.set_bump(args.issue, args.action == "bump", forge=forge)
                print(
                    f"vibey-gh: {'bumped' if args.action == 'bump' else 'unbumped'} issue #{args.issue}"
                )
            elif args.action == "ensure-labels":
                issue_triage.ensure_labels(forge)
                print("vibey-gh: issue triage labels are ready")
            else:  # pragma: no cover
                raise ValueError(f"unknown action: {args.action}")
        except (RuntimeError, ValueError, TypeError) as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        return 0

    @staticmethod
    def _github_release(args: argparse.Namespace) -> int:
        cfg = InfrastructureGhConfig.load_config()
        try:
            result = args.services.release_result.publish(
                cfg, target=args.target, version=args.version
            )
        except (RuntimeError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(asdict(result), sort_keys=True))
        return 0

    @staticmethod
    def _write_summary(args: argparse.Namespace, text: str) -> None:
        """Append to the job summary when running in Actions. Best-effort: a summary that
        cannot be written is not a reason to fail a train that merged correctly."""
        path = args.summary or os.environ.get("GITHUB_STEP_SUMMARY")
        if not path:
            return
        try:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            print(f"vibey-gh: could not write the summary: {exc}", file=sys.stderr)

    @staticmethod
    def _flatten(args: argparse.Namespace, flattener: FlattenerInterface | None = None) -> int:
        try:
            plan, notes = (flattener or Flattener()).flatten(
                InfrastructureGhConfig.load_config(),
                onto=args.onto,
                message=args.message,
                push=args.push,
                dry_run=args.dry_run,
                orphan_comments=args.orphan_comments,
            )
        except FlattenError as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        for note in notes:
            print(f"  {note}")
        outcome = "would be flattened onto" if args.dry_run else "flattened onto"
        print(f"vibey-gh: {plan.branch} {outcome} {plan.base}")
        return 0

    @staticmethod
    def _promote(args: argparse.Namespace) -> int:
        if args.admin_fallback and not args.wait:
            # Without --wait nothing merges here (the merge train does), so the flag would be
            # accepted and silently ignored -- refused instead, so nobody believes it applied.
            print("vibey-gh: --admin-fallback only applies with --wait", file=sys.stderr)
            return 2
        cfg = InfrastructureGhConfig.load_config()
        if Cli._held_for_the_sabbath(args, cfg):
            return 0
        try:
            result = args.services.promote.promote(
                cfg,
                dry_run=args.dry_run,
                method=args.method,
                wait=args.wait,
                admin_fallback=args.admin_fallback,
            )
        except RuntimeError as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        for note in result.notes:
            print(f"  {note}")
        print(f"vibey-gh: {result.changed_files} file(s) differ; version {result.version}")
        Cli._write_summary(args, Cli._promotion_summary(result))
        return 0

    @staticmethod
    def _promotion_summary(result: Promotion) -> str:
        lines = ["## Promotion", ""]
        lines += [f"- {note}" for note in result.notes]
        lines += ["", f"Files differing: {result.changed_files}", f"Version: `{result.version}`"]
        return "\n".join(lines) + "\n"

    @staticmethod
    def _realign(args: argparse.Namespace) -> int:
        try:
            _changed, message = args.services.realign.realign(InfrastructureGhConfig.load_config())
        except RuntimeError as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        print(f"vibey-gh: {message}")
        return 0

    @staticmethod
    def _report_superseded(
        args: argparse.Namespace, reporter: Callable[..., SupersededReport] | None = None
    ) -> int:
        import subprocess

        cfg = InfrastructureGhConfig.load_config()
        changed: list[str] | None = None
        if args.governance_since:
            # The ratifying merge is one push; its range names what it changed. An unreadable
            # range is reported loudly rather than silently waiving Article V.4 — but it never
            # fails the release: the publish already happened, and the amendment is enforced
            # by the review and the humans as well as by this bookkeeping.
            run = subprocess.run(
                ["git", "diff", "--name-only", f"{args.governance_since}...HEAD"],
                capture_output=True,
                text=True,
                cwd=cfg.root,
                check=False,
            )
            if run.returncode == 0:
                changed = [line for line in run.stdout.splitlines() if line.strip()]
            else:
                print(
                    "vibey-gh: could not read the governance range "
                    f"{args.governance_since!r}: {run.stderr.strip()} — Article V.4 was NOT "
                    "evaluated for this release; check it by hand",
                    file=sys.stderr,
                )
        report = (reporter or args.services.superseded_report.report_superseded)(
            cfg, args.index, args.project, args.version, changed
        )
        if report.governance:
            print(
                "vibey-gh: RATIFIED GOVERNANCE CHANGE — Article V.4 of the Constitution: no"
                " artifact circulates under superseded law. Every previous release is named"
                " below, zero exceptions, retention window overridden."
            )
        for problem in report.problems:
            print(f"vibey-gh: {problem}", file=sys.stderr)
        if report.skipped:
            print(f"vibey-gh: {args.index} — {', '.join(report.skipped)}")
        if report.superseded:
            print(
                f"vibey-gh: {len(report.superseded)} release(s) on {args.index} superseded by {args.version}:"
            )
            for version in report.superseded:
                print(f"  - {version}")
            # PyPI has no yank API, so the only thing that can be automated is working out the
            # list. Print where to act on it; see vibey_gh/yank.py for why.
            print(f"\n  Yank at: {report.manage_url}")
        # A publish has already succeeded by the time this runs. Reporting a bookkeeping failure
        # as a failed release would misrepresent it, so problems are printed, not fatal.
        checklist = report.checklist_markdown(args.version)
        if args.checklist_out and checklist:
            # The release is already published: a failed write is reported, never fatal.
            try:
                Path(args.checklist_out).write_text(checklist, encoding="utf-8")
            except OSError as error:
                print(f"vibey-gh: could not write the yank checklist: {error}", file=sys.stderr)
            else:
                print(f"vibey-gh: wrote the yank checklist to {args.checklist_out}")
        return 0

    @staticmethod
    def _failover(args: argparse.Namespace) -> int:
        from vibey.infrastructure.gh.services.failover_support import FailoverSupport

        cfg = FailoverSupport.load(Path(args.config).expanduser() if args.config else None)
        state = Path(args.state).expanduser() if args.state else None
        FailoverSupport.run(cfg, state_path=state, once=args.once)
        return 0

    @staticmethod
    def _tidy(args: argparse.Namespace) -> int:

        cfg = InfrastructureGhConfig.load_config()
        report = args.services.tidy_report.survey(cfg, local=not args.ci)
        for problem in report.problems:
            print(f"vibey-gh tidy: {problem}", file=sys.stderr)
            return 1
        rows = (
            ("merged remote branches", report.remote_merged),
            ("merged local branches", report.local_merged),
            ("gone-upstream local branches", report.local_gone),
            ("prunable worktrees", report.prunable_worktrees),
            ("draft releases (human decision)", report.draft_releases),
            ("orphan tags (human decision)", report.orphan_tags),
        )
        for label, items in rows:
            if items:
                print(f"vibey-gh tidy: {label}: {', '.join(items)}")
        if report.stashes:
            print(f"vibey-gh tidy: {report.stashes} stash(es) — yours, untouched")
        if report.untracked:
            print(f"vibey-gh tidy: {report.untracked} untracked path(s) — yours, untouched")
        if report.clean:
            print("vibey-gh tidy: clean — no technical clutter (9.a)")
            return 0
        if args.apply:
            for action in args.services.tidy_report.apply(cfg, report):
                print(f"vibey-gh tidy: {action}")
            # Drafts and orphan tags remain: reported above, removed only by a human.
            return 0
        print(
            "vibey-gh tidy: technical clutter present (sub-doctrine 9.a) —"
            " `vibey-gh tidy --apply` removes the provably-lossless classes"
        )
        return 1

    @staticmethod
    def _forge_snapshot(args: argparse.Namespace) -> int:
        """Capture the forge's state into `--out` (vibey#136, slice S1); read-only against the forge.

        Exit 0 when every selected class was captured, 1 when any could not be looked at (the
        rest are still written, and the manifest says which), 2 for arguments that name no
        capture at all. A class the forge would not answer for is reported by name with the
        forge's reason, never as a class with nothing in it.
        """
        from datetime import timedelta

        from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
        from vibey.infrastructure.gh.repositories.jsonl_snapshot_store import JsonlSnapshotStore
        from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot

        prefix = "vibey-gh forge-snapshot:"
        if (args.out is None) == (args.verify is None):
            print(
                f"{prefix} exactly one of --out (capture) or --verify DIR is required",
                file=sys.stderr,
            )
            return 2
        if args.verify is not None:
            return Cli._verify_forge_snapshot(Path(args.verify), prefix)
        classes = None
        if args.classes is not None:
            classes = [name.strip() for name in args.classes.split(",") if name.strip()]
        # GitHub unless `--forge` names another: the command read GitHub alone before it could read
        # any other, and `[platform] kind` defaults to Forgejo, so following it would change what a
        # bare `forge-snapshot` does for every caller that never named a forge.
        forge = args.forge or "github"
        try:
            cfg = InfrastructureGhConfig.load_config()
            repository, problem = (args.repo, "")
            if not repository:
                repository, problem = ForgeSelector().repository_for(cfg, forge)
            if not repository:
                raise ValueError(problem or "name it with --repo, or with [platform] repository")
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            print(f"{prefix} could not tell which repository to read: {exc}", file=sys.stderr)
            return 1
        out = Path(args.out)
        try:
            reader = args.services.forge_selector().snapshot_reader(
                cfg, forge=forge, repository=repository, per_page=args.per_page
            )
            store = JsonlSnapshotStore(out, forge=reader.forge, repository=reader.repository)
            capture = ForgeSnapshot(
                reader,
                store,
                clock_skew=timedelta(seconds=args.clock_skew),
                inventory=args.services.forge_inventory(),
            )
            manifest = capture.capture(classes=classes, since=args.since)
        except (SnapshotStoreError, OSError) as exc:
            print(f"{prefix} {exc}", file=sys.stderr)
            return 1
        except ValueError as exc:
            print(f"{prefix} {exc}", file=sys.stderr)
            return 2
        print(f"{prefix} {manifest['forge']} {manifest['repository']} into {out}")
        if args.since == ForgeSnapshot.RESUME and manifest["since"] is None:
            print(f"{prefix} no resume point was recorded, so this capture is a full one")
        for name, entry in manifest["classes"].items():
            if entry["status"] == "captured":
                head = (entry["head"] or "none")[:12]
                print(
                    f"  {name}: {entry['observed']} observed, {entry['appended']} appended,"
                    f" {entry['unchanged']} unchanged; {entry['records']} record(s), head {head}"
                )
            elif entry["status"] == "could-not-look":
                print(
                    f"  {name}: COULD NOT LOOK, nothing written: {entry['problem']}",
                    file=sys.stderr,
                )
            else:
                print(f"  {name}: not selected")
        print(
            f"{prefix} {len(manifest['excluded'])} artifact class(es) not captured, each named"
            f" with its reason in {out / 'manifest.json'}"
        )
        accounting = manifest["inventory"]
        if accounting["unaccounted"] is None:
            print(
                f"{prefix} no inventory of what the {manifest['forge']} API exposes, so no account"
            )
        elif accounting["unaccounted"]:
            print(
                f"{prefix} API class(es) neither captured nor excluded:"
                f" {', '.join(accounting['unaccounted'])}",
                file=sys.stderr,
            )
        if not accounting["verified"]:
            print(
                f"{prefix} the {manifest['forge']} inventory was not read in full", file=sys.stderr
            )
        if manifest["resume_since"] is not None:
            print(
                f"{prefix} resume with --since {manifest['resume_since']} (or --since {ForgeSnapshot.RESUME})"
            )
        return 0 if manifest["complete"] else 1

    @staticmethod
    def _release_surface_check(args: argparse.Namespace) -> int:
        """Exit 0 when the site is complete, 1 when it is not, 2 when nothing was asked."""
        from vibey.infrastructure.gh.services.release_surface_check import ReleaseSurfaceCheck

        prefix = "vibey-gh release-surface-check:"
        if not (args.paper or args.book):
            print(f"{prefix} pass --paper, --book or both", file=sys.stderr)
            return 2
        problems = ReleaseSurfaceCheck().problems(
            Path(args.site_dir), paper=args.paper, book=args.book
        )
        if args.paper and args.paper_source:
            from vibey.infrastructure.gh.services.paper_artifact_check import PaperArtifactCheck

            check = PaperArtifactCheck(pdf_min_bytes=args.pdf_min_bytes)
            problems += check.problems(Path(args.site_dir), Path(args.paper_source))
        for problem in problems:
            print(f"{prefix} {problem}", file=sys.stderr)
        if problems:
            return 1
        print(f"{prefix} the release surfaces are complete")
        return 0

    @staticmethod
    def _forge_state(args: argparse.Namespace) -> int:
        """Read one object's state back out of a snapshot, as of a moment (#1574); read-only.

        Exit 0 when a record is found, 1 when there is none to give (the object was never
        recorded, or was first recorded later) or the snapshot cannot be read, 2 for a moment or
        an argument that names no query. The payload is printed on stdout and the facts about the
        record on stderr, so the output pipes into `jq`. Which forge and repository the snapshot
        holds comes from its own manifest, so the command needs neither a forge nor a credential.
        """
        import json

        from vibey.infrastructure.gh.models.forge_snapshot_interface_support import (
            ForgeSnapshotInterfaceSupport,
        )
        from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
        from vibey.infrastructure.gh.repositories.jsonl_snapshot_store import JsonlSnapshotStore
        from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
        from vibey.infrastructure.gh.services.forge_state_query import ForgeStateQuery

        prefix = "vibey-gh forge-state:"
        root = Path(args.directory)
        try:
            manifest = json.loads((root / ForgeSnapshot.MANIFEST_NAME).read_text(encoding="utf-8"))
            forge, repository = manifest["forge"], manifest["repository"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"{prefix} {root} holds no readable snapshot manifest: {exc}", file=sys.stderr)
            return 1
        if args.issue is None and not args.native_id:
            print(f"{prefix} --class needs --native-id", file=sys.stderr)
            return 2
        query = ForgeStateQuery(JsonlSnapshotStore(root, forge=forge, repository=repository))
        try:
            if args.issue is not None:
                found = query.issue(args.issue, args.as_of)
            else:
                found = query.state(args.forge_class, args.native_id, args.as_of)
        except SnapshotStoreError as exc:
            print(f"{prefix} {exc}", file=sys.stderr)
            return 1
        except ValueError as exc:
            print(f"{prefix} {exc}", file=sys.stderr)
            return 2
        last = found.last_capture or "never"
        if found.status != ForgeSnapshotInterfaceSupport.STATE_FOUND or found.record is None:
            reason = (
                "was recorded, but first at a later moment"
                if found.status == ForgeSnapshotInterfaceSupport.STATE_BEFORE_FIRST
                else "is not in this snapshot"
            )
            print(
                f"{prefix} the object {reason}; that says nothing about whether it existed"
                f" (latest capture began {last})",
                file=sys.stderr,
            )
            return 1
        record = found.record
        print(json.dumps(record["payload"], indent=2, sort_keys=True))
        print(
            f"{prefix} {record['class']} {record['native_id']} as of {args.as_of}:"
            f" captured_at {record['captured_at']}, seal {record['sha256']}"
            f" (latest capture began {last})",
            file=sys.stderr,
        )
        return 0

    @staticmethod
    def _forge_replay(args: argparse.Namespace) -> int:
        """Restore a snapshot into a Forgejo repository and prove the round trip (#1575).

        Without `--apply` nothing is written and no forge is asked. Exit 0 for a plan, or for a
        replay whose re-capture matches; 1 when it stopped or differs; 2 for bad arguments.
        """
        import json
        from dataclasses import asdict, replace

        from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
        from vibey.infrastructure.gh.repositories.jsonl_snapshot_store import JsonlSnapshotStore
        from vibey.infrastructure.gh.services.forge_replay import ForgeReplay
        from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
        from vibey.infrastructure.gh.services.platform_config import PlatformConfig
        from vibey.infrastructure.gh.services.round_trip_comparison import RoundTripComparison

        prefix = "vibey-gh forge-replay:"
        if args.apply and (args.out is None or not args.repo):
            print(f"{prefix} --apply needs --repo and --out", file=sys.stderr)
            return 2
        root = Path(args.directory)
        try:
            manifest_bytes = (root / ForgeSnapshot.MANIFEST_NAME).read_bytes()
            manifest = json.loads(manifest_bytes)
            forge, repository = manifest["forge"], manifest["repository"]
            source = JsonlSnapshotStore(root, forge=forge, repository=repository)
            cfg = InfrastructureGhConfig.load_config()
            platform = cfg.platform
            if platform.kind != "forgejo":
                platform = PlatformConfig(kind="forgejo")
            selector = args.services.forge_selector()
            adapter = selector.select(
                replace(cfg, platform=replace(platform, repository=args.repo))
            )
            restore = cast("ForgejoForgeInterface", adapter).restore_target(per_page=args.per_page)
            replay = ForgeReplay(adapter, restore)
            plan = replay.plan(source, forge, repository)
        except (SnapshotStoreError, OSError, ValueError, KeyError, TypeError) as exc:
            print(f"{prefix} {root} cannot be replayed: {exc}", file=sys.stderr)
            return 1
        print(
            f"{prefix} {forge} {repository}: {len(plan.labels)} label(s),"
            f" {len(plan.milestones)} milestone(s), {len(plan.tags)} tag(s),"
            f" {len(plan.releases)} release(s), {len(plan.issues)} issue(s),"
            f" {len(plan.change_requests)} change request(s),"
            f" {len(plan.comments)} comment(s), {len(plan.reviews)} review(s)"
        )
        for excluded in plan.exclusions:
            print(f"  not restored: {excluded.subject}: {excluded.reason}")
        if not args.apply:
            print(f"{prefix} dry run, nothing written; --apply writes to the target")
            return 0
        report = replay.replay(plan)
        for excluded in report.exclusions[len(plan.exclusions) :]:
            print(f"  not restored: {excluded.subject}: {excluded.reason}")
        if report.problem:
            print(f"{prefix} stopped, rerun to finish: {report.problem}", file=sys.stderr)
            return 1
        out = Path(args.out)
        try:
            captured = JsonlSnapshotStore(out, forge="forgejo", repository=args.repo)
            again = ForgeSnapshot(restore, captured).capture(classes=list(ForgeReplay.REPLAYED))
            unread = [
                name
                for name in ForgeReplay.REPLAYED
                if again["classes"][name]["status"] != "captured"
            ]
            if unread:
                print(
                    f"{prefix} written, but the target could not be read back: {', '.join(unread)}",
                    file=sys.stderr,
                )
                return 1
            differences = RoundTripComparison().compare(plan, report, captured)
            evidence = {
                "instance": platform.host,
                "source": {"forge": forge, "repository": repository},
                "target": {"forge": "forgejo", "repository": args.repo},
                "captured_at": again["captured_at"],
                "source_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                "target_manifest_sha256": hashlib.sha256(
                    (out / ForgeSnapshot.MANIFEST_NAME).read_bytes()
                ).hexdigest(),
                "mapping": [asdict(item) for item in report.objects],
                "excluded": [asdict(item) for item in report.exclusions],
                "differences": [asdict(item) for item in differences],
            }
            (out / "round-trip.json").write_text(
                json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
        except (SnapshotStoreError, OSError, ValueError) as exc:
            print(f"{prefix} written, but not verified: {exc}", file=sys.stderr)
            return 1
        for found in differences:
            print(
                f"{prefix} DIFFERS {found.forge_class} {found.source_id} {found.field}",
                file=sys.stderr,
            )
        print(f"{prefix} {len(differences)} difference(s); evidence in {out / 'round-trip.json'}")
        return 1 if differences else 0

    @staticmethod
    def _verify_forge_snapshot(root: Path, prefix: str) -> int:
        """Check a snapshot directory against its own seals and manifest (#1570); 0 intact, 1 broken."""
        from vibey.infrastructure.gh.services.snapshot_verifier import SnapshotVerifier

        breaks = SnapshotVerifier(root).verify()
        for found in breaks:
            where = found.forge_class if found.line is None else f"{found.forge_class}:{found.line}"
            print(f"{prefix} BROKEN {where} [{found.kind}] {found.detail}", file=sys.stderr)
        if breaks:
            print(f"{prefix} {root} is not intact: {len(breaks)} break(s)", file=sys.stderr)
            return 1
        print(f"{prefix} {root} is intact")
        return 0

    @staticmethod
    def _corpus_index(args: argparse.Namespace) -> int:
        from vibey.infrastructure.gh.services.corpus_support import CorpusSupport

        cfg = InfrastructureGhConfig.load_config()
        if args.check:
            ok, message = CorpusSupport.check(cfg)
            print(f"vibey-gh corpus-index: {message}", file=None if ok else sys.stderr)
            return 0 if ok else 1
        target = CorpusSupport.write(cfg)
        index = CorpusSupport.build(cfg)
        print(
            f"vibey-gh corpus-index: wrote {target.name} — {len(index['chunks'])} chunk(s)"
            f" across {len(index['documents'])} document(s), corpus"
            f" {index['corpus_sha256'][:12]}…"
        )
        return 0

    @staticmethod
    def _marketplace(
        args: argparse.Namespace, renderer: MarketplaceRendererInterface | None = None
    ) -> int:
        from vibey.infrastructure.gh.models.marketplace_error import MarketplaceError
        from vibey.infrastructure.gh.services.marketplace_renderer import MarketplaceRenderer

        cfg = InfrastructureGhConfig.load_config()
        renderer = renderer or MarketplaceRenderer()
        if args.check:
            ok, message = renderer.check(cfg)
            print(f"vibey-gh marketplace: {message}", file=None if ok else sys.stderr)
            return 0 if ok else 1
        try:
            manifest = renderer.build(cfg)
            target = renderer.write(cfg)
        except MarketplaceError as exc:
            print(f"vibey-gh marketplace: {exc}", file=sys.stderr)
            return 1
        print(
            f"vibey-gh marketplace: wrote {target.relative_to(cfg.root).as_posix()} —"
            f" {len(manifest['plugins'])} plugin(s) from {len(cfg.marketplace.members)}"
            f" member(s) as {manifest['name']!r}"
        )
        return 0

    @staticmethod
    def _push_scope(args: argparse.Namespace) -> int:
        """Judge the refs a pre-push hook was handed: does this push carry code at all?

        Reads git's pre-push standard input. Prints `NO_CODE` on stdout and exits 0 only when
        every ref is the declared `[pr_automation.fallback] heartbeat_ref` and every commit is
        an empty tree with no parents that brings nothing else; the reason goes to stderr so the
        person pushing sees why the heavy stage did not run. Any other push -- or a
        configuration that cannot be read, so that nothing is declared -- prints nothing on
        stdout and exits 1, and the gate runs in full.
        """
        from vibey.infrastructure.gh.services.push_scope import PushScope

        try:
            declared = InfrastructureGhConfig.load_config().pr_automation.fallback.heartbeat_ref
        except (OSError, ValueError) as exc:
            print(f"vibey-gh push-scope: no heartbeat ref could be read ({exc})", file=sys.stderr)
            return 1
        verdict = PushScope(refs=(declared,)).judge((args.services.stdin or sys.stdin).read())
        if verdict.carries_code:
            return 1
        print(
            f"vibey-gh push-scope: {verdict.reason}; nothing for the pre-push gate to judge",
            file=sys.stderr,
        )
        print(PushScope.NO_CODE)
        return 0

    @staticmethod
    def _lane_readiness(cfg: GhConfig) -> LaneReadinessInterface:
        """The sovereign lane's readiness as this machine can read it: the runner `[runners]`
        declares, listed with its own credential, and the model `[pr_automation.fallback]`
        names, read through the fit's sampler. One function so a test can hand `--beat` an exact
        answer instead of a runner and a model endpoint."""
        from vibey.infrastructure.gh.services.ollama_model_sampler import OllamaModelSampler
        from vibey.infrastructure.gh.services.sovereign_lane_readiness import SovereignLaneReadiness
        from vibey.infrastructure.gh.services.sovereign_runner import SovereignRunner

        fallback = cfg.pr_automation.fallback
        runner = SovereignRunner(cfg, home=Path.home(), uid=os.getuid())
        return SovereignLaneReadiness(
            fallback, runner=runner, model=OllamaModelSampler(fallback.base_url)
        )

    @staticmethod
    def _sovereign(args: argparse.Namespace) -> int:
        """Publish or read the sovereign heartbeat (doctrine 8.a).

        `--beat` is what the heartbeat timer runs (`vibey-gh heartbeat install`); the bare form
        is what a workflow runs to decide whether it may schedule the sovereign lane at all.
        `--beat` pushes from the timer's own clone, through that clone's gate, and only when the
        lane can serve -- the runner registered and online, the model endpoint answering -- and
        with `--record` writes what it did for `heartbeat status`. The probe prints its verdict
        and, under Actions, writes `ready=` to `$GITHUB_OUTPUT` so a job `if:` can consume it.
        """
        from vibey.infrastructure.gh.models.readiness import Readiness

        cfg = InfrastructureGhConfig.load_config()
        fallback = cfg.pr_automation.fallback
        held = Cli._guard(args, cfg).hold()
        if args.beat:
            from vibey.infrastructure.gh.services.beat_record import BeatRecord

            now = datetime.now(UTC).timestamp()
            if held is not None:
                # 8.i: the heartbeat keeps beating through the window -- publishing nothing,
                # but recording that it rests and until when, so a liveness check reads rest
                # rather than death (10.f), and exiting 0 so the unit is never marked failed.
                reason = f"resting for the Sabbath until {held.resumes.isoformat()} ({held.basis})"
                if args.record:
                    BeatRecord(now, False, reason, held.resumes.timestamp()).write(
                        Path(args.record)
                    )
                print(f"vibey-gh sovereign: {reason}")
                return 0
            clone, problem = Cli._heartbeat_timer(cfg).clone_dir()
            previous = BeatRecord.read(Path(args.record)) if args.record else None
            ended = previous is not None and previous.resting_until is not None
            # Re-arm what the window held: the workflows once, on the first beat after it; the
            # paused lanes on every beat until each one's resume has succeeded.
            for line in Cli._sabbath_resume(
                cfg,
                None if clone is None else str(clone),
                ended=ended,
                dispatch=args.services.resume_dispatch,
            ):
                print(f"vibey-gh sabbath: {line}")
            if clone is None:
                result = Readiness(False, f"heartbeat withheld: {problem}")
            else:
                result = args.services.sovereign.beat(
                    fallback.heartbeat_ref,
                    readiness=(args.services.lane_readiness or Cli._lane_readiness)(cfg),
                    remote=args.remote,
                    cwd=str(clone),
                )
            if args.record:
                BeatRecord(now, result.ready, result.reason).write(Path(args.record))
        elif held is not None:
            result = Readiness(False, f"resting for the Sabbath until {held.resumes.isoformat()}")
            output = os.environ.get("GITHUB_OUTPUT")
            if output:
                with open(output, "a", encoding="utf-8") as handle:
                    handle.write("ready=false\n")
                    handle.write(f"reason={' '.join(result.reason.split())}\n")
        else:
            if fallback.runs_on and not getattr(args, "host", False):
                # A GitHub-hosted runner cannot be offline, so the heartbeat -- which exists to
                # say whether the operator's own machine is up -- has nothing to answer.
                result = Readiness(
                    True, f"the sovereign lane runs on a GitHub-hosted runner ({fallback.runs_on})"
                )
            else:
                result = args.services.sovereign.probe(
                    fallback.heartbeat_ref,
                    max_age_minutes=fallback.heartbeat_max_age_minutes,
                    remote=args.remote,
                )
            output = os.environ.get("GITHUB_OUTPUT")
            if output:
                with open(output, "a", encoding="utf-8") as handle:
                    handle.write(f"ready={'true' if result.ready else 'false'}\n")
                    # Why, as well as whether: the gate names it when the lane is not offered.
                    # Every reason is this module's own one-line sentence, never forge text.
                    handle.write(f"reason={' '.join(result.reason.split())}\n")
        print(f"vibey-gh sovereign: {result.reason}")
        # A probe that finds no runner is a fact, not a failure: exiting non-zero would
        # turn "the sovereign lane is not available right now" into a red job.
        return 0 if (result.ready or not args.beat) else 1

    @staticmethod
    def _heartbeat_timer(
        cfg: GhConfig,
        service: HeartbeatTimer.ServiceManager | None = None,
        timer: type[HeartbeatTimer] | None = None,
    ) -> HeartbeatTimerInterface:
        """The heartbeat timer as this machine runs it. A module function because argparse
        dispatches to functions, and `heartbeat`, `runner` and `sovereign --beat` all build the
        timer the same way."""
        from vibey.infrastructure.gh.services.heartbeat_timer import HeartbeatTimer

        return (timer or HeartbeatTimer)(cfg, home=Path.home(), uid=os.getuid(), service=service)

    @staticmethod
    def _install_heartbeat(timer: HeartbeatTimerInterface, *, load: bool) -> int:
        """Render and install the heartbeat timer, printing each act; 0 only when it is in place
        (and loaded, with `load`). A module function: `heartbeat install` and `runner install`
        share it, and argparse dispatches to functions."""
        plan, problem = timer.render()
        if plan is None:
            print(f"vibey-gh heartbeat: {problem}", file=sys.stderr)
            return 1
        lines, loaded = timer.install(plan, load=load)
        for line in lines:
            print(line)
        if not loaded:
            return 1
        if not load:
            print("the heartbeat timer was not loaded. Next, in order:")
            for number, step in enumerate(timer.next_steps(plan), start=1):
                print(f"  {number}. {step}")
        return 0

    @staticmethod
    def _heartbeat(
        args: argparse.Namespace, service: HeartbeatTimer.ServiceManager | None = None
    ) -> int:
        """Stand the sovereign heartbeat's timer up from the tree, report on it, or remove it.

        launchd on macOS, a systemd user timer on Linux. Only `install --load` and
        `uninstall --apply` touch the service manager; `service` is the seam tests replace.
        """
        timer = Cli._heartbeat_timer(
            InfrastructureGhConfig.load_config(), service, args.services.heartbeat_timer
        )
        if args.action == "install":
            return Cli._install_heartbeat(timer, load=args.load)
        if args.action == "status":
            lines, healthy = timer.status()
            for line in lines:
                print(line)
            return 0 if healthy else 1
        for line in timer.uninstall(apply=args.apply):
            print(line)
        if not args.apply:
            print("dry run: nothing was changed; pass --apply to do it")
        return 0

    @staticmethod
    def _runner(
        args: argparse.Namespace,
        launchctl: SovereignRunner.Launchctl | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> int:
        """Stand the sovereign review runner up from `[runners]`, or check or remove it (12.c).

        Only `install --load` and `--apply` touch launchd; every other form reads or writes
        files and prints what the operator runs next. `launchctl` is the seam tests replace.
        `install` and `uninstall` do the same for the heartbeat timer, which is what tells the
        gate the runner is there.
        """
        from vibey.infrastructure.gh.services.service_scheduler import ServiceScheduler
        from vibey.infrastructure.gh.services.sovereign_runner import SovereignRunner

        cfg = InfrastructureGhConfig.load_config()
        runner = SovereignRunner(
            cfg, home=Path.home(), uid=os.getuid(), launchctl=launchctl, sleep=sleep
        )
        plan, problem = runner.render()
        if plan is None:
            print(f"vibey-gh runner: {problem}", file=sys.stderr)
            return 1
        if args.action == "check":
            problems = runner.check(plan)
            for line in problems:
                print(line, file=sys.stderr)
            if problems:
                return 1
            print(f"vibey-gh runner: {plan.label} matches the tree and its credential is usable")
            return 0
        if args.action == "install":
            lines, loaded = runner.install(plan, load=args.load)
            for line in lines:
                print(line)
            if not loaded:
                return 1
            if not args.load:
                print("nothing was loaded. Next, in order:")
                print(
                    f"  0. create a fine-grained token: repository {plan.repository} only,"
                    f" {SovereignRunner.PAT_PERMISSION} (docs/runbooks/sovereign-review-runner.md)"
                )
                for number, step in enumerate(runner.next_steps(plan), start=1):
                    print(f"  {number}. {step}")
            # The runner is finished above whatever happens here; a heartbeat that cannot be
            # installed is reported on its own, with what to do next, and the exit status says
            # the lane will not be offered yet (10.f).
            print("the heartbeat timer:")
            if (
                Cli._install_heartbeat(
                    Cli._heartbeat_timer(cfg, launchctl, args.services.heartbeat_timer),
                    load=args.load,
                )
                == 0
            ):
                return 0
            done = "installed and loaded" if args.load else "installed"
            print(
                f"vibey-gh runner: the runner is {done}, but its heartbeat timer is not, so the"
                " gate will not offer the sovereign lane yet. Fix what is named above, then run"
                f" `vibey-gh heartbeat install{' --load' if args.load else ''}`"
                " (docs/runbooks/sovereign-review-runner.md).",
                file=sys.stderr,
            )
            return 1
        if args.action == "cleanup":
            if plan.scheduler == ServiceScheduler.SYSTEMD:
                print(
                    "vibey-gh runner: cleanup looks for launchd agents only; stray systemd"
                    " units are not checked",
                    file=sys.stderr,
                )
                return 1
            lines = runner.remove(runner.strays(plan), apply=args.apply)
        else:
            lines = runner.uninstall(plan, apply=args.apply)
            lines += Cli._heartbeat_timer(cfg, launchctl, args.services.heartbeat_timer).uninstall(
                apply=args.apply
            )
        for line in lines:
            print(line)
        if not args.apply:
            print("dry run: nothing was changed; pass --apply to do it")
        return 0

    @staticmethod
    def _fit(args: argparse.Namespace) -> int:
        from pathlib import Path

        from vibey.infrastructure.gh.services.fit_loop import FitLoop
        from vibey.infrastructure.gh.services.ollama_model_sampler import OllamaModelSampler

        # The runner the model is read from: --base-url, else VIBEY_OLLAMA_URL, else the one
        # the local review is configured to call -- so the fit describes the runner it gates.
        base_url = OllamaModelSampler.resolve_base_url(
            args.base_url,
            fallback=InfrastructureGhConfig.load_config().pr_automation.fallback.base_url,
        )
        machine = args.services.fit_support.sample_machine()
        model = args.services.fit_support.sample_model(args.model, base_url)
        # The decision is recorded with everything needed to re-derive it, and prior
        # observations in the journal inform this projection — which is what makes repeated
        # Unless --no-journal:
        # --journal, else VIBEY_GH_FIT_JOURNAL, else ~/.local/state/vibey-gh/fit.jsonl.
        if args.no_journal:
            journal = None
        elif args.journal:
            journal = Path(args.journal)
        else:
            journal = FitLoop.default_journal()
        loop = FitLoop(args.model, journal=journal, base_url=base_url)
        loop.replay()
        if args.observed_seconds is not None:
            loop.observe(
                payload_bytes=args.payload_bytes,
                elapsed_s=args.observed_seconds,
                concurrent=max(args.queue, 1),
            )
        verdict = loop.admit(
            payload_bytes=args.payload_bytes,
            deadline_s=args.deadline,
            queue_depth=args.queue,
            machine=machine,
            model=model,
        )
        print(
            f"vibey-gh fit: machine {machine.total_gb} GB total, {machine.free_gb} GB free,"
            f" swap {machine.swap_used_gb}/{machine.swap_total_gb} GB —"
            f" {machine.available_gb} GB available"
        )
        if not machine.readable:
            print(
                "vibey-gh fit: machine memory could not be read — that reading is unknown, not empty"
            )
        if model is None:
            print(
                f"vibey-gh fit: model {args.model} could not be read from the runner at {base_url}"
            )
        else:
            print(
                f"vibey-gh fit: model {model.name} {model.size_gb} GB, context {model.context_length}"
                + ("" if model.resident else " — not loaded; size is its weights on disk")
            )
        print(f"vibey-gh fit: {verdict.verdict.upper()} — {verdict.reason}")
        if journal is not None:
            print(f"vibey-gh fit: journal {journal}")
        if verdict.headroom_gb:
            print(f"vibey-gh fit: headroom wanted: {verdict.headroom_gb} GB")
        for note in verdict.notes:
            print(f"vibey-gh fit: note — {note}")
        advice = loop.recommendation()
        if advice:
            print(f"vibey-gh fit: ACTION NEEDED — {advice}")
        return 0 if verdict.ok else 1

    @staticmethod
    def _slots(args: argparse.Namespace) -> int:
        # Module-level like every other handler here: argparse dispatches through
        # `set_defaults(func=...)`. It only resolves configuration; the work is `SlotCommands`'
        # (ADR-0016).
        cfg = InfrastructureGhConfig.load_config()
        commands = args.services.slot_commands(
            cfg.local_models,
            fallback_model=cfg.pr_automation.fallback.model,
            fallback_url=cfg.pr_automation.fallback.base_url,
        )
        return int(getattr(commands, args.slots_action)(args))

    @staticmethod
    def _estimate(
        args: argparse.Namespace, *, probes: EstimateProbesInterface | None = None
    ) -> int:
        # Module-level like every other handler in this file: argparse dispatches through
        # `set_defaults(func=...)`. It only resolves configuration and prints; the estimate
        # itself is `OperationEstimator`'s (ADR-0016).
        from vibey.infrastructure.gh.services.estimate_probes import EstimateProbes
        from vibey.infrastructure.gh.services.feasibility_evaluator import FeasibilityEvaluator
        from vibey.infrastructure.gh.services.fit_loop import FitLoop
        from vibey.infrastructure.gh.services.ollama_model_sampler import OllamaModelSampler
        from vibey.infrastructure.gh.services.pipeline import Pipeline

        cfg = InfrastructureGhConfig.load_config()
        try:
            pipeline = Pipeline.from_config(cfg.estimate)
            evaluator = FeasibilityEvaluator(report_first=cfg.estimate.report_first)
        except ValueError as exc:
            print(f"vibey-gh estimate: {exc}", file=sys.stderr)
            return 2
        # The same runner and model the local lane uses, unless told otherwise: --base-url,
        # else VIBEY_OLLAMA_URL, else [pr_automation.fallback] base_url; --model, else
        # [estimate] model, else [pr_automation.fallback] model.
        base_url = OllamaModelSampler.resolve_base_url(
            args.base_url, fallback=cfg.pr_automation.fallback.base_url
        )
        model = args.model or cfg.estimate.model or cfg.pr_automation.fallback.model
        # The fit loop's own observations inform the duration and are never written here;
        # the hardware series appends its own sample lines to the same journal.
        if args.no_journal:
            journal = None
        elif args.journal:
            journal = Path(args.journal)
        else:
            journal = FitLoop.default_journal()
        try:
            measured_by = (probes or EstimateProbes()).build(
                cfg, stage_names=pipeline.names, journal=journal
            )
        except ValueError as exc:
            print(f"vibey-gh estimate: {exc}", file=sys.stderr)
            return 2
        billing_reference = Path(args.billing_ledger or cfg.estimate.forecast_billing_ledger)
        billing_ledger = (
            billing_reference if billing_reference.is_absolute() else cfg.root / billing_reference
        )
        estimator = args.services.operation_estimator(
            model,
            base_url=base_url,
            offline=cfg.estimate.offline and not args.online,
            journal=journal,
            pipeline=pipeline,
            evaluator=evaluator,
            probes=measured_by,
            billing_ledger=billing_ledger,
            billing_cycle=args.cycle,
            phi_fit=Cli._phi_fit(cfg),
        )
        try:
            result = estimator.estimate(
                args.operation, start=args.start, payload_bytes=args.payload_bytes
            )
            if args.record_run:
                Cli._predict(args.record_run, result, cfg, base_seconds=args.base_seconds)
        except (OSError, TypeError, ValueError) as exc:
            print(f"vibey-gh estimate: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(result.as_dict(), indent=2, sort_keys=True, ensure_ascii=False))
        else:
            print("\n".join(result.lines()))
        return int(result.exit_code)

    @staticmethod
    def _positive_seconds(text: str) -> float:
        value = float(text)
        if not (value > 0 and math.isfinite(value)):
            raise argparse.ArgumentTypeError(f"must be a positive number of seconds: {text}")
        return value

    @staticmethod
    def _phi_fit(cfg: GhConfig) -> PhiFit:
        """φ fitted from the prediction ledger; one that cannot be read grades nothing."""
        from dataclasses import replace

        from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger
        from vibey.infrastructure.gh.services.phi_fitter import PhiFitter

        fitter = PhiFitter(
            min_graded_runs=cfg.estimate.phi_min_graded_runs,
            min_varied=cfg.estimate.phi_min_varied,
            ridge=cfg.estimate.phi_ridge,
            floor=cfg.estimate.forecast_phi_floor,
            epsilon=cfg.estimate.forecast_phi_epsilon,
        )
        try:
            pairs = PredictionLedger().pairs(cfg.root / cfg.estimate.prediction_ledger)
        except (OSError, TypeError, ValueError, KeyError) as exc:
            empty = fitter.fit(())
            return replace(
                empty, reason=f"{empty.reason}: the prediction ledger is unreadable ({exc})"
            )
        return fitter.fit(pairs)

    @staticmethod
    def _predict(
        run: str, estimate: OperationEstimate, cfg: GhConfig, *, base_seconds: float | None = None
    ) -> None:
        """Keep what was predicted for `run`, for `grade-run` to judge."""
        from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
        from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger

        PredictionLedger().predict(
            FeasibilityPrediction(
                run=run,
                operation=estimate.operation,
                start=estimate.start,
                stages=tuple(stage.name for stage in estimate.stages),
                verdict=estimate.verdict.verdict,
                blocked_at=estimate.verdict.blocked_at,
                confidence=estimate.verdict.confidence,
                recorded_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                coordinates=tuple(
                    (c.name, c.value) for c in estimate.state.coordinates if c.value is not None
                ),
                base_seconds=base_seconds,
            ),
            cfg.root / cfg.estimate.prediction_ledger,
        )

    @staticmethod
    def _grade_run(args: argparse.Namespace) -> int:
        """Record what a predicted run did, and say how the prediction turned out."""
        from vibey.infrastructure.gh.models.run_outcome import RunOutcome
        from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger
        from vibey.infrastructure.gh.services.prediction_grader import PredictionGrader

        cfg = InfrastructureGhConfig.load_config()
        path = cfg.root / cfg.estimate.prediction_ledger
        ledger, grader = PredictionLedger(), PredictionGrader()
        try:
            ledger.record_outcome(
                RunOutcome(
                    run=args.run,
                    failed_at=args.failed_at,
                    source=args.source,
                    recorded_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                    elapsed_seconds=args.seconds,
                ),
                path,
            )
            pairs = ledger.pairs(path)
        except (OSError, TypeError, ValueError) as exc:
            print(f"vibey-gh grade-run: {exc}", file=sys.stderr)
            return 2
        for prediction, outcome in pairs:
            if prediction.run == args.run:
                print(f"vibey-gh grade-run: {args.run}: {grader.grade(prediction, outcome)}")
        print(f"vibey-gh grade-run: {grader.describe(grader.tally(pairs))}")
        return 0

    @staticmethod
    def _run_stage(args: argparse.Namespace) -> int:
        """Run one stage of a predicted run; its exit code is the observation."""
        from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger
        from vibey.infrastructure.gh.services.prediction_grader import PredictionGrader
        from vibey.infrastructure.gh.services.stage_runner import StageRunner

        cfg = InfrastructureGhConfig.load_config()
        path = cfg.root / cfg.estimate.prediction_ledger
        command = args.stage_command
        command = command[1:] if command[:1] == ["--"] else command
        try:
            code = StageRunner().run(args.run, args.stage, command, path)
            pairs = PredictionLedger().pairs(path)
        except (OSError, TypeError, ValueError) as exc:
            print(f"vibey-gh run-stage: {exc}", file=sys.stderr)
            return 2
        # On stderr: stdout belongs to the stage's own command.
        grader = PredictionGrader()
        for prediction, outcome in pairs:
            if prediction.run == args.run:
                grade = grader.grade(prediction, outcome)
                print(f"vibey-gh run-stage: {args.run}: {grade}", file=sys.stderr)
        print(f"vibey-gh run-stage: {grader.describe(grader.tally(pairs))}", file=sys.stderr)
        return code

    @staticmethod
    def _forecast(args: argparse.Namespace) -> int:
        """Refresh the append-only delivery estimate and its human report."""
        from dataclasses import replace

        from vibey.infrastructure.gh.models.phi_config import PhiConfig
        from vibey.infrastructure.gh.repositories.delivery_estimate_ledger import (
            DeliveryEstimateLedger,
        )
        from vibey.infrastructure.gh.repositories.prediction_ledger import PredictionLedger
        from vibey.infrastructure.gh.services.billing_ledger_reader import BillingLedgerReader
        from vibey.infrastructure.gh.services.delivery_estimator import DeliveryEstimator
        from vibey.infrastructure.gh.services.delivery_source_reader import DeliverySourceReader
        from vibey.infrastructure.gh.services.prediction_grader import PredictionGrader
        from vibey.infrastructure.gh.services.work_history_calculator import WorkHistoryCalculator

        cfg = InfrastructureGhConfig.load_config()
        try:
            platform = replace(cfg.platform, repository=args.repo or cfg.platform.repository)
            forge = ForgeSelector().select(replace(cfg, platform=platform))
            repository, problem = forge.repository_name()
            if problem:
                raise ValueError(problem)
            source = DeliverySourceReader(forge=forge).read(
                repository, root=cfg.root, limit=args.limit
            )
            history = WorkHistoryCalculator(cfg.estimate.forecast_size_weights).calculate(source)
            billing_reference = Path(args.billing_ledger or cfg.estimate.forecast_billing_ledger)
            billing_path = (
                billing_reference
                if billing_reference.is_absolute()
                else cfg.root / billing_reference
            )
            billing = BillingLedgerReader().read(billing_path)
            billing_problems = tuple(
                problem.replace(str(billing_path), str(billing_reference))
                for problem in billing.problems
            )
            ledger = DeliveryEstimateLedger()
            ledger_path = (
                Path(args.record) if args.record else cfg.root / cfg.estimate.forecast_ledger
            )
            prior_records = ledger.read(ledger_path) if not args.no_record else ()
            state = Cli._forecast_state(args.materials)
            estimator = DeliveryEstimator(
                phi=PhiConfig(
                    floor=cfg.estimate.forecast_phi_floor,
                    epsilon=cfg.estimate.forecast_phi_epsilon,
                    exponent=cfg.estimate.forecast_phi_exponent,
                    unknown_factor=cfg.estimate.forecast_phi_unknown_factor,
                )
            )
            at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            forecast = estimator.calculate(
                history,
                billing.usage,
                state=state,
                recorded_at=at,
                source_fingerprint=source.fingerprint,
                prior_records=prior_records,
                assumptions=(
                    f"repository={repository}",
                    f"source_revision={source.source_revision}",
                    f"billing_ledger={billing_reference}",
                ),
                problems=(*source.problems, *billing_problems),
                phi_fit=Cli._phi_fit(cfg),
            )
            forecast = replace(
                forecast,
                publish_billing=cfg.estimate.forecast_publish_billing,
                billing_problems=billing_problems,
            )
            grader = PredictionGrader()
            track = grader.tally(
                PredictionLedger().pairs(cfg.root / cfg.estimate.prediction_ledger)
            )
            if not args.no_record:
                ledger.record(forecast, ledger_path)
            report_path = (
                Path(args.report) if args.report else cfg.root / cfg.estimate.forecast_report
            )
            if not args.no_report:
                ledger.write_report(forecast, report_path, grader.describe(track))
            summary = Path(args.summary) if args.summary else Cli._summary_path()
            if summary is not None:
                summary.parent.mkdir(parents=True, exist_ok=True)
                summary.write_text("\n".join(forecast.published_lines()) + "\n", encoding="utf-8")
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            print(f"vibey-gh forecast: {exc}", file=sys.stderr)
            return 1
        if args.json:
            document = {**forecast.as_dict(), "feasibility_predictions": track.to_dict()}
            print(json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False))
        else:
            print("\n".join(forecast.lines()))
        return 1 if args.strict and forecast.problems else 0

    @staticmethod
    def _forecast_state(path: Path | None) -> StateVector:
        from vibey.infrastructure.gh.models.coordinate import Coordinate
        from vibey.infrastructure.gh.services.state_vector import StateVector

        if path is None:
            return StateVector.unknown()
        document = json.loads(path.read_text(encoding="utf-8"))
        rows = document.get("materials") if isinstance(document, dict) else document
        if not isinstance(rows, list):
            raise TypeError("materials input must be a list or an object with a materials list")
        measurements = []
        for row in rows:
            if not isinstance(row, dict):
                raise TypeError("each material reading must be an object")
            coordinate = row.get("coordinate")
            if not isinstance(coordinate, str) or coordinate.count(".") != 1:
                raise ValueError("each material reading needs coordinate='material.property'")
            material, prop = coordinate.split(".")
            raw_value = row.get("value")
            value = None if raw_value is None else float(raw_value)
            measurements.append(
                Coordinate(
                    material,
                    prop,
                    value,
                    str(row.get("source", "provided by --materials")),
                    float(row["measured_at"]) if row.get("measured_at") is not None else None,
                )
            )
        return StateVector.unknown().with_measurements(measurements)

    @staticmethod
    def _summary_path() -> Path | None:
        value = os.environ.get("GITHUB_STEP_SUMMARY", "")
        return Path(value) if value else None

    @staticmethod
    def _doctor(args: argparse.Namespace) -> int:
        from vibey.infrastructure.gh.services.finding import Finding

        findings = Finding.diagnose(root=None)
        for f in findings:
            print(
                f"  {f.severity}: {f.message}",
                file=sys.stderr if f.severity == "error" else sys.stdout,
            )
        errors = sum(1 for f in findings if f.severity == "error")
        if errors:
            print(
                f"vibey-gh doctor: {errors} problem(s) that will break the automation",
                file=sys.stderr,
            )
            return 1
        # An "info" finding is printed above but is not a warning, so it is not counted as one.
        warnings = sum(1 for f in findings if f.severity == "warning")
        if warnings:
            print(f"vibey-gh doctor: no blockers; {warnings} warning(s)")
        else:
            print("vibey-gh doctor: the automation should function")
        return 0

    @staticmethod
    def _paper_provenance(
        args: argparse.Namespace, reader: RevisionReaderInterface | None = None
    ) -> Provenance | None:
        """The article's provenance from the flags and, with `--provenance`, from git and the clock.

        Nothing here is typed by a person: the revision and its commit time come from the
        checkout (or the `--revision` the workflow already holds), the render time from the
        clock, and the names, addresses and links from configuration.
        """
        from vibey.infrastructure.gh.models.provenance import Provenance

        if not args.provenance:
            return None
        selected = reader if reader is not None else args.services.revision_reader(Path.cwd())
        sha, committed_at, committed_unix = selected.read(args.revision or "HEAD")
        now = datetime.now(UTC).replace(microsecond=0)
        return Provenance(
            author=args.author,
            email=args.email,
            affiliation=args.affiliation,
            author_url=args.author_url,
            site_url=args.site,
            repository_url=args.repository,
            revision=sha,
            committed_at=committed_at,
            committed_unix=committed_unix,
            rendered_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            rendered_unix=int(now.timestamp()),
        )

    @staticmethod
    def _paper(args: argparse.Namespace, reader: RevisionReaderInterface | None = None) -> int:
        from vibey.infrastructure.gh.models.docx_error import DocxError
        from vibey.infrastructure.gh.models.paper_error import PaperError
        from vibey.infrastructure.gh.services.paper import Paper

        out = Path(args.output)
        source = Path(args.source)
        output_format = args.format or ("docx" if out.suffix.casefold() == ".docx" else "tex")
        try:
            markdown = source.read_text(encoding="utf-8")
            provenance = Cli._paper_provenance(args, reader)
            out.parent.mkdir(parents=True, exist_ok=True)
            if output_format == "docx":
                Paper.write_docx(
                    markdown,
                    out,
                    author=args.author,
                    journal=args.journal,
                    keywords=args.keywords,
                    provenance=provenance,
                )
                print(f"docx: {out}")
                return 0
            tex = Paper.render_paper(
                markdown,
                author=args.author,
                journal=args.journal,
                keywords=args.keywords,
                provenance=provenance,
            )
        except (PaperError, DocxError, OSError) as error:
            print(f"vibey-gh paper: {error}", file=sys.stderr)
            return 1
        out.write_text(tex, encoding="utf-8")
        print(f"tex: {out}")
        return 0

    @staticmethod
    def _paper_figures(args: argparse.Namespace) -> int:
        """Emit the paper's figures as standalone TeX, or inline their SVG renderings.

        Two halves of one pipeline that a TeX engine sits between. `--emit DIR` writes one
        standalone document per figure plus a manifest; the workflow compiles each with the
        pinned Tectonic and converts the page to SVG. `--inline SVGDIR --output FILE` then
        writes the paper with every rendered figure embedded, for the site and the book.
        """
        from vibey.infrastructure.gh.models.paper_error import PaperError
        from vibey.infrastructure.gh.services.paper import Paper

        source = Path(args.source)
        try:
            markdown = source.read_text(encoding="utf-8")
            found = Paper.figures(markdown)
            if args.emit is not None:
                target = Path(args.emit)
                target.mkdir(parents=True, exist_ok=True)
                manifest = []
                for figure in found:
                    stem = figure.label.replace(":", "-")
                    (target / f"{stem}.tex").write_text(
                        Paper.figure_document(figure), encoding="utf-8"
                    )
                    manifest.append(
                        {
                            "label": figure.label,
                            "file": f"{stem}.tex",
                            "environment": figure.environment,
                        }
                    )
                (target / "manifest.json").write_text(
                    json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
                )
                print(f"figures: {len(manifest)} emitted into {target}")
                return 0
            svg_dir = Path(args.inline)
            rendered = {}
            for figure in found:
                candidate = svg_dir / f"{figure.label.replace(':', '-')}.svg"
                if candidate.is_file():
                    rendered[figure.label] = candidate.read_text(encoding="utf-8")
            output = Path(args.output) if args.output else source
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(Paper.inline_figures(markdown, rendered), encoding="utf-8")
            missing = [f.label for f in found if f.label not in rendered]
            print(f"figures: {len(rendered)} of {len(found)} inlined into {output}")
            if missing:
                print("figures without a rendering, kept as source: " + ", ".join(missing))
        except (PaperError, OSError) as error:
            print(f"vibey-gh paper-figures: {error}", file=sys.stderr)
            return 1
        return 0

    @staticmethod
    def _book(args: argparse.Namespace) -> int:
        from vibey.infrastructure.gh.models.book_error import BookError
        from vibey.infrastructure.gh.models.docx_error import DocxError
        from vibey.infrastructure.gh.services.book import Book
        from vibey.infrastructure.gh.services.print_interior import PrintInterior

        meta = {
            "title": args.title,
            "author": args.author,
            "subtitle": args.subtitle,
            "publisher": args.publisher,
            "description": args.description,
            "language": args.language,
            "edition": args.edition,
            "identifier": args.identifier,
            "date": args.date,
        }
        # Only the layout flags actually given: an absent one is the interior's own default,
        # so the defaults live in one place and are not restated here.
        layout = {
            name: getattr(args, name)
            for name in (
                "margin_top",
                "margin_bottom",
                "margin_outside",
                "gutter",
                "font_size",
                "line_height",
                "font_family",
                "code_font_family",
                "running_head_length",
            )
            if getattr(args, name) is not None
        }
        try:
            if args.trim is not None:
                layout["trim_width"], layout["trim_height"] = PrintInterior.parse_trim(args.trim)
            written = Book.build_book(
                site_dir=Path(args.site_dir),
                config_text=Path(args.config_file).read_text(encoding="utf-8"),
                output_dir=Path(args.output_dir),
                meta={k: v for k, v in meta.items() if v},
                interior=PrintInterior(**layout),
            )
        except (BookError, DocxError, OSError) as error:
            print(f"vibey-gh book: {error}", file=sys.stderr)
            return 1
        for kind, path in written.items():
            print(f"{kind}: {path}")
        return 0

    @staticmethod
    def _local_authority(args: argparse.Namespace) -> int:
        from vibey.infrastructure.gh.services.sync_outcome import SyncOutcome

        paths = (
            [Path(p) for p in args.repos]
            if args.repos
            else SyncOutcome.discover(Path(args.root).expanduser())
        )
        if not paths:
            print("vibey-gh local-authority: no repositories found", file=sys.stderr)
            return 1
        protected = tuple(b for b in (args.protected or "").split(",") if b)
        SyncOutcome.run(
            paths,
            interval=args.interval,
            once=args.once,
            protected=protected,
            check=not args.no_check,
        )
        return 0

    @staticmethod
    def _local_triage(args: argparse.Namespace) -> int:
        forwarded: list[str] = []
        if args.issue:
            forwarded += ["--issue", args.issue]
        forwarded += ["--model", args.model] if args.model else []
        forwarded += ["--base-url", args.base_url] if args.base_url else []
        if args.max_chars is not None:
            forwarded += ["--max-chars", str(args.max_chars)]
        if args.timeout is not None:
            forwarded += ["--timeout", str(args.timeout)]
        return int(args.services.local_review.triage(forwarded))

    @staticmethod
    def _local_review(args: argparse.Namespace) -> int:
        forwarded: list[str] = []
        for flag, value in (
            ("--diff", args.diff),
            ("--model", args.model),
            ("--base-url", args.base_url),
            ("--max-chars", args.max_chars),
            ("--timeout", args.timeout),
            ("--role", args.role),
            ("--scope", args.scope),
            ("--context-dir", args.context_dir),
            ("--max-document-chars", args.max_document_chars),
            ("--context-paths", args.context_paths),
            ("--source-dir", args.source_dir),
            ("--max-source-chars", args.max_source_chars),
            ("--context-window", args.context_window),
            ("--reasoning-reserve", args.reasoning_reserve),
            ("--chars-per-token", args.chars_per_token),
            ("--think", args.think),
            ("--max-chunks", args.max_chunks),
            ("--retries", args.retries),
            ("--retry-backoff-seconds", args.retry_backoff_seconds),
            ("--prompt-tokens-per-second", args.prompt_tokens_per_second),
            ("--output-tokens-per-second", args.output_tokens_per_second),
            ("--slot-wait-seconds", args.slot_wait_seconds),
            ("--head-sha", args.head_sha),
            ("--outcome", args.outcome),
        ):
            if value is not None:
                forwarded += [flag, str(value)]
        # A switch, not a value: forwarded only when given, so the configuration decides
        # otherwise.
        if args.split_added_hunks is not None:
            forwarded.append(
                "--split-added-hunks" if args.split_added_hunks else "--no-split-added-hunks"
            )
        return int(args.services.local_review.review(forwarded))

    @staticmethod
    def _review_outcomes(args: argparse.Namespace) -> int:
        reader = args.services.review_outcome_reader(args.repo or "", workflow=args.workflow)
        try:
            table = reader.tabulate(args.runs)
        except (RuntimeError, ValueError) as error:
            print(f"vibey-gh review-outcomes: {error}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(table.as_json(), indent=2))
        else:
            print(table.render(), end="")
        return 0

    @staticmethod
    def _conversation(args: argparse.Namespace) -> int:
        cfg = InfrastructureGhConfig.load_config()
        try:
            if args.action in ("evaluate", "context"):
                talk = args.services.conversation
                fetch = talk.fetch_discussion if args.discussion else talk.fetch_subject
                subject = fetch(args.subject)
                # Resolved, never guessed: an ID naming no comment on this thread or its review
                # is an error here, not a licence to answer the newest comment in its place.
                comment = ConversationThread(subject).comment(args.comment_id or "")
                if args.action == "evaluate":
                    comments = list(subject.get("comments") or [])
                    decision = Conversation.evaluate(
                        comment, subject, cfg, stored=Conversation.parse_state(comments)
                    )
                    print(decision.to_json())
                else:
                    document = Conversation.context(subject, comment, cfg, max_bytes=args.max_bytes)
                    if args.output:
                        args.output.parent.mkdir(parents=True, exist_ok=True)
                        args.output.write_text(document, encoding="utf-8")
                        print(f"vibey-gh: wrote {len(document.encode())} bytes to {args.output}")
                    else:
                        print(document, end="")
            elif args.action == "reply":
                body = Cli._read_text(args.body, args.services.stdin)
                talk = args.services.conversation
                post = talk.reply_to_discussion if args.discussion else talk.reply
                comment_id, problem = post(args.subject, body, cfg)
                if problem:
                    raise RuntimeError(f"could not post the reply: {problem}")
                print(f"vibey-gh: replied on #{args.subject} (comment {comment_id})")
            else:  # record-response
                talk = args.services.conversation
                keep = talk.record_discussion if args.discussion else talk.record
                state = keep(args.subject, Cli._read_json(args.input, args.services.stdin))
                print(json.dumps(asdict(state), sort_keys=True))
        except (OSError, RuntimeError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        return 0

    @staticmethod
    def _read_text(value: str, stdin: TextIO | None = None) -> str:
        """A literal value, the contents of a file at that path, or stdin for `-`."""
        if value == "-":
            return (stdin or sys.stdin).read()
        path = Path(value)
        try:
            is_file = path.is_file()
        except OSError:
            # An inline value may exceed the platform's filename length limit. A failed path
            # probe must not prevent using the value itself.
            is_file = False
        return path.read_text(encoding="utf-8") if is_file else value

    @staticmethod
    def _reconcile(args: argparse.Namespace) -> int:
        cfg = InfrastructureGhConfig.load_config()
        try:
            outcomes = args.services.reconcile.reconcile(cfg, dry_run=args.dry_run)
        except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        stalled = 0
        for outcome in outcomes:
            print(
                f"  #{outcome['pr']} ({outcome['branch']}): {outcome['action']} — {outcome['reason']}"
            )
            # Deciding an action and performing it are different things: a rebase can conflict
            # and abort, a push can be refused by a lease, GitHub can decline an update. Print
            # the decision and the outcome separately, because a decision reported alone reads
            # exactly like a success and hides a branch that never moved.
            if "applied" in outcome and not outcome["applied"]:
                stalled += 1
                print(f"      not applied: {outcome.get('detail', 'no detail reported')}")
            elif outcome.get("deleted") is False:
                print("      branch deletion was refused by GitHub")
        summary = f"vibey-gh: reconciled {len(outcomes)} open pull request(s)"
        if stalled:
            summary += f"; {stalled} action(s) did not take effect"
        print(summary)
        return 0

    @staticmethod
    def _rulesets(args: argparse.Namespace) -> int:
        if args.check:
            return int(args.services.ruleset_drift.dispatch(args))
        cfg = InfrastructureGhConfig.load_config()
        try:
            outcomes = args.services.diff.reconcile(cfg, dry_run=args.dry_run)
        except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        for outcome in outcomes:
            state = "changed" if outcome["changed"] else "current"
            note = ""
            if outcome["unexpected_rules"]:
                note = f" — unexpected rule(s) preserved: {', '.join(outcome['unexpected_rules'])}"
            if outcome.get("removed_rules"):
                note += f" — removed rule(s): {', '.join(outcome['removed_rules'])}"
            print(f"  {outcome['ruleset']} ({outcome['branch']}): {state}{note}")
        # Report what was observed, not what was attempted (12.e): a dry run applies nothing,
        # and only a ruleset the forge accepted counts as applied.
        changed = sum(1 for outcome in outcomes if outcome["changed"])
        if args.dry_run:
            print(
                f"vibey-gh: dry run: {changed} of {len(outcomes)} ruleset(s) would change; "
                "nothing applied"
            )
        else:
            applied = sum(1 for outcome in outcomes if outcome["applied"])
            print(f"vibey-gh: reconciled {len(outcomes)} ruleset(s); applied {applied}")
        return 0

    @staticmethod
    def _surface(args: argparse.Namespace) -> int:
        try:
            arguments = json.loads(args.arguments)
            if not isinstance(arguments, list):
                raise TypeError("arguments must be a JSON array")
            capability_exit = 0
            if args.cmd == "api":
                status, payload = args.services.surfaces.api_dispatch(
                    "POST",
                    f"/v1/capabilities/{args.capability}",
                    json.dumps({"arguments": arguments}).encode(),
                )
                if status == 200:
                    capability_exit = int(payload["exit_code"])
            elif args.cmd == "mcp":
                payload = args.services.surfaces.mcp_dispatch(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {"name": args.capability, "arguments": {"arguments": arguments}},
                    }
                )
                status = 200 if "result" in payload else 400
                if status == 200:
                    result_text = payload["result"]["content"][0]["text"]
                    capability_exit = int(json.loads(result_text)["exit_code"])
            elif args.cmd == "sdk":
                result = args.services.surfaces.invoke(args.capability, arguments)
                status, payload = 200, result.as_dict()
                capability_exit = result.exit_code
            else:
                secret = os.environ.get("VIBEY_GH_WEBHOOK_SECRET", "").encode()
                body = json.dumps({"capability": args.capability, "arguments": arguments}).encode()
                signature = (
                    "sha256="
                    + __import__("hmac").new(secret, body, __import__("hashlib").sha256).hexdigest()
                )
                state_dir = Path(
                    os.environ.get(
                        "VIBEY_GH_WEBHOOK_STATE_DIR",
                        str(
                            InfrastructureGhConfig.load_config().root
                            / ".vibey-gh"
                            / "webhook-deliveries"
                        ),
                    )
                )
                status, payload = WebhookDispatcher(
                    secret, args.services.surfaces.invoke, state_dir
                ).dispatch(args.delivery, signature, body)
                if status == 200:
                    capability_exit = int(payload["exit_code"])
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            print(f"vibey-gh: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(payload, sort_keys=True))
        return capability_exit if status == 200 else 1

    @staticmethod
    def main(argv: list[str] | None = None, *, services: CliServices | None = None) -> int:
        BranchTracer.enable()
        parser = argparse.ArgumentParser(prog="vibey-gh", description=__doc__)
        sub = parser.add_subparsers(dest="cmd", required=True)

        c = sub.add_parser("check", help="verify hooks and fingerprints")
        c.add_argument("--apply", action="store_true", help="add missing file headers")
        c.add_argument(
            "--commits", metavar="RANGE", help="also check commit trailers, e.g. main..HEAD"
        )
        c.add_argument("--quiet", action="store_true", help="exit status only, for hooks")
        c.add_argument(
            "--ci",
            action="store_true",
            help="skip the local core.hooksPath check, which no runner can satisfy",
        )
        c.set_defaults(func=Cli._check)

        i = sub.add_parser("install", help="install the git hooks")
        i.add_argument(
            "--hooks-only",
            action="store_true",
            help="write only the git hooks, leaving workflows and other managed files as they are",
        )
        i.set_defaults(func=Cli._install)

        st = sub.add_parser(
            "setup",
            help="take a fresh clone to a working contributor environment, in one idempotent command",
            description=(
                "Take a fresh clone to a working contributor environment: sync the environment, "
                "install the pre-commit framework's hooks and then the provenance hooks, check the "
                "test database, and finish with `vibey doctor` (advisory). Safe to re-run. It never "
                "overwrites a core.hooksPath it did not set, and never creates a PostgreSQL role, "
                "password or ~/.pgpass."
            ),
        )
        st.add_argument(
            "--postgres",
            action="store_true",
            help="also install a local PostgreSQL server; a role, password and ~/.pgpass are never created",
        )
        st.add_argument(
            "--skip-doctor", action="store_true", help="do not finish by running `vibey doctor`"
        )
        st.add_argument(
            "--check",
            action="store_true",
            help="report the state of each step and change and run nothing",
        )
        st.set_defaults(func=Cli._setup)

        v = sub.add_parser("version", help="derive the version to release")
        v.add_argument(
            "--config",
            type=Path,
            metavar="PATH",
            help="derive against an alternate configuration — a second distribution this "
            "repository publishes. Repository-root-relative, and it does not move the root.",
        )
        v.add_argument("--since", default="origin/main")
        v.add_argument("--dev", metavar="BUILD", help="print <release>.dev<BUILD> instead")
        v.add_argument("--apply", action="store_true")
        v.add_argument("--explain", action="store_true")
        v.set_defaults(func=Cli._version)

        for name, attr in (("trailer", "trailer"), ("trailer-key", "trailer_key")):
            p = sub.add_parser(name, help=f"print the {name}")
            p.set_defaults(
                func=lambda a, _attr=attr: (
                    print(getattr(InfrastructureGhConfig.load_config(), _attr)),
                    0,
                )[1]
            )

        conventional = sub.add_parser(
            "conventional-message", help="normalize a commit message to Conventional Commits"
        )
        conventional.add_argument("--file", type=Path, help="rewrite this commit-message file")
        conventional.set_defaults(func=Cli._conventional_message)

        provenance_message = sub.add_parser(
            "provenance-message", help="normalize a commit subject and add the provenance trailer"
        )
        provenance_message.add_argument(
            "--file", type=Path, help="rewrite this commit-message file"
        )
        provenance_message.set_defaults(func=Cli._provenance_message)

        conventional_check = sub.add_parser(
            "conventional-check", help="verify Conventional Commit subjects in a range"
        )
        conventional_check.add_argument("--commits", required=True, metavar="RANGE")
        conventional_check.set_defaults(func=Cli._conventional_check)

        provenance_check = sub.add_parser(
            "provenance-check", help="verify provenance trailers in a commit range"
        )
        provenance_check.add_argument("--commits", required=True, metavar="RANGE")
        provenance_check.set_defaults(func=Cli._provenance_check)

        sab = sub.add_parser("sabbath", help="the Sabbath window on this host (sub-doctrine 8.i)")
        sab.add_argument("action", choices=("status", "register-lane", "resume"))
        sab.add_argument("--name", help="register-lane: the paused lane's name")
        sab.add_argument("--cwd", help="register-lane: where its resume command runs")
        sab.add_argument(
            "--dispatch",
            action="store_true",
            help="resume: also re-fire the held merge train and promotion",
        )
        sab.add_argument(
            "resume_command",
            nargs="*",
            help="register-lane: the command that resumes the lane, after --",
        )
        sab.set_defaults(func=Cli._sabbath)

        m = sub.add_parser("merge-train", help="merge every ready pull request")
        m.add_argument("--method", default="squash", choices=("squash", "rebase", "merge"))
        m.add_argument("--pr", type=int, help="evaluate only this pull request")
        m.add_argument("--dry-run", action="store_true")
        m.add_argument(
            "--label",
            default=Verdict.NEEDS_REVIEW_LABEL,
            help="label applied to a pull request held for the owner's review; "
            "pass an empty string to apply none",
        )
        m.add_argument(
            "--summary",
            metavar="FILE",
            help="write a markdown table here (default: $GITHUB_STEP_SUMMARY)",
        )
        # A flag and never a configuration key: a declared default-on would re-enable the
        # bypass for every unattended caller (CI, the storm tools). ADR-0053, sub-doctrine 12.d.
        m.add_argument(
            "--admin-fallback",
            action="store_true",
            help="retry a merge GitHub refuses with `gh pr merge --admin`, bypassing the "
            "ruleset. Off by default; for a person at the keyboard, for this run only. "
            "Unattended callers must never pass it",
        )
        m.set_defaults(func=Cli._merge_train)

        automation = sub.add_parser(
            "pr-automation", help="evaluate and persist event-driven PR automation state"
        )
        automation_sub = automation.add_subparsers(dest="action", required=True)
        evaluate = automation_sub.add_parser("evaluate", help="classify one exact PR head")
        evaluate.add_argument("--pr", type=int, required=True)
        evaluate.add_argument("--head-sha", required=True)
        evaluate.set_defaults(func=Cli._pr_automation)
        ready = automation_sub.add_parser(
            "ready-draft", help="mark an exact stable draft head ready for review"
        )
        ready.add_argument("--pr", type=int, required=True)
        ready.add_argument("--head-sha", required=True)
        ready.set_defaults(func=Cli._pr_automation)
        budget = automation_sub.add_parser(
            "repair-budget",
            help="report how many of the bounded repair attempts this pull request has left",
        )
        budget.add_argument("--pr", type=int, required=True)
        budget.set_defaults(func=Cli._pr_automation)
        for command in ("record-review", "record-repair"):
            record = automation_sub.add_parser(command, help=f"persist a structured {command[7:]}")
            record.add_argument("--pr", type=int, required=True)
            record.add_argument("--input", required=True, help="JSON object, file, or - for stdin")
            record.set_defaults(func=Cli._pr_automation)
        combine = automation_sub.add_parser(
            "combine",
            help="compose one review verdict from the lane or lanes that answered it",
        )
        combine.add_argument(
            "--paid",
            default="",
            help=(
                "the paid reviewer's answer: JSON object, file, or -; empty when it returned"
                " nothing, and always empty with --half none"
            ),
        )
        combine.add_argument(
            "--half",
            required=True,
            choices=ReviewComposer.PAID_HALVES,
            help=(
                "what the paid reviewer answered: the full schema, the wider half alone, or"
                " 'none' when no paid review is declared and the sovereign verdict is the whole"
                " review (8.b)"
            ),
        )
        combine.add_argument(
            "--sovereign",
            default="",
            help=(
                "the sovereign lane's verdict (JSON object or file): its diff half, required with"
                " --half requires-wider-context; its whole review, required with --half none;"
                " empty when that lane produced none"
            ),
        )
        combine.add_argument("--head-sha", required=True)
        combine.set_defaults(func=Cli._pr_automation)
        mirror = automation_sub.add_parser(
            "mirror-fork", help="open a repository-owned replacement for a fork PR"
        )
        mirror.add_argument("--pr", type=int, required=True)
        mirror.set_defaults(func=Cli._pr_automation)
        heal = automation_sub.add_parser(
            "self-heal", help="refill an exhausted repair budget, itself bounded"
        )
        heal.add_argument(
            "--pr", type=int, help="one pull request; omit to sweep every exhausted one"
        )
        heal.set_defaults(func=Cli._pr_automation)
        labels = automation_sub.add_parser(
            "ensure-labels", help="create or update automation labels"
        )
        labels.set_defaults(func=Cli._pr_automation)

        issues = sub.add_parser(
            "issue-automation", help="evaluate issues and persist autonomous solution state"
        )
        issues_sub = issues.add_subparsers(dest="action", required=True)
        issue_evaluate = issues_sub.add_parser("evaluate", help="classify one issue")
        issue_evaluate.add_argument("--issue", type=int, required=True)
        issue_evaluate.set_defaults(func=Cli._issue_automation)
        issue_context = issues_sub.add_parser(
            "context", help="render one issue as a bounded, explicitly untrusted briefing"
        )
        issue_context.add_argument("--issue", type=int, required=True)
        issue_context.add_argument("--output", type=Path, help="write here instead of stdout")
        issue_context.add_argument(
            "--max-bytes", type=int, default=IssueAutomation.DEFAULT_CONTEXT_BYTES
        )
        issue_context.set_defaults(func=Cli._issue_automation)
        issue_record = issues_sub.add_parser(
            "record-solution", help="persist a structured solution attempt"
        )
        issue_record.add_argument("--issue", type=int, required=True)
        issue_record.add_argument(
            "--input", required=True, help="JSON object, file, or - for stdin"
        )
        issue_record.set_defaults(func=Cli._issue_automation)
        issue_list = issues_sub.add_parser(
            "list-eligible", help="every open issue a recovery sweep should dispatch"
        )
        issue_list.set_defaults(func=Cli._issue_automation)
        issue_labels = issues_sub.add_parser(
            "ensure-labels", help="create or update issue automation labels"
        )
        issue_labels.set_defaults(func=Cli._issue_automation)

        issue_triage_parser = sub.add_parser(
            "issue-triage", help="classify and order all open issues"
        )
        triage_sub = issue_triage_parser.add_subparsers(dest="action", required=True)
        triage_sweep = triage_sub.add_parser("sweep", help="reconcile every open issue")
        triage_sweep.set_defaults(func=Cli._issue_triage)
        for action, help_text in (
            ("bump", "promote an issue above ordinary priority"),
            ("unbump", "remove an issue promotion"),
        ):
            triage_command = triage_sub.add_parser(action, help=help_text)
            triage_command.add_argument("--issue", type=int, required=True)
            triage_command.set_defaults(func=Cli._issue_triage)
        triage_labels = triage_sub.add_parser("ensure-labels", help="create triage labels")
        triage_labels.set_defaults(func=Cli._issue_triage)

        release = sub.add_parser(
            "github-release", help="idempotently create an immutable version tag and GitHub Release"
        )
        release.add_argument("--target", required=True, help="exact main commit SHA to tag")
        release.add_argument(
            "--version", help="version override (default: configured version file)"
        )
        release.set_defaults(func=Cli._github_release)

        p = sub.add_parser("promote", help="promote the integration branch to the release branch")
        p.add_argument(
            "--method", default=Promote.DEFAULT_METHOD, choices=("rebase", "squash", "merge")
        )
        p.add_argument("--dry-run", action="store_true")
        wait_mode = p.add_mutually_exclusive_group()
        wait_mode.add_argument(
            "--wait",
            action="store_true",
            help="legacy synchronous mode: wait for checks and merge in this process",
        )
        wait_mode.add_argument(
            "--no-wait",
            action="store_false",
            dest="wait",
            help="open the promotion PR and let event-driven automation merge it (default)",
        )
        p.add_argument(
            "--summary", metavar="FILE", help="write markdown here (default: $GITHUB_STEP_SUMMARY)"
        )
        # A flag and never a configuration key, as for merge-train (ADR-0053, 12.d).
        p.add_argument(
            "--admin-fallback",
            action="store_true",
            help="with --wait: retry a merge GitHub refuses with `gh pr merge --admin`, "
            "bypassing the ruleset. Off by default; for a person at the keyboard, for this "
            "run only. Unattended callers must never pass it",
        )
        p.set_defaults(func=Cli._promote)

        f = sub.add_parser(
            "flatten",
            help="rewrite the current branch as one commit on its base, trailers re-derived",
        )
        f.add_argument(
            "--onto",
            metavar="REF",
            help="the base to flatten onto (default: origin/<integration branch>), fetched first "
            "from the remote its own name gives — a fetch that fails refuses the flatten, because "
            "a stale base defeats the check that keeps this from reverting merged work",
        )
        f.add_argument(
            "--message",
            metavar="TEXT",
            help="the commit message; by default the first non-merge commit's, minus its trailers",
        )
        f.add_argument(
            "--push",
            action="store_true",
            help="push the rewritten branch to its own upstream remote (default `origin`; "
            "never the base's) with a lease pinned to what this clone last saw that remote "
            "holding (a branch the remote does not have yet is created without one); without "
            "it the exact push command is printed instead",
        )
        f.add_argument(
            "--orphan-comments",
            action="store_true",
            help="flatten even though the branch's open pull request has unresolved review "
            "threads. They are anchored to the commits being replaced, so the force-push marks "
            "every one of them outdated: each thread detaches from the code it was about, "
            "collapses, and stops prompting anyone to answer it. Without this flag such a "
            "branch is refused and the threads are listed instead",
        )
        f.add_argument(
            "--dry-run",
            action="store_true",
            help="report what it would do and change nothing at all, the base included: no fetch, "
            "so the plan reads the base as this clone already has it and says so",
        )
        f.set_defaults(func=Cli._flatten)

        r = sub.add_parser("realign", help="realign the integration branch with the release branch")
        r.set_defaults(func=Cli._realign)

        y = sub.add_parser(
            "report-superseded",
            help="report which releases the published one supersedes (PyPI has no yank API)",
        )
        y.add_argument("--index", choices=["pypi", "testpypi"], required=True)
        y.add_argument("--project", required=True, help="the distribution name on the index")
        y.add_argument("--version", required=True, help="the version just published; never listed")
        y.add_argument(
            "--governance-since",
            default="",
            help=(
                "git ref opening the release range; if the range touches a governance file"
                " (constitution, commandments, bill of rights, standing subdoctrines), every"
                " previous release is reported superseded — Article V.4, zero exceptions"
            ),
        )
        y.add_argument(
            "--checklist-out",
            default="",
            help="also write the list as a Markdown yank checklist; no file when nothing is listed",
        )
        y.set_defaults(func=Cli._report_superseded)

        local = sub.add_parser(
            "local-review",
            help="review a diff with a local model: the sovereign lane's diff half, or the fallback",
        )
        local.add_argument("--diff", help="path to a diff file (default: stdin)")
        local.add_argument("--model", help="override [pr_automation.fallback] model")
        local.add_argument("--base-url", help="override [pr_automation.fallback] base_url")
        local.add_argument("--max-chars", type=int, help="override max_diff_chars")
        local.add_argument("--timeout", type=int, help="override timeout_seconds")
        local.add_argument(
            "--role",
            choices=("fallback", "sovereign"),
            help=(
                "how the verdict labels itself: 'sovereign' when it carries the diff half,"
                " 'fallback' (the default) when it stands in for a paid review that failed"
            ),
        )
        local.add_argument(
            "--scope",
            choices=("diff-groundable", "full"),
            help=(
                "what to answer: the diff-groundable half (the default), or 'full' -- the whole"
                " review, asked of the sovereign lane when no paid review is declared (8.b)"
            ),
        )
        local.add_argument(
            "--context-dir",
            help="documents a whole review judges the documentation contract against",
        )
        local.add_argument(
            "--max-document-chars",
            type=int,
            help=(
                "override [pr_automation.fallback] max_document_chars: the most characters of"
                " documents a whole review is shown"
            ),
        )
        local.add_argument(
            "--context-paths",
            help=(
                "override [pr_automation.fallback] context_paths, space-separated: the order the"
                " documents give way in, the last first"
            ),
        )
        local.add_argument(
            "--source-dir",
            help=(
                "the full text at this head of the files the diff changes: shown beside the diff"
                " as reference only, never judged"
            ),
        )
        local.add_argument(
            "--max-source-chars",
            type=int,
            help=(
                "override [pr_automation.fallback] max_source_chars: the most characters of"
                " sources one request is shown"
            ),
        )
        local.add_argument(
            "--context-window",
            type=int,
            help="override [pr_automation.fallback] context_window: the model's window, in tokens",
        )
        local.add_argument(
            "--reasoning-reserve",
            type=int,
            help="override reasoning_reserve_tokens: room kept for reasoning and the answer",
        )
        local.add_argument("--chars-per-token", type=int, help="override chars_per_token")
        local.add_argument(
            "--think",
            choices=("", "low", "medium", "high"),
            help="override think: the reasoning effort sent to the model (empty sends none)",
        )
        local.add_argument(
            "--max-chunks",
            type=int,
            help=(
                "override [pr_automation.fallback] max_chunks: the most parts a diff too large"
                " for one request is reviewed in"
            ),
        )
        local.add_argument(
            "--split-added-hunks",
            action=argparse.BooleanOptionalAction,
            default=None,
            help=(
                "override [pr_automation.fallback] split_added_hunks: split a hunk that only adds"
                " lines and is too large for one part between lines, rather than refuse it"
            ),
        )
        local.add_argument(
            "--retries",
            type=int,
            help="override retries: further attempts after an unreachable or timed-out model",
        )
        local.add_argument(
            "--retry-backoff-seconds",
            type=int,
            help="override retry_backoff_seconds: the wait before the first retry, then doubled",
        )
        local.add_argument(
            "--prompt-tokens-per-second",
            type=int,
            help=(
                "override prompt_tokens_per_second: how fast the model reads a prompt, which"
                " with output_tokens_per_second scales each request's deadline with its size"
            ),
        )
        local.add_argument(
            "--output-tokens-per-second",
            type=int,
            help="override output_tokens_per_second: how fast the model writes its answer",
        )
        local.add_argument(
            "--slot-wait-seconds",
            type=int,
            help=(
                "override slot_wait_seconds: the longest a request waits for the model to come"
                " free before it is sent; 0 sends at once"
            ),
        )
        local.add_argument(
            "--head-sha",
            help="the exact head the diff is of; stamped into the verdict as reviewed_head_sha",
        )
        local.add_argument(
            "--outcome",
            help="write the outcome record, coded in vibey.infrastructure.gh.services.review_outcome's vocabulary, here",
        )
        local.set_defaults(func=Cli._local_review)

        # The sovereign review measured against planted defects: recall and false positives,
        # recorded with their intervals, and the floor an approver will read (status).
        canary = sub.add_parser(
            "review-canary",
            help="measure the sovereign review against a corpus of planted defects and controls",
        )
        ReviewCanary.declare(canary).set_defaults(func=ReviewCanary.dispatch)

        outcomes = sub.add_parser(
            "review-outcomes",
            help=(
                "tabulate why the last runs of the PR review workflow did or did not produce a"
                " verdict, from the records each run left (read-only)"
            ),
        )
        outcomes.add_argument(
            "--runs", type=int, default=50, help="how many of the newest runs to read (default 50)"
        )
        outcomes.add_argument(
            "--repo", help="owner/name; default: the repository gh resolves from here"
        )
        outcomes.add_argument(
            "--workflow",
            default="pr-review.yml",
            help="the review workflow's file name (default pr-review.yml)",
        )
        outcomes.add_argument("--json", action="store_true", help="print the table as JSON")
        outcomes.set_defaults(func=Cli._review_outcomes)

        # Each sovereign review request's timings, read back from the outcome records the review
        # job archives: the rates its runner sustained, and the rates a deadline could use.
        timings = sub.add_parser(
            "review-timings",
            help=(
                "report the model's observed rates and timeouts per model and runner from"
                " local-review outcome records, and suggest deadline rates (read-only)"
            ),
        )
        ReviewTimings.declare(timings).set_defaults(func=ReviewTimings.dispatch)

        doc = sub.add_parser(
            "doctor",
            help="will the automation actually work? — the adoption preflight, offline",
        )
        doc.set_defaults(func=Cli._doctor)

        ty = sub.add_parser(
            "tidy",
            help="the clean repo (9.a): survey technical clutter; --apply removes the lossless classes",
        )
        ty.add_argument(
            "--apply", action="store_true", help="delete merged/gone refs and prune worktrees"
        )
        ty.add_argument(
            "--ci", action="store_true", help="cloud classes only (no local-clone judgments)"
        )
        ty.set_defaults(func=Cli._tidy)

        la = sub.add_parser(
            "local-authority",
            help="keep remotes tracking green local branches — the capped-lane sync loop",
        )
        la.add_argument(
            "--repos", nargs="*", help="explicit repository paths (default: scan --root)"
        )
        la.add_argument(
            "--root", default="~/git", help="scanned for work trees carrying .vibey-gh.toml"
        )
        la.add_argument("--interval", type=int, default=120, help="seconds between passes")
        la.add_argument("--once", action="store_true", help="one pass, then exit")
        la.add_argument(
            "--protected",
            default="",
            help="comma-separated branches never pushed (default: each repo's own integration and release branches)",
        )
        la.add_argument(
            "--no-check", action="store_true", help="skip the per-repo provenance check"
        )
        la.set_defaults(func=Cli._local_authority)

        fo = sub.add_parser(
            "failover",
            help="hand the operator seat to a local agent while the paid lane is out of credit",
        )
        fo.add_argument(
            "--config",
            default="",
            help="machine-level TOML (default ~/.config/vibey-gh/failover.toml); missing file = disabled",
        )
        fo.add_argument(
            "--state",
            default="",
            help="seat-state file (default ~/.local/state/vibey-gh/failover.json)",
        )
        fo.add_argument("--once", action="store_true", help="one probe and transition, then exit")
        fo.set_defaults(func=Cli._failover)

        fs = sub.add_parser(
            "forge-snapshot",
            help="read-only capture of issues, change requests, reviews, releases and more into"
            " hash-chained JSONL (#136)",
        )
        fs.add_argument("--out", help="the snapshot directory; created if missing")
        fs.add_argument(
            "--verify",
            metavar="DIR",
            help="instead of capturing, re-derive every seal in the snapshot directory DIR and exit 1"
            " naming the first break in each file; reads nothing from the forge (#1570)",
        )
        fs.add_argument(
            "--classes",
            help="comma-separated artifact classes (default: every supported class), e.g."
            " issue,comment,change-request",
        )
        fs.add_argument(
            "--since",
            help="ISO 8601 moment to capture from, or 'resume' for the manifest's resume point;"
            " omitted, the capture is a full one",
        )
        fs.add_argument(
            "--forge",
            choices=[kind.value for kind in ForgeKind],
            help="the forge to read (default: github). A forge other than github is read through its"
            " adapter, with --repo or [platform] repository naming the repository (#1572)",
        )
        fs.add_argument("--repo", default="", help="owner/name (default: $GH_REPO, then gh's own)")
        fs.add_argument("--per-page", type=int, default=100, help="listing page size, 1 to 100")
        fs.add_argument(
            "--clock-skew",
            type=int,
            default=300,
            metavar="SECONDS",
            help="how far this machine's clock may run ahead of the forge's; a cursor taken from"
            " it is set back this far (default 300)",
        )
        fs.set_defaults(func=Cli._forge_snapshot)

        fq = sub.add_parser(
            "forge-state",
            help="read one object's state back from a forge snapshot, as of a moment (#1574)",
        )
        fq.add_argument("directory", help="a snapshot directory made by forge-snapshot")
        fq.add_argument("--as-of", required=True, help="ISO 8601 moment; no offset is read as UTC")
        target = fq.add_mutually_exclusive_group(required=True)
        target.add_argument("--issue", type=int, help="the issue's number, as people say it")
        target.add_argument(
            "--class", dest="forge_class", help="a forge-neutral class; needs --native-id"
        )
        fq.add_argument("--native-id", help="the object's native id, as the record holds it")
        fq.set_defaults(func=Cli._forge_state)

        fr = sub.add_parser(
            "forge-replay",
            help="restore a forge snapshot into an empty Forgejo repository and compare a"
            " re-capture with it (#1575); a dry run unless --apply",
        )
        fr.add_argument("directory", help="a snapshot directory made by forge-snapshot")
        fr.add_argument("--repo", default="", help="owner/name of the empty Forgejo repository")
        fr.add_argument("--out", help="where the re-capture and round-trip.json are written")
        fr.add_argument("--apply", action="store_true", help="write to the target")
        fr.add_argument(
            "--per-page",
            type=int,
            default=50,
            help="listing page size; no larger than the server's MAX_RESPONSE_ITEMS (default 50)",
        )
        fr.set_defaults(func=Cli._forge_replay)

        rs = sub.add_parser(
            "release-surface-check",
            help="fail unless a built channel site holds one paper and one book (#1599)",
        )
        rs.add_argument("--site-dir", required=True, help="the built channel site")
        rs.add_argument("--paper", action="store_true", help="this project publishes a paper")
        rs.add_argument("--book", action="store_true", help="this project publishes a book")
        rs.add_argument(
            "--paper-source",
            help="the paper's Markdown; also checks paper.pdf is a PDF and paper.docx is it (#1628)",
        )
        rs.add_argument(
            "--pdf-min-bytes", type=int, default=1024, help="the smallest paper.pdf accepted"
        )
        rs.set_defaults(func=Cli._release_surface_check)

        ci_ = sub.add_parser(
            "corpus-index",
            help="build the governance corpus index — chunked, hashed, deterministic (#249)",
        )
        ci_.add_argument("--check", action="store_true", help="fail loudly on corpus drift")
        ci_.set_defaults(func=Cli._corpus_index)

        mk = sub.add_parser(
            "marketplace",
            help="render the root Claude Code marketplace from the workspace members",
        )
        mk.add_argument(
            "--check", action="store_true", help="fail loudly when the root manifest drifts"
        )
        mk.set_defaults(func=Cli._marketplace)

        ps = sub.add_parser(
            "push-scope",
            help="read pre-push refs on stdin; print carries-no-code only for the declared heartbeat",
        )
        ps.set_defaults(func=Cli._push_scope)

        sv = sub.add_parser(
            "sovereign",
            help="sovereign readiness (8.a): publish or read the local runner's heartbeat",
        )
        sv.add_argument("--beat", action="store_true", help="publish a heartbeat (run on a timer)")
        sv.add_argument(
            "--host",
            action="store_true",
            help="probe the self-hosted runner's heartbeat even when a hosted runner serves"
            " the sovereign lane (the pr-af host venue asks this)",
        )
        sv.add_argument("--remote", default="origin", help="git remote carrying the heartbeat ref")
        sv.add_argument(
            "--record",
            metavar="FILE",
            help="with --beat, write what it did (published or withheld, and why) for status",
        )
        sv.set_defaults(func=Cli._sovereign)

        hb = sub.add_parser(
            "heartbeat",
            help="stand the sovereign heartbeat's timer up from the tree, report on it, remove it",
        )
        hb_sub = hb.add_subparsers(dest="action", required=True)
        hb_install = hb_sub.add_parser(
            "install",
            help="create the timer's clone and gate, test the gate, render the launchd agent or"
            " systemd timer, and print the next commands",
        )
        hb_install.add_argument(
            "--load", action="store_true", help="also (re)load it with launchctl or systemctl"
        )
        hb_sub.add_parser(
            "status",
            help="installed, current, the clone's gate, loaded, and the last beat's age and result",
        )
        hb_uninstall = hb_sub.add_parser(
            "uninstall",
            help="unload the timer and move its units and clone aside (dry run by default)",
        )
        hb_uninstall.add_argument("--apply", action="store_true", help="do it, rather than list it")
        hb.set_defaults(func=Cli._heartbeat, load=False, apply=False)

        rn = sub.add_parser(
            "runner",
            help="stand the sovereign review runner up from [runners], or check or remove it",
        )
        rn_sub = rn.add_subparsers(dest="action", required=True)
        rn_install = rn_sub.add_parser(
            "install", help="render the unit and supervisor; print the next commands"
        )
        rn_install.add_argument(
            "--load", action="store_true", help="also (re)load the unit with launchctl or systemctl"
        )
        rn_sub.add_parser(
            "check", help="compare the installed runner and its credential with the tree"
        )
        for action, helptext in (
            ("cleanup", "unload agents under unit_prefix the tree no longer declares"),
            ("uninstall", "unload the declared agent and delete the files install wrote"),
        ):
            removal = rn_sub.add_parser(action, help=f"{helptext} (dry run by default)")
            removal.add_argument("--apply", action="store_true", help="do it, rather than list it")
        rn.set_defaults(func=Cli._runner, load=False, apply=False)

        ft = sub.add_parser(
            "fit",
            help="the fit calculus (#263): both sides measured, the projection stated",
        )
        ft.add_argument("--model", default="gpt-oss:20b", help="the model actually wanted")
        ft.add_argument("--queue", type=int, default=0, help="jobs already ahead of this one")
        ft.add_argument("--payload-bytes", type=int, default=8192, help="size of the work")
        ft.add_argument("--deadline", type=float, default=900.0, help="the caller's deadline")
        ft.add_argument(
            "--observed-seconds",
            type=float,
            help="record what this payload ACTUALLY took, feeding the estimate (#263)",
        )
        ft.add_argument(
            "--base-url",
            default="",
            help="the Ollama runner to read the model from (default: $VIBEY_OLLAMA_URL, else"
            " [pr_automation.fallback] base_url)",
        )
        ft_journal = ft.add_mutually_exclusive_group()
        ft_journal.add_argument(
            "--journal",
            help="record this decision, and read prior ones back, so repeated calls"
            " form a self-adjusting loop (#263) (default: $VIBEY_GH_FIT_JOURNAL, else"
            " ~/.local/state/vibey-gh/fit.jsonl)",
        )
        ft_journal.add_argument(
            "--no-journal",
            action="store_true",
            help="decide from this call alone: record nothing and read nothing back",
        )
        ft.set_defaults(func=Cli._fit)

        sl = sub.add_parser(
            "slots",
            help="how many runs of one local model fit on this device at once (8.c, 8.j):"
            " measured per device, gated on the evidence",
        )
        sl_sub = sl.add_subparsers(dest="slots_action", required=True)
        sl_corpus = sl_sub.add_parser(
            "corpus", help="draw a stratified corpus of turn segments from a turn pool"
        )
        sl_corpus.add_argument(
            "--pool", required=True, help="a vibey-gh/turn-pool/1 JSON-lines file"
        )
        sl_corpus.add_argument("--out", required=True, help="where the corpus is written")
        sl_corpus.add_argument("--segments", type=int, default=16, help="segments to draw")
        sl_corpus.add_argument(
            "--segment-length", type=int, default=3, help="consecutive turns per segment"
        )
        sl_corpus.add_argument(
            "--strata",
            default="16384,32768,49152",
            help="prompt-depth edges in tokens, comma-separated (default 16384,32768,49152)",
        )
        sl_corpus.add_argument(
            "--min-per-stratum", type=int, default=2, help="segments every non-empty stratum keeps"
        )
        sl_corpus.add_argument("--seed", type=int, default=0, help="the sampling seed")
        sl_allowed = sl_sub.add_parser(
            "allowed",
            help="print how many runs of the model may run at once on this device; the reason"
            " goes to stderr, and missing or stale evidence requests a calibration",
        )
        sl_allowed.add_argument("--model", default="", help="default: [local_models] model")
        sl_allowed.add_argument(
            "--base-url", default="", help="the production runner (default: $VIBEY_OLLAMA_URL)"
        )
        sl_allowed.add_argument("--json", action="store_true", help="print the decision as JSON")
        sl_allowed.add_argument(
            "--strict", action="store_true", help="exit 2 when a declared number was refused"
        )
        sl_cal = sl_sub.add_parser(
            "calibrate",
            help="sweep N = 1, 2, ... concurrent runs on this device and record the evidence",
        )
        sl_cal.add_argument("--corpus", required=True, help="a corpus from `vibey-gh slots corpus`")
        sl_cal.add_argument("--model", default="", help="default: [local_models] model")
        sl_cal.add_argument(
            "--context-window", type=int, default=0, help="default: [local_models] context_window"
        )
        sl_cal.add_argument(
            "--base-url", default="", help="the production runner (default: $VIBEY_OLLAMA_URL)"
        )
        sl_cal.add_argument(
            "--binary", default="", help="the runner binary (default: [local_models] ollama_binary)"
        )
        sl_cal.add_argument(
            "--port", type=int, default=0, help="default: [local_models] calibration_port"
        )
        sl_cal.add_argument(
            "--max-runs", type=int, default=0, help="default: [local_models] max_runs"
        )
        sl_cal.add_argument("--num-predict", type=int, default=768, help="output tokens per turn")
        sl_cal.add_argument(
            "--seed", type=int, default=42, help="the sampling seed (temperature 0)"
        )
        sl_cal.add_argument(
            "--no-repeat-baseline",
            action="store_true",
            help="measure one slot once, not twice (fidelity is then judged against 1.0)",
        )
        sl_cal.add_argument(
            "--extra",
            action="append",
            help="also measure N@CONTEXT after the sweep, e.g. 2@32768; recorded, never gating",
        )
        sl_cal.add_argument(
            "--server-setting",
            action="append",
            help="an OLLAMA_NAME=VALUE the calibration runner starts with",
        )
        sl_cal.add_argument("--interval", type=float, default=1.0, help="seconds between samples")
        sl_cal.add_argument("--lock", default="", help="default: [local_models] lock")
        sl_cal.add_argument(
            "--wait-idle",
            type=float,
            default=1800.0,
            help="seconds to wait for the production runner to idle before giving up",
        )
        sl_cal.add_argument(
            "--if-requested",
            action="store_true",
            help="calibrate only when `slots allowed` has requested it for this device",
        )
        sl_cal.add_argument("--log-dir", default="", help="where the calibration runner logs")
        sl_cal.add_argument(
            "--out",
            default="",
            help="also write the evidence (and a .md summary) here, after every step",
        )
        sl.set_defaults(func=Cli._slots)

        es = sub.add_parser(
            "estimate",
            help="before a run (#134): feasibility along the whole pipeline, duration, cost,"
            " and each coordinate's distance from peak -- unknown where unmeasured",
        )
        es.add_argument(
            "--operation",
            required=True,
            help="the stage the run must reach, e.g. develop or main (default stages: install,"
            " interview, feature-branch, develop, develop-deployment, develop-validation, main,"
            " main-deployment, main-validation; [estimate] stages replaces them)",
        )
        es.add_argument(
            "--from",
            dest="start",
            default=None,
            help="the stage the run starts at (default: the first stage)",
        )
        es.add_argument("--json", action="store_true", help="print the estimate as JSON")
        es.add_argument(
            "--model",
            default="",
            help="the local model the fit coordinates are measured against (default: [estimate]"
            " model, else [pr_automation.fallback] model)",
        )
        es.add_argument(
            "--base-url",
            default="",
            help="the Ollama runner to read the model from (default: $VIBEY_OLLAMA_URL, else"
            " [pr_automation.fallback] base_url)",
        )
        es.add_argument(
            "--payload-bytes",
            type=int,
            default=OperationEstimate.DEFAULT_PAYLOAD_BYTES,
            help="size of the work the local model's service time is projected for",
        )
        es.add_argument(
            "--online",
            action="store_true",
            help="also read a runner that is not on this machine (default: offline, unless"
            " [estimate] offline = false)",
        )
        es.add_argument(
            "--billing-ledger",
            type=Path,
            help="the billing ledger whose measured cost is shown beside C(o) (default:"
            " [estimate.forecast] billing_ledger, the file vibey-gh forecast reads)",
        )
        es.add_argument(
            "--cycle",
            type=int,
            help="show the measured cost of this project cycle only, the span `vibey cost`"
            " totals (default: the whole billing ledger)",
        )
        es_journal = es.add_mutually_exclusive_group()
        es_journal.add_argument(
            "--journal",
            help="the fit journal: its observations inform the duration, and the hardware"
            " series appends one sample to it"
            " (default: $VIBEY_GH_FIT_JOURNAL, else ~/.local/state/vibey-gh/fit.jsonl)",
        )
        es_journal.add_argument(
            "--no-journal",
            action="store_true",
            help="no journal: the duration and the hardware series are unknown, and nothing"
            " is written",
        )
        es.add_argument(
            "--record-run",
            metavar="RUN",
            help="keep this prediction under RUN, for `grade-run` to judge (default: not kept)",
        )
        es.add_argument(
            "--base-seconds",
            type=Cli._positive_seconds,
            help="with --record-run, how long this run is expected to take with nothing"
            " dilating it; a run without it never counts toward the fit of phi",
        )
        es.set_defaults(func=Cli._estimate)

        gr = sub.add_parser(
            "grade-run",
            help="record what a run did and grade the prediction `estimate --record-run` kept",
        )
        gr.add_argument("--run", required=True, help="the name given to --record-run")
        did = gr.add_mutually_exclusive_group(required=True)
        did.add_argument("--completed", action="store_true", help="the run completed")
        did.add_argument("--failed-at", metavar="STAGE", help="the stage the run failed at")
        gr.add_argument(
            "--source", required=True, help="the run, log or page that shows what happened"
        )
        gr.add_argument(
            "--seconds",
            type=Cli._positive_seconds,
            help="how long the run took; a run without it never counts toward the fit of phi",
        )
        gr.set_defaults(func=Cli._grade_run)

        rs = sub.add_parser(
            "run-stage",
            help="run one stage of a run `estimate --record-run` predicted, and record what"
            " it did; the run is graded from its stages",
        )
        rs.add_argument("--run", required=True, help="the name given to --record-run")
        rs.add_argument("--stage", required=True, help="the predicted stage this command is")
        rs.add_argument(
            "stage_command",
            nargs=argparse.REMAINDER,
            metavar="-- COMMAND",
            help="the stage's own command, run without a shell; its exit code is kept",
        )
        rs.set_defaults(func=Cli._run_stage)

        fc = sub.add_parser(
            "forecast",
            help="continuously estimate remaining delivery time and all billing-system usage",
        )
        fc.add_argument(
            "--repo", default="", help="owner/name (default: configured forge repository)"
        )
        fc.add_argument(
            "--limit",
            type=int,
            default=1000,
            help="maximum historical issues and pull requests to read (default: 1000)",
        )
        fc.add_argument(
            "--billing-ledger",
            type=Path,
            help="core `vibey ledger export` JSONL used for actual dollars, turns and event usage",
        )
        fc.add_argument(
            "--materials",
            type=Path,
            help="JSON material readings: a list of {coordinate, value, source} objects",
        )
        record_mode = fc.add_mutually_exclusive_group()
        record_mode.add_argument(
            "--record",
            type=Path,
            help="append to this estimate ledger (default: [estimate.forecast] ledger)",
        )
        record_mode.add_argument(
            "--no-record",
            action="store_true",
            help="calculate without reading or appending the estimate ledger",
        )
        report_mode = fc.add_mutually_exclusive_group()
        report_mode.add_argument(
            "--report",
            type=Path,
            help="write the human report here (default: [estimate.forecast] report)",
        )
        report_mode.add_argument(
            "--no-report",
            action="store_true",
            help="do not write the human report",
        )
        fc.add_argument(
            "--summary",
            type=Path,
            help="also write the report lines to this path (default: $GITHUB_STEP_SUMMARY)",
        )
        fc.add_argument("--json", action="store_true", help="print the complete forecast as JSON")
        fc.add_argument(
            "--strict",
            action="store_true",
            help="return non-zero when a source could not be read; default keeps the forecast visible",
        )
        fc.set_defaults(func=Cli._forecast)

        pp = sub.add_parser(
            "paper",
            help="render docs/paper.md as a journal-class LaTeX document (IEEEtran)",
        )
        pp.add_argument("--source", default="docs/paper.md")
        pp.add_argument("--output", default="paper/paper.tex")
        pp.add_argument(
            "--format",
            choices=("tex", "docx"),
            help="output format; inferred from .docx output names, otherwise tex",
        )
        pp.add_argument("--author", required=True)
        pp.add_argument(
            "--journal", action="store_true", help="journal layout instead of conference"
        )
        pp.add_argument("--keywords", default="")
        # What a submitted article states about itself, never typed by hand: with
        # --provenance the revision and its commit time are read from git (or --revision),
        # the render time from the clock, and the rest from these flags.
        pp.add_argument(
            "--provenance",
            action="store_true",
            help="state the revision, dates and authorship in the byline, first-page note and"
            " wherever the source writes <!-- vibey:provenance -->",
        )
        pp.add_argument("--revision", default="", help="the revision to state (default: HEAD)")
        pp.add_argument("--email", default="", help="the corresponding author's email address")
        pp.add_argument("--affiliation", default="", help="the author's affiliation line")
        pp.add_argument("--author-url", default="", help="the author's own address")
        pp.add_argument("--site", default="", help="the published documentation site")
        pp.add_argument("--repository", default="", help="the repository the revision belongs to")
        pp.set_defaults(func=Cli._paper)
        pf = sub.add_parser(
            "paper-figures",
            help="emit the paper's figures as standalone TeX, or inline their SVG renderings",
        )
        pf.add_argument("--source", default="docs/paper.md")
        mode = pf.add_mutually_exclusive_group(required=True)
        mode.add_argument("--emit", help="write one standalone .tex per figure into this directory")
        mode.add_argument(
            "--inline", help="read <label>.svg files from this directory and inline them"
        )
        pf.add_argument(
            "--output", default="", help="with --inline: where to write (default: the source)"
        )
        pf.set_defaults(func=Cli._paper_figures)
        bk = sub.add_parser(
            "book",
            help="export the built docs site as an EPUB and a KDP print-ready HTML",
        )
        bk.add_argument("--site-dir", required=True, help="the built site directory")
        bk.add_argument(
            "--config-file",
            default="properdocs.yml",
            help="site configuration whose nav orders the chapters",
        )
        bk.add_argument("--output-dir", default="book", help="where book files are written")
        bk.add_argument("--title", required=True)
        bk.add_argument("--author", required=True)
        bk.add_argument("--subtitle", default="")
        bk.add_argument("--publisher", default="")
        bk.add_argument("--description", default="")
        bk.add_argument("--language", default="en", help="BCP 47 tag: <html lang>, xml:lang")
        bk.add_argument(
            "--edition",
            default="",
            help="folded into the derived EPUB identifier: a new edition is a new book",
        )
        bk.add_argument(
            "--identifier",
            default="",
            help="the EPUB dc:identifier as given (e.g. urn:isbn:...); default derived and stable",
        )
        bk.add_argument("--date", default="", help="publication date YYYY-MM-DD (default: today)")
        # The print interior's physical parameters (ADR-0018). Omitted, each is the interior's
        # own default -- the standard KDP 6x9in paperback -- quoted from it in the help.
        from vibey.infrastructure.gh.services.book import Book

        bk.add_argument(
            "--trim",
            help="trim size WIDTHxHEIGHT, bare numbers in inches, e.g. 5.5x8.5 or 148mmx210mm"
            f" (default {Book.DEFAULT_TRIM_WIDTH}x{Book.DEFAULT_TRIM_HEIGHT})",
        )
        bk.add_argument(
            "--gutter",
            help="inside (binding) margin; KDP's minimum grows with page count: 24-150 pages"
            " 0.375in, 151-300 0.5in, 301-500 0.625in, 501-700 0.75in, 701-828 0.875in"
            f" (default {Book.DEFAULT_GUTTER})",
        )
        for flag, default, what in (
            ("--margin-top", Book.DEFAULT_MARGIN_TOP, "top margin"),
            ("--margin-bottom", Book.DEFAULT_MARGIN_BOTTOM, "bottom margin"),
            ("--margin-outside", Book.DEFAULT_MARGIN_OUTSIDE, "outside (fore-edge) margin"),
            ("--font-size", Book.DEFAULT_FONT_SIZE, "body type size, bare numbers in pt"),
            ("--line-height", Book.DEFAULT_LINE_HEIGHT, "body leading"),
            ("--font-family", Book.DEFAULT_FONT_FAMILY, "body CSS font stack"),
            ("--code-font-family", Book.DEFAULT_CODE_FONT_FAMILY, "code CSS font stack"),
        ):
            bk.add_argument(flag, help=f"{what} (default {default})")
        bk.add_argument(
            "--running-head-length",
            type=int,
            help="characters of a chapter title kept in its running head"
            f" (default {Book.DEFAULT_RUNNING_HEAD_LENGTH})",
        )
        bk.set_defaults(func=Cli._book)

        lt = sub.add_parser(
            "local-triage",
            help="triage an issue with a local model when the paid solver produced nothing",
        )
        lt.add_argument("--issue", help="path to a file with the issue text (default: stdin)")
        lt.add_argument("--model", default="")
        lt.add_argument("--base-url", default="")
        lt.add_argument("--max-chars", type=int, default=None)
        lt.add_argument("--timeout", type=int, default=None)
        lt.set_defaults(func=Cli._local_triage)

        talk = sub.add_parser("conversation", help="respond to a mention in a comment")
        talk_sub = talk.add_subparsers(dest="action", required=True)
        for name, helptext in (
            ("evaluate", "decide whether one comment gets a response"),
            ("context", "render the thread as a bounded, untrusted briefing"),
            ("reply", "post an answer as a comment"),
            ("record-response", "persist one interaction against the thread"),
        ):
            item = talk_sub.add_parser(name, help=helptext)
            item.add_argument("--subject", type=int, required=True, help="issue or PR number")
            item.add_argument("--comment-id", help="exact comment; omit for the newest")
            item.add_argument(
                "--discussion", action="store_true", help="--subject is a discussion number"
            )
            if name == "context":
                item.add_argument("--output", type=Path)
                item.add_argument(
                    "--max-bytes", type=int, default=Conversation.DEFAULT_CONTEXT_BYTES
                )
            if name == "reply":
                item.add_argument("--body", required=True, help="text, file, or - for stdin")
            if name == "record-response":
                item.add_argument(
                    "--input", required=True, help="JSON object, file, or - for stdin"
                )
            item.set_defaults(func=Cli._conversation)

        rec = sub.add_parser(
            "reconcile-branches",
            help="rebase, close, or leave open branches stranded by a realign rewrite",
        )
        rec.add_argument("--dry-run", action="store_true", help="decide without mutating anything")
        rec.set_defaults(func=Cli._reconcile)

        rs = sub.add_parser(
            "rulesets", help="reconcile the integration and release branch rulesets"
        )
        rs.add_argument("--dry-run", action="store_true", help="decide without applying anything")
        rs.add_argument(
            "--check",
            action="store_true",
            help="read-only: exit 1 when any live repository ruleset differs from the declaration",
        )
        rs.set_defaults(func=Cli._rulesets)

        ca = sub.add_parser(
            "ci-areas",
            help="turn a diff into the CI areas it touches, a tier and the matrices to run",
        )
        CiAreasCommand.declare_areas(ca).set_defaults(func=CiAreasCommand.dispatch_areas)

        cm = sub.add_parser(
            "ci-matrix",
            help="print the full or pull-request rows of one CI matrix job from the declared map",
        )
        CiAreasCommand.declare_matrix(cm).set_defaults(func=CiAreasCommand.dispatch_matrix)

        ti = sub.add_parser(
            "test-impact",
            help="the affected-tests map: build it from a coverage run, select the tests a diff affects",
        )
        ImpactCommand.declare(ti).set_defaults(func=ImpactCommand.dispatch)

        cc = sub.add_parser(
            "cover-changed",
            help="run the tests a diff affects and report its changed lines and branches nothing covers",
        )
        CoverChangedCommand.declare(cc).set_defaults(func=CoverChangedCommand.dispatch)

        gt = sub.add_parser(
            "gates",
            help="the graduated gate ladder: the level an event earns, and what each level runs",
        )
        GatesCommand.declare(gt).set_defaults(func=GatesCommand.dispatch)

        fg = sub.add_parser(
            "forge",
            help="single forge operations for pipeline steps: change requests, issues, labels",
        )
        ForgeCommand.declare(fg).set_defaults(func=ForgeCommand.dispatch)

        cn = sub.add_parser(
            "ci-nightly",
            help="the nightly full CI run: its last-green watermark and its red tracking issue",
        )
        CiNightly.declare(cn).set_defaults(
            func=lambda args: args.services.ci_nightly.dispatch(args)
        )

        pa = sub.add_parser(
            "pin-actions",
            help="pin every GitHub Actions `uses:` to a commit SHA, the tag kept as a comment",
        )
        PinActions.declare(pa).set_defaults(func=PinActions.dispatch)

        sm = sub.add_parser(
            "skip-marker-check",
            help="refuse a GitHub skip marker in a pull request's commits, title or body",
        )
        SkipMarkerGuard.declare(sm).set_defaults(
            func=lambda args: args.services.skip_marker_guard.dispatch(args)
        )

        ac = sub.add_parser(
            "advisory-check",
            help="fail on npm advisories at [advisories] audit_level, less the declared exceptions",
        )
        AdvisoryGate.declare(ac).set_defaults(
            func=lambda args: args.services.advisory_gate.dispatch(args)
        )

        cl = sub.add_parser(
            "changelog",
            help="fold changelog fragments in (assemble), or check a pull request's (check)",
        )
        Changelog.declare(cl).set_defaults(func=Changelog.dispatch)

        bh = sub.add_parser(
            "branch-health",
            help="open, update or close the tracking issue for a red permanent branch",
        )
        BranchHealth.declare(bh).set_defaults(
            func=lambda args: args.services.branch_health.dispatch(args)
        )

        ti = sub.add_parser(
            "tracking-issue",
            help="open, update or close the one issue that tracks a named condition",
        )
        TrackingIssue.declare(ti).set_defaults(
            func=lambda args: args.services.tracking_issue.dispatch(args)
        )

        # A thin delegate for people. The delegated approver never comes this way: it runs
        # `python -m vibey.infrastructure.gh.approval_check`, so this module is not on its trust path.
        ac = sub.add_parser(
            "approve-check",
            help="exit 0 only if every [unattended_approval] condition holds for a pull request",
        )
        ApprovalCheck.declare(ac).set_defaults(
            func=lambda args: args.services.approval_check.dispatch(args)
        )

        # The trigger the delegated approver never had: judge every open pull request and wake one
        # independent reviewer for each the grant admits.
        ar = sub.add_parser(
            "approver-run",
            help="start the delegated approver for every open pull request the grant admits",
        )
        ApproverRun.declare(ar).set_defaults(func=ApproverRun.dispatch)

        # The release-surfaces workflow's announcement after a docs deploy: a concise changelog
        # since the previous accepted announcement, grouped and capped, then the surface links.
        an = sub.add_parser(
            "announce",
            help="post a published docs channel's concise changelog to the Discord webhook",
        )
        Announcer.declare(an).set_defaults(func=Announcer.dispatch)

        for surface in ("api", "mcp", "sdk", "webhook"):
            adapter = sub.add_parser(
                surface, help=f"invoke a capability through the {surface} adapter"
            )
            adapter.add_argument("capability", choices=Surfaces.CAPABILITIES)
            adapter.add_argument(
                "--arguments", default="[]", help="JSON array of capability arguments"
            )
            if surface == "webhook":
                adapter.add_argument("--delivery", required=True, help="unique webhook delivery ID")
            adapter.set_defaults(func=Cli._surface)

        args = parser.parse_args(argv)
        args.services = services or CliServices()
        if args.cmd in CommandMeter.MEASURED_COMMANDS:
            meter = CommandMeter.for_repository(InfrastructureGhConfig.load_config())
            return meter.run(args.cmd, getattr(args, "action", None), lambda: int(args.func(args)))
        return int(args.func(args))
