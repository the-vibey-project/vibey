# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TestHarness` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.test_outcome_policy_interface import (
        TestOutcomePolicyInterface,
    )
    from vibey.domain.engine.services.interfaces.test_run_key_interface import TestRunKeyInterface
    from vibey.domain.engine.services.interfaces.value_digest_interface import ValueDigestInterface


@runtime_checkable
class TestHarnessInterface(Protocol):
    @classmethod
    def value_digest(cls) -> ValueDigestInterface: ...

    @classmethod
    def test_run_key(cls) -> TestRunKeyInterface: ...

    @classmethod
    def test_outcome_policy(cls) -> TestOutcomePolicyInterface: ...
