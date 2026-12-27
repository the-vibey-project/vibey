# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory stand-ins for the email, App Configuration, Service Bus and SQL clients."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.app_configuration_client_factory_interface import (
    AppConfigurationClientFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.email_client_factory_interface import (
    EmailClientFactoryInterface,
)


@dataclass(frozen=True)
class SendResult:
    id: str


class SendPoller:
    def __init__(self, message_id: str) -> None:
        self.message_id = message_id

    def result(self) -> SendResult:
        return SendResult(self.message_id)


class InMemoryEmailClient(EmailClientFactoryInterface):
    """The factory and the client."""

    def __init__(self, message_id: str = "msg-1") -> None:
        self.message_id = message_id
        self.connection_strings: list[str] = []
        self.messages: list[dict[str, Any]] = []

    def create(self, connection_string: str) -> InMemoryEmailClient:
        self.connection_strings.append(connection_string)
        return self

    def begin_send(self, message: dict[str, Any]) -> SendPoller:
        self.messages.append(message)
        return SendPoller(self.message_id)


class SettingsProbe(AppConfigurationClientFactoryInterface):
    """The factory and the client. `pulled` counts the settings a caller actually read."""

    def __init__(
        self,
        *,
        construction_error: Exception | None = None,
        list_error: Exception | None = None,
    ) -> None:
        self.construction_error = construction_error
        self.list_error = list_error
        self.created: list[tuple[str, str]] = []
        self.pulled = 0

    def create(self, *, connection_string: str, endpoint: str) -> SettingsProbe:
        if self.construction_error is not None:
            raise self.construction_error
        self.created.append((connection_string, endpoint))
        return self

    def list_configuration_settings(self) -> Any:
        if self.list_error is not None:
            raise self.list_error

        def settings() -> Any:
            for _ in range(100):
                self.pulled += 1
                yield object()

        return settings()


class InMemoryQueueSender:
    def __init__(self) -> None:
        self.sent: list[Any] = []

    def send_messages(self, message: Any) -> None:
        self.sent.append(message)


class InMemoryQueueClient:
    """A Service Bus client that hands out one sender per queue and counts the asks."""

    def __init__(self) -> None:
        self.senders: dict[str, InMemoryQueueSender] = {}
        self.asked: list[str] = []

    def get_queue_sender(self, *, queue_name: str) -> InMemoryQueueSender:
        self.asked.append(queue_name)
        return self.senders.setdefault(queue_name, InMemoryQueueSender())


class SqlResult:
    def __init__(self, rows: list[tuple[Any, ...]], rowcount: int) -> None:
        self.rows = rows
        self.rowcount = rowcount

    def fetchall(self) -> list[tuple[Any, ...]]:
        return list(self.rows)


class RecordingSqlSession:
    """A session that records statements and answers each with `rows` and `rowcount`."""

    def __init__(self, *, rows: list[tuple[Any, ...]] | None = None, rowcount: int = 1) -> None:
        self.rows = rows or []
        self.rowcount = rowcount
        self.executed: list[tuple[str, dict[str, Any]]] = []

    def execute(self, statement: Any, params: dict[str, Any] | None = None) -> SqlResult:
        self.executed.append((str(statement), dict(params or {})))
        return SqlResult(self.rows, self.rowcount)
