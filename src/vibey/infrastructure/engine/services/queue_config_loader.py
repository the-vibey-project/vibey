# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import tomllib
from collections.abc import Mapping
from pathlib import Path

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.queue_config import QueueConfig
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.interfaces.queue_config_loader_interface import (
    QueueConfigLoaderInterface,
)


class QueueConfigLoader(QueueConfigLoaderInterface):
    """Reads `[queue]` from a vibey.toml, and only `[queue]` (ADR-0054).

    The queue-priority grant reader needs the queue policy and nothing else, so it does
    not demand the `[project]` table a whole-document parse requires. A missing file declares no
    source: the operator alone may reorder the queue, which is the default the
    absence of a grant means (12.f, 12.j). A malformed file raises -- a declaration
    that cannot be read is not the same fact as no declaration (10.f).
    """

    def load(self, path: Path, *, environ: Mapping[str, str] | None = None) -> QueueConfig:
        """`environ`, when given, is overlaid as `load_config_from_path` overlays it, so a
        `VIBEY_QUEUE_REAP_*` variable still beats the file."""
        from vibey.infrastructure.engine.services.config_loader import ConfigLoader

        try:
            text = path.read_text()
        except FileNotFoundError:
            return QueueConfig()
        except (OSError, UnicodeDecodeError) as exc:
            # A file that is there and cannot be read -- no permission, a directory, not
            # text -- is not the same fact as no file, and must never read as one.
            raise ConfigError(str(path), f"cannot be read: {exc}") from exc
        try:
            data = Config.parse_toml_string(text)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(str(path), f"is not valid TOML: {exc}") from exc
        if environ is not None:
            ConfigLoader.apply_env_overrides(data, environ)
        return QueueConfig.from_data(data)
