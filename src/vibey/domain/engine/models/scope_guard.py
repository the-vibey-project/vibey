# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re


class ScopeGuard:
    """Scope-bound mutation guard for Phase 2 implementation isolation (Milestone 9 task 9.3)."""

    _FORBIDDEN_FILE_RE = re.compile(
        r"(^|/|\\)(\.git(/|\\|$)|secrets\.json|id_rsa|id_ed25519|id_ecdsa|\.env(\.[a-z0-9_-]+)?($|/|\\))",
        re.IGNORECASE,
    )
