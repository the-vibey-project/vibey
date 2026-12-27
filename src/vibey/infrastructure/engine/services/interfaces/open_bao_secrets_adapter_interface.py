# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The OpenBao secrets seam.

Mirrors `vibey/infrastructure/secrets/openbao.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.secrets_port_interface import SecretsPortInterface


@runtime_checkable
class OpenBaoSecretsAdapterInterface(SecretsPortInterface, Protocol):
    """The self-hosted OpenBao implementation of the Secrets port."""
