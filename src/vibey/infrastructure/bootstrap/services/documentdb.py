# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
import time
from typing import Any

from vibey.infrastructure.bootstrap.repositories.document_client_factory import (
    DocumentClientFactory,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.document_client_factory_interface import (
    DocumentClientFactoryInterface,
)
from vibey.infrastructure.bootstrap.services.failclose import Failclose
from vibey.infrastructure.bootstrap.services.interfaces.documentdb_interface import (
    DocumentdbInterface,
)


class Documentdb(DocumentdbInterface):
    """MongoDB / Cosmos DB document database access."""

    _logger = logging.getLogger(__name__)

    @staticmethod
    def mongo_client_from_env(
        *, uri_env: str = "NOSQL_URI", client_factory: DocumentClientFactoryInterface | None = None
    ) -> Any:
        """Build a pymongo ``MongoClient`` from env."""
        uri = Failclose.require_env(uri_env)
        return (client_factory or DocumentClientFactory()).create(uri, 5000)

    @staticmethod
    def documentdb_health(
        *,
        uri_env: str = "NOSQL_URI",
        database_env: str = "NOSQL_DATABASE",
        client_factory: DocumentClientFactoryInterface | None = None,
    ) -> dict[str, Any]:
        """Return ``{status, latency_ms}`` for health probes."""
        start = time.perf_counter()
        try:
            client = Documentdb.mongo_client_from_env(
                uri_env=uri_env, client_factory=client_factory
            )
            db_name = Failclose.fail_open_env(database_env) or "admin"
            client[db_name].command("ping")
            latency = (time.perf_counter() - start) * 1000
            client.close()
            return {"status": "ok", "latency_ms": round(latency, 2)}
        except Exception as exc:
            return {"status": "error", "latency_ms": None, "error": str(exc)}
