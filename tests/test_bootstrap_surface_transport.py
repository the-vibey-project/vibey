# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`queue` is the default surface transport (sub-doctrine 8.f, ADR-0047 section 15), and
`direct` chosen over it says so through `build_app`.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

import pytest

from tests.fakes.app import InMemoryResourcesFactory
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.tracker_config import TrackerConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config


def test_queue_is_the_default_transport() -> None:
    assert Config.parse_config({"project": {"name": "x"}}).surfaces.transport == "queue"


@pytest.mark.asyncio
async def test_direct_after_the_flip_warns_that_8f_is_not_held(
    capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    cfg = VibeyConfig(
        project=ProjectConfig(name="demo"),
        tracker=TrackerConfig(url="http://plane", token="t", workspace_slug="w", project_id="p"),
    )
    async with BootstrapSupport.build_app(
        config=cfg, resources_factory=InMemoryResourcesFactory()
    ) as resources:
        assert type(resources.tracker.inner).__name__ == "PlaneTrackerAdapter"
    said = capsys.readouterr()
    assert "surface.transport.direct" in said.out + said.err + caplog.text
