# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Nextcloud file storage seam.

Mirrors `vibey/infrastructure/files/nextcloud.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface


@runtime_checkable
class NextcloudFilesAdapterInterface(FilesPortInterface, Protocol):
    """The self-hosted Nextcloud WebDAV implementation of the Files port."""
