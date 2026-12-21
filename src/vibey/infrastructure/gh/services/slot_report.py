# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.slot_report_interface import SlotReportInterface
from vibey.infrastructure.gh.services.slots import Slots


class SlotReport(SlotReportInterface):
    """The human summary of one calibration."""

    @staticmethod
    def bounds_cell(verdict: Mapping[str, Any] | None) -> str:
        if verdict is None:
            return "not judged"
        if not verdict["within_bounds"]:
            return "no: " + "; ".join(verdict["breaches"])
        warnings = verdict.get("floor_warnings") or []
        return "yes (floor: " + "; ".join(warnings) + ")" if warnings else "yes"

    @staticmethod
    def row(step: Mapping[str, Any], verdict: Mapping[str, Any] | None) -> str:
        fidelity = step.get("fidelity") or {}
        memory = step.get("memory", {})
        return (
            f"| {step['parallel']} | {step['num_ctx']} | {step['ok']}/{step['turns']}"
            f" | {step['throughput_turns_per_hour']} | {step['output_tokens_per_s']}"
            f" | {step['latency_p50_s']} | {step['latency_p95_s']}"
            f" | {round((memory.get('wired_peak_bytes') or 0) / Slots.GB, 2)}"
            f" | {memory.get('swapout_mb_per_minute')}"
            f" | {fidelity.get('structural', '-')}/{fidelity.get('exact', '-')}"
            f" | {SlotReport.bounds_cell(verdict)} |"
        )

    @staticmethod
    def markdown(evidence: Mapping[str, Any]) -> str:
        judgement = evidence.get("judgement", {})
        fp = evidence.get("fingerprint", {})
        cutoff = evidence.get("cutoff", {})
        corpus = evidence.get("corpus", {})
        lines = [
            f"# Slot calibration: {fp.get('model')} on {fp.get('hardware')}",
            "",
            f"- Object: {evidence.get('object')}",
            (
                f"- Fingerprint: `{evidence.get('fingerprint_key')}` -- {fp.get('processor')},"
                f" {round((fp.get('memory_bytes') or 0) / 2**30)} GiB, {fp.get('accelerator')},"
                f" {fp.get('os')}, {fp.get('runtime')}, digest {str(fp.get('model_digest'))[:12]},"
                f" context {fp.get('context_window')}"
            ),
            f"- Cutoff: {cutoff.get('started')} to {cutoff.get('ended')}",
            (
                f"- Corpus: `{str(evidence.get('source', {}).get('corpus_sha256', ''))[:16]}`,"
                f" {corpus.get('segments')} segments / {corpus.get('turns')} turns per step"
            ),
            (
                f"- Ideal concurrent runs: **{judgement.get('ideal')}** --"
                f" {judgement.get('stop') or 'the sweep reached its limit'}"
            ),
            *(
                [
                    (
                        "- **Contaminated:** another runner held a model resident and no clean"
                        " reading could be taken; this is not evidence for the device."
                    )
                ]
                if evidence.get("contaminated")
                else []
            ),
            "",
            (
                "| N | ctx/slot | ok/turns | turns/h | out tok/s | p50 s | p95 s | peak wired GB"
                " | swap-out MB/min | fidelity (struct/exact) | within bounds |"
            ),
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        verdicts = {j["parallel"]: j for j in judgement.get("steps", [])}
        rows: list[tuple[Mapping[str, Any], Mapping[str, Any] | None]] = [
            (s, verdicts.get(s["parallel"])) for s in evidence.get("steps", [])
        ]
        if evidence.get("baseline_repeat"):
            rows.insert(1, (evidence["baseline_repeat"], None))
        rows += [(s, None) for s in evidence.get("extras", [])]
        lines += [SlotReport.row(step, verdict) for step, verdict in rows]
        consistency = evidence.get("self_consistency")
        if consistency:
            lines += [
                "",
                (
                    f"One slot run twice agreed with itself: structural {consistency.get('structural')},"
                    f" exact {consistency.get('exact')} over {consistency.get('compared')} turns."
                ),
            ]
        for heading, key in (("Not measured", "not_measured"), ("Confidence", "confidence")):
            value = evidence.get(key)
            if value:
                lines += ["", f"## {heading}", ""]
                lines += (
                    [f"- {item}" for item in value] if isinstance(value, list) else [str(value)]
                )
        return "\n".join(lines) + "\n"
