# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path


class ImpactMapSupport:
    """The declared selection policy and the affected-tests map file.

    The map answers one question, "which test files execute this source file?", from the
    coverage data of one instrumented run (`pytest --cov --cov-context=test`: every executed line
    is recorded with the test that executed it). It is a CACHE: gitignored, rebuilt by one
    command (`vibey-gh test-impact build`), and it carries the commit it was built from so a map
    that does not describe the code in front of it is refused (`ImpactSelector`) instead of
    trusted.

    Reading the coverage data. coverage.py's own reports (`coverage json --show-contexts`, the
    `CoverageData` API) expand every line into the list of tests that ran it, which is lines times
    tests: for a suite of tens of thousands of tests that is gigabytes and does not finish. The
    data file is a documented SQLite database (`file`, `context`, `arc`, `line_bits`), and the
    question here is one `SELECT DISTINCT` over it. That is a capability gap in coverage.py's
    reporting surface, not a preference, and it is why this module reads the file directly. The
    schema is versioned (`coverage_schema`); any version this code was not written against is
    refused, so a coverage upgrade fails loudly rather than producing a quiet wrong map.
    """

    COVERAGE_SCHEMAS = (7,)

    CONFIG_FILE = Path(".github/test-impact.toml")

    _TABLES = {
        "map": {"path"},
        "sources": {"roots"},
        "tests": {"paths", "file_globs", "always"},
        "select": {"default_base", "new_source_is_full", "full", "inert"},
        "run": {"args"},
    }
