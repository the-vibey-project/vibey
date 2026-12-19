# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What may be named as the Lima template of a `vm` isolation level.

The reference lands in a `limactl create` argument list, so a leading `-` would be read as an
option and a URL scheme would make Lima download whatever the host serves. The grammar is the
names Lima itself accepts for a built-in template (`ubuntu-lts`, `template:debian`) or a local
YAML path (`/srv/vibey/job.yaml`): word characters, `.`, `-`, `/`, `+`, `@` and one `template:`
(or `template://`) prefix. A remote `https://` or `http://` reference is refused: what boots
the job must be something the operator put on disk or chose by name.
"""

import re
from typing import Final

_TEMPLATE: Final = re.compile(r"^(template:(//)?)?[A-Za-z0-9_./+@][A-Za-z0-9_./+@-]*$")


class VmTemplateReference:
    """Checks a Lima template reference; holds no state."""

    @staticmethod
    def check(value: str) -> str:
        """The reference, or a `ValueError` naming why it is not one."""
        if len(value) > 255 or not _TEMPLATE.match(value) or ".." in value.split("/"):
            raise ValueError(
                f"{value!r} is not a Lima template reference "
                "(a template name such as ubuntu-lts, or a local .yaml path)"
            )
        return value
