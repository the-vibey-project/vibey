# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class AzCli:
    """AzCliClientAdapter: the real AzureClientPort, over the `az` CLI.

    Deliberately never a default -- bootstrap keeps the in-memory adapter
    unless a caller passes this one explicitly (`vibey worker --azure az`).
    Every mutating call re-verifies consent against the spec's scope digest
    here, at the last boundary before real infrastructure changes, even
    though the acceptance handler already did: consent is never assumed to
    have survived transport.

    Reads are `az ... -o json` subprocesses; the deployment path renders the
    spec into an ARM template (arm.py) and submits it with
    `az deployment group create`. `az` must be installed and logged in
    (`az login`); `preflight()` runs `az account show -o none` through the
    injected executor before a worker is trusted to this adapter.
    """

    AZ_CLI_ENV_ALLOW: tuple[str, ...] = (
        "AZURE_CONFIG_DIR",
        "AZURE_EXTENSION_DIR",
        "AZURE_HTTP_USER_AGENT",
        "AZURE_CORE_*",
        "AZURE_DEFAULTS_*",
        "AZURE_CLOUD_*",
        "AZURE_LOGGING_*",
        "AZURE_EXTENSION_*",
    )
