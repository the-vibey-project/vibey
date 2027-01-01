# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a failed gate printed that says why it failed (pure)."""

import re

from vibey.domain.engine.services.interfaces.gate_excerpt_interface import GateExcerptInterface


class GateExcerpt(GateExcerptInterface):
    _FAILURES = re.compile(r"^=+ (?:FAILURES|ERRORS) =+$", re.MULTILINE)
    _SUMMARY = re.compile(r"^=+ short test summary info =+$", re.MULTILINE)
    _AFTER_FAILURES = re.compile(
        r"^(?:-+ coverage.*|=+ (?:short test summary info|warnings summary) =+)$", re.MULTILINE
    )

    def of(self, stdout: str, stderr: str, *, limit: int = 1500) -> str:
        parts: list[str] = []
        if errors := stderr.strip():
            parts.append(errors[-limit:])
        if output := stdout.strip():
            parts.append(f"[stdout] {self._telling(output, limit)}")
        return "\n".join(parts) or "(no output)"

    def _telling(self, output: str, limit: int) -> str:
        """The tail is often a coverage table, so pytest's own sections are preferred."""
        started = self._FAILURES.search(output)
        if started is None:
            return output[-limit:]
        ended = self._AFTER_FAILURES.search(output, started.end())
        failures = output[started.start() : ended.start() if ended else None].rstrip()
        summary = self._SUMMARY.search(output)
        named = output[summary.start() :][: limit // 2] if summary else ""
        return "\n".join(part for part in (named, failures[-(limit - len(named)) :]) if part)
