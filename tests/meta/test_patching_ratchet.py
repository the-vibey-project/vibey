# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Patching in tests only goes down (#401, sub-doctrine 9.b).

Substitution belongs at a declared seam. This freezes how much each test file patches
today: a new patch fails here, and so does a removed one until the baseline records it.
Print a fresh baseline with `uv run python -m tests.meta.test_patching_ratchet`.
`monkeypatch.setenv`, `delenv`, `chdir` and `syspath_prepend` are not counted: the
environment is a declared seam.
"""

import ast
import json
from pathlib import Path

_TESTS = Path(__file__).resolve().parents[1]
_REPO = _TESTS.parent
_BASELINE = Path(__file__).with_name("patching_baseline.json")


class PatchCounter:
    """Counts the three ways a test substitutes by patching."""

    PATCH_CALLS = frozenset(
        {"patch", "mock.patch", "patch.object", "patch.dict", "mock.patch.object"}
    )
    MOCKS = frozenset({"MagicMock", "AsyncMock", "Mock", "NonCallableMock", "create_autospec"})

    def count(self, source: str) -> dict[str, int]:
        found = {"setattr": 0, "patch": 0, "mock": 0}
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call):
                called = ast.unparse(node.func)
                found["setattr"] += called == "monkeypatch.setattr"
                found["patch"] += called in self.PATCH_CALLS
            if isinstance(node, ast.Name) and node.id in self.MOCKS:
                found["mock"] += 1
            if isinstance(node, ast.Attribute) and node.attr in self.MOCKS:
                found["mock"] += 1
        return found

    def tree(self, root: Path) -> dict[str, dict[str, int]]:
        counted = {
            path.relative_to(_REPO).as_posix(): self.count(path.read_text(encoding="utf-8"))
            for path in root.rglob("*.py")
        }
        return {name: counted[name] for name in sorted(counted) if any(counted[name].values())}


def test_the_counter_sees_each_kind_of_patch() -> None:
    source = (
        "monkeypatch.setattr(a, 'b', c)\n"
        "monkeypatch.setenv('A', 'b')\n"
        "with mock.patch.object(a, 'b', new=AsyncMock()): pass\n"
        "x = mock.MagicMock()\n"
    )

    assert PatchCounter().count(source) == {"setattr": 1, "patch": 1, "mock": 2}


def test_patch_counts_equal_the_baseline() -> None:
    now = PatchCounter().tree(_TESTS)
    recorded = json.loads(_BASELINE.read_text(encoding="utf-8"))
    changed = [
        f'{name}: recorded {recorded.get(name)}, now "{name}": {json.dumps(now.get(name))}'
        for name in sorted(set(now) | set(recorded))
        if now.get(name) != recorded.get(name)
    ]

    assert changed == [], "lower the baseline for a removal; never add a patch:\n" + "\n".join(
        changed
    )


if __name__ == "__main__":
    print(json.dumps(PatchCounter().tree(_TESTS), indent=2))
