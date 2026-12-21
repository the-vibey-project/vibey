# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json

from vibey.domain.engine.models.probe_verdict import ProbeVerdict
from vibey.domain.engine.services.interfaces.probe_verdict_reader_interface import (
    ProbeVerdictReaderInterface,
)


class ProbeVerdictReader(ProbeVerdictReaderInterface):
    """Reads a probe process's exit code and output into a verdict. Pure."""

    def read(self, exit_code: int, stdout: str) -> ProbeVerdict:
        """Only an exit of 0 with a JSON result saying `is_error: false` is a success;
        anything else, a refusal included, is not (a status is evidence-bounded)."""
        if exit_code != 0:
            return ProbeVerdict(False, f"exit {exit_code}")
        try:
            body = json.loads(stdout)
        except ValueError:
            return ProbeVerdict(False, "the probe printed no JSON result")
        if not isinstance(body, dict) or body.get("is_error") is not False:
            return ProbeVerdict(False, "the probe's result is an error")
        return ProbeVerdict(True, str(body.get("subtype", "success")))
