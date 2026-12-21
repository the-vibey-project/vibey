# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SocialSignalEntry:
    """One authentic social signal from one real human agent.

    `agent` names the person or institution whose signal this is; `source` is the
    provenance hyperlink rendered at the point of reference; `human_attested` is the
    operator's own attestation — set by the human who added the entry — that the
    signal is genuine and comes from a real human agent, never a machine. Validation
    refuses an entry without all three: machine-manufactured social proof is false
    witness, and the config layer is the first gate that stops it.
    """

    kind: str
    agent: str
    source: str
    human_attested: bool = False
    # The 4.a amendment — verification expires: the ISO date the operator last
    # verified this signal's authenticity. Required; a claim without a date cannot
    # age, and every authenticity claim must age.
    attested_on: str = ""
    # A signal discovered inauthentic is revoked: it renders nowhere, forever, and
    # can never be re-attested — the tombstone outlives every optimism.
    revoked: bool = False
    quote: str = ""
    role: str = ""
    org: str = ""
    date: str = ""
    value: str = ""
