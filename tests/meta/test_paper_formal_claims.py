# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every theorem and invariant of the research paper is checked by CI or narrowed in the text.

`scripts/paper_formal_claims.toml` lists each block with the tests that check it, or the
sentence of the paper that states what is not checked (#1626).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_every_formal_claim_is_checked_or_narrowed() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/paper_formal_claims.py", "check"],
        cwd=REPO,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
