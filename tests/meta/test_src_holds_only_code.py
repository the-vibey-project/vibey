# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`src/vibey` holds Python and declared package data, and nothing else (ADR-0119, sub-doctrine 9.l)."""

from __future__ import annotations

from scripts.source_shape import SourceShape


def test_src_vibey_holds_only_code_and_declared_package_data() -> None:
    strays = SourceShape.from_repository().stray_files()
    assert not strays, (
        f"{len(strays)} files under src/vibey are neither Python nor declared package data "
        "(`[tool.vibey.layout] package_data`); tests, docs, scripts, meta files and agent guidance "
        "live at the repository root:\n" + "\n".join(strays[:40])
    )
