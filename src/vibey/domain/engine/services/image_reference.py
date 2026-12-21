# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What may be named as a container image in `[isolation]`.

The reference lands in a `docker run` argument list, so a leading `-` would be read as an option
(`--privileged`, `-v /:/host`) and Docker has no `--` to stop that. The grammar is the common
subset of OCI references: lower-case path components, an optional registry host with a port, a
tag and/or a digest. Anything else is refused when the file is read.
"""

from __future__ import annotations

import re
from typing import Final

from vibey.domain.engine.services.interfaces.image_reference_interface import (
    ImageReferenceInterface,
)


class ImageReference(ImageReferenceInterface):
    """Checks a container image reference; holds no state."""

    _REFERENCE: Final = re.compile(
        r"^[a-z0-9]([a-z0-9._-]*[a-z0-9])?(:[0-9]+)?(/[a-z0-9]([a-z0-9._-]*[a-z0-9])?)*"
        r"(:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?(@sha256:[a-f0-9]{64})?$"
    )

    @staticmethod
    def check(value: str) -> str:
        """The reference, or a `ValueError` naming why it is not one."""
        if len(value) > 255 or not ImageReference._REFERENCE.match(value):
            raise ValueError(f"{value!r} is not a container image reference (e.g. repo/name:1.2)")
        return value
