# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hosted estimate job reads and reports; it publishes nothing (#1560)."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def _workflow() -> dict:
    loaded = yaml.safe_load(
        (ROOT / ".github/workflows/delivery-estimate.yml").read_text(encoding="utf-8")
    )
    return loaded


def test_the_estimate_refreshes_once_an_hour_and_by_hand_only() -> None:
    """The operator's rule (2026-09-24): hourly, never per push, pull request or issue."""
    workflow = _workflow()
    # YAML 1.1 reads the bare key `on` as True.
    triggers = workflow.get("on", workflow.get(True))
    assert set(triggers) == {"schedule", "workflow_dispatch"}
    (cron,) = [entry["cron"] for entry in triggers["schedule"]]
    minute, hour, *_ = cron.split()
    assert minute.isdigit() and hour == "*", f"not once an hour: {cron!r}"


def test_the_hosted_job_never_overwrites_the_published_estimate() -> None:
    """It has no billing ledger, so whatever it wrote would replace the operator's page."""
    workflow = _workflow()
    jobs = workflow["jobs"]
    scripts = [step.get("run", "") for job in jobs.values() for step in job["steps"]]
    forecasts = [
        line.strip()
        for script in scripts
        for line in script.splitlines()
        if line.strip().startswith("vibey-gh forecast")
    ]
    assert forecasts == ["vibey-gh forecast --no-record --no-report"]
    assert not any("git push" in script or "gh pr create" in script for script in scripts)
    assert workflow["permissions"]["contents"] == "read"
    assert all(job.get("permissions", {}).get("contents") != "write" for job in jobs.values())


def test_the_billing_ledger_can_never_be_committed() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".vibey/billing-ledger.jsonl" in ignored
