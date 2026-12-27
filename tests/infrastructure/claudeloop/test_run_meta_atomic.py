# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`meta.json` is polled by `status`, `stop` and `tail` while the run rewrites it, so a
reader must see the old file or the new one, never a truncated one."""

import os
from pathlib import Path

from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory


def test_meta_is_replaced_and_never_rewritten_in_place(tmp_path: Path) -> None:
    directory = RunDirectory.create(tmp_path / "runs", cwd=tmp_path)
    before = directory.meta_path.read_text(encoding="utf-8")
    held = tmp_path / "held.json"
    os.link(directory.meta_path, held)  # what a reader that already opened the file holds

    directory.update_meta(status="finished")

    assert held.read_text(encoding="utf-8") == before
    assert directory.read_meta().status == "finished"
    assert not list(directory.root.glob("meta.json.*"))
