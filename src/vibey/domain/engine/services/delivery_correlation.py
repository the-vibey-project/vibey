# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID, uuid5

from vibey.domain.engine.models.correlation_id import CorrelationId
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)


class DeliveryCorrelation(DeliveryCorrelationInterface):
    """Derives a delivery's correlation id from the project it belongs to."""

    def __init__(self, namespace: UUID = Correlation.DELIVERY_NAMESPACE) -> None:
        self._namespace = namespace

    @property
    def namespace(self) -> UUID:
        """The namespace every id from this deriver is folded into."""
        return self._namespace

    def for_project(self, project_id: UUID) -> CorrelationId:
        """The delivery's correlation id. Same project, same id, always."""
        return CorrelationId(uuid5(self._namespace, str(project_id)))
