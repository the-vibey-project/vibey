# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from pathlib import Path

import pytest

from tests.fakes.automation_drift import ScriptedAutomationDrift
from tests.fakes.installed_distributions import ScriptedDistributions
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.interfaces.installed_distributions_interface import (
    InstalledDistributionsInterface,
)
from vibey.infrastructure.gh.services.interfaces.managed_automation_drift_interface import (
    ManagedAutomationDriftInterface,
)


def test_automation_drift_fake_answers_raises_and_records(tmp_path: Path) -> None:
    fake = ScriptedAutomationDrift("x")

    assert isinstance(fake, ManagedAutomationDriftInterface)
    assert fake.problems(GhConfig(root=tmp_path)) == ("x",)
    assert fake.calls == [GhConfig(root=tmp_path)]
    with pytest.raises(OSError, match="denied"):
        ScriptedAutomationDrift(error=OSError("denied")).problems(GhConfig(root=tmp_path))


def test_distributions_fake_states_exact_versions_only(tmp_path: Path) -> None:
    fake = ScriptedDistributions({"a": "1"})

    assert isinstance(fake, InstalledDistributionsInterface)
    assert (fake.version("a"), fake.version("b")) == ("1", None)
    assert not fake.installed_from_source("a")
    assert not fake.installs("a", tmp_path)
