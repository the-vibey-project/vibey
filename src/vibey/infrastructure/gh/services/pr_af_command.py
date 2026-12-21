# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from typing import TextIO

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.pr_af_verdict import PrAfVerdict
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.pr_af_client_interface import PrAfClientInterface
from vibey.infrastructure.gh.services.interfaces.pr_af_command_interface import PrAfCommandInterface
from vibey.infrastructure.gh.services.pr_af import PrAf
from vibey.infrastructure.gh.services.pr_af_client import PrAfClient
from vibey.infrastructure.gh.services.pr_af_local_model import PrAfLocalModel


class PrAfCommand(PrAfCommandInterface):
    """The workflow's entry point: one review, its outputs, and a summary a person reads."""

    def __init__(
        self,
        cfg: GhConfig | None = None,
        *,
        client: PrAfClientInterface | None = None,
        env: Mapping[str, str] | None = None,
        out: TextIO = sys.stdout,
    ) -> None:
        self._cfg = cfg or InfrastructureGhConfig.load_config()
        self._client = client
        self._env = env if env is not None else os.environ
        self._out = out

    @classmethod
    def main(cls) -> int:
        """The workflow's entry: `python -c` of this, the form that needs no module of its own."""
        return cls().run()

    def run(self) -> int:
        cfg = self._cfg.pr_automation.pr_af
        venue = self._env.get("PR_AF_VENUE", "hosted")
        if not cfg.enabled:
            return self._finish(PrAfVerdict(None, reason="pr-af is not declared"), venue)
        pr_url = self._pr_url()
        if not pr_url:
            print(
                "pr-af: PR_URL, or PR plus GITHUB_REPOSITORY, is required",
                file=sys.stderr,
            )
            self._write_outputs(
                {
                    "passed": "",
                    "findings": "",
                    "event": "",
                    "reason": "no pull request URL was supplied",
                    "model": self._model(venue),
                    "venue": venue,
                }
            )
            return 1
        client = self._client or PrAfClient(
            self._env.get("PR_AF_SERVER", "http://127.0.0.1:8080"),
            poll_seconds=PrAf._as_float(self._env.get("PR_AF_POLL_SECONDS", "30"), 30),
            timeout_seconds=PrAf._as_float(
                self._env.get("PR_AF_TIMEOUT_SECONDS", ""),
                max(60.0, float(cfg.timeout_minutes * 60 - 900)),
            ),
        )
        verdict = client.review(
            pr_url,
            depth=self._env.get("PR_AF_DEPTH", cfg.depth),
            dry_run=PrAf._truthy(self._env.get("PR_AF_DRY_RUN", "")),
            max_cost_usd=PrAf._as_float(self._env.get("PR_AF_MAX_COST_USD", ""), cfg.max_cost_usd),
            max_duration_seconds=PrAf._as_int(
                self._env.get("PR_AF_MAX_DURATION_SECONDS", ""), cfg.max_duration_seconds
            ),
        )
        return self._finish(verdict, venue)

    def _model(self, venue: str) -> str:
        """The model that reviewed on this venue: the local one only on a local host."""
        cfg = self._cfg.pr_automation.pr_af
        if venue == "host" and cfg.host_provider == "local":
            return PrAfLocalModel(self._cfg).model
        return cfg.model

    def _pr_url(self) -> str:
        explicit = self._env.get("PR_URL", "").strip()
        if explicit:
            return explicit
        number = self._env.get("PR", "").strip()
        repository = self._env.get("GITHUB_REPOSITORY", "").strip()
        server = self._env.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
        if number.isdigit() and repository:
            return f"{server}/{repository}/pull/{number}"
        return ""

    def _reason(self, verdict: PrAfVerdict, venue: str) -> str:
        """The reason the gate and the summary publish, in words a person can act on.

        pr-af's intake step asks the model for a structured `IntakeResult`. A model that
        answers with an empty object fails that step with a wall of "Field required" lines
        that never names the model and reads like a pr-af bug. It is a model that cannot
        drive pr-af, so say that, name it, and say who decides the gate instead.
        """
        if verdict.passed is None and PrAf._EMPTY_INTAKE.search(verdict.reason):
            return (
                f"pr-af's intake step got an empty answer from its model `{self._model(venue)}`, "
                "so there is no review to read; a different `[pr_automation.pr_af] model` is "
                "the fix, and until then the fallback reviewer decides the gate"
            )
        return verdict.reason

    def _finish(self, verdict: PrAfVerdict, venue: str) -> int:
        reason = self._reason(verdict, venue)
        self._write_outputs(
            {
                "passed": "" if verdict.passed is None else ("true" if verdict.passed else "false"),
                "findings": str(verdict.findings),
                "event": verdict.event,
                "reason": reason,
                "model": self._model(venue),
                "venue": venue,
                "cost_usd": f"{verdict.cost_usd:.4f}",
                "duration_seconds": f"{verdict.duration_seconds:.1f}",
            }
        )
        self._write_summary(verdict, venue, reason)
        print(
            json.dumps(
                {
                    "passed": verdict.passed,
                    "findings": verdict.findings,
                    "event": verdict.event,
                    "reason": reason,
                    "budget_exhausted": verdict.budget_exhausted,
                }
            ),
            file=self._out,
        )
        return 0

    def _write_outputs(self, values: Mapping[str, str]) -> None:
        target = self._env.get("GITHUB_OUTPUT")
        if target:
            with open(target, "a", encoding="utf-8") as handle:
                handle.writelines(f"{name}={value}\n" for name, value in values.items())

    def _write_summary(self, verdict: PrAfVerdict, venue: str, reason: str | None = None) -> None:
        target = self._env.get("GITHUB_STEP_SUMMARY")
        if not target:
            return
        if verdict.passed is None:
            outcome = "no verdict"
        elif verdict.passed:
            outcome = "passed"
        else:
            outcome = f"blocked ({verdict.findings} blocking finding(s))"
        lines = [
            "### pr-af review",
            "",
            f"- Venue: `{venue}`",
            f"- Model: `{self._model(venue)}`",
            f"- Outcome: **{outcome}**",
            f"- Review event: `{verdict.event or 'none'}`",
            f"- Reason: {verdict.reason if reason is None else reason}",
        ]
        if verdict.cost_usd:
            lines.append(f"- Cost: ${verdict.cost_usd:.2f}")
        if verdict.duration_seconds:
            lines.append(f"- Duration: {verdict.duration_seconds / 60:.1f} min")
        with open(target, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
