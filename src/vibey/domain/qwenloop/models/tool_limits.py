# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.qwenloop.services.config_support import ConfigSupport


@dataclass(frozen=True, slots=True)
class ToolLimits:
    """How much any one tool call may read or return. Declared here with defaults and
    overridable from the config file's `[tools]` table (sub-doctrine 12.h). A limit the
    model passes in a call may narrow these, never widen them."""

    # read_file / open_file: characters of file content one call returns.
    max_read_chars: int = 200_000
    # search: matching lines one call returns.
    max_search_matches: int = 40
    # find: file paths one call returns.
    max_find_results: int = 60
    # search: characters kept of any one matching line.
    max_line_chars: int = 160
    # search: a file larger than this is skipped rather than read.
    max_file_bytes: int = 2_000_000
    # search: skipped files named in an answer; the answer always counts all of them.
    max_skipped_examples: int = 5
    # search with regex=true: wall-clock seconds the isolated matcher may run before it is
    # killed. A model-supplied pattern can backtrack catastrophically; this bounds one call.
    search_timeout_seconds: float = 10.0
    # search / find: directory names never descended into.
    skip_dirs: tuple[str, ...] = ConfigSupport.DEFAULT_SKIP_DIRS
