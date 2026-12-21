# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import urllib.error
import urllib.request
from typing import Any

from vibey.infrastructure.engine.services.interfaces.no_redirect_interface import (
    NoRedirectInterface,
)


class _NoRedirect(urllib.request.HTTPRedirectHandler, NoRedirectInterface):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None
