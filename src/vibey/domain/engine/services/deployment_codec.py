# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Mapping

from vibey.domain.engine.services.deployment_spec_codec import DeploymentSpecCodec
from vibey.domain.engine.services.interfaces.deployment_codec_interface import (
    DeploymentCodecInterface,
)

type _Table = Mapping[str, object]


class DeploymentCodec(DeploymentCodecInterface):
    """A deployment spec as a ledger payload and back, with a content digest (gap C5, 7.c).

    `vibey deploy rollback` returns to the last accepted deployment state, and that state is a
    `DeploymentSpec`. The thorough ledger (7.c) is where an accepted spec belongs, so both the writer and
    the reader of that record need one pure codec, and a digest that tells two specs apart when their ids
    match (a verification-to-design loop in one cycle re-synthesizes a different spec under the same id).

    Pure: no I/O. The hash is the ledger's own `digest_event`, so there is one canonical hash.
    """

    @classmethod
    @functools.cache
    def deployment_spec_codec(cls) -> DeploymentSpecCodec:
        return DeploymentSpecCodec()

    """The codec every writer and reader of an accepted spec shares. Stateless, so one instance serves."""
