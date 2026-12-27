# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Final


class Egress:
    """The egress allow-list for container isolation (`[isolation] egress`, M9).

    A container started at `container` isolation has no network. A project that needs a few
    destinations -- a model provider's API, a package index -- names them, and *only* those are
    reachable. This module is the pure half: what an entry may say, read once when the file is
    loaded. The enforcement is not here and is not new: it is the runner's egress gate
    (`vibey_gh/templates/runner/egress/egress_gate.py`, ADR-0083), started with
    `EGRESS_MODEL_GATE=off` on an `--internal` Docker network that a `container` job joins
    (`ContainerConfig.egress_proxy`, which `OciContainerExecutor` refuses to run without). The gate
    reads the list as `EGRESS_ALLOW`, so the entries here are exactly its host patterns.

    Deny by default, and an entry that could widen the list past what its author meant is refused
    when the file is read, not guessed at later:

    - `host` is an exact name; `*.suffix` is every name *below* `suffix`, never `suffix` itself.
    - Only HTTPS (port 443) is ever meant; the gate tunnels nothing else, so a port is refused.
    - An IP address is never an entry. A literal would bypass the name check and could name a
      private or metadata address; the gate resolves a name and refuses one that points at a
      non-public address.
    - `*` alone, a wildcard on a top-level domain (`*.com`), a scheme, a path, a credential, a
      comma (the gate's separator) and a port are refused.

    The reason this is a separate reading and not the gate's own: the gate is a standalone
    standard-library script that takes its list from an environment variable and keeps every
    pattern it is given. Refusing a bad list belongs where the file is read.
    """

    _LABEL: Final = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")

    _MAX_NAME: Final = 253
