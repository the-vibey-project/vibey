# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class SessionGrantRefused(VibeyError):
    """An engine session's web-only hub principal was not minted, or its token file not read:
    the run folder is missing, a symlink, not a folder, not this account's or open to other
    accounts; its `web-token` already exists (one grant per run folder); the token source gave
    an unusable token; `now` is not a finite instant; or the file to read is not this account's
    own owner-only regular file (SP-LOOPS Phase 6, R1). The message names the path, never the
    token. Nothing was left behind."""
