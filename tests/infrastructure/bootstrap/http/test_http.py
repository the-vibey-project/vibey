# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""HTTP client tests."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.controllers.http import Http


def test_normalize_pem_fixes_escaped_newlines() -> None:
    pem = "-----BEGIN CERT-----\\nABC\\n-----END CERT-----"
    assert "\\n" not in Http.normalize_pem(pem)


def test_request_with_retry_calls_session() -> None:
    requests_made: list[tuple[str, str]] = []

    class Session:
        def request(self, method: str, url: str, **kwargs: object) -> None:
            requests_made.append((method, url))

    # A literal public address: the SSRF guard judges it without a name lookup.
    Http.request_with_retry("GET", "https://93.184.216.34", session=Session())
    assert requests_made == [("GET", "https://93.184.216.34")]
