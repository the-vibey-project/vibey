# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class EvidenceSource(StrEnum):
    TRACKED_CODE = "tracked-code"
    TEST_RESULT = "test-result"
    REMOTE_RESPONSE = "remote-response"
    EVENT_STREAM = "event-stream"
    STORE_SNAPSHOT = "store-snapshot"
    """Vibey's own state rows (project, job, engine health) read at the cutoff. Those rows
    are neither tracked code nor an event stream."""
