# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every self-sourcing guard names the package the root manifest actually declares.

A workflow or hook installs the tree's own tooling only when `[install] self_source` holds a
`pyproject.toml` declaring the expected name; on a mismatch it silently installs the last
published release instead. After the one-tree move two guards still asked for `vibey-gh`, so
every develop release ran an old tool against the new layout and failed.
"""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

_GUARD = re.compile(r"""grep -qE '\^name = "(?P<name>[^"]+)"' "[^"]*pyproject\.toml\"""")

_SEARCHED = (
    ".github/workflows",
    ".githooks",
    "src/vibey/infrastructure/gh/templates/workflows",
    "src/vibey/infrastructure/gh/templates/githooks",
)


def _guards() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for directory in _SEARCHED:
        for path in sorted((ROOT / directory).glob("*")):
            if not path.is_file():
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                match = _GUARD.search(line)
                if match:
                    where = f"{path.relative_to(ROOT).as_posix()}:{number}"
                    found.append((where, match.group("name")))
    return found


def test_every_self_source_guard_names_the_root_package() -> None:
    manifest = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    expected = manifest["project"]["name"]
    guards = _guards()

    assert any(where.startswith(".github/workflows/vibey-engine.yml:") for where, _ in guards)
    assert [(where, name) for where, name in guards if name != expected] == []
