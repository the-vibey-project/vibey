# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What may be named as the Lima template of a `vm` isolation level.

The reference lands in a `limactl create` argument list, so a leading `-` would be read as an
option and a URL scheme would make Lima download whatever the host serves. The grammar is the
names Lima itself accepts for a built-in template (`ubuntu-lts`, `template:debian`) or a local
YAML path (`/srv/vibey/job.yaml`): word characters, `.`, `-`, `/`, `+`, `@` and one `template:`
(or `template://`) prefix. A remote `https://` or `http://` reference is refused: what boots
the job must be something the operator put on disk or chose by name.
"""

from __future__ import annotations

import re
from typing import Final

from vibey.domain.engine.services.interfaces.vm_template_reference_interface import (
    VmTemplateReferenceInterface,
)


class VmTemplateReference(VmTemplateReferenceInterface):
    """Checks a Lima template reference; holds no state."""

    _TEMPLATE: Final = re.compile(r"^(template:(//)?)?[A-Za-z0-9_./+@][A-Za-z0-9_./+@-]*$")

    @staticmethod
    def check(value: str) -> str:
        """The reference, or a `ValueError` naming why it is not one."""
        if (
            len(value) > 255
            or not VmTemplateReference._TEMPLATE.match(value)
            or ".." in value.split("/")
        ):
            raise ValueError(
                f"{value!r} is not a Lima template reference "
                "(a template name such as ubuntu-lts, or a local .yaml path)"
            )
        return value
