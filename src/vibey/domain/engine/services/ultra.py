# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.ultra_interface import UltraInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.ultra_policy import UltraPolicy


class Ultra(UltraInterface):
    """ULTRA: effort without a ceiling (ADR-0063), the pure half.

    - **Chosen, never climbed into.** A project runs ULTRA when the latest trusted of its
      `UltraStarted` / `UltraStopped` events is a start. No ladder reaches ULTRA, and an
      ULTRA pass never parks for running long: the attempt ladder is not consulted.
    - **"Done" is a checkpoint.** A pass that ends with a done verdict is followed by the
      next pass, numbered one higher, under its own job key, so a replayed pass is answered
      by that key and never runs twice.
    - **What stops it.** The operator's Stop (the latest control is `UltraStopped`), and the
      budget brake at a declared cap. Nothing else. A run with no dollar cap needs the
      no-cap declaration (sub-doctrine 8.b as amended): without it the pass waits for a cap.
      `CreditsExhausted` stays a handoff; it is not decided here.
    - **The no-cap path's facts.** The phrase a person types, and the measured cost per hour
      of an engine from its recorded spend -- `None`, shown as "unknown", when nothing has
      been measured (8.g).

    Only `trusted` events count: an engine's output is mapped onto no ULTRA kind, but a kind
    is a string, and a control nobody on the host gave is not a control.
    """

    NO_CAP_PHRASE: Final = "I accept unlimited spending"

    """What a person types to declare no cap (8.b, ADR-0063 step 2). Matched exactly."""

    ULTRA_PAYLOAD_KEY: Final = "ultra_pass"

    """The BUILD job payload key that carries an ULTRA pass's number."""

    @classmethod
    @functools.cache
    def ultra_policy(cls) -> UltraPolicy:
        from vibey.domain.engine.services.ultra_policy import UltraPolicy

        return UltraPolicy()
