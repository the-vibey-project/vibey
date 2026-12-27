# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.domain.engine.services.interfaces.surface_redaction_interface import (
    SurfaceRedactionInterface,
)
from vibey.domain.engine.services.surface_request_redactor import SurfaceRequestRedactor


class SurfaceRedaction(SurfaceRedactionInterface):
    """Redacting a surface request for the ledger and for a dead letter (ADR-0047 sections 8 and 9).

    Two records keep a request after its operation is over, and they need different redaction.

    - **The ledger** (sub-doctrine 7.c): "secrets, credentials and people's private details are
      redacted where they would appear, and the redaction is itself recorded -- never a silent
      omission." SD-01 section 1 forbids relaying private details. So a secret, a person's address,
      number or message, and raw bytes never enter it: each becomes a digest or a length and digest,
      and the payload lists what was redacted and why.
    - **A dead letter**: a sensitive argument becomes a digest and bytes become a length and digest,
      but a person's own words (an email body, an SMS) are kept, so a person can decide and requeue it.
      `retained` says whether the request can be rebuilt from the row.

    A guarded operation also needs a stable digest of its full request, so that one idempotency key
    reused with other arguments is refused (ADR-0047 section 8).

    Pure: `hashlib`, `base64` and `json` are stdlib and do no I/O. It works on wire arguments, the
    output of `SurfaceArgsCodec.to_wire`.
    """

    @classmethod
    @functools.cache
    def surface_redactor(cls) -> SurfaceRequestRedactor:
        return SurfaceRequestRedactor()

    """The redactor every surface client and lane shares. Stateless, so one instance serves."""
