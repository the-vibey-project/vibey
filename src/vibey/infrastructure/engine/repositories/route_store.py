# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each route stored once, in the loop's state directory (ADR-0046 §3); database-free.

A redelivered route is answered from the stored record, so the inner round robin is never
advanced twice. A record is linked into place with its content already in it, so it is
either absent or whole after a crash.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import structlog

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.infrastructure.engine.repositories.interfaces.route_store_interface import (
    RouteStoreInterface,
)


class RouteStore(RouteStoreInterface):
    """Routes under `<root>/routes/<route_id>.json`."""

    def __init__(
        self,
        root: Path,
        codec: RunProtocolCodecInterface | None = None,
        *,
        logger: LoggerInterface | None = None,
    ) -> None:
        self._root = root
        self._codec = codec if codec is not None else RunProtocolCodec()
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )

    def create_once(self, routed: RunRouted) -> RunRouted:
        path = self._route_path(routed.route_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
        temp.write_bytes(self._codec.to_bytes(routed))
        try:
            os.link(temp, path)
            return routed
        except FileExistsError:
            stored = self.get(routed.route_id)
            if stored is not None:
                return stored
            # An unreadable record is replaced, never trusted.
            os.replace(temp, path)
            self._log.warning("route_record_replaced", route_id=str(routed.route_id))
            return routed
        finally:
            temp.unlink(missing_ok=True)

    def get(self, route_id: UUID) -> RunRouted | None:
        try:
            body = self._route_path(route_id).read_bytes()
        except FileNotFoundError:
            return None
        try:
            message = self._codec.from_bytes(body)
        except MalformedRunMessage:
            message = None
        if not isinstance(message, RunRouted) or message.route_id != route_id:
            self._log.warning("route_record_unreadable", route_id=str(route_id))
            return None
        return message

    def prune(self, older_than: datetime) -> int:
        pruned = 0
        for path in (self._root / "routes").glob("*.json"):
            try:
                route_id = UUID(path.stem)
            except ValueError:
                continue
            routed = self.get(route_id)
            if routed is not None and routed.routed_at < older_than:
                path.unlink(missing_ok=True)
                pruned += 1
        return pruned

    def _route_path(self, route_id: UUID) -> Path:
        return self._root / "routes" / f"{route_id}.json"
