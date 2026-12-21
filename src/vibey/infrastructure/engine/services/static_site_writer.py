# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path, PurePosixPath

from vibey.application.engine.models.invalid_ledger_shard import InvalidLedgerShard
from vibey.application.engine.models.ledger_site_plan import (
    LedgerSitePlan,
)
from vibey.infrastructure.engine.services.interfaces.html_safe_json_interface import (
    HtmlSafeJsonInterface,
)
from vibey.infrastructure.engine.services.interfaces.static_site_writer_interface import (
    StaticSiteWriterInterface,
)
from vibey.infrastructure.engine.services.static_export import StaticExport


class StaticSiteWriter(StaticSiteWriterInterface):
    """Writes a site plan's documents into a directory."""

    def __init__(self, *, encoder: HtmlSafeJsonInterface | None = None) -> None:
        if encoder is None:
            encoder = StaticExport.html_safe_json()
        self._encoder = encoder

    def write(self, plan: LedgerSitePlan, directory: Path) -> None:
        targets = {
            self._target(directory, relative): document
            for relative, document in plan.documents.items()
        }
        directory.mkdir(parents=True, exist_ok=True)
        for folder in sorted({target.parent for target in targets} - {directory}):
            folder.mkdir(parents=True, exist_ok=True)
            for stale in folder.glob("*.json"):
                if stale not in targets:
                    stale.unlink()
        for target, document in targets.items():
            target.write_text(self._encoder.dumps(document), encoding="utf-8")

    @staticmethod
    def _target(directory: Path, relative: str) -> Path:
        pure = PurePosixPath(relative)
        if pure.is_absolute() or ".." in pure.parts or not pure.parts:
            raise InvalidLedgerShard(f"refusing to write outside the site directory: {relative!r}")
        return directory.joinpath(*pure.parts)
