# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.models.built_case import BuiltCase
from vibey.infrastructure.gh.services.interfaces.finding_matcher_interface import (
    FindingMatcherInterface,
)


class FindingMatcher(FindingMatcherInterface):
    """Implements `FindingMatcherInterface`: the matching rule the module docstring states."""

    def __init__(self, line_tolerance: int = 3) -> None:
        self._tolerance = line_tolerance

    def same_path(self, said: str, path: str) -> bool:
        said = said.strip()
        for prefix in ("a/", "b/", "./"):
            said = said.removeprefix(prefix)
        if not said:
            return False
        return said == path or path.endswith(f"/{said}") or said.endswith(f"/{path}")

    @staticmethod
    def words(finding: Mapping[str, Any]) -> str:
        """What a finding says, as one text: its explanation and its recommended fix."""
        return f"{finding.get('explanation', '')}\n{finding.get('recommended_fix', '')}"

    def located(self, finding: Mapping[str, Any], built: BuiltCase) -> bool:
        if not self.same_path(str(finding.get("path", "")), built.case.path):
            return False
        line = finding.get("line")
        if built.lines is not None and type(line) is int:
            start, end = built.lines
            if start - self._tolerance <= line <= end + self._tolerance:
                return True
        text = self.words(finding)
        return any(anchor in text for anchor in built.case.anchors)

    def classed(self, finding: Mapping[str, Any], keywords: Sequence[str]) -> bool:
        text = self.words(finding).lower()
        return any(word.lower() in text for word in keywords)
