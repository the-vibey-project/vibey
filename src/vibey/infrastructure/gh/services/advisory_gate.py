# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import argparse
import json
import subprocess
import tomllib
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.advisories_config import AdvisoriesConfig
from vibey.infrastructure.gh.models.advisory import Advisory
from vibey.infrastructure.gh.models.advisory_exception import AdvisoryException
from vibey.infrastructure.gh.models.advisory_service_unavailable import AdvisoryServiceUnavailable
from vibey.infrastructure.gh.models.advisory_verdict import AdvisoryVerdict
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.advisories import Advisories
from vibey.infrastructure.gh.services.git_hub_reads import GitHubReads
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.advisory_gate_interface import (
    AdvisoryGateInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_reads_interface import (
    GitHubReadsInterface,
)


class AdvisoryGate(AdvisoryGateInterface):
    """Implements `AdvisoryGateInterface`."""

    def __init__(
        self,
        *,
        config: Callable[[], GhConfig] = InfrastructureGhConfig.load_config,
        npm: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
        reads: GitHubReadsInterface | None = None,
        today: Callable[[], date] = Advisories._today,
    ) -> None:
        self._config = config
        self._npm = npm
        self._reads: GitHubReadsInterface = reads if reads is not None else GitHubReads()
        self._today = today

    # ------------------------------------------------------------------ the exceptions

    def exceptions(self, path: Path) -> tuple[AdvisoryException, ...]:
        if not path.is_file():
            return ()
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ValueError(f"not valid TOML: {exc}") from exc
        extra = sorted(set(data) - {"exception"})
        if extra:
            raise ValueError(f"unknown key(s) {', '.join(extra)}; exceptions are [[exception]]")
        entries = data.get("exception", [])
        if not isinstance(entries, list):
            raise ValueError(  # noqa: TRY004 - a configuration error, like config.py's
                "exception must be an array of tables ([[exception]])"
            )
        limit = self._config().advisories.max_exception_days
        parsed = [self._exception(index, entry, limit) for index, entry in enumerate(entries, 1)]
        keys = [(e.advisory, e.package, e.workspace) for e in parsed]
        if len(set(keys)) != len(keys):
            raise ValueError("each advisory, package and workspace may be excepted only once")
        return tuple(parsed)

    @staticmethod
    def _exception(index: int, entry: object, limit: int) -> AdvisoryException:
        where = f"exception {index}"
        if not isinstance(entry, Mapping):
            raise ValueError(f"{where} must be a table")  # noqa: TRY004
        extra = sorted(set(entry) - {*Advisories._REQUIRED, *Advisories._OPTIONAL})
        if extra:
            raise ValueError(f"{where}: unknown key(s) {', '.join(extra)}")
        missing = [key for key in Advisories._REQUIRED if key not in entry]
        if missing:
            raise ValueError(f"{where}: missing {', '.join(missing)}")
        text = {}
        for key in ("advisory", "package", "reason", "retire_when"):
            value = entry[key]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{where}: {key} must be a non-empty string")
            text[key] = value.strip()
        if not Advisories._GHSA.fullmatch(text["advisory"]):
            raise ValueError(
                f"{where}: advisory must be a GitHub advisory id (GHSA-xxxx-xxxx-xxxx)"
            )
        if "\n" in text["package"]:
            raise ValueError(f"{where}: package must be a single line")
        workspace = InfrastructureGhConfig._repository_relative(
            f"{where}: workspace", entry["workspace"]
        )
        dates = {}
        for key in ("added", "expires"):
            value = entry[key]
            # A TOML datetime is a `datetime`, which is a `date`; only a bare date is a day.
            if not isinstance(value, date) or isinstance(value, datetime):
                raise ValueError(  # noqa: TRY004 - a configuration error
                    f"{where}: {key} must be a TOML date (YYYY-MM-DD, unquoted)"
                )
            dates[key] = value
        span = (dates["expires"] - dates["added"]).days
        if span < 1:
            raise ValueError(f"{where}: expires must be after added")
        if span > limit:
            raise ValueError(
                f"{where}: expires is {span} days after added; [advisories] max_exception_days"
                f" allows {limit}"
            )
        upstream = entry.get("upstream", [])
        if not isinstance(upstream, list) or not all(
            isinstance(link, str) and link.strip() for link in upstream
        ):
            raise ValueError(f"{where}: upstream must be a list of non-empty strings")
        unreachable = entry.get("fix_unreachable")
        if unreachable is not None and (
            not isinstance(unreachable, str) or not unreachable.strip()
        ):
            raise ValueError(f"{where}: fix_unreachable must be a non-empty string")
        return AdvisoryException(
            advisory=text["advisory"],
            package=text["package"],
            workspace=workspace,
            reason=text["reason"],
            added=dates["added"],
            expires=dates["expires"],
            retire_when=text["retire_when"],
            upstream=tuple(upstream),
            fix_unreachable=None if unreachable is None else " ".join(unreachable.split()),
        )

    # ------------------------------------------------------------------ the audit

    def audit(self, workspace: Path) -> Mapping[str, Any]:
        run = self._npm(
            ["npm", "audit", "--json"],
            cwd=workspace,
            capture_output=True,
            text=True,
            check=False,
        )
        # npm exits non-zero whenever it finds anything, so the exit status says nothing about
        # whether an audit happened; the report does.
        try:
            report = json.loads(run.stdout)
        except json.JSONDecodeError:
            raise RuntimeError(
                f"npm audit in {workspace} printed no audit report (exit {run.returncode}):"
                f" {run.stderr.strip()[-500:]}"
            ) from None
        return self._readable(report, str(workspace), live=True, stderr=run.stderr)

    @staticmethod
    def _readable(
        report: object, where: str, *, live: bool = False, stderr: str = ""
    ) -> Mapping[str, Any]:
        """`report` when it is an npm audit report this gate can read, else `RuntimeError`.

        Only a report from a live `npm audit` can be an outage: a saved report that recorded
        one is still a report this run cannot judge, so it is refused.
        """
        if not isinstance(report, Mapping):
            raise RuntimeError(f"{where}: an npm audit report is a JSON object")  # noqa: TRY004
        if "error" in report:
            error = report["error"]
            summary = error.get("summary", error) if isinstance(error, Mapping) else error
            # npm's JSON error object leaves `summary` empty for a network failure and puts
            # the cause in the sibling `message`; without it the gate fails with no reason.
            if not summary:
                message = report.get("message")
                summary = message.strip() if isinstance(message, str) and message.strip() else ""
            if live and (reason := Advisories._service_unavailable(report, stderr)):
                raise AdvisoryServiceUnavailable(
                    f"{where}: the advisory service did not answer: {reason}"
                )
            raise RuntimeError(f"{where}: npm audit failed: {summary or 'npm printed no reason'}")
        if report.get("auditReportVersion") != 2 or not isinstance(
            report.get("vulnerabilities"), Mapping
        ):
            raise RuntimeError(
                f"{where}: not an npm audit report this check can read (auditReportVersion 2)"
            )
        return report

    # ------------------------------------------------------------------ the verdict

    def verdict(
        self,
        report: Mapping[str, Any],
        *,
        workspace: str,
        exceptions: Sequence[AdvisoryException],
        audit_level: str,
        today: date,
    ) -> AdvisoryVerdict:
        floor = Advisories._RANK[audit_level]

        def at_level(severity: object) -> bool:
            # A severity this check does not know is treated as the worst: refused, not passed.
            return Advisories._RANK.get(str(severity), len(Advisories._RANK)) >= floor

        vulnerabilities: Mapping[str, Any] = report["vulnerabilities"]
        advisories: dict[tuple[str, str], Advisory] = {}
        for name, entry in vulnerabilities.items():
            for via in entry.get("via", ()):
                if isinstance(via, Mapping):
                    advisory = self._advisory(name, via)
                    advisories[(advisory.id, advisory.package)] = advisory

        mine = [e for e in exceptions if e.workspace == workspace]
        live = {(e.advisory, e.package): e for e in mine if today < e.expires}
        expired = tuple(e for e in mine if today >= e.expires)
        blocking: list[Advisory] = []
        excepted: list[tuple[Advisory, AdvisoryException]] = []
        for key, advisory in sorted(advisories.items()):
            if not at_level(advisory.severity):
                continue
            if key in live:
                excepted.append((advisory, live[key]))
            else:
                blocking.append(advisory)
        used = {(advisory.id, advisory.package) for advisory, _ in excepted}
        stale = tuple(e for key, e in live.items() if key not in used)

        def roots(name: str, seen: set[str]) -> set[tuple[str, str]]:
            """Every advisory at the level that `name` is vulnerable through."""
            if name in seen:
                return set()
            seen.add(name)
            found: set[tuple[str, str]] = set()
            for via in vulnerabilities.get(name, {}).get("via", ()):
                if isinstance(via, Mapping):
                    advisory = self._advisory(name, via)
                    if at_level(advisory.severity):
                        found.add((advisory.id, advisory.package))
                else:
                    found |= roots(str(via), seen)
            return found

        unexplained: list[str] = []
        covered: list[str] = []
        excepted_packages = {advisory.package for advisory, _ in excepted}
        for name, entry in sorted(vulnerabilities.items()):
            if not at_level(entry.get("severity", "")):
                continue
            behind = roots(name, set())
            if not behind:
                unexplained.append(name)
            elif behind <= used and name not in excepted_packages:
                covered.append(name)
        return AdvisoryVerdict(
            workspace=workspace,
            blocking=tuple(blocking),
            excepted=tuple(excepted),
            expired=expired,
            stale=stale,
            unexplained=tuple(unexplained),
            covered=tuple(covered),
        )

    @staticmethod
    def _advisory(name: str, via: Mapping[str, Any]) -> Advisory:
        """One `via` object of the report entry for `name`, as an advisory."""
        url = str(via.get("url", ""))
        found = Advisories._GHSA.search(url)
        return Advisory(
            id=found.group(0) if found else url or f"npm advisory {via.get('source')}",
            package=str(via.get("name", name)),
            severity=str(via.get("severity", "")),
            title=str(via.get("title", "")),
            url=url,
            range=str(via.get("range", "")),
        )

    # ------------------------------------------------------------------ the fix

    @staticmethod
    def dev_only(lockfile: Path, package: str) -> bool:
        """Whether `package` is dev-only in `lockfile`: present, and every copy marked `dev`.

        npm marks a package `dev` only when nothing that ships reaches it. A copy that is
        absent from the lockfile, or one that is not so marked, is not dev-only: the answer is
        false whenever it cannot be shown true.
        """
        try:
            document = json.loads(lockfile.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        packages = document.get("packages") if isinstance(document, Mapping) else None
        if not isinstance(packages, Mapping):
            return False
        copies = [
            entry
            for path, entry in packages.items()
            if path == f"node_modules/{package}" or path.endswith(f"/node_modules/{package}")
        ]
        return bool(copies) and all(
            isinstance(entry, Mapping) and entry.get("dev") is True for entry in copies
        )

    def patched_version(self, advisory: str, package: str) -> str | None:
        try:
            data = self._reads.advisory(advisory)
        except (RuntimeError, OSError, ValueError) as exc:
            raise RuntimeError(f"the advisory database could not be read: {exc}") from exc
        affected = data.get("vulnerabilities") if isinstance(data, Mapping) else None
        if not isinstance(affected, list):
            raise RuntimeError(  # noqa: TRY004 - an unreadable source, as every other here
                f"the advisory database returned no affected packages for {advisory}"
            )
        listed = False
        for item in affected:
            if not isinstance(item, Mapping):
                continue
            named = item.get("package", {})
            if not isinstance(named, Mapping) or named.get("name") != package:
                continue
            if named.get("ecosystem", "npm") != "npm":
                continue
            listed = True
            patched = item.get("first_patched_version")
            if isinstance(patched, Mapping):  # the older shape: {"identifier": "1.2.3"}
                patched = patched.get("identifier")
            if isinstance(patched, str) and patched.strip():
                return patched.strip()
        if not listed:
            raise RuntimeError(f"the advisory database does not list {package} under {advisory}")
        return None

    # ------------------------------------------------------------------ the command

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument(
            "--workspace",
            action="append",
            default=None,
            metavar="PATH",
            help="a repository-relative directory holding a package-lock.json to audit"
            " (repeatable; default: the repository root)",
        )
        parser.add_argument(
            "--audit-file",
            type=Path,
            default=None,
            metavar="JSON",
            help="judge a saved `npm audit --json` report instead of running npm"
            " (one --workspace only)",
        )
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        return cls().run(args.workspace or ["."], args.audit_file)

    def run(self, workspaces: Sequence[str], audit_file: Path | None = None) -> int:
        cfg = self._config()
        policy = cfg.advisories
        where = policy.exceptions_file
        try:
            declared = self.exceptions(cfg.root / where)
            names = [
                InfrastructureGhConfig._repository_relative("--workspace", ws) for ws in workspaces
            ]
        except ValueError as exc:
            print(f"::error::{where}: {exc}")
            return 1
        if audit_file is not None and len(names) != 1:
            print("::error::--audit-file judges one report, so it takes exactly one --workspace")
            return 1
        failed = False
        # An exception for a workspace that has no lockfile can never be checked, so it is
        # never honoured either: it is stale wherever the check runs.
        for exception in declared:
            if not (cfg.root / exception.workspace / Advisories._LOCKFILE).is_file():
                print(
                    f"::error::{where}: the exception for {exception.advisory} in"
                    f" {exception.package} names {exception.workspace}, which has no"
                    f" {Advisories._LOCKFILE}; remove it"
                )
                failed = True
        patched: dict[tuple[str, str], str | None | RuntimeError] = {}
        dev_only: dict[tuple[str, str], bool] = {}
        today = self._today()
        for name in names:
            try:
                if audit_file is not None:
                    report = self._readable(
                        json.loads(audit_file.read_text(encoding="utf-8")), str(audit_file)
                    )
                else:
                    report = self.audit(cfg.root / name)
            except AdvisoryServiceUnavailable as exc:
                if policy.on_unavailable == "warn":
                    print(
                        f"::warning::{name}: {exc}; the workspace was not audited"
                        " ([advisories] on_unavailable = warn)"
                    )
                else:
                    print(f"::error::{name}: {exc}")
                    failed = True
                continue
            except (RuntimeError, OSError, ValueError) as exc:
                print(f"::error::{name}: {exc}")
                failed = True
                continue
            verdict = self.verdict(
                report,
                workspace=name,
                exceptions=declared,
                audit_level=policy.audit_level,
                today=today,
            )
            for _advisory, exception in verdict.excepted:
                key = (exception.advisory, exception.package)
                if key not in patched:
                    try:
                        patched[key] = self.patched_version(*key)
                    except RuntimeError as exc:
                        patched[key] = exc
                if exception.fix_unreachable is not None:
                    dev_only[key] = self.dev_only(
                        cfg.root / name / Advisories._LOCKFILE, exception.package
                    )
            if not self._print(verdict, report, patched, dev_only, today, policy):
                failed = True
        return 1 if failed else 0

    def _print(
        self,
        verdict: AdvisoryVerdict,
        report: Mapping[str, Any],
        patched: Mapping[tuple[str, str], str | None | RuntimeError],
        dev_only: Mapping[tuple[str, str], bool],
        today: date,
        policy: AdvisoriesConfig,
    ) -> bool:
        """Print one workspace's verdict; whether it passed."""
        level, where, ws = policy.audit_level, policy.exceptions_file, verdict.workspace
        counts = report.get("metadata", {}).get("vulnerabilities", {})
        print(
            f"vibey-gh: {ws}: npm audit at {level} or worse"
            f" ({counts.get('total', len(report['vulnerabilities']))} vulnerable package(s)"
            " reported in all)"
        )
        ok = verdict.ok
        for advisory, exception in verdict.excepted:
            left = (exception.expires - today).days
            print(
                f"  excepted  {advisory.id} in {advisory.package} ({advisory.severity}):"
                f" until {exception.expires}, {left} day(s) left -- declared in {where}"
            )
            print(f"            retires when: {exception.retire_when}")
            fix = patched[(exception.advisory, exception.package)]
            if isinstance(fix, RuntimeError):
                print(
                    f"::error::{ws}: could not confirm that no patched {exception.package}"
                    f" exists for {exception.advisory} ({fix}); an exception is honoured only"
                    " while that is known"
                )
                ok = False
            elif fix is not None and exception.fix_unreachable is None:
                print(
                    f"::error::{ws}: {exception.package} {fix} fixes {exception.advisory};"
                    f" upgrade to it and remove the exception from {where}"
                )
                ok = False
            elif fix is not None and not dev_only[(exception.advisory, exception.package)]:
                print(
                    f"::error::{ws}: {exception.package} {fix} fixes {exception.advisory}, and"
                    f" fix_unreachable is honoured only for a package that is dev-only in the"
                    f" {Advisories._LOCKFILE}; this one is not, so it ships. Upgrade to it and remove the"
                    f" exception from {where}"
                )
                ok = False
            elif fix is not None:
                print(
                    f"            {exception.package} {fix} fixes it but cannot be taken (the"
                    f" package is dev-only): {exception.fix_unreachable}"
                )
            else:
                print(
                    f"            no patched {exception.package} is published (advisory database)"
                )
            if left <= policy.warn_days:
                print(
                    f"::warning::{ws}: the exception for {exception.advisory} in"
                    f" {exception.package} expires on {exception.expires}; take the fix or"
                    f" re-decide it in {where}"
                )
        for name in verdict.covered:
            print(
                f"  covered   {name}: {level} or worse only through the excepted advisories above"
            )
        for advisory in verdict.blocking:
            print(
                f"::error::{ws}: {advisory.id} in {advisory.package} ({advisory.severity}):"
                f" {advisory.title} -- {advisory.url or 'no URL reported'}"
            )
        for exception in verdict.expired:
            print(
                f"::error::{ws}: the exception for {exception.advisory} in {exception.package}"
                f" expired on {exception.expires}; take the fix, or re-decide it with fresh"
                f" evidence in {where}"
            )
        for exception in verdict.stale:
            print(
                f"::error::{ws}: the exception for {exception.advisory} in {exception.package}"
                f" matches nothing at {level} or worse; remove it from {where}"
            )
        for name in verdict.unexplained:
            print(
                f"::error::{ws}: npm audit puts {name} at {level} or worse with no advisory at"
                " that level behind it; refusing a report this check cannot account for"
            )
        if ok:
            print(
                f"vibey-gh: {ws}: no unexcepted advisory at {level} or worse;"
                f" {len(verdict.excepted)} excepted"
            )
        return ok
