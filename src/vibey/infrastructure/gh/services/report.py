# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Enforce that every code change is attributable.

Two places, because a change can be either:

1. **Source files** carry a header comment — but only files whose language HAS comments,
   and only files that are code.
2. **Every commit** carries a trailer. This is what makes the rule total: a change to a
   Markdown document, a JSON manifest, or any generated artefact still arrives as a
   commit, and the commit is fingerprinted even when the file cannot be.

The second point is the whole design. A naive "comment in every changed file" rule cannot
express itself in JSON, and corrupts content whose bytes are meaningful — a generated
document verified against its source, or Markdown that a model loads as context. The
trailer covers those without touching them.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.branch_tracer import BranchTracer
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.report_interface import ReportInterface


@dataclass
class Report(ReportInterface):
    HEAD_LINES = 5

    COMMIT_RANGE_SCOPE = ("--no-merges", "--first-parent")

    CONVENTIONAL_SUBJECT = re.compile(
        r"^(?:[a-z][a-z0-9-]*)(?:\([a-z0-9][a-z0-9._/-]*\))?!?: [^\s].*$"
    )

    missing_header: list[Path]
    superseded_header: list[Path]
    duplicate_header: list[Path]
    missing_trailer: list[str]
    invalid_subject: list[str]
    branch_logging: list[str]
    checked_files: int

    @property
    def ok(self) -> bool:
        return (
            not self.missing_header
            and not self.superseded_header
            and not self.duplicate_header
            and not self.missing_trailer
            and not self.invalid_subject
            and not self.branch_logging
        )

    @staticmethod
    def conventional_subject(subject: str) -> bool:
        return bool(Report.CONVENTIONAL_SUBJECT.fullmatch(subject.strip()))

    @staticmethod
    def normalize_commit_message(message: str) -> str:
        """Return a Conventional Commit message without disturbing its body or trailers."""
        if not message:
            return message
        subject_line, separator, rest = message.partition("\n")
        carriage_return = "\r" if subject_line.endswith("\r") else ""
        subject = subject_line.removesuffix("\r").strip()
        if subject and not Report.conventional_subject(subject):
            return f"chore: {subject}{carriage_return}{separator}{rest}"
        return message

    @staticmethod
    def normalize_provenance_message(message: str, cfg: GhConfig | None = None) -> str:
        """Normalize a topic commit and append the configured provenance trailer.

        This is reserved for the guarded Dependabot repair workflow. Human-authored commits
        still go through the normal hook, while this bookkeeping-only repair lets the bot's
        same-repository branch satisfy the repository's provenance contract automatically.
        """
        cfg = cfg or InfrastructureGhConfig.load_config()
        normalized = Report.normalize_commit_message(message).rstrip()
        if not normalized:
            return message
        pattern = re.compile(rf"^{re.escape(cfg.trailer_key)}:\s*\S", re.MULTILINE | re.IGNORECASE)
        if pattern.search(normalized):
            return normalized + "\n"
        trailer = os.environ.get("VIBEY_GH_PROVENANCE_TRAILER") or cfg.trailer
        return f"{normalized}\n\n{trailer}\n"

    @staticmethod
    def commits_with_invalid_subject(rev_range: str, cfg: GhConfig) -> list[str]:
        result = subprocess.run(
            ["git", "log", *Report.COMMIT_RANGE_SCOPE, "--format=%H%x1f%s%x1e", rev_range],
            cwd=cfg.root,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"cannot read {rev_range}: {result.stderr.strip()}")
        invalid = []
        for record in filter(None, (item.strip("\n") for item in result.stdout.split("\x1e"))):
            sha, subject = (record.split("\x1f") + [""])[:2]
            if not Report.conventional_subject(subject):
                invalid.append(f"{sha[:9]} {subject}")
        return invalid

    @staticmethod
    def sources(cfg: GhConfig) -> list[Path]:
        seen: list[Path] = []
        for pattern in cfg.sources:
            for path in sorted(cfg.root.glob(pattern)):
                if path.is_file() and path not in seen:
                    seen.append(path)
        return seen

    @staticmethod
    def header_occurrences(text: str, cfg: GhConfig) -> int:
        return sum(
            1 for line in text.splitlines()[: Report.HEAD_LINES] if line.strip() == cfg.header
        )

    @staticmethod
    def has_header(text: str, cfg: GhConfig) -> bool:
        return Report.header_occurrences(text, cfg) > 0

    @staticmethod
    def superseded_headers(text: str, cfg: GhConfig) -> int:
        """Header lines carrying a text this project used to stamp, within the head window."""
        old = {f"# {t}" for t in cfg.superseded_texts}
        return sum(1 for line in text.splitlines()[: Report.HEAD_LINES] if line.strip() in old)

    @staticmethod
    def replace_superseded(text: str, cfg: GhConfig) -> str:
        """Rewrite superseded header lines to the current header, in place.

        Replacement, not insertion: `--apply` used to only insert the current header, so a
        fingerprint-text change left the old line behind underneath the new one — 770 files
        across five repositories carried two provenance comments while `check` reported ok.
        If the current header is also present (that exact stacking), the superseded line is
        simply removed instead of duplicating it.
        """
        already = Report.has_header(text, cfg)
        old = {f"# {t}" for t in cfg.superseded_texts}
        kept: list[str] = []
        replaced = False
        for index, line in enumerate(text.splitlines(keepends=True)):
            if index < Report.HEAD_LINES and line.strip() in old:
                if already or replaced:
                    continue
                newline = "\r\n" if line.endswith("\r\n") else "\n"
                kept.append(cfg.header + newline)
                replaced = True
                continue
            kept.append(line)
        return "".join(kept)

    @staticmethod
    def insert_header(text: str, cfg: GhConfig) -> str:
        """Header on line 1, or straight after a shebang if the file has one."""
        lines = text.splitlines(keepends=True)
        at = 1 if lines and lines[0].startswith("#!") else 0
        lines.insert(at, cfg.header + "\n")
        return "".join(lines)

    @staticmethod
    def dedupe_header(text: str, cfg: GhConfig) -> str:
        """Collapse repeated header lines within the head window down to the first."""
        lines = text.splitlines(keepends=True)
        seen = False
        kept = []
        for index, line in enumerate(lines):
            if index < Report.HEAD_LINES and line.strip() == cfg.header:
                if seen:
                    continue
                seen = True
            kept.append(line)
        return "".join(kept)

    @staticmethod
    def commits_missing_trailer(rev_range: str, cfg: GhConfig) -> list[str]:
        result = subprocess.run(
            ["git", "log", *Report.COMMIT_RANGE_SCOPE, "--format=%H%x1f%s%x1f%b%x1e", rev_range],
            cwd=cfg.root,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"cannot read {rev_range}: {result.stderr.strip()}")

        pattern = re.compile(rf"^{re.escape(cfg.trailer_key)}:\s*\S", re.MULTILINE | re.IGNORECASE)
        missing = []
        for record in filter(None, (r.strip("\n") for r in result.stdout.split("\x1e"))):
            sha, subject, body = (record.split("\x1f") + ["", ""])[:3]
            if not pattern.search(body):
                missing.append(f"{sha[:9]} {subject}")
        return missing

    @staticmethod
    def check(
        cfg: GhConfig | None = None, rev_range: str | None = None, apply: bool = False
    ) -> Report:
        cfg = cfg or InfrastructureGhConfig.load_config()
        files = Report.sources(cfg)

        # Superseded headers are handled FIRST, so a file whose only header is an old text is
        # repaired by replacement rather than reported missing and given a second line.
        stale = [
            p for p in files if Report.superseded_headers(p.read_text(encoding="utf-8"), cfg) > 0
        ]
        if apply:
            for path in stale:
                path.write_text(
                    Report.replace_superseded(path.read_text(encoding="utf-8"), cfg),
                    encoding="utf-8",
                )
            stale = []

        occurrences = {
            p: Report.header_occurrences(p.read_text(encoding="utf-8"), cfg) for p in files
        }
        missing = [p for p in files if occurrences[p] == 0 and p not in stale]
        duplicated = [p for p in files if occurrences[p] > 1]
        if apply:
            for path in missing:
                path.write_text(
                    Report.insert_header(path.read_text(encoding="utf-8"), cfg), encoding="utf-8"
                )
            for path in duplicated:
                path.write_text(
                    Report.dedupe_header(path.read_text(encoding="utf-8"), cfg), encoding="utf-8"
                )
            missing = []
            duplicated = []

        trailers = Report.commits_missing_trailer(rev_range, cfg) if rev_range else []
        subjects = Report.commits_with_invalid_subject(rev_range, cfg) if rev_range else []
        branch_logging = BranchTracer.branch_logging_problems(files)
        return Report(
            missing_header=missing,
            superseded_header=stale,
            duplicate_header=duplicated,
            missing_trailer=trailers,
            invalid_subject=subjects,
            branch_logging=branch_logging,
            checked_files=len(files),
        )
