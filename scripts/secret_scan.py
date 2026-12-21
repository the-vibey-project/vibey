# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fail when a tracked file holds something shaped like a credential.

    python scripts/secret_scan.py                 # every file git tracks
    python scripts/secret_scan.py a.py b/c.toml   # these files only (what pre-commit passes)

The credential shapes are the family's one catalogue, the same `SecretTextRedactor` the
ledger, claudeloop and codexloop redact with (vibey-runners-common, sub-doctrine 10.e): a
shape added to it is scanned for here with no change to this file. This script adds only what
a scan needs and a redactor does not -- a private-key header, a list of files, an allowlist
and an exit code -- and everything that could be a key is one, in `scripts/secret_scan.toml`
(12.c). A third-party scanner was not used because none shares that catalogue (capability gap:
a second list of shapes would drift from the first).

A finding names the file, the line and a fingerprint of the match; it never prints the match.
Exit 0 clean, 1 findings, 2 an unreadable configuration (a scan that could not run is never a
pass, 12.f).
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import re
import subprocess  # nosec B404 - one fixed argv, below
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from vibey.infrastructure.runners.services.secret_text_redactor import SecretTextRedactor

try:
    from scripts.interfaces.secret_scan_interface import (
        FileListerInterface,
        SecretScannerInterface,
    )
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.secret_scan_interface import (  # type: ignore[import-not-found,no-redef]
        FileListerInterface,
        SecretScannerInterface,
    )

#: Where this script finds its own configuration: the one location derived rather than
#: declared, because a tool must find its configuration before it can read anything out of
#: it (sub-doctrine 12.h states this exception and forbids widening it).
DEFAULT_CONFIG = Path(__file__).resolve().with_suffix(".toml")
REPO = Path(__file__).resolve().parents[1]

_PRIVATE_KEY_HEADER = re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----")


class SecretScanConfigError(ValueError):
    """The configuration is missing, unreadable or incomplete; the message says what to add."""


@dataclass(frozen=True)
class Finding:
    """One credential-shaped run. Carries a fingerprint, never the run."""

    path: str
    line: int
    fingerprint: str

    def render(self) -> str:
        return f"{self.path}:{self.line}: credential-shaped text (fingerprint {self.fingerprint})"


@dataclass(frozen=True)
class SecretScanSettings:
    """Everything `scripts/secret_scan.toml` declares, typed. A missing key is an error."""

    skip_globs: tuple[str, ...]
    max_bytes: int
    allow_paths: tuple[str, ...] = field(default=())
    allow_fingerprints: frozenset[str] = field(default=frozenset())

    @classmethod
    def load(cls, path: Path) -> SecretScanSettings:
        try:
            table = tomllib.loads(path.read_text(encoding="utf-8"))
            scan = table["secret_scan"]
            allow = table.get("allow", [])
            paths: list[str] = []
            prints: set[str] = set()
            for entry in allow:
                if not str(entry.get("reason", "")).strip():
                    raise SecretScanConfigError(f"an [[allow]] entry has no reason: {entry}")
                if "path" in entry:
                    paths.append(str(entry["path"]))
                elif "fingerprint" in entry:
                    prints.add(str(entry["fingerprint"]))
                else:
                    raise SecretScanConfigError(
                        f"an [[allow]] entry names no path or fingerprint: {entry}"
                    )
            return cls(
                skip_globs=tuple(scan["skip_globs"]),
                max_bytes=int(scan["max_bytes"]),
                allow_paths=tuple(paths),
                allow_fingerprints=frozenset(prints),
            )
        except SecretScanConfigError:
            raise
        except (OSError, KeyError, tomllib.TOMLDecodeError, TypeError, ValueError) as exc:
            raise SecretScanConfigError(f"{path}: {type(exc).__name__}: {exc}") from exc


class GitFileLister(FileListerInterface):
    """Lists the files git tracks."""

    def tracked(self, root: Path) -> Sequence[str]:
        # A fixed argv; the only variable is the working directory.
        out = subprocess.run(  # nosec B603 B607
            ["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True
        ).stdout
        return [name for name in out.decode("utf-8", "surrogateescape").split("\0") if name]


class SecretScanner(SecretScannerInterface):
    """Scans text with the family's one redactor, plus a private-key header."""

    def __init__(
        self,
        settings: SecretScanSettings,
        redactor: SecretTextRedactor | None = None,
    ) -> None:
        self._settings = settings
        self._redactor = redactor or SecretTextRedactor()
        self.skipped: list[str] = []

    def scan_text(self, path: str, text: str) -> list[Finding]:
        findings: list[Finding] = []
        for number, line in enumerate(text.splitlines(), start=1):
            spans = [(m.start(), m.end()) for m in _PRIVATE_KEY_HEADER.finditer(line)]
            spans += self._redactor.spans(line)
            for start, stop in sorted(spans):
                digest = hashlib.sha256(line[start:stop].encode("utf-8")).hexdigest()[:16]
                findings.append(Finding(path, number, digest))
        return findings

    def scan_files(self, root: Path, paths: Sequence[str]) -> list[Finding]:
        findings: list[Finding] = []
        for relative in paths:
            if self._skipped(relative):
                continue
            data = self._read(root / relative, relative)
            if data is None:
                continue
            findings += [
                found for found in self.scan_text(relative, data) if not self._allowed(found)
            ]
        return findings

    def _skipped(self, relative: str) -> bool:
        return any(fnmatch.fnmatch(relative, glob) for glob in self._settings.skip_globs)

    def _allowed(self, finding: Finding) -> bool:
        if finding.fingerprint in self._settings.allow_fingerprints:
            return True
        return any(fnmatch.fnmatch(finding.path, glob) for glob in self._settings.allow_paths)

    def _read(self, path: Path, relative: str) -> str | None:
        """The file as text, or None for a file that is not text, is gone, or is too large;
        a file too large or unreadable is named in `skipped`, never silently passed."""
        try:
            if path.is_symlink() or not path.is_file():
                return None
            if path.stat().st_size > self._settings.max_bytes:
                self.skipped.append(f"{relative}: larger than {self._settings.max_bytes} bytes")
                return None
            raw = path.read_bytes()
        except OSError as exc:
            self.skipped.append(f"{relative}: {type(exc).__name__}")
            return None
        if b"\0" in raw:
            return None  # binary
        return raw.decode("utf-8", errors="replace")


def main(
    argv: Sequence[str] | None = None,
    *,
    root: Path = REPO,
    lister: FileListerInterface | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("paths", nargs="*", help="files to scan; default: every tracked file")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)
    try:
        settings = SecretScanSettings.load(args.config)
    except SecretScanConfigError as exc:
        print(f"secret-scan: {exc}", file=sys.stderr)
        return 2
    scanner = SecretScanner(settings)
    paths = args.paths or (lister or GitFileLister()).tracked(root)
    findings = scanner.scan_files(root, paths)
    for note in scanner.skipped:
        print(f"secret-scan: not scanned, {note}", file=sys.stderr)
    for found in findings:
        print(found.render(), file=sys.stderr)
    if findings:
        print(
            f"secret-scan: {len(findings)} credential-shaped run(s). Remove the secret and rotate it; "
            "if it is a synthetic value, allow it in scripts/secret_scan.toml with a reason.",
            file=sys.stderr,
        )
        return 1
    print(f"secret-scan: clean ({len(paths)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
