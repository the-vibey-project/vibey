# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.private_details_interface import (
    PrivateDetailsInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.private_detail_patterns import PrivateDetailPatterns


class PrivateDetails(PrivateDetailsInterface):
    """One pure catalogue of people's private details: emails, phone numbers, street addresses.

    Sub-doctrine 7.c says people's private details are redacted where they would appear, and
    SD-01 §1 forbids gathering or relaying them. The patterns live here once (10.e); the publication
    policy imports the email pattern from here rather than keeping a second copy.

    The patterns are heuristics: the North American phone plan, E.164 numbers, and English street
    suffixes only. Widening them to other locales is a follow-up.
    """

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

    @classmethod
    @functools.cache
    def private_details(cls) -> PrivateDetailPatterns:
        from vibey.domain.engine.services.private_detail_patterns import PrivateDetailPatterns

        return PrivateDetailPatterns()

    """The default catalogue; stateless, so one instance serves every caller."""
