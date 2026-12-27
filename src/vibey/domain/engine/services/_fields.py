# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.contracts.malformed_test_harness_message import MalformedTestHarnessMessage
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.services.interfaces.fields_interface import FieldsInterface


class _Fields(FieldsInterface):
    """One JSON object with exactly the keys a schema names, read with typed accessors.

    Private to this module on purpose: the message codec (`test_harness_protocol`) keeps its
    primitive readers private and publishes only the selection, environment and gate-report helpers,
    which this module composes. The few scalar readers below are the same strictness (a bool is never
    an int, an extra key is refused) and would move to a shared home when a third codec needs them.
    """

    def __init__(self, raw: object, keys: frozenset[str], name: str) -> None:
        if not isinstance(raw, Mapping):
            raise MalformedTestHarnessMessage(f"{name} must be a JSON object")
        missing = keys - raw.keys()
        if missing:
            raise MalformedTestHarnessMessage(
                f"{name}: missing key(s): {', '.join(sorted(missing))}"
            )
        extra = raw.keys() - keys
        if extra:
            raise MalformedTestHarnessMessage(f"{name}: unknown key(s): {', '.join(sorted(extra))}")
        self._table: Mapping[str, object] = raw

    def raw(self, key: str) -> object:
        return self._table[key]

    def text(self, key: str) -> str:
        value = self._table[key]
        if not isinstance(value, str):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be a string, not {type(value).__name__}"
            )
        return value

    def integer(self, key: str) -> int:
        value = self._table[key]
        # bool is an int subclass; `true` is not a pid.
        if isinstance(value, bool) or not isinstance(value, int):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be an integer, not {type(value).__name__}"
            )
        return value

    def number(self, key: str) -> float:
        value = self._table[key]
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be a number, not {type(value).__name__}"
            )
        return float(value)

    def flag(self, key: str) -> bool:
        value = self._table[key]
        if not isinstance(value, bool):
            raise MalformedTestHarnessMessage(
                f"{key!r} must be a boolean, not {type(value).__name__}"
            )
        return value

    def items(self, key: str) -> list[object]:
        value = self._table[key]
        if not isinstance(value, list):
            raise MalformedTestHarnessMessage(f"{key!r} must be a list, not {type(value).__name__}")
        return value

    def strings(self, key: str) -> tuple[str, ...]:
        items = self.items(key)
        if not all(isinstance(item, str) for item in items):
            raise MalformedTestHarnessMessage(f"{key!r} must be a list of strings")
        return tuple(str(item) for item in items)

    def uuid(self, key: str) -> UUID:
        text = self.text(key)
        try:
            return UUID(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(f"{key!r} is not a UUID: {text!r}") from exc

    def instant(self, key: str) -> datetime:
        text = self.text(key)
        try:
            moment = datetime.fromisoformat(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(f"{key!r} is not an ISO 8601 time: {text!r}") from exc
        if moment.utcoffset() is None:
            raise MalformedTestHarnessMessage(f"{key!r} must be timezone-aware: {text!r}")
        return moment

    def outcome(self, key: str) -> TestOutcome:
        text = self.text(key)
        try:
            return TestOutcome(text)
        except ValueError as exc:
            raise MalformedTestHarnessMessage(f"{key!r} is not a TestOutcome: {text!r}") from exc

    def optional[T](self, key: str, read: Callable[[str], T]) -> T | None:
        return None if self._table[key] is None else read(key)
