# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.canary_report_interface import (
    CanaryReportInterface,
)


class CanaryReport(CanaryReportInterface):
    """Implements `CanaryReportInterface`. The block says only what the entry says, so it
    is the same on every day it is rendered: how old the measurement is now, and whether
    the settings have moved since, are `status`'s to say."""

    @staticmethod
    def _share(value: Any) -> str:
        return "—" if value is None else f"{value:.1%}"

    def _row(self, label: str, part: Mapping[str, Any]) -> str:
        k, n = part.get("k", 0), part.get("n", 0)
        rate = f"{k} of {n} ({self._share(part.get('rate'))})" if n else f"{k} of {n}"
        interval = (
            f"{self._share(part.get('low'))} – {self._share(part.get('high'))}"
            if part.get("low") is not None
            else "unmeasured"
        )
        return f"| {label} | {rate} | {interval} |"

    @staticmethod
    def _reused(entry: Mapping[str, Any]) -> str:
        """When the reviews were heard, if not in the run that recorded them."""
        reused = int(entry.get("reused_reviews") or 0)
        if not reused:
            return ""
        window = entry.get("reviewed_between")
        when = (
            f"reviews ran from {window[0]} to {window[1]}"
            if window
            else "the work file kept no time for them"
        )
        return (
            f" {reused} of its reviews were heard earlier and resumed from a work file, so"
            f" its finish time is when it was scored and recorded; {when}."
        )

    def block(self, entry: Mapping[str, Any] | None) -> str:
        from vibey.infrastructure.gh.services.review_canary import ReviewCanary

        if entry is None:
            body = [
                (
                    "No measurement is recorded yet. `vibey-gh review-canary run` reviews the"
                    " corpus and records one."
                ),
            ]
            return "\n".join([ReviewCanary.BEGIN, "", *body, "", ReviewCanary.END])
        results = entry["results"]
        settings = entry["settings"]
        corpus = entry["corpus"]
        floor = entry["floor"]
        silent = results["no_verdict"]
        confidence = f"{results['confidence']:.0%}"
        scope = (
            f"a subset of {len(entry.get('case_ids') or [])} of the corpus's {corpus['cases']}"
            " cases"
            if entry.get("subset")
            else f"all {corpus['cases']} cases"
        )
        codes = ", ".join(f"{code} {count}" for code, count in silent["codes"].items())
        meets = "meets" if entry.get("meets_floor_as_measured") else "does not meet"
        body = [
            (
                f"Latest measurement: finished {entry['finished_at']} on `{entry['host']}`, at"
                f" commit `{str(entry['commit'])[:12]}`, over {scope} of corpus"
                f" `{str(corpus['digest'])[:12]}` ({corpus['defects']} defects in"
                f" {corpus['classes']} classes, {corpus['controls']} controls). Model"
                f" `{settings['model']}`, think `{settings['think'] or 'default'}`, window"
                f" {settings['context_window']}, reserve {settings['reasoning_reserve_tokens']},"
                f" scope `{settings['scope']}`, source context"
                f" {'on' if settings['source_context'] else 'off'}.{self._reused(entry)}"
            ),
            "",
            f"| Measure | Result | {confidence} Wilson interval |",
            "|---|---|---|",
            self._row("Recall: blocked, on the planted lines, naming the class", results["recall"]),
            self._row("Recall: blocked, on the planted lines", results["recall_located"]),
            self._row("False positives: controls blocked", results["false_positive"]),
            (
                f"| No verdict | {silent['count']} of {silent['of']}"
                f"{f' ({codes})' if codes else ''} | not counted either way |"
            ),
            "",
            "| Class | Caught | No verdict |",
            "|---|---|---|",
            *[
                f"| `{name}` | {row['caught']} of {row['n']} | {row['no_verdict']} |"
                for name, row in results["per_class"].items()
            ],
            "",
            (
                "Small samples: each interval is what this many cases can say, and is wide on"
                " purpose. Against the floor declared when it ran -- recall's lower bound at"
                f" least {floor['min_recall_lower_bound']}, the false-positive rate's upper"
                f" bound at most {floor['max_false_positive_upper_bound']} -- this measurement"
                f" **{meets}** it. Whether it still stands (its age, and settings changed"
                " since) is `vibey-gh review-canary status`'s to say."
            ),
        ]
        return "\n".join([ReviewCanary.BEGIN, "", *body, "", ReviewCanary.END])

    def apply(self, text: str, block: str) -> str:
        from vibey.infrastructure.gh.services.review_canary import ReviewCanary

        start, end = text.find(ReviewCanary.BEGIN), text.find(ReviewCanary.END)
        if start < 0 or end < start:
            raise ValueError(
                "the report page has no generated review-canary block; add the two markers"
                f" {ReviewCanary.BEGIN!r} and {ReviewCanary.END!r} where it belongs"
            )
        return text[:start] + block + text[end + len(ReviewCanary.END) :]
