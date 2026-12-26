# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An ADR's status agrees with the canon it argues (ADR-0020, sub-doctrine 12.b).

An ADR records a decision; the canon records the law. Once the canon ratifies every rule a
record cites, one still marked "proposed" misinforms its reader (7.b, 10.f). A record that
still waits says so in its status, or cites a rule the canon has not ratified.

Module-level test functions rather than a class with an interface beside it (ADR-0117),
following the other meta-tests: pytest collects `test_*` functions.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DECISIONS = REPO / "docs" / "architecture" / "decisions"
CANON = REPO / "docs" / "governance" / "doctrines.md"
ENTRY = re.compile(r"^\*\*(\d{1,2}\.[a-z]) — [^*]+\*\*\s*\*\(([^)]*)\)", re.MULTILINE)
STATUS = re.compile(r"\*\*Status:\*\*\s*(.*?)(?: · |\n|$)")
HEADING_STATUS = re.compile(r"^## Status\s*\n+(.+)", re.MULTILINE)
CITES = re.compile(r"\*\*Cites:\*\*(.*?)(?:·|\n\n)", re.DOTALL)
RULE = r"\d{1,2}\.[a-z]"
SUBDOCTRINE = re.compile(rf"(?<![\w.])({RULE})(?!\w)")
# A cite that says itself it is proposed, such as "proposed 12.p/12.q".
CITED_AS_PROPOSED = re.compile(rf"proposed\s+(?:sub-doctrines?\s+)?{RULE}(?:\s*/\s*{RULE})*")
WAITS = ("needs operator ratification", "needs the operator", "awaits", "operator's merge")

# Records that were "proposed" with every cited rule ratified when this test arrived, and that
# #529 did not examine. Whether each is accepted is the operator's call. It only shrinks.
UNRECONCILED = frozenset(
    (
        "0050",
        "0051",
        "0052",
        "0053",
        "0056",
        "0057",
        "0060",
        "0061",
        "0062",
        "0063",
        "0065",
        "0066",
        "0067",
        "0068",
        "0071",
        "0072",
        "0076",
        "0077",
        "0079",
        "0088",
        "0091",
        "0092",
        "0093",
        "0094",
        "0095",
        "0096",
        "0097",
        "0098",
        "0099",
        "0103",
        "0104",
        "0105",
        "0106",
        "0107",
        "0109",
        "0110",
        "0111",
        "0112",
        "0113",
        "0114",
    )
)


def _canon() -> dict[str, bool]:
    """Every sub-doctrine the canon holds, and whether its entry says it is ratified."""
    text = CANON.read_text(encoding="utf-8")
    return {m.group(1): "ratified" in m.group(2) for m in ENTRY.finditer(text)}


def _status(text: str) -> str | None:
    found = STATUS.search(text) or HEADING_STATUS.search(text)
    return found.group(1).strip() if found else None


def _records(*, as_law: bool = True) -> list[tuple[str, str, list[str]]]:
    """(number, status, cited sub-doctrines) for every ADR on disk. With `as_law`, a cite
    that calls itself proposed is left out: the record does not claim it as law."""
    records = []
    for path in sorted(DECISIONS.glob("0*.md")):
        text = path.read_text(encoding="utf-8")
        status = _status(text)
        assert status, f"{path.name} has no status"
        cites = CITES.search(text)
        field = cites.group(1) if cites else ""
        if as_law:
            field = CITED_AS_PROPOSED.sub("", field)
        records.append((path.name[:4], status, SUBDOCTRINE.findall(field)))
    return records


def _stale() -> set[str]:
    """Proposed records that name nothing they wait for and cite only ratified rules."""
    canon = _canon()
    return {
        number
        for number, status, cited in _records(as_law=False)
        if status.lower().startswith("proposed")
        and not any(marker in status.lower() for marker in WAITS)
        and all(canon.get(rule, False) for rule in cited)
    }


def test_the_canon_is_parsed() -> None:
    canon = _canon()

    assert all(canon[rule] for rule in ("7.c", "8.b", "8.c", "9.c", "10.f"))
    assert not canon["12.m"]


def test_both_status_shapes_are_read() -> None:
    assert _status("**Status:** accepted · **Date:** x") == "accepted"
    assert _status("## Status\n\nProposed.\n") == "Proposed."


def test_every_cited_subdoctrine_exists_in_the_canon() -> None:
    canon = _canon()
    unknown = [(n, rule) for n, _, cited in _records() for rule in cited if rule not in canon]

    assert not unknown, f"ADRs cite sub-doctrines the canon does not hold: {unknown}"


def test_an_accepted_record_cites_only_ratified_rules() -> None:
    canon = _canon()
    wrong = [
        (number, rule)
        for number, status, cited in _records()
        if status.lower().startswith("accepted")
        for rule in cited
        if not canon.get(rule, False)
    ]

    assert not wrong, f"accepted ADRs cite unratified sub-doctrines: {wrong}"


def test_a_proposed_record_names_what_it_waits_for() -> None:
    stale = sorted(_stale() - UNRECONCILED)

    assert not stale, (
        f"{stale} say 'proposed' although every sub-doctrine they cite is ratified; "
        "say accepted, or name in the status what they wait for"
    )


def test_the_unreconciled_baseline_only_shrinks() -> None:
    fixed = sorted(UNRECONCILED - _stale())

    assert not fixed, f"remove {fixed} from UNRECONCILED; they no longer need it"
