# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Final


class TrustedTableSyntax:
    """Writes one table of the person's own `vibey.toml` and nothing else (SP-LOOPS Task 7).

    vibey had a trusted-config reader (`TomlTrustedTableReader`, ADR-0101) but no writer: until the
    `vibey loops marketplace | plugin | mcp` commands nothing changed a `vibey.toml`. This is the one
    writer, kept small, for any table a command owns:

    - **Only the table changes.** The file is scanned the way TOML reads it -- strings (all four
      kinds), comments, arrays and inline tables -- to find every header of the table and of its
      sub-tables (`[loops]`, `[[loops.marketplaces]]`, however spelt: `[ "loops" ]` is the same
      table). Those lines are replaced by the table rendered afresh, at the place the first of them
      stood (at the end of the file when there were none); every other byte is kept as it was.
      Comments and blank lines after the table's last key belong to what follows and are kept.
    - **Nothing is lost silently.** A comment inside the table would be dropped by a rewrite, so the
      write is refused instead (`ConfigError`), as `vibey connect` refuses a commented settings file.
      The result is parsed before it is written and must hold exactly the new table and, apart from
      it, exactly what the file held: a table spelt as dotted keys or inline, or anything else the
      scan did not see, is refused with nothing written. Either refusal tells the person to edit the
      file by hand; `render_table` gives the text to paste.
    - **Written the way a secret-bearing file is.** The new text goes to a temporary file beside the
      real one (0600 from the moment it exists), is fsynced and renamed over it, and the folder is
      fsynced; a failure removes the temporary file and leaves the old one. The file ends 0600
      whatever it was, and a missing folder is made 0700. A symlinked `vibey.toml` (dotfiles) is
      written where it points and stays a link: the link is the person's choice.

    The writer takes no lock of its own: a caller that reads a table, changes it and writes it back
    holds `SidecarLock` beside the file for the whole round (`vibey loops` does), so two at once cannot
    lose a change.

    Values are what TOML holds exactly and `tomllib` gives back: strings, booleans, integers, lists
    and tables. Anything else is refused. Declared by
    `interfaces/trusted_table_writer_interface.py::TrustedTableWriterInterface`.
    """

    _BARE_KEY: Final = re.compile(r"[A-Za-z0-9_-]+")

    _ESCAPES: Final = {
        '"': '\\"',
        "\\": "\\\\",
        "\b": "\\b",
        "\t": "\\t",
        "\n": "\\n",
        "\f": "\\f",
        "\r": "\\r",
    }

    _STRING: Final = re.compile(
        r'"""(?:[^"\\]|\\.|"{1,2}(?!"))*"{3,5}'
        r"|'''(?:[^']|'{1,2}(?!'))*'{3,5}"
        r'|"(?:[^"\\\n]|\\.)*"'
        r"|'[^'\n]*'",
        re.DOTALL,
    )

    """TOML's four string kinds, multi-line first."""

    _HAND_EDIT: Final = "edit it by hand (`vibey loops` prints the table to paste when it refuses)"
