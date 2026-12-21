# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class HostHealth:
    """What `vibey doctor` says about the machine's health (scripts/host_health.py).

    The weekly host-health run appends one JSON line per week, each carrying the forecast as of
    that run. This reads the newest line and turns it into the doctor's lines: how old it is,
    what was measured and skipped, when the machine is predicted to need replacing and which
    driver binds, and any hypothesis the record offers -- printed as a note, never a finding. A record that is missing or older than the declared age is said out
    loud (a WARN, or a FAIL with `[host_health] required = true`), never passed over (12.e).
    Pure: the caller reads the file and passes the time.
    """

    SCHEMA: Final = "vibey-host-health/1"

    DEFAULT_LOCAL_RECORD: Final = "~/.local/state/vibey/host-health/records.jsonl"

    """The host's own record, as `[host_health] local_record` in scripts/host_health.toml
declares it; tests/scripts/test_host_health.py fails if the two disagree."""

    COMMITTED_RECORD: Final = "docs/architecture/evidence/host-health.jsonl"

    INSTALL_HINT: Final = (
        "`uv run --no-project --python 3.12 python scripts/host_health.py install` renders the"
        " weekly unit"
    )

    ATTENTION: Final = ("exceeded", "unconfirmed")
