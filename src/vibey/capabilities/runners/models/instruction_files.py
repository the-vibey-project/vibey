# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class InstructionFiles:
    """The repository's `CLAUDE.md` and `AGENTS.md` as instruction text (SP-LOOPS Phase 4, Task 6;
    R8; moved here from claudeloop in Phase 5, R12, so every loop given a snapshot reads them the
    same way).

    A capability snapshot switches Claude Code's own settings off (`setting_sources = []`, R5), and
    with them its own reading of the repository's `CLAUDE.md`; the local runner never read them at
    all. So a loop reads the files the snapshot names (`[loops] instruction_files`) itself, from the
    run's `cwd` only and never from a folder below it, and the session's system prompt carries them
    after the voice contract and the autonomy fragment, so the repository's rules never outrank
    either. They are never put in the plan: a wind-down seed must reach the engine byte for byte.

    A file is either inlined whole or named with the reason it was not; it is never truncated
    (ADR-0075). A file over `[loops] instruction_max_bytes` is named with its size and the agent is
    told to read it. A symlink is refused, never followed, as are a file that is not regular, bytes
    that are not UTF-8 and a file that cannot be opened. A missing file is skipped and counted
    nowhere. At most `max_bytes + 1` bytes of any file are read.

    A loop that lists its own capabilities also holds the files to what its standing budget leaves
    (Phase 5, R9): with `budget_chars` given, a file whose block (and the blank line before it) would
    not fit what remains is named with its size instead, and every line that names a file takes its
    room too. Without it -- claudeloop -- nothing changes. Declared by
    `interfaces/instruction_file_reader_interface.py::InstructionFileReaderInterface`.
    """

    HEADING: Final = "## Repository instructions ({name})"

    """The heading each inlined file sits under, so the agent can tell which file a rule came from."""

    OVER_CAP: Final = (
        "{name} ({size} bytes) is longer than the [loops] instruction_max_bytes of {max_bytes}; "
        "read it from the repository before you start."
    )

    OVER_BUDGET: Final = (
        "{name} ({size} bytes) does not fit this loop's standing context "
        "([loops] capability_prompt_tokens); read it from the repository before you start."
    )

    SYMLINK: Final = "{name} is a symbolic link, which is never followed; it was not read."

    NOT_REGULAR: Final = "{name} is not a regular file; it was not read."

    NOT_UTF8: Final = "{name} is not UTF-8 text; it was not read."

    UNOPENABLE: Final = "{name} could not be opened; it was not read."

    _JOINER: Final = "\n\n"
