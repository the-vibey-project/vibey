# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The docs publish deploys again when the first attempt fails.

GitHub's artifact listing is sometimes behind an upload made a fraction of a second
earlier, and `deploy-pages` then says there is no `github-pages` artifact.
"""

from pathlib import Path

import pytest
import yaml

_REPO = Path(__file__).resolve().parents[2]
_WORKFLOWS = (
    _REPO / ".github/workflows/release-surfaces.yml",
    _REPO / "src/vibey/infrastructure/gh/templates/workflows/release-surfaces.yml",
)


@pytest.mark.parametrize("path", _WORKFLOWS, ids=lambda p: p.parent.parent.name)
def test_a_failed_pages_deploy_is_tried_once_more(path: Path) -> None:
    jobs = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]
    steps = [s for job in jobs.values() for s in job.get("steps", [])]
    first, pause, second = (
        steps[i : i + 3] for i, s in enumerate(steps) if s.get("id") == "deploy"
    ).__next__()

    assert first["continue-on-error"] is True
    assert pause["if"] == second["if"] == "steps.deploy.outcome == 'failure'"
    assert pause["run"].startswith("sleep ")
    assert second["uses"] == first["uses"]
    # The retry is the last word: if it fails too, the job fails.
    assert "continue-on-error" not in second
