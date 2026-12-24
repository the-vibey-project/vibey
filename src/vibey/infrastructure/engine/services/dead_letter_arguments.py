# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redacting a dead letter's arguments, including ones that do not fit their operation."""

from __future__ import annotations

from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.interfaces.surface_request_redactor_interface import (
    SurfaceRequestRedactorInterface,
)
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_request_redactor import SurfaceRequestRedactor
from vibey.infrastructure.engine.services.interfaces.dead_letter_arguments_interface import (
    DeadLetterArgumentsInterface,
)


class DeadLetterArguments(DeadLetterArgumentsInterface):
    def __init__(
        self,
        redactor: SurfaceRequestRedactorInterface | None = None,
        catalogue: SurfaceCatalogueInterface | None = None,
    ) -> None:
        self._redactor = redactor or SurfaceRequestRedactor()
        self._catalogue = catalogue or SurfaceCatalogue()

    def of(self, request: SurfaceRequest) -> tuple[dict[str, object], bool]:
        spec = self._catalogue.get(request.surface, request.operation)
        try:
            redacted = self._redactor.for_dead_letter(spec, request.args)
        except (KeyError, TypeError, ValueError):
            # Arguments that do not fit the operation cannot be redacted one by one.
            return {"digest": self._redactor.digest(dict(request.args))}, False
        return dict(redacted.args), redacted.retained
