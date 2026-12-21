# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.ci_areas import CiAreas
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.ci_areas_command_interface import (
    CiAreasCommandInterface,
)
from vibey.infrastructure.gh.services.interfaces.command_runner_interface import (
    CommandRunnerInterface,
)
from vibey.infrastructure.gh.services.subprocess_runner import SubprocessRunner


class CiAreasCommand(CiAreasCommandInterface):
    """`vibey-gh ci-areas` and `vibey-gh ci-matrix`."""

    def __init__(self, *, runner: CommandRunnerInterface | None = None) -> None:
        self._runner: CommandRunnerInterface = runner or SubprocessRunner()

    # ------------------------------------------------------------------ declaration

    @staticmethod
    def _common(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument(
            "--checkout",
            type=Path,
            default=None,
            help="the repository root (default: the nearest directory declaring a project)",
        )
        parser.add_argument(
            "--areas-config",
            type=Path,
            default=None,
            help=f"the area map (default: {CiAreas.AREAS_FILE} under the root)",
        )
        parser.add_argument(
            "--matrices-config",
            type=Path,
            default=None,
            help=f"the matrix map (default: {CiAreas.MATRICES_FILE} under the root)",
        )
        return parser

    @classmethod
    def declare_areas(cls, parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument("--base", default="", help="the base commit of the diff")
        parser.add_argument("--head", default="", help="the head commit of the diff")
        parser.add_argument("--event", default="", help="the GitHub event name")
        parser.add_argument(
            "--base-ref", default="", help="the branch the change merges into or was pushed to"
        )
        parser.add_argument(
            "--last-green",
            default="",
            help=(
                "the head commit of the last green run of this event (`vibey-gh ci-nightly "
                "last-green`); a skippable event whose --head is that commit runs nothing"
            ),
        )
        parser.add_argument(
            "--format",
            choices=("github-output", "json"),
            default="github-output",
            help="`key=value` lines for $GITHUB_OUTPUT, or one JSON object",
        )
        return cls._common(parser)

    @classmethod
    def declare_matrix(cls, parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument("--job", required=True, help="the matrix job, e.g. `tools`")
        parser.add_argument(
            "--tier", choices=CiAreas._TIERS, default="full", help="which rows to print"
        )
        return cls._common(parser)

    @classmethod
    def dispatch_areas(cls, args: argparse.Namespace) -> int:
        return cls().areas(
            base=args.base,
            head=args.head,
            event=args.event,
            base_ref=args.base_ref,
            fmt=args.format,
            paths=cls._paths(args),
            last_green=args.last_green,
        )

    @classmethod
    def dispatch_matrix(cls, args: argparse.Namespace) -> int:
        return cls().matrix(job=args.job, tier=args.tier, paths=cls._paths(args))

    @staticmethod
    def _paths(args: argparse.Namespace) -> tuple[Path, Path, Path]:
        root = (args.checkout or InfrastructureGhConfig.find_root()).resolve()
        return (
            root,
            args.areas_config or root / CiAreas.AREAS_FILE,
            args.matrices_config or root / CiAreas.MATRICES_FILE,
        )

    # ------------------------------------------------------------------ the commands

    def areas(
        self,
        *,
        base: str,
        head: str,
        event: str,
        base_ref: str,
        fmt: str,
        paths: tuple[Path, Path, Path],
        last_green: str = "",
    ) -> int:
        """Print the decision for the diff `base...head`; any doubt prints the full defaults."""
        root, areas_path, matrices_path = paths
        try:
            ci = CiAreas.load(areas_path, matrices_path)
        except Exception as exc:  # noqa: BLE001 - a broken map must widen, never fail the job
            print(f"vibey-gh: ci-areas: {exc}", file=sys.stderr)
            self._emit(self._fallback(areas_path, matrices_path), (str(exc),), fmt)
            return 0
        unchanged = ci.unchanged(event, head, last_green)
        if unchanged:
            for reason in unchanged:
                print(f"vibey-gh: ci-areas: skip tier: {reason}", file=sys.stderr)
            self._emit(ci.outputs(ci.skip_decision(*unchanged)), unchanged, fmt)
            return 0
        reasons = ci.gate(event, base_ref)
        if reasons:
            decision = ci.full_decision(*reasons)
        else:
            changed, failure = self._changed(base, head, root)
            if failure:
                decision = ci.full_decision(failure)
            else:
                decision = ci.classify(changed, event=event, base_ref=base_ref)
        for reason in decision.reasons:
            print(f"vibey-gh: ci-areas: full tier: {reason}", file=sys.stderr)
        self._emit(ci.outputs(decision), decision.reasons, fmt)
        return 0

    @staticmethod
    def _emit(outputs: Mapping[str, str], reasons: Sequence[str], fmt: str) -> None:
        """Print `outputs`; paths and reasons never reach stdout as lines of their own."""
        if fmt == "json":
            print(
                json.dumps(
                    {
                        "areas": json.loads(outputs["areas"]),
                        "full": outputs["full"] == "true",
                        "tier": outputs["tier"],
                        "reasons": list(reasons),
                        "outputs": dict(outputs),
                    }
                )
            )
            return
        for key, value in outputs.items():
            print(f"{key}={value}")

    @staticmethod
    def _fallback(areas_path: Path, matrices_path: Path) -> dict[str, str]:
        """The all-full defaults when a map could not be loaded: everything the readable
        parts of the declaration can still say (every area name, every full matrix)."""

        def table(path: Path) -> dict[str, Any]:
            try:
                with path.open("rb") as handle:
                    return tomllib.load(handle)
            except (OSError, ValueError):
                return {}

        declared = table(areas_path).get("areas")
        names = sorted(declared) if isinstance(declared, dict) else []
        compact = (",", ":")
        out = {
            "areas": json.dumps(names, separators=compact),
            "full": "true",
            "tier": "full",
        }
        matrices: dict[str, str] = {}
        for job, spec in table(matrices_path).items():
            rows = spec.get("full") if isinstance(spec, dict) else None
            # Only a job whose full rows are a non-empty list of tables is printed; anything
            # else cannot be stood behind, and its keys stay absent (the workflow's own
            # defaults step supplies them).
            if isinstance(rows, list) and rows and all(isinstance(row, dict) for row in rows):
                output = spec.get("output")
                prefix = output if isinstance(output, str) else job
                out[f"{prefix}_any"] = "true"
                matrices[f"{prefix}_matrix"] = json.dumps({"include": rows}, separators=compact)
        return {**out, **matrices}

    def matrix(self, *, job: str, tier: str, paths: tuple[Path, Path, Path]) -> int:
        """Print `{"include": rows}` for one job at one tier, with no diff involved."""
        _, areas_path, matrices_path = paths
        try:
            rows = CiAreas.load(areas_path, matrices_path).rows(job, tier)
        except (OSError, ValueError, TypeError) as exc:
            print(f"vibey-gh: ci-matrix: {exc}", file=sys.stderr)
            return 1
        print(json.dumps({"include": rows}, separators=(",", ":")))
        return 0

    def _changed(self, base: str, head: str, root: Path) -> tuple[list[str], str]:
        """The changed paths of `base...head` (three dots: the merge base, so a pull request
        behind its base is not charged with the base's newer changes), or why they are unknown."""
        if not base or not head or set(base) == {"0"}:
            return [], "the diff has no usable base or head, so what changed is unknown"
        if base.startswith("-") or head.startswith("-"):
            return [], "the base or head looks like an option, not a commit"
        done = self._runner.run(
            ["git", "diff", "--name-only", "--no-renames", "-z", f"{base}...{head}"], root
        )
        if done.returncode:
            return [], f"git diff {base}...{head} failed ({done.returncode}): {done.output}"
        # NUL-separated, so a path with spaces, quotes, newlines or non-ASCII arrives whole.
        return [path for path in done.stdout.split("\0") if path], ""
