# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import re
import subprocess
import tomllib
from datetime import UTC, date, datetime

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.flattener import Flattener
from vibey.infrastructure.gh.services.interfaces.versioning_interface import VersioningInterface
from vibey.infrastructure.gh.services.package_manifests import PackageManifests


class Versioning(VersioningInterface):
    """Derive the release version from what actually changed.

    This has to be automatic, not remembered. A PyPI upload with `skip-existing` turns an
    unbumped release into a green run that publishes nothing, silently, with no warning — so
    a human-maintained version is a silent-failure generator.

        breaking marker        -> MAJOR   the range said so; outranks the two lines below it
        content_paths changed  -> MINOR   the product changed; users receive something new
        only code_paths        -> PATCH   an internal fix
        neither                -> NONE    docs, CI, tooling: nothing an installed user gets
        version already ahead  -> NONE    a deliberate bump is in place; never double it,
                                          unless the range now owes more (#393): a staged
                                          minor followed by a break is raised to the major
        above [version] max_major -> NONE  refused: nothing is derived from, or raised to, a
                                          major over the ceiling; a staged version at or under
                                          it beside a released one over it is a renumber, kept

    MAJOR escalates a decision the two lines under it already reached; it never creates one.
    A range that reaches no installed user still releases nothing, and writing
    `BREAKING-CHANGE:` over a documentation edit does not change that.

    `none` is a legitimate and common answer. The promotion still happens; it simply does not
    publish, which is correct rather than a failure.
    """

    VERSION_RE = re.compile(
        r'^([ \t]*(?:__version__|CURRENT)(?:[ \t]*:[ \t]*Final)?\s*=\s*")([^"]+)(")', re.MULTILINE
    )

    JSON_VERSION_KEYS = ("version",)

    MANIFESTS = PackageManifests()

    TOML_VERSION_RE = re.compile(r'^(version\s*=\s*")([^"]+)(")', re.MULTILINE)

    CFF_VERSION_RE = re.compile(r"^(version:[ \t]*)(\S+)([ \t]*)$", re.MULTILINE)

    CFF_DATE_RE = re.compile(
        r"^(date-released:[ \t]*)(\"?)(\d{4}-\d{2}-\d{2})(\"?)([ \t]*)$", re.MULTILINE
    )

    @staticmethod
    def _toml_version(text: str) -> str | None:
        """The [project] version, read with the parser rather than a regex."""
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            return None
        version = data.get("project", {}).get("version")
        return str(version) if version is not None else None

    @staticmethod
    def _project_table(text: str) -> tuple[int, int]:
        """(start, end) character offsets of the [project] table's body."""
        match = re.search(r"^\[project\]\s*$", text, re.MULTILINE)
        if match is None:
            raise RuntimeError("no [project] table")
        start = match.end()
        nxt = re.search(r"^\[", text[start:], re.MULTILINE)
        return start, start + (nxt.start() if nxt else len(text) - start)

    @staticmethod
    def _git(cfg: GhConfig, *args: str) -> str:
        r = subprocess.run(
            ["git", *args], cwd=cfg.root, capture_output=True, text=True, check=False
        )
        if r.returncode:
            raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
        return r.stdout

    @staticmethod
    def read_version(cfg: GhConfig) -> str:
        """The working version, from the first configured version file."""
        for rel in cfg.version_files:
            path = cfg.root / rel
            if not path.is_file():
                continue
            if Versioning.MANIFESTS.owns(rel):
                version = Versioning.MANIFESTS.read(rel, path.read_text(encoding="utf-8"))
                if version is not None:
                    return version
            elif path.suffix == ".json":
                data = json.loads(path.read_text(encoding="utf-8"))
                meta = data.get("metadata", data)
                for key in Versioning.JSON_VERSION_KEYS:
                    if key in meta:
                        return str(meta[key])
            elif path.suffix == ".toml":
                version = Versioning._toml_version(path.read_text(encoding="utf-8"))
                if version is not None:
                    return version
            elif path.suffix == ".cff":
                match = Versioning.CFF_VERSION_RE.search(path.read_text(encoding="utf-8"))
                if match:
                    return match.group(2)
            else:
                match = Versioning.VERSION_RE.search(path.read_text(encoding="utf-8"))
                if match:
                    return match.group(2)
        raise RuntimeError("no version found in any configured version file")

    @staticmethod
    def read_version_at(cfg: GhConfig, ref: str) -> str | None:
        for rel in cfg.version_files:
            r = subprocess.run(
                ["git", "show", f"{ref}:{rel}"],
                cwd=cfg.root,
                capture_output=True,
                text=True,
                check=False,
            )
            if r.returncode:
                continue
            if Versioning.MANIFESTS.owns(rel):
                version = Versioning.MANIFESTS.read(rel, r.stdout)
                if version is not None:
                    return version
            elif rel.endswith(".json"):
                try:
                    data = json.loads(r.stdout)
                except json.JSONDecodeError:
                    continue
                meta = data.get("metadata", data)
                for key in Versioning.JSON_VERSION_KEYS:
                    if key in meta:
                        return str(meta[key])
            elif rel.endswith(".toml"):
                version = Versioning._toml_version(r.stdout)
                if version is not None:
                    return version
            elif rel.endswith(".cff"):
                match = Versioning.CFF_VERSION_RE.search(r.stdout)
                if match:
                    return match.group(2)
            else:
                match = Versioning.VERSION_RE.search(r.stdout)
                if match:
                    return match.group(2)
        return None

    @staticmethod
    def bump(version: str, level: str, max_major: int | None = None) -> str:
        """The next version at `level` — `major`, `minor`, or anything else meaning patch.

        `major` is derived like the other two, not chosen. A version this function cannot
        produce is a version the next release derives from a number the machine does not
        believe in: `decide` reads the working version back, sees it ahead of the released
        one, and answers "a deliberate bump is in place" — once, for that release. The
        release after it derives from the hand-written number as though the tool had written
        it. So the only safe way to reach 1.0.0 is for the deriver to be able to reach it.

        `max_major` (`[version] max_major`) is the operator's ceiling: a `major` that would
        land above it is a `minor` instead, so a project that has not declared 1.0.0 cannot
        be carried there by a breaking-change marker. Unset, nothing is capped.
        """
        major, minor, patch = (int(p) for p in version.split(".")[:3])
        if level == "major" and not Versioning._capped(version, max_major):
            return f"{major + 1}.0.0"
        if level == "major":
            level = "minor"
        return f"{major}.{minor + 1}.0" if level == "minor" else f"{major}.{minor}.{patch + 1}"

    @staticmethod
    def _capped(version: str, max_major: int | None) -> bool:
        """True when a major bump of `version` would exceed `[version] max_major`.

        Module-level beside `bump`, its caller, for the reason `decide` is (ADR-0016 has not
        converged this module yet)."""
        return max_major is not None and int(version.split(".")[0]) + 1 > max_major

    @staticmethod
    def exceeds_cap(version: str, max_major: int | None) -> bool:
        """True when `version` itself is already above `[version] max_major`.

        `_capped` asks whether the NEXT major would cross the ceiling; this asks whether the
        version in hand already has. While the cap is set, the deriver never answers with a
        version above it, and a version above it is never derived from: a range classified
        against `4.6.0` under `max_major = 0` owes `4.7.0`, which is the cap undone by a
        minor. Unset, or a version whose major is not a number, is never above the cap --
        the second is left exactly as it was, as `_staged` leaves every version it cannot
        read. Public because `promote` and `merge_train` refuse to ship such a version too.
        Module-level beside `_capped` for the reason `decide` is (ADR-0016 has not converged
        this module yet)."""
        if max_major is None:
            return False
        try:
            return int(version.split(".")[0]) > max_major
        except ValueError:
            return False

    @staticmethod
    def _cap_refusal(version: str, max_major: int | None) -> str:
        """The reason given when `version` is above the cap: names both, says what to do."""
        return (
            f"{version} is above [version] max_major = {max_major}; refusing to derive a "
            f"version from it — renumber to a major of {max_major} or less, or raise the cap"
        )

    @staticmethod
    def breaking_marker(cfg: GhConfig, since: str, head: str) -> str | None:
        """The first breaking-change declaration in `since..head`, verbatim, or None.

        Conventional Commits accepts two ways to say it and this reads both: a
        `BREAKING-CHANGE:` / `BREAKING CHANGE:` footer anywhere in the range, and a `!` before
        the colon of any subject in it. Neither is spelled here. Both are asked of
        `flatten.Flattener`, which already owns them for this package, because THE TWO MUST
        AGREE: `vibey-gh flatten` re-marks the flattened subject with `!` and carries every
        breaking footer forward onto the commit it writes. If this module read the range more
        narrowly than that one writes it, `vibey-gh` would publish a minor over a commit
        `vibey-gh` itself had just marked breaking — one half of this package contradicting
        the other, in the direction nobody notices until somebody's build breaks against a
        version that promised not to.

        Every commit is read, not the first. That is the same lesson `_breaking_footers`
        records: a range routinely breaks something in a later commit than the one whose
        subject survives a flatten.
        """
        log = Versioning._git(
            cfg, "log", "--reverse", "--no-merges", "--format=%B%x1e", f"{since}..{head}"
        )
        for raw in log.split("\x1e"):
            body = raw.strip("\n")
            if not body:
                continue
            subject = body.partition("\n")[0]
            if Flattener._marks_breaking(subject):
                return subject.strip()
            footers = Flattener._breaking_lines(body)
            if footers:
                return footers[0][1]
        return None

    @staticmethod
    def _provenance_only(cfg: GhConfig, since: str, path: str) -> bool:
        """True when every changed line in `path` is a provenance header line.

        The fingerprint header is the one diff this tool can prove is inert: it writes the
        header, knows its exact text — current and superseded alike — and enforces it
        byte-for-byte. Without this filter, adopting the fingerprint or migrating
        `fingerprint.text` counts as a content change and derives a minor release whose entire
        diff is comments. Observed on a live adoption: 181 files gained the header and nothing
        else, and the repository was bumped 0.4.1 -> 0.5.0 for it. Superseded texts count so a
        text MIGRATION (old line out, new line in) is discounted the same as a fresh stamp.

        Only comment forms of the header count. A header line plus any other change keeps the
        file counting, because the file then contains a real change.
        """
        markers = (cfg.text, *cfg.superseded_texts)
        diff = Versioning._git(cfg, "diff", "--unified=0", since, "HEAD", "--", path)
        saw_content_line = False
        for line in diff.splitlines():
            if not line or line[0] not in "+-" or line.startswith(("+++", "---")):
                continue
            saw_content_line = True
            body = line[1:].strip()
            # Any comment leader is fine; what identifies the line is the header text itself.
            if not any(marker in body for marker in markers):
                return False
        return saw_content_line

    @staticmethod
    def decide(cfg: GhConfig, since: str) -> tuple[str | None, str]:
        released = Versioning.read_version_at(cfg, since)
        if released is None:
            return None, f"cannot read a version at {since}; refusing to guess"

        working = Versioning.read_version(cfg)
        if working != released:
            return Versioning._staged(
                cfg,
                since,
                "HEAD",
                released,
                working,
                f"already at {working} while {since} is {released} — "
                "a deliberate bump is in place, leaving it alone",
            )

        return Versioning._classify(cfg, since, "HEAD", working)

    @staticmethod
    def owed_at(cfg: GhConfig, since: str, head: str) -> tuple[str | None, str]:
        """What `decide` would say about an arbitrary committed head — the merge-time
        re-derivation (#254). A promotion opened when everything was bumped can gain
        bump-deriving merges before it merges; the merger re-asks this question against
        the CURRENT head, and a non-None answer means the promotion owes a release
        commit and is not ready. Reads committed state only — no working tree."""
        released = Versioning.read_version_at(cfg, since)
        if released is None:
            return None, f"cannot read a version at {since}; refusing to guess"
        staged = Versioning.read_version_at(cfg, head)
        if staged is None:
            return None, f"cannot read a version at {head}; refusing to guess"
        if staged != released:
            return Versioning._staged(
                cfg,
                since,
                head,
                released,
                staged,
                f"already at {staged} while {since} is {released} — a deliberate bump is in place",
            )
        return Versioning._classify(cfg, since, head, staged)

    @staticmethod
    def _staged(
        cfg: GhConfig, since: str, head: str, released: str, staged: str, kept: str
    ) -> tuple[str | None, str]:
        """A staged bump is kept — unless the range now owes a higher one (#393).

        A deliberate bump is never doubled and never lowered. But a staged `2.1.0` followed
        by a breaking change is not a decision this module may keep: MAJOR escalates what the
        range already reached, so the range, derived against the RELEASED version, owes
        `3.0.0`, and publishing `2.1.0` would ship a break under a minor number. A staged
        version this module cannot read as `major.minor.patch` is left exactly as it was.

        Under `[version] max_major` a staged version is never raised past the ceiling, and a
        staged version already above it is refused rather than kept. A RELEASED version above
        the ceiling with a staged one at or under it is a declared renumber (`4.6.0` released,
        `0.3.0` staged, cap `0`): the range is not classified against the released number,
        because everything derived from it would carry its major back over the cap.

        A module function, like `decide` and `owed_at` — its only callers — in a module that
        ADR-0016 has not converged yet; it moves into their class when they do.
        """
        if Versioning.exceeds_cap(staged, cfg.max_major):
            return None, Versioning._cap_refusal(staged, cfg.max_major)
        if Versioning.exceeds_cap(released, cfg.max_major):
            return None, (
                f"{kept} — a renumber under [version] max_major = {cfg.max_major}: "
                f"{released} is above the cap, so nothing is derived from it"
            )
        owed, why = Versioning._classify(cfg, since, head, released)
        if owed is None:
            return None, kept
        try:
            higher = tuple(int(p) for p in owed.split(".")[:3]) > tuple(
                int(p) for p in staged.split(".")[:3]
            )
        except ValueError:
            return None, kept
        if higher:
            return owed, f"staged {staged} raised to {owed}: {why}"
        return None, kept

    @staticmethod
    def _classify(cfg: GhConfig, since: str, head: str, working: str) -> tuple[str | None, str]:
        # A working version already above the cap derives nothing: any level bumped from it
        # keeps its major, so the answer would be a version above the cap (see exceeds_cap).
        if Versioning.exceeds_cap(working, cfg.max_major):
            return None, Versioning._cap_refusal(working, cfg.max_major)
        changed = [
            line
            for line in Versioning._git(cfg, "diff", "--name-only", since, head).splitlines()
            if line
        ]
        if not changed:
            return None, f"no changes since {since}"
        # Discount files whose entire diff is the provenance header before classifying, so
        # stamping a repository (or re-stamping it after a fingerprint.text change) never
        # manufactures a release by itself. See _provenance_only.
        substantive = [f for f in changed if not Versioning._provenance_only(cfg, since, f)]
        discounted = len(changed) - len(substantive)
        changed = substantive
        if not changed:
            return None, (
                f"{discounted} file(s) changed, but every changed line is the provenance "
                "header — comments reach no installed user, so there is nothing to release"
            )
        if any(f.startswith(p) for f in changed for p in cfg.content_paths):
            level, why = "minor", "packaged content changed"
        elif any(f.startswith(p) for f in changed for p in cfg.code_paths):
            level, why = "patch", "only internal code changed"
        else:
            return None, (
                f"{len(changed)} file(s) changed but none reach an installed user "
                "(docs, workflows, tooling) — nothing to release"
            )
        # Asked only once the range has been shown to reach an installed user. A break is a
        # promise about an interface somebody installed, so a range that ships nothing has no
        # interface to break — and a MAJOR derived from a docs-only diff would be a version
        # number asserting an incompatibility that does not exist.
        marker = Versioning.breaking_marker(cfg, since, head)
        if marker is not None:
            if Versioning._capped(working, cfg.max_major):
                return Versioning.bump(working, "major", cfg.max_major), (
                    f"{why}, and the range declares a break "
                    f"(capped to a minor: [version] max_major = {cfg.max_major}): {marker}"
                )
            return Versioning.bump(
                working, "major"
            ), f"{why}, and the range declares a break: {marker}"
        return Versioning.bump(working, level), why

    @staticmethod
    def apply_version(
        cfg: GhConfig, new: str, *, released: date | None = None, regenerate: bool = True
    ) -> list[str]:
        """Write `new` into every configured version file. All of them, or the tree is
        inconsistent and its own validator will reject it.

        A citation file that states a `date-released:` gets `released` beside the new version
        -- today in UTC unless a caller names the day -- so the two never disagree.

        With `regenerate` (the default), every `[version] regenerate` command then runs and
        the files it rewrote are returned too, so they join the release commit. A dev build
        passes False: its tree is published, never committed, so re-deriving it buys nothing."""
        released = released or datetime.now(UTC).date()
        written = []
        for rel in cfg.version_files:
            path = cfg.root / rel
            if not path.is_file():
                continue
            if Versioning.MANIFESTS.owns(rel):
                text = Versioning.MANIFESTS.write(rel, path.read_text(encoding="utf-8"), new)
                path.write_text(text, encoding="utf-8")
            elif path.suffix == ".json":
                data = json.loads(path.read_text(encoding="utf-8"))
                target = data.get("metadata") if isinstance(data.get("metadata"), dict) else data
                target["version"] = new
                path.write_text(
                    json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )
            elif path.suffix == ".toml":
                text = path.read_text(encoding="utf-8")
                start, end = Versioning._project_table(text)
                patched, n = Versioning.TOML_VERSION_RE.subn(
                    rf"\g<1>{new}\g<3>", text[start:end], count=1
                )
                if n != 1:
                    raise RuntimeError(f"{rel}: expected one [project] version, found {n}")
                path.write_text(text[:start] + patched + text[end:], encoding="utf-8")
            elif path.suffix == ".cff":
                text = path.read_text(encoding="utf-8")
                patched, n = Versioning.CFF_VERSION_RE.subn(rf"\g<1>{new}\g<3>", text, count=1)
                if n != 1:
                    raise RuntimeError(f"{rel}: expected one top-level version:, found {n}")
                patched = Versioning.CFF_DATE_RE.sub(
                    rf"\g<1>\g<2>{released.isoformat()}\g<4>\g<5>", patched, count=1
                )
                path.write_text(patched, encoding="utf-8")
            else:
                text = path.read_text(encoding="utf-8")
                patched, n = Versioning.VERSION_RE.subn(rf"\g<1>{new}\g<3>", text, count=1)
                if n != 1:
                    raise RuntimeError(f"{rel}: expected one __version__ line, found {n}")
                path.write_text(patched, encoding="utf-8")
            written.append(rel)

        # A uv-managed project's lockfile pins its own package at the version just
        # replaced above -- self-referencing, since `uv sync` installs the project
        # editable. Leaving it stale doesn't fail quietly: uv.lock desync on this
        # commit and *only* this commit, then blocks the very promotion that just
        # produced it (`uv lock --check` fails, and CI never runs it any other
        # time). Re-lock whenever a pyproject.toml changed and a lockfile exists.
        if (
            any(rel.endswith("pyproject.toml") for rel in written)
            and (cfg.root / "uv.lock").is_file()
        ):
            r = subprocess.run(
                ["uv", "lock"], cwd=cfg.root, capture_output=True, text=True, check=False
            )
            if r.returncode:
                raise RuntimeError(f"uv lock: {r.stderr.strip()}")
            written.append("uv.lock")

        # The managed workflows are the other artefact derived from this number. With
        # `[install] pin_version` on in the repository that IS the fallback distribution, each
        # one pins the fallback install to its own `[project] version`, so a bump that does not
        # re-render leaves every deployed workflow pinning the PREVIOUS release -- and the
        # drift check fails on the release commit itself. Exactly the lockfile's failure mode,
        # fixed in the same breath rather than left to a runbook step. Imported here, not at
        # module scope: `install` reads `pyproject.toml` for the pin and must read it AFTER
        # this function has rewritten it.
        from vibey.infrastructure.gh.services.action import Action

        written.extend(Action.rerender_version_pinned(cfg))

        if regenerate:
            written.extend(path for path in Versioning._regenerate(cfg) if path not in written)

        return written

    @staticmethod
    def _regenerate(cfg: GhConfig) -> list[str]:
        """Run every `[version] regenerate` command and return the paths it changed.

        The third artefact class derived from the number, after the lockfile and the pinned
        workflows -- but one this package cannot know about, so the repository declares it.
        4.1.0 shipped a release commit whose continuation prompts still read 4.0.0, and the
        meta-test that renders them failed on that commit and on every pull request after it
        (2026-10-05). A command that fails stops the release: a commit whose derived files
        could not be re-derived is the stale commit this exists to prevent.

        Module-level beside `apply_version`, its only caller, for the reason that function is.
        """
        if not cfg.version_regenerate:
            return []
        before = Versioning._dirty(cfg)
        for argv in cfg.version_regenerate:
            run = subprocess.run(
                list(argv), cwd=cfg.root, capture_output=True, text=True, check=False
            )
            if run.returncode:
                detail = " ".join(((run.stderr or run.stdout) or "").split())[:300]
                raise RuntimeError(f"version.regenerate {' '.join(argv)!r} failed: {detail}")
        return sorted(Versioning._dirty(cfg) - before)

    @staticmethod
    def _dirty(cfg: GhConfig) -> set[str]:
        """Every changed or new path in the working tree. Diffed around the regenerators, so a
        path already changed before they ran -- a version file the bump wrote, already in the
        caller's list, or an edit that is nobody's release -- is never claimed by them.

        Module-level for the reason `_regenerate` is."""
        run = subprocess.run(
            ["git", "status", "--porcelain=v1", "--untracked-files=all", "-z"],
            cwd=cfg.root,
            capture_output=True,
            text=True,
            check=False,
        )
        if run.returncode:
            raise RuntimeError(f"version.regenerate needs a git work tree: {run.stderr.strip()}")
        entries = [entry for entry in run.stdout.split("\0") if entry]
        return {entry[3:] for entry in entries}

    @staticmethod
    def dev_version(cfg: GhConfig, build: str) -> str:
        """`<release>.dev<build>` — distinct per push, PEP 440 valid, and sorting before the
        release it anticipates, which is the correct relationship."""
        digits = re.sub(r"\D", "", str(build)) or "0"
        return f"{Versioning.read_version(cfg)}.dev{int(digits)}"
