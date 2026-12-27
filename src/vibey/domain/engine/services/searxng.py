# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Final

from vibey.domain.engine.services.interfaces.searxng_interface import SearxngInterface


class Searxng(SearxngInterface):
    """The local SearXNG vibey installs and runs itself, its pure half (ADR-0102).

    All search vibey controls asks a local SearXNG first (the operator's ruling of 2026-11-21).
    vibey runs that SearXNG in a container, from one image it names by digest, with one command line
    fixed here: what reaches a container runtime is decided in this module and nowhere else.

    - **The image** is `SEARXNG_IMAGE`, a reviewed constant: `docker.io/searxng/searxng` pinned by
      its multi-platform digest, never a tag, a setting or a project's value. It is refreshed by
      hand with `scripts/searxng_image_digest.py` and reviewed like any other change.
    - **The provision record** (`provision.json` beside the settings, in the person's own
      configuration folder) says which image was pulled, the loopback port, the identity marker the
      SearXNG answers with, its unit's label and the runtime's absolute path. `parse` refuses any
      value vibey would not have written, so a record that was changed can never widen the command
      line: an image other than the pinned one, a runtime that is not podman or docker in one of the
      trusted folders (`TRUSTED_RUNTIME_DIRS`), a label outside the service manager's closed alphabet,
      a port outside 1-65535. (Infrastructure checks the runtime's file again; the label is never
      taken from the record, only compared.) `parse_installed` reads a record of an earlier pin, to
      recognise its SearXNG and update it, never to run it.
    - **The settings** are rendered from fixed text and two random hex values (`secret_key`, and the
      marker in `instance_name`), each checked against its alphabet, so neither can change the YAML's
      shape.
    - **The command line** (`run_argv`): `--rm`, a name of the person's own (`vibey-searxng-<uid>`)
      and labels saying whose it is (`vibey.searxng.owner=<uid>`) and which image it runs, so vibey
      never removes a container it did not start; `--pull=never` (nothing downloads when
      the unit starts), a read-only root, every capability dropped, no new privileges, a process and
      memory limit, the person's own user (podman maps it with `--userns=keep-id`), the port published
      on 127.0.0.1 only, the settings mounted read-only, and tmpfs for what SearXNG writes. Never
      `--privileged`, never the host network, never the runtime's socket, never a home folder.

    Pure: no I/O, no clock, no randomness (the random hex is handed in). Declared by
    `interfaces/searxng_interface.py`.
    """

    SEARXNG_IMAGE: Final = "docker.io/searxng/searxng@sha256:fc1d81d7e9d04d3c8b3e23c7162feddf5c3d6aecd32e67a56eaabcb8d8747f79"

    """The image vibey pulls and runs. Read 2026-11-22 from registry-1.docker.io
(`searxng/searxng:latest`, an anonymous HEAD of its manifest index) by
`scripts/searxng_image_digest.py`; recorded in ADR-0102. A new digest is a reviewed change."""

    IMAGE_REF: Final = re.compile(r"docker\.io/searxng/searxng@sha256:[0-9a-f]{64}")

    """What an image reference vibey runs must look like: SearXNG's own repository, by digest."""

    MARKER: Final = re.compile(r"vibey-[0-9a-f]{32}")

    """The `instance_name` vibey's SearXNG answers on `/config`: how vibey knows it is its own."""

    _SECRET: Final = re.compile(r"[0-9a-f]{64}")

    _HEX32: Final = re.compile(r"[0-9a-f]{32}")

    RUNTIMES: Final = ("podman", "docker")

    LOCAL_ENDPOINTS: Final = ("unix://", "npipe://")

    """How a runtime endpoint on this computer starts: a socket or a named pipe."""

    """The container runtimes vibey drives, in the order it prefers them."""

    TRUSTED_RUNTIME_DIRS: Final[dict[str, tuple[str, ...]]] = {
        "darwin": (
            "/opt/homebrew/bin",
            "/usr/local/bin",
            "/usr/bin",
            "/Applications/Docker.app/Contents/Resources/bin",
        ),
        "linux": ("/usr/bin", "/usr/local/bin", "/bin", "/snap/bin"),
    }

    """The only folders a runtime is taken from, per platform, in order: never the PATH, which an
editor may have taken from a project (a `bin/` it prepends, direnv). A record's runtime must lie
in one of them."""

    TRUSTED_RUNTIME_ROOTS: Final[dict[str, tuple[str, ...]]] = {
        "darwin": ("/opt/homebrew/", "/usr/local/", "/usr/", "/Applications/Docker.app/"),
        "linux": ("/usr/", "/bin/", "/snap/"),
    }

    """Where a runtime found in a trusted folder may point (Homebrew's links lead into its Cellar,
Docker Desktop's into its app bundle): a link leading anywhere else is refused."""

    CONTAINER_PREFIX: Final = "vibey-searxng"

    OWNER_LABEL: Final = "vibey.searxng.owner"

    """The label naming the uid whose container it is: vibey removes only a container carrying its own."""

    IMAGE_LABEL: Final = "vibey.searxng.image"

    CONTAINER_PORT: Final = 8080

    """Where SearXNG listens inside its container (the image's default)."""

    SETTINGS_IN_CONTAINER: Final = "/etc/searxng/settings.yml"

    WRITABLE: Final = ("/etc/searxng", "/var/cache/searxng", "/tmp")  # nosec B108 - in the container

    """What the container may write, each a tmpfs: its root is read-only. `/etc/searxng` is where
the image's entrypoint keeps files it makes; the settings file is mounted over it, read-only."""

    PIDS_LIMIT: Final = 256

    MEMORY_LIMIT: Final = "512m"

    _UNSAFE_PATH: Final = re.compile(r"[\x00-\x1f\x7f:,]")

    """Characters the `--volume` syntax would misread (`:` and `,` separate its fields)."""

    @staticmethod
    def _name(path: str) -> str:
        """The last part of a POSIX path (pure string work: the domain imports no `pathlib`)."""
        # Module-level function: a one-line string helper both the plan's checks and its argv use.
        return path.rstrip("/").rpartition("/")[2]
