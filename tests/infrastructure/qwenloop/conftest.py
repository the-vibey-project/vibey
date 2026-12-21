"""Re-exports the qwenloop context's fixtures (tests/support/plugins/qwenloop.py) for this directory."""

from tests.support.plugins.qwenloop import (  # noqa: F401
    isolated_settings,
    no_local_ollama,
    unknown_model_capabilities,
)
