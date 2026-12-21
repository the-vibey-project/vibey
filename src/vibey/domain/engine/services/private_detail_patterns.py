# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re

from vibey.domain.engine.models.private_detail_class import PrivateDetailClass
from vibey.domain.engine.models.private_detail_match import PrivateDetailMatch
from vibey.domain.engine.services.interfaces.private_detail_patterns_interface import (
    PrivateDetailPatternsInterface,
)
from vibey.domain.engine.services.private_details import PrivateDetails


class PrivateDetailPatterns(PrivateDetailPatternsInterface):
    def __init__(
        self, *, public_addresses: tuple[str, ...] = PrivateDetails.DEFAULT_PUBLIC_ADDRESSES
    ) -> None:
        self._public = tuple(re.compile(pattern, re.IGNORECASE) for pattern in public_addresses)

    def is_private_key(self, key: str) -> bool:
        return PrivateDetails.PRIVATE_DETAIL_KEY_NAMES.match(key) is not None

    def find(self, text: str) -> tuple[PrivateDetailMatch, ...]:
        found: list[PrivateDetailMatch] = []
        for match in PrivateDetails.EMAIL_PATTERN.finditer(text):
            if not any(public.search(match.group()) for public in self._public):
                found.append(
                    PrivateDetailMatch(PrivateDetailClass.EMAIL, match.start(), match.end())
                )
        for pattern in PrivateDetails.PHONE_PATTERNS:
            for match in pattern.finditer(text):
                found.append(
                    PrivateDetailMatch(PrivateDetailClass.PHONE, match.start(), match.end())
                )
        for match in PrivateDetails.STREET_ADDRESS_PATTERN.finditer(text):
            found.append(
                PrivateDetailMatch(PrivateDetailClass.STREET_ADDRESS, match.start(), match.end())
            )
        found.sort(key=lambda m: (m.start, -m.end))
        kept: list[PrivateDetailMatch] = []
        for candidate in found:
            if kept and candidate.start < kept[-1].end:
                continue
            kept.append(candidate)
        return tuple(kept)

    def replace(self, text: str, marker: str) -> tuple[str, tuple[PrivateDetailClass, ...]]:
        matches = self.find(text)
        if not matches:
            return text, ()
        classes: list[PrivateDetailClass] = []
        for match in matches:
            if match.detail_class not in classes:
                classes.append(match.detail_class)
        for match in reversed(matches):
            text = text[: match.start] + marker + text[match.end :]
        return text, tuple(classes)
