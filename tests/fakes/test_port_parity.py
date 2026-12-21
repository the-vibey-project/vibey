# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Port parity: every Fake satisfies its Protocol at the structural level.

Modelled after codexloop/tests/application/test_ports.py — a parametrized
table of (name, fake_instance, Protocol) triples so a new fake that forgets
a method fails immediately instead of only when a specific test happens to
call it.
"""

import pytest

from tests.fakes import (
    FakeEngineHealthRepository,
    FakeHumanGateRepository,
    FakeJobRepository,
    FakeRotationCursorRepository,
)
from vibey.application.engine.services.interfaces.engine_health_repository_interface import (
    EngineHealthRepositoryInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.rotation_cursor_repository_interface import (
    RotationCursorRepositoryInterface,
)

_PORT_TABLE: list[tuple[str, object, type]] = [
    ("JobRepository", FakeJobRepository(), JobRepositoryInterface),
    ("HumanGateRepository", FakeHumanGateRepository(), HumanGateRepositoryInterface),
    ("EngineHealthRepository", FakeEngineHealthRepository(), EngineHealthRepositoryInterface),
    ("RotationCursorRepository", FakeRotationCursorRepository(), RotationCursorRepositoryInterface),
]


@pytest.mark.parametrize(
    ("name", "fake", "protocol"),
    _PORT_TABLE,
    ids=[t[0] for t in _PORT_TABLE],
)
def test_fake_satisfies_protocol(name: str, fake: object, protocol: type) -> None:
    assert isinstance(fake, protocol), (
        f"Fake{name} does not satisfy {protocol.__name__} — missing or mismatched methods"
    )
