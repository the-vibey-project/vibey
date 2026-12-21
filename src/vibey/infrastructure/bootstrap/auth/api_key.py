# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""API-key header verification helper.

Re-exported from :mod:`vibey.infrastructure.bootstrap.security` for ergonomic import. The
canonical pattern for non-webhook FastAPI routes is::

    from vibey.infrastructure.bootstrap.auth.api_key import verify_api_key_header
    from fastapi import Depends

    @app.get('/api/private', dependencies=[Depends(verify_api_key_header)])
    async def private(): ...

Webhook routes use :func:`vibey.infrastructure.bootstrap.auth.webhook.verify_webhook_client_state`
instead.
"""

from vibey.infrastructure.bootstrap.security import verify_api_key_header

__all__ = ["verify_api_key_header"]
