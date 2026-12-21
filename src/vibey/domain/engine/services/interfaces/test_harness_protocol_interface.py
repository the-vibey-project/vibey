# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TestHarnessProtocol` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.test_harness_codec_interface import (
        TestHarnessCodecInterface,
    )


@runtime_checkable
class TestHarnessProtocolInterface(Protocol):
    @classmethod
    def test_harness_codec(cls) -> TestHarnessCodecInterface: ...
