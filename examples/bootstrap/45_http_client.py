# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Example 45 — hardened HTTP client."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.controllers.http import Http

session = Http.build_session()
resp = Http.request_with_retry("GET", "https://httpbin.org/get", session=session)
print(resp.status_code)
