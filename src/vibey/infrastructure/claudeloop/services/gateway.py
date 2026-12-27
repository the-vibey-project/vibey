# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable

from structlog.stdlib import BoundLogger

from vibey.infrastructure.claudeloop.services.interfaces.gateway_interface import GatewayInterface
from vibey.infrastructure.claudeloop.services.logging import Logging


class Gateway(GatewayInterface):
    """ClaudeSDKClient-backed AgentGateway and CapacityProbe.

    Deliberately uses ClaudeSDKClient (streaming-input mode), never query() —
    query() raises a bare Exception after yielding an error ResultMessage and the
    process exits non-zero, where ClaudeSDKClient survives to be resumed with
    another send_turn(). See
    docs/architecture/decisions/0002-agent-sdk-over-subprocess.md."""

    EventListener = Callable[[dict[str, object]], None]

    @staticmethod
    def _logger() -> BoundLogger:
        return Logging.get_logger(component="agent.gateway")
