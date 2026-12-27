# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime, tzinfo

from vibey.cli.engine.services.interfaces.time_bound_parser_interface import (
    TimeBoundParserInterface,
)
from vibey.domain.engine.models.invalid_ledger_query import InvalidLedgerQuery


class TimeBoundParser(TimeBoundParserInterface):
    """Reads ISO-8601 dates and times. A value with no zone is read in `assume`
    (UTC by default), so the same command means the same window on every machine."""

    def __init__(self, assume: tzinfo = UTC) -> None:
        self._assume = assume

    def parse(self, value: str) -> datetime:
        try:
            moment = datetime.fromisoformat(value.strip())
        except ValueError as exc:
            raise InvalidLedgerQuery(
                f"{value!r} is not an ISO-8601 date or time (e.g. 2026-09-18 or "
                "2026-09-18T14:30:00+00:00)"
            ) from exc
        if moment.utcoffset() is None:
            return moment.replace(tzinfo=self._assume)
        return moment
