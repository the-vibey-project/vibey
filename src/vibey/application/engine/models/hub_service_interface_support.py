# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

type HubDocument = object


class HubServiceInterfaceSupport:
    """The hub's seams: what it asks of vibey, what renders its answers, and what it offers.

    Mirrors `vibey/application/hub/hub_service.py` (ADR-0016, ADR-0067). Interfaces declare;
    they never consume. The records the seams are declared over are imported under
    TYPE_CHECKING only.

    A document is what a route returns: plain JSON-able data. The hub renders every one
    through `HubDocumentsInterface`, and `vibey serve` supplies the implementation from the
    same presenters the CLI's `--json` prints through -- so a client reads one contract
    whether it runs `vibey gates --json` or asks the hub (doctrine 7).
    """

    """JSON-able data: what a route returns."""
