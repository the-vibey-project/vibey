# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class OpenStackCli:
    """What the `openstack` CLI may see of the worker's environment: its own `OS_*` settings
    (the clouds.yaml selector, application credentials, tokens), on top of the system basics.

    The standing child-environment rule still applies under it, so `OS_PASSWORD` is never
    passed on: password auth belongs in clouds.yaml or secure.yaml."""

    OPENSTACK_CLI_ENV_ALLOW: tuple[str, ...] = ("OS_*",)
