# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Does the sovereign review catch real defects? Measured offline, against planted ones.

A 2026-09-30 audit found the sovereign review at `think = "low"` passing all four pull
requests its own gate had blocked, and an earlier study found that showing the model the
changed files cut its false findings -- but every one of those runs measured AGREEMENT. No
pull request in them carried a known-true defect, so whether any setting blocks one was
never measured (docs/architecture/evidence/autonomy-2026-10-01.md, "Not measured"). An
approver that trusts a passing review is only as safe as that review's recall.

`vibey-gh review-canary` measures it:

* **The corpus** (`[pr_automation.review_canary] corpus`) holds diffs against this
  repository's own code, each built as exact edits to one file at a pinned commit and
  carrying exactly one planted defect of a declared class, beside clean controls.
* **The review** is the one pull requests get: every case goes through `local-review`'s
  own entry point with the arguments `pr-review.yml` renders from
  `[pr_automation.fallback]` -- model, think level, window, reserve, budget, slot wait,
  the declared documents, the changed file's full text as reference -- never a forked
  prompt. A test holds the two argument lists to each other.
* **The matching rule** (`FindingMatcher`): a planted defect is CAUGHT only when the
  verdict blocks (anything but an explicit pass) AND one finding is on the planted file,
  either at a `line` within `line_tolerance` of the planted lines or quoting one of the
  case's anchors, AND uses one of its class's keywords. A control is a FALSE POSITIVE when
  the verdict blocks or any finding is `blocking`. A review with no verdict -- a timeout, a
  busy model, a refusal -- is NO_VERDICT: named with its code, and never counted as caught,
  missed, clean or false.
* **The record** is one digest-chained line per measurement in `ledger`: recall and the
  false-positive rate with Wilson intervals, the no-verdict count, recall per class, and
  the model, settings, commit, host and times it ran under. `render` writes the latest into
  `report`'s generated block, and `render --check` fails when the block has drifted.
* **The floor** (`min_recall_lower_bound`, `max_false_positive_upper_bound`,
  `max_age_days`) is what `status` holds the latest measurement to. Nothing approves on it
  yet; it is the number the approver will read.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import tempfile
import time
import tomllib
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from vibey.infrastructure.gh.models.built_case import BuiltCase
from vibey.infrastructure.gh.models.canary_case import CanaryCase
from vibey.infrastructure.gh.models.canary_floor import CanaryFloor
from vibey.infrastructure.gh.models.corpus import Corpus
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.canary_scorer import CanaryScorer
from vibey.infrastructure.gh.services.case_result import CaseResult
from vibey.infrastructure.gh.services.corpus_loader import CorpusLoader
from vibey.infrastructure.gh.services.finding_matcher import FindingMatcher
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.canary_ledger_interface import (
    CanaryLedgerInterface,
)
from vibey.infrastructure.gh.services.interfaces.canary_report_interface import (
    CanaryReportInterface,
)
from vibey.infrastructure.gh.services.interfaces.canary_scorer_interface import (
    CanaryScorerInterface,
)
from vibey.infrastructure.gh.services.interfaces.corpus_loader_interface import (
    CorpusLoaderInterface,
)
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.interfaces.review_canary_interface import (
    ReviewCanaryInterface,
)
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome


class ReviewCanary(ReviewCanaryInterface):
    """Implements `ReviewCanaryInterface`: the `vibey-gh review-canary` command."""

    CORPUS_SCHEMA: Final = "vibey-gh/review-canary-corpus/1"

    LEDGER_FORMAT: Final = "vibey-gh/review-canary-ledger/1"

    SHARD_FORMAT: Final = "vibey-gh/review-canary-shard/1"

    LEDGER_KIND: Final = "ReviewCanaryMeasured"

    _GENESIS: Final = "0" * 64

    _ID = re.compile(r"[a-z0-9][a-z0-9-]*")

    _SHA = re.compile(r"[0-9a-f]{40}")

    VERDICT_SETTINGS: Final = (
        "model",
        "think",
        "context_window",
        "reasoning_reserve_tokens",
        "chars_per_token",
        "max_diff_chars",
        "max_document_chars",
        "max_chunks",
        "split_added_hunks",
        "source_context",
        "max_source_chars",
        "context_paths",
        "scope",
        "role",
    )

    BEGIN = (
        "<!-- BEGIN GENERATED review-canary — regenerated by `vibey-gh review-canary render` -->"
    )

    END = "<!-- END GENERATED review-canary -->"

    def __init__(
        self,
        *,
        config: Callable[[], GhConfig] = InfrastructureGhConfig.load_config,
        reviewer: Callable[[list[str]], int] | None = None,
        loader: Callable[[Path], CorpusLoaderInterface] = CorpusLoader,
        scorer: CanaryScorerInterface | None = None,
        ledger: CanaryLedgerInterface | None = None,
        report: CanaryReportInterface | None = None,
        client: Callable[[str], OllamaClientInterface] | None = None,
        run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
        now: Callable[[], datetime] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        environ: Mapping[str, str] | None = None,
        out: Callable[[str], None] = print,
    ) -> None:
        from vibey.infrastructure.gh.repositories.canary_ledger import CanaryLedger
        from vibey.infrastructure.gh.services.canary_report import CanaryReport

        self._config = config
        self._reviewer = reviewer
        self._loader = loader
        self._scorer = scorer
        self._ledger = ledger or CanaryLedger()
        self._report = report or CanaryReport()
        self._client = client
        self._run = run
        self._now = now or (lambda: datetime.now(UTC))
        self._monotonic = monotonic
        self._environ = os.environ if environ is None else environ
        self._out = out

    # ------------------------------------------------------------------ what is reviewed

    @staticmethod
    def settings(cfg: GhConfig) -> dict[str, Any]:
        """Every setting the pull-request review runs with, from `[pr_automation.fallback]`
        and `[pr_automation] paid_review`, exactly as `pr-review.yml` renders them."""
        fallback = cfg.pr_automation.fallback
        return {
            "model": fallback.model,
            "think": fallback.think,
            "context_window": fallback.context_window,
            "reasoning_reserve_tokens": fallback.reasoning_reserve_tokens,
            "chars_per_token": fallback.chars_per_token,
            "max_diff_chars": fallback.max_diff_chars,
            "max_document_chars": fallback.max_document_chars,
            "max_chunks": fallback.max_chunks,
            "split_added_hunks": fallback.split_added_hunks,
            "source_context": fallback.source_context,
            "max_source_chars": fallback.max_source_chars,
            "max_source_file_bytes": fallback.max_source_file_bytes,
            "context_paths": list(fallback.context_paths),
            # No paid review declared (8.b): the sovereign lane answers the whole review.
            "scope": "diff-groundable" if cfg.pr_automation.paid_review else "full",
            "role": "sovereign",
            "timeout_seconds": fallback.timeout_seconds,
            "retries": fallback.retries,
            "retry_backoff_seconds": fallback.retry_backoff_seconds,
            "prompt_tokens_per_second": fallback.prompt_tokens_per_second,
            "output_tokens_per_second": fallback.output_tokens_per_second,
            "slot_wait_seconds": fallback.slot_wait_seconds,
        }

    @staticmethod
    def settings_digest(settings: Mapping[str, Any]) -> str:
        from vibey.infrastructure.gh.repositories.canary_ledger import CanaryLedger

        return CanaryLedger.digest({key: settings[key] for key in ReviewCanary.VERDICT_SETTINGS})

    @staticmethod
    def argv(
        settings: Mapping[str, Any],
        *,
        base_url: str,
        diff: Path,
        outcome: Path,
        context_dir: Path,
        source_dir: Path,
    ) -> list[str]:
        """`vibey-gh local-review`'s arguments, flag for flag as `pr-review.yml` passes
        them -- less `--head-sha`, since a canary case is no commit."""
        # fmt: off
        argv = [
            "--diff", str(diff),
            "--model", str(settings["model"]),
            "--base-url", base_url,
            "--max-chars", str(settings["max_diff_chars"]),
            "--max-document-chars", str(settings["max_document_chars"]),
            "--timeout", str(settings["timeout_seconds"]),
            "--context-window", str(settings["context_window"]),
            "--reasoning-reserve", str(settings["reasoning_reserve_tokens"]),
            "--chars-per-token", str(settings["chars_per_token"]),
            "--think", str(settings["think"]),
            "--max-chunks", str(settings["max_chunks"]),
            "--split-added-hunks" if settings["split_added_hunks"] else "--no-split-added-hunks",
            "--retries", str(settings["retries"]),
            "--retry-backoff-seconds", str(settings["retry_backoff_seconds"]),
            "--prompt-tokens-per-second", str(settings["prompt_tokens_per_second"]),
            "--output-tokens-per-second", str(settings["output_tokens_per_second"]),
            "--slot-wait-seconds", str(settings["slot_wait_seconds"]),
            "--outcome", str(outcome),
            "--role", str(settings["role"]),
        ]
        if settings["scope"] == "full":
            argv += [
                "--scope", "full",
                "--context-dir", str(context_dir),
                "--context-paths", " ".join(settings["context_paths"]),
            ]
        if settings["source_context"]:
            argv += [
                "--source-dir", str(source_dir),
                "--max-source-chars", str(settings["max_source_chars"]),
            ]
        # fmt: on
        return argv

    def _review(self, argv: list[str]) -> int:
        if self._reviewer is not None:
            return self._reviewer(argv)
        from vibey.infrastructure.gh.services.local_review import LocalReview

        return LocalReview.review(argv)

    def review_case(
        self,
        built: BuiltCase,
        settings: Mapping[str, Any],
        *,
        base_url: str,
        documents: Mapping[str, str],
    ) -> dict[str, Any]:
        """One case through `local-review`, in a scratch directory laid out as the workflow
        lays out its runner's: the diff, the documents, the changed file's text. Returns
        what the review said -- the verdict, or None and why not -- unscored, so a run
        resumed from its work file is scored by the rule in force, not the one it ran under."""
        with tempfile.TemporaryDirectory(prefix="vibey-review-canary-") as scratch:
            root = Path(scratch)
            diff, result = root / "pr.diff", root / "outcome.json"
            diff.write_text(built.diff, encoding="utf-8")
            for name, text in documents.items():
                target = root / "context" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
            if len(built.after.encode()) <= int(settings["max_source_file_bytes"]):
                target = root / "sources" / built.case.path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(built.after, encoding="utf-8")
            argv = self.argv(
                settings,
                base_url=base_url,
                diff=diff,
                outcome=result,
                context_dir=root / "context",
                source_dir=root / "sources",
            )
            said, complained = io.StringIO(), io.StringIO()
            started = self._monotonic()
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(complained):
                status = self._review(argv)
            seconds = self._monotonic() - started
            record = json.loads(result.read_text(encoding="utf-8")) if result.is_file() else {}
        if status == 0:
            verdict: Mapping[str, Any] | None = json.loads(said.getvalue())
            code, reason = ReviewOutcome.REVIEWED, ""
        else:
            verdict = None
            code = str(record.get("code") or ReviewOutcome.UNKNOWN)
            lines = [line for line in complained.getvalue().splitlines() if line.strip()]
            reason = (lines[-1] if lines else str(record.get("reason", "")))[:300]
        return {
            "verdict": verdict,
            "code": code,
            "seconds": round(seconds, 1),
            "attempts": int(record.get("attempts", 0)),
            "parts": int(record.get("parts", 0)),
            "reason": reason,
            "reviewed_at": self._now().isoformat(),
        }

    # ------------------------------------------------------------------ measuring

    def _git(self, root: Path, *args: str) -> str:
        done = self._run(  # nosec B603 B607 - a fixed argv, never a shell
            ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
        )
        return done.stdout.strip() if done.returncode == 0 else ""

    def _connect(self, base_url: str) -> OllamaClientInterface:
        if self._client is not None:
            return self._client(base_url)
        from vibey.infrastructure.gh.services.ollama_client import OllamaClient

        return OllamaClient(base_url)

    @staticmethod
    def floor(cfg: GhConfig) -> CanaryFloor:
        canary = cfg.pr_automation.review_canary
        return CanaryFloor(
            min_recall_lower_bound=float(canary.min_recall_lower_bound),
            max_false_positive_upper_bound=float(canary.max_false_positive_upper_bound),
            max_age_days=canary.max_age_days,
        )

    def _corpus(self, cfg: GhConfig) -> tuple[CorpusLoaderInterface, Corpus, list[str]]:
        canary = cfg.pr_automation.review_canary
        loader = self._loader(cfg.root)
        corpus = loader.load(cfg.root / canary.corpus)
        problems = loader.problems(
            corpus,
            min_defects=canary.min_defects,
            min_classes=canary.min_classes,
            min_controls=canary.min_controls,
        )
        return loader, corpus, problems

    @staticmethod
    def _resume(work: Path | None, settings_digest: str) -> dict[str, dict[str, Any]]:
        """What a previous run with these settings already heard, by case id and diff."""
        done: dict[str, dict[str, Any]] = {}
        if work is None or not work.is_file():
            return done
        for line in work.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            value = json.loads(line)
            if value.get("settings_digest") == settings_digest:
                done[f"{value['case']}@{value['case_digest']}"] = value["review"]
        return done

    @staticmethod
    def measured_settings(cfg: GhConfig) -> dict[str, Any]:
        """`settings`, with the deadline rates `[pr_automation.review_canary]` declares for the
        hardware the canary runs on in place of the review's own, when it declares them."""
        settings = ReviewCanary.settings(cfg)
        canary = cfg.pr_automation.review_canary
        if canary.prompt_tokens_per_second:
            settings["prompt_tokens_per_second"] = canary.prompt_tokens_per_second
            settings["output_tokens_per_second"] = canary.output_tokens_per_second
        return settings

    @staticmethod
    def case_digest(built: BuiltCase) -> str:
        """What a review of `built` was a review of: the diff and everything it is scored by."""
        from vibey.infrastructure.gh.repositories.canary_ledger import CanaryLedger

        return CanaryLedger.digest(
            {
                "diff": built.diff,
                "lines": built.lines,
                "anchors": list(built.case.anchors),
                "class": built.case.defect_class,
                "kind": built.case.kind,
            }
        )

    def _scoring(self, cfg: GhConfig) -> CanaryScorerInterface:
        return self._scorer or CanaryScorer(
            FindingMatcher(cfg.pr_automation.review_canary.line_tolerance)
        )

    def _chosen(
        self, cfg: GhConfig, case_ids: Sequence[str]
    ) -> tuple[CorpusLoaderInterface, Corpus, list[CanaryCase]]:
        """The corpus, refused unless it is a measurement, and the cases asked for."""
        loader, corpus, problems = self._corpus(cfg)
        if problems:
            raise ValueError("the corpus is not a measurement: " + "; ".join(problems))
        known = {case.id for case in corpus.cases}
        unknown = [case_id for case_id in case_ids if case_id not in known]
        if unknown:
            raise ValueError(f"no such case: {', '.join(unknown)}")
        return (
            loader,
            corpus,
            [case for case in corpus.cases if not case_ids or case.id in case_ids],
        )

    def _listen(
        self, cfg: GhConfig, settings: Mapping[str, Any]
    ) -> tuple[str, dict[str, Any], dict[str, str]]:
        """The model's endpoint, the conditions it is heard under, and the documents shown."""
        base_url = self._environ.get("VIBEY_OLLAMA_URL") or cfg.pr_automation.fallback.base_url
        client = self._connect(base_url)
        resident = client.loaded()
        conditions: dict[str, Any] = {
            "base_url": base_url,
            "ollama_version": client.version(),
            "model_digest": client.digest(str(settings["model"])),
            "loaded_at_start": (
                None if resident is None else [str(model.get("name", "")) for model in resident]
            ),
        }
        documents: dict[str, str] = {}
        if settings["scope"] == "full":
            for name in settings["context_paths"]:
                page = cfg.root / name
                if page.is_file():
                    documents[name] = page.read_text(encoding="utf-8")
        conditions["documents"] = {
            name: hashlib.sha256(text.encode()).hexdigest()[:16] for name, text in documents.items()
        }
        return base_url, conditions, documents

    @staticmethod
    def _score(
        scorer: CanaryScorerInterface, corpus: Corpus, built: BuiltCase, review: Mapping[str, Any]
    ) -> CaseResult:
        case = built.case
        keywords = corpus.classes[case.defect_class].keywords if case.is_defect else ()
        typed: CaseResult = scorer.score(
            built,
            keywords,
            review["verdict"],
            code=str(review["code"]),
            seconds=float(review["seconds"]),
            attempts=int(review["attempts"]),
            parts=int(review["parts"]),
            reason=str(review["reason"]),
        )
        return typed

    def _progress(self, label: str, number: int, of: int, result: CaseResult) -> None:
        self._out(
            f"vibey-gh: review-canary{label} {number}/{of} {result.case_id}: {result.outcome}"
            f" ({result.code}, {result.seconds:.0f}s)"
        )

    def _hear(
        self,
        cfg: GhConfig,
        loader: CorpusLoaderInterface,
        corpus: Corpus,
        chosen: Sequence[CanaryCase],
        *,
        work: Path | None,
        label: str = "",
    ) -> dict[str, Any]:
        """Review each chosen case -- or take what `work` already heard of it under these
        settings -- scoring and reporting each as it is heard."""
        settings = self.measured_settings(cfg)
        digest = self.settings_digest(settings)
        base_url, conditions, documents = self._listen(cfg, settings)
        scorer = self._scoring(cfg)
        done = self._resume(work, digest)
        started_at = self._now()
        results: list[CaseResult] = []
        reviews: list[dict[str, Any]] = []
        for number, case in enumerate(chosen, 1):
            built = loader.build(corpus, case)
            case_digest = self.case_digest(built)
            review = done.get(f"{case.id}@{case_digest}")
            reused = review is not None
            if review is None:
                review = self.review_case(built, settings, base_url=base_url, documents=documents)
                if work is not None:
                    work.parent.mkdir(parents=True, exist_ok=True)
                    with work.open("a", encoding="utf-8") as handle:
                        line = {
                            "case": case.id,
                            "case_digest": case_digest,
                            "settings_digest": digest,
                            "review": review,
                        }
                        handle.write(json.dumps(line, sort_keys=True) + "\n")
            result = self._score(scorer, corpus, built, review)
            results.append(result)
            reviews.append(
                {"case": case.id, "case_digest": case_digest, "review": review, "reused": reused}
            )
            self._progress(label, number, len(chosen), result)
        return {
            "settings": settings,
            "settings_digest": digest,
            "conditions": conditions,
            "started_at": started_at.isoformat(),
            "results": results,
            "reviews": reviews,
        }

    def _provenance(self, cfg: GhConfig) -> dict[str, str]:
        """Where a measurement ran: the commit, the host, and the runner."""
        return {
            "commit": self._git(cfg.root, "rev-parse", "HEAD"),
            "host": platform.node(),
            "platform": platform.platform(),
            "python": platform.python_version(),
            "runner": self._environ.get("RUNNER_NAME", ""),
        }

    def _payload(
        self,
        cfg: GhConfig,
        corpus: Corpus,
        chosen: Sequence[CanaryCase],
        heard: Mapping[str, Any],
        provenance: Mapping[str, str],
    ) -> dict[str, Any]:
        """The ledger line for what was heard: one shape, whether one run heard it or shards."""
        canary = cfg.pr_automation.review_canary
        scorer = self._scoring(cfg)
        results: list[CaseResult] = list(heard["results"])
        moments = [
            str(item["review"]["reviewed_at"])
            for item in heard["reviews"]
            if item["review"].get("reviewed_at")
        ]
        summary = scorer.summarize(results, list(corpus.classes), canary.confidence_z)
        floor = self.floor(cfg)
        meets, _ = scorer.meets(summary, floor)
        subset = len(chosen) != len(corpus.cases)
        return {
            "recorded_at": self._now().isoformat(),
            "started_at": heard["started_at"],
            "finished_at": self._now().isoformat(),
            **provenance,
            "corpus": {
                "path": canary.corpus,
                "digest": corpus.digest,
                "pin": corpus.pin,
                "cases": len(corpus.cases),
                "defects": len(corpus.defects),
                "controls": len(corpus.controls),
                "classes": len({case.defect_class for case in corpus.defects}),
            },
            "subset": subset,
            "case_ids": [case.id for case in chosen] if subset else [],
            # The run's own times are when it scored and recorded. When reviews came from a
            # work file, these say how many, and when the reviews that carry a time ran.
            "reused_reviews": sum(1 for item in heard["reviews"] if item["reused"]),
            "reviewed_between": [min(moments), max(moments)] if moments else None,
            "settings": heard["settings"],
            "settings_digest": heard["settings_digest"],
            "conditions": heard["conditions"],
            "matching": {"line_tolerance": canary.line_tolerance},
            "results": summary,
            "floor": {
                "min_recall_lower_bound": floor.min_recall_lower_bound,
                "max_false_positive_upper_bound": floor.max_false_positive_upper_bound,
                "max_age_days": floor.max_age_days,
            },
            "meets_floor_as_measured": meets and not subset,
            "cases": [result.as_dict() for result in results],
        }

    def _record(self, cfg: GhConfig, payload: Mapping[str, Any]) -> None:
        canary = cfg.pr_automation.review_canary
        self._ledger.append(cfg.root / canary.ledger, payload)
        if canary.report:
            self.render()

    def run(
        self,
        case_ids: Sequence[str] = (),
        *,
        work: Path | None = None,
        record: bool = True,
    ) -> dict[str, Any]:
        cfg = self._config()
        loader, corpus, chosen = self._chosen(cfg, case_ids)
        heard = self._hear(cfg, loader, corpus, chosen, work=work)
        payload = self._payload(cfg, corpus, chosen, heard, self._provenance(cfg))
        if record:
            self._record(cfg, payload)
        return payload

    # ------------------------------------------------------------------ sharding

    @staticmethod
    def parse_shard(text: str) -> tuple[int, int]:
        """`I/N` as `(I, N)`: the shard counted from 0, of `N`."""
        found = re.fullmatch(r"(\d+)/(\d+)", text.strip())
        if not found or not 0 <= int(found[1]) < int(found[2]):
            raise ValueError(f"--shard is I/N with 0 <= I < N, not {text!r}")
        return int(found[1]), int(found[2])

    def plan(self) -> dict[str, Any]:
        cfg = self._config()
        shards = cfg.pr_automation.review_canary.shards
        return {
            "model": cfg.pr_automation.fallback.model,
            "shards": [f"{index}/{shards}" for index in range(shards)],
        }

    def shard(self, index: int, of: int, *, out: Path, work: Path | None = None) -> dict[str, Any]:
        if not 0 <= index < of:
            raise ValueError(f"shard {index}/{of} does not exist: I is 0 to N-1")
        cfg = self._config()
        loader, corpus, cases = self._chosen(cfg, ())
        chosen = [case for number, case in enumerate(cases) if number % of == index]
        heard = self._hear(cfg, loader, corpus, chosen, work=work, label=f" shard {index}/{of}")
        written: dict[str, Any] = {
            "format": ReviewCanary.SHARD_FORMAT,
            "shard": {"index": index, "of": of},
            "corpus": {"digest": corpus.digest, "pin": corpus.pin, "cases": len(corpus.cases)},
            "settings": heard["settings"],
            "settings_digest": heard["settings_digest"],
            "conditions": heard["conditions"],
            "started_at": heard["started_at"],
            "finished_at": self._now().isoformat(),
            **self._provenance(cfg),
            "reviews": heard["reviews"],
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(written, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return written

    @staticmethod
    def _together(values: Sequence[str]) -> str:
        """One value where the shards agree, or every value they gave, sorted."""
        distinct = sorted(set(values))
        return distinct[0] if len(distinct) == 1 else ", ".join(distinct)

    @staticmethod
    def _resident(shards: Sequence[Mapping[str, Any]]) -> list[str] | None:
        """The models loaded when the shards started: the one answer they agree on, or every
        model any of them found loaded."""
        seen: list[list[str] | None] = [
            shard["conditions"].get("loaded_at_start") for shard in shards
        ]
        if all(value == seen[0] for value in seen):
            return seen[0]
        return list(dict.fromkeys(name for value in seen for name in value or []))

    @staticmethod
    def _read_shard(path: Path) -> dict[str, Any]:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path} is not JSON: {exc.msg}") from exc
        if not isinstance(value, dict) or value.get("format") != ReviewCanary.SHARD_FORMAT:
            raise ValueError(f"{path} is not a review-canary shard ({ReviewCanary.SHARD_FORMAT})")
        return value

    def _shard_problems(self, shards: Sequence[Mapping[str, Any]], corpus: Corpus) -> list[str]:
        """Every way the shards are not one measurement of the whole corpus."""
        problems: list[str] = []
        first = shards[0]
        ways = sorted({int(shard["shard"]["of"]) for shard in shards})
        if len(ways) > 1:
            problems.append(f"the shards were cut {' and '.join(map(str, ways))} ways")
        of = int(first["shard"]["of"])
        given = Counter(int(shard["shard"]["index"]) for shard in shards)
        problems += [
            f"shard {index}/{of} is given {count} times"
            for index, count in sorted(given.items())
            if count > 1
        ]
        problems += [f"shard {index}/{of} is missing" for index in range(of) if index not in given]
        for shard in shards:
            name = f"shard {shard['shard']['index']}/{shard['shard']['of']}"
            if (shard["corpus"]["digest"], shard["corpus"]["pin"]) != (corpus.digest, corpus.pin):
                problems.append(f"{name} measured another corpus than the one in force")
            moved = sorted(
                key
                for key in set(shard["settings"]) | set(first["settings"])
                if shard["settings"].get(key) != first["settings"].get(key)
            )
            if moved:
                problems.append(f"{name} ran under other settings: {', '.join(moved)}")
            heard = {
                key: value for key, value in shard["conditions"].items() if key != "loaded_at_start"
            }
            expected = {
                key: value for key, value in first["conditions"].items() if key != "loaded_at_start"
            }
            moved = sorted(
                key for key in set(heard) | set(expected) if heard.get(key) != expected.get(key)
            )
            if moved:
                problems.append(f"{name} heard another model or documents: {', '.join(moved)}")
            if shard["commit"] != first["commit"]:
                problems.append(
                    f"{name} ran at commit {shard['commit'][:12]}, not {first['commit'][:12]}"
                )
        place = {case.id: number for number, case in enumerate(corpus.cases)}
        heard_count = Counter(item["case"] for shard in shards for item in shard["reviews"])
        for shard in shards:
            index = int(shard["shard"]["index"])
            for item in shard["reviews"]:
                number = place.get(item["case"])
                if number is None:
                    problems.append(f"case {item['case']} is not in the corpus")
                elif number % of != index:
                    problems.append(
                        f"case {item['case']} is in shard {index}/{of}, but belongs to"
                        f" {number % of}/{of}"
                    )
        problems += [
            f"case {case} is reviewed {count} times"
            for case, count in sorted(heard_count.items())
            if count > 1
        ]
        problems += [
            f"case {case.id} is reviewed by no shard"
            for case in corpus.cases
            if case.id not in heard_count
        ]
        return problems

    def merge(self, paths: Sequence[Path], *, record: bool = True) -> dict[str, Any]:
        if not paths:
            raise ValueError("merge needs the shard files")
        shards = sorted(
            (self._read_shard(path) for path in paths),
            key=lambda shard: int(shard["shard"]["index"]),
        )
        cfg = self._config()
        loader, corpus, chosen = self._chosen(cfg, ())
        problems = self._shard_problems(shards, corpus)
        by_case = {item["case"]: item for shard in shards for item in shard["reviews"]}
        built = {case.id: loader.build(corpus, case) for case in chosen}
        problems += [
            f"case {case_id} was reviewed as another diff than the corpus builds"
            for case_id, item in by_case.items()
            if case_id in built and item["case_digest"] != self.case_digest(built[case_id])
        ]
        if problems:
            raise ValueError("the shards are not one measurement: " + "; ".join(problems))
        scorer = self._scoring(cfg)
        results: list[CaseResult] = []
        for number, case in enumerate(chosen, 1):
            result = self._score(scorer, corpus, built[case.id], by_case[case.id]["review"])
            results.append(result)
            self._progress("", number, len(chosen), result)
        first = shards[0]
        heard = {
            "settings": first["settings"],
            "settings_digest": self.settings_digest(first["settings"]),
            "conditions": {**first["conditions"], "loaded_at_start": self._resident(shards)},
            "started_at": min(str(shard["started_at"]) for shard in shards),
            "results": results,
            "reviews": [by_case[case.id] for case in chosen],
        }
        provenance = {
            key: self._together([str(shard[key]) for shard in shards])
            for key in ("commit", "host", "platform", "python", "runner")
        }
        payload = self._payload(cfg, corpus, chosen, heard, provenance)
        if record:
            self._record(cfg, payload)
        return payload

    def render(self, *, check: bool = False) -> int:
        """Write the latest measurement into the report page's block; with `check`, only
        say whether the page already shows it (0) or has drifted (1)."""
        cfg = self._config()
        canary = cfg.pr_automation.review_canary
        if not canary.report:
            self._out("vibey-gh: [pr_automation.review_canary] declares no report page")
            return 0
        entries = self._ledger.read(cfg.root / canary.ledger)
        page = cfg.root / canary.report
        text = page.read_text(encoding="utf-8")
        rendered = self._report.apply(text, self._report.block(entries[-1] if entries else None))
        if check:
            if rendered != text:
                self._out(
                    f"vibey-gh: {canary.report}'s review-canary block does not show the latest"
                    " measurement; run `vibey-gh review-canary render`"
                )
                return 1
            self._out(f"vibey-gh: {canary.report}'s review-canary block is current")
            return 0
        page.write_text(rendered, encoding="utf-8")
        return 0

    def status(self) -> dict[str, Any]:
        cfg = self._config()
        canary = cfg.pr_automation.review_canary
        floor = self.floor(cfg)
        said: dict[str, Any] = {
            "floor": {
                "min_recall_lower_bound": floor.min_recall_lower_bound,
                "max_false_positive_upper_bound": floor.max_false_positive_upper_bound,
                "max_age_days": floor.max_age_days,
            },
        }
        entries = self._ledger.read(cfg.root / canary.ledger)
        if not entries:
            return {
                "meets_floor": None,
                "reasons": [f"no measurement is recorded in {canary.ledger}"],
                **said,
            }
        latest = entries[-1]
        _, reasons = self._scoring(cfg).meets(latest["results"], floor)
        if latest.get("subset"):
            reasons.append("the latest measurement reviewed a subset of the corpus, not all of it")
        corpus = cfg.root / canary.corpus
        current = hashlib.sha256(corpus.read_bytes()).hexdigest() if corpus.is_file() else ""
        if current != latest["corpus"]["digest"]:
            reasons.append("the corpus has changed since the latest measurement")
        settings = self.settings(cfg)
        moved = [
            key
            for key in ReviewCanary.VERDICT_SETTINGS
            if latest["settings"].get(key) != settings[key]
        ]
        if moved:
            reasons.append(
                "the review's settings have changed since it was measured: " + ", ".join(moved)
            )
        finished = datetime.fromisoformat(str(latest["finished_at"]))
        age = (self._now() - finished).total_seconds() / 86400
        if age > floor.max_age_days:
            reasons.append(f"the latest measurement is {age:.1f} days old, over max_age_days")
        return {
            "meets_floor": not reasons,
            "reasons": reasons,
            "measured_at": latest["finished_at"],
            "age_days": round(age, 2),
            "commit": latest["commit"],
            "host": latest["host"],
            "model": latest["settings"]["model"],
            "recall": latest["results"]["recall"],
            "false_positive": latest["results"]["false_positive"],
            "no_verdict": latest["results"]["no_verdict"],
            **said,
        }

    # ------------------------------------------------------------------ the command

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        actions = parser.add_subparsers(dest="canary_action", required=True)
        actions.add_parser("check", help="validate the corpus and build every case (offline)")
        show = actions.add_parser("show", help="print one case's diff and planted lines")
        show.add_argument("--case", required=True, help="the case's id")
        run = actions.add_parser(
            "run", help="review the corpus with the PR review's settings and record the result"
        )
        run.add_argument(
            "--case",
            action="append",
            default=[],
            help="review only this case (repeatable); a subset never meets the floor",
        )
        run.add_argument(
            "--work",
            type=Path,
            default=None,
            help="a JSON-lines file each review is appended to, so a run cut short resumes",
        )
        run.add_argument("--no-record", action="store_true", help="print the result, write nothing")
        run.add_argument("--json", action="store_true", help="print the measurement as JSON")
        run.add_argument(
            "--shard",
            default=None,
            metavar="I/N",
            help="review only the cases whose place in the corpus is I modulo N (I from 0),"
            " writing what was heard to --out for `merge`; records nothing",
        )
        run.add_argument(
            "--out", type=Path, default=None, help="the file a --shard run writes its reviews to"
        )
        merge = actions.add_parser(
            "merge",
            help="score and record the shard files of one sharded run as one measurement",
        )
        merge.add_argument("files", type=Path, nargs="+", help="every shard's --out file")
        merge.add_argument(
            "--no-record", action="store_true", help="print the result, write nothing"
        )
        merge.add_argument("--json", action="store_true", help="print the measurement as JSON")
        actions.add_parser(
            "plan", help="print, as JSON, the model to serve and one I/N per declared shard"
        )
        render = actions.add_parser(
            "render", help="write the latest measurement into the report page's block"
        )
        render.add_argument(
            "--check", action="store_true", help="fail if the block does not show it"
        )
        status = actions.add_parser(
            "status", help="does the latest measurement meet the floor? (exit 0 yes, 1 no, 3 none)"
        )
        status.add_argument("--json", action="store_true", help="print the answer as JSON")
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        return cls().command(args)

    def command(self, args: argparse.Namespace) -> int:
        try:
            if args.canary_action == "check":
                return self._check()
            if args.canary_action == "show":
                return self._show(args.case)
            if args.canary_action == "run" and (args.shard or args.out):
                return self._run_shard(args)
            if args.canary_action == "run":
                measured = self.run(args.case, work=args.work, record=not args.no_record)
                self._out(json.dumps(measured, indent=2) if args.json else self.summary(measured))
                return 0
            if args.canary_action == "merge":
                measured = self.merge(args.files, record=not args.no_record)
                self._out(json.dumps(measured, indent=2) if args.json else self.summary(measured))
                return 0
            if args.canary_action == "plan":
                self._out(json.dumps(self.plan()))
                return 0
            if args.canary_action == "render":
                return self.render(check=args.check)
            answer = self.status()
        except (OSError, ValueError, KeyError, tomllib.TOMLDecodeError) as exc:
            self._out(f"vibey-gh: review-canary: {exc}")
            return 2
        if args.json:
            self._out(json.dumps(answer, indent=2, sort_keys=True))
        else:
            verdict = {True: "meets", False: "does not meet", None: "has no measurement for"}
            self._out(f"vibey-gh: the sovereign review {verdict[answer['meets_floor']]} the floor")
            for reason in answer["reasons"]:
                self._out(f"  - {reason}")
        return {True: 0, False: 1, None: 3}[answer["meets_floor"]]

    def _run_shard(self, args: argparse.Namespace) -> int:
        if not (args.shard and args.out):
            raise ValueError("--shard and --out go together")
        if args.case or args.no_record:
            raise ValueError(
                "a shard reviews its own cases and records nothing: drop --case and --no-record"
            )
        index, of = self.parse_shard(args.shard)
        written = self.shard(index, of, out=args.out, work=args.work)
        if args.json:
            self._out(json.dumps(written, indent=2, sort_keys=True))
        else:
            self._out(
                f"vibey-gh: review-canary shard {index}/{of}: {len(written['reviews'])} cases"
                f" heard, written to {args.out}"
            )
        return 0

    def _check(self) -> int:
        _, corpus, problems = self._corpus(self._config())
        for problem in problems:
            self._out(f"  - {problem}")
        if problems:
            self._out("vibey-gh: the review-canary corpus is not a measurement")
            return 1
        self._out(
            f"vibey-gh: the review-canary corpus builds: {len(corpus.defects)} defects in"
            f" {len({case.defect_class for case in corpus.defects})} classes,"
            f" {len(corpus.controls)} controls, pinned at {corpus.pin[:12]}"
        )
        return 0

    def _show(self, case_id: str) -> int:
        cfg = self._config()
        loader, corpus, _ = self._corpus(cfg)
        for case in corpus.cases:
            if case.id == case_id:
                built = loader.build(corpus, case)
                where = (
                    f" {case.defect_class}, planted at lines {built.lines[0]}-{built.lines[1]}"
                    if built.lines
                    else ""
                )
                self._out(f"# {case.id}: {case.kind}{where} -- {case.how}")
                self._out(built.diff)
                return 0
        raise ValueError(f"no such case: {case_id}")

    @staticmethod
    def summary(measured: Mapping[str, Any]) -> str:
        results = measured["results"]

        def part(name: str) -> str:
            value = results[name]
            if value["low"] is None:
                return f"{value['k']} of {value['n']} (unmeasured)"
            return (
                f"{value['k']} of {value['n']} ({value['rate']:.1%}; {results['confidence']:.0%}"
                f" Wilson {value['low']:.1%}-{value['high']:.1%})"
            )

        silent = results["no_verdict"]
        lines = [
            f"vibey-gh: recall {part('recall')}",
            f"vibey-gh: recall on location alone {part('recall_located')}",
            f"vibey-gh: false positives {part('false_positive')}",
            f"vibey-gh: no verdict {silent['count']} of {silent['of']} {silent['codes']}",
        ]
        if measured["subset"]:
            lines.append("vibey-gh: a subset -- never measured against the floor")
        elif measured["meets_floor_as_measured"]:
            lines.append("vibey-gh: meets the floor")
        else:
            lines.append("vibey-gh: does not meet the floor")
        return "\n".join(lines)
