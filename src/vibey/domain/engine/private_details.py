# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One pure catalogue of people's private details: emails, phone numbers, street addresses.

Sub-doctrine 7.c says people's private details are redacted where they would appear, and
SD-01 §1 forbids gathering or relaying them. The patterns live here once (10.e); the publication
policy imports the email pattern from here rather than keeping a second copy.

The patterns are heuristics: the North American phone plan, E.164 numbers, and English street
suffixes only. Widening them to other locales is a follow-up.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from vibey.domain.engine.interfaces.private_details_interface import PrivateDetailPatternsInterface

__all__ = [
    "DEFAULT_PUBLIC_ADDRESSES",
    "EMAIL_PATTERN",
    "PHONE_PATTERNS",
    "PRIVATE_DETAILS",
    "PRIVATE_DETAIL_KEY_NAMES",
    "STREET_ADDRESS_PATTERN",
    "PrivateDetailClass",
    "PrivateDetailMatch",
    "PrivateDetailPatterns",
]


class PrivateDetailClass(StrEnum):
    EMAIL = "email"
    PHONE = "phone"
    STREET_ADDRESS = "street-address"


@dataclass(frozen=True, slots=True)
class PrivateDetailMatch:
    detail_class: PrivateDetailClass
    start: int
    end: int


EMAIL_PATTERN: Final = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
)

PHONE_PATTERNS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"(?<![\w+])\+[1-9]\d{7,14}(?!\d)"),
    re.compile(
        r"(?<![\w+])(?:\+?1[ .-]?)?(?:\([2-9]\d{2}\)|[2-9]\d{2})[ .-][2-9]\d{2}[ .-]\d{4}(?!\d)"
    ),
)

STREET_ADDRESS_PATTERN: Final = re.compile(
    r"(?<![\w-])\d{1,6}[A-Za-z]?\s+(?:[A-Z][A-Za-z'.-]*\s+){1,4}"
    r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way|Place|Pl"
    r"|Terrace|Ter|Circle|Cir|Highway|Hwy|Parkway|Pkwy)\b\.?"
)

PRIVATE_DETAIL_KEY_NAMES: Final = re.compile(
    r"^(?:e[_-]?mail|email[_-]?address|author[_-]?email|committer[_-]?email|phone"
    r"|phone[_-]?number|mobile|telephone|home[_-]?address|street[_-]?address"
    r"|postal[_-]?address|mailing[_-]?address|postal[_-]?code|postcode|zip[_-]?code)$",
    re.IGNORECASE,
)

DEFAULT_PUBLIC_ADDRESSES: Final[tuple[str, ...]] = (
    r"^no-?reply@",
    r"@users\.noreply\.github\.com$",
    r"^git@",
)
"""Role and transport addresses, not a person's private details."""


class PrivateDetailPatterns:
    def __init__(self, *, public_addresses: tuple[str, ...] = DEFAULT_PUBLIC_ADDRESSES) -> None:
        self._public = tuple(re.compile(pattern, re.IGNORECASE) for pattern in public_addresses)

    def is_private_key(self, key: str) -> bool:
        return PRIVATE_DETAIL_KEY_NAMES.match(key) is not None

    def find(self, text: str) -> tuple[PrivateDetailMatch, ...]:
        found: list[PrivateDetailMatch] = []
        for match in EMAIL_PATTERN.finditer(text):
            if not any(public.search(match.group()) for public in self._public):
                found.append(
                    PrivateDetailMatch(PrivateDetailClass.EMAIL, match.start(), match.end())
                )
        for pattern in PHONE_PATTERNS:
            for match in pattern.finditer(text):
                found.append(
                    PrivateDetailMatch(PrivateDetailClass.PHONE, match.start(), match.end())
                )
        for match in STREET_ADDRESS_PATTERN.finditer(text):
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


PRIVATE_DETAILS: Final[PrivateDetailPatternsInterface] = PrivateDetailPatterns()
"""The default catalogue; stateless, so one instance serves every caller."""
