# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Seams the web search declares. Interfaces declare; they never consume."""

from vibey.infrastructure.engine.web.interfaces.backup_notice_interface import BackupNoticeInterface
from vibey.infrastructure.engine.web.interfaces.bounded_request_interface import (
    BoundedRequestInterface,
)
from vibey.infrastructure.engine.web.interfaces.guarded_opener_interface import (
    AbortableOpenerInterface,
    GuardedOpenerInterface,
    SameOriginRedirectsInterface,
    TrackedHandlerInterface,
)
from vibey.infrastructure.engine.web.interfaces.local_first_search_interface import (
    LocalFirstSearchInterface,
)
from vibey.infrastructure.engine.web.interfaces.search_backend_interface import (
    SearchBackendInterface,
)
from vibey.infrastructure.engine.web.interfaces.untrusted_text_interface import (
    UntrustedTextInterface,
)

__all__ = [
    "AbortableOpenerInterface",
    "BackupNoticeInterface",
    "BoundedRequestInterface",
    "GuardedOpenerInterface",
    "LocalFirstSearchInterface",
    "SameOriginRedirectsInterface",
    "TrackedHandlerInterface",
    "SearchBackendInterface",
    "UntrustedTextInterface",
]
