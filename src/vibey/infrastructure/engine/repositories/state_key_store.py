# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
import stat
import sys
from pathlib import Path

from vibey.infrastructure.engine.models.state_key_missing import StateKeyMissing
from vibey.infrastructure.engine.models.state_sync_settings import (
    StateSyncSettings,
)
from vibey.infrastructure.engine.services.interfaces.state_key_store_interface import (
    StateKeyStoreInterface,
)
from vibey.infrastructure.engine.services.state_key import StateKey
from vibey.infrastructure.engine.services.state_key_support import StateKeySupport


class StateKeyStore(StateKeyStoreInterface):
    """Declared by `interfaces/state_key_interface.py::StateKeyStoreInterface`."""

    def __init__(
        self,
        settings: StateSyncSettings,
        *,
        keychain: bool | None = None,
        runner: StateKeySupport.Runner = StateKeySupport.run_security,
    ) -> None:
        if keychain is None:
            keychain = sys.platform == "darwin" and Path(StateKeySupport.SECURITY).exists()
        if '"' in settings.repository:
            raise ValueError("a repository name has no quotes")
        self._settings = settings
        self._keychain = keychain
        self._runner = runner

    @property
    def _account(self) -> str:
        return self._settings.repository or "default"

    def _from_keychain(self) -> str:
        if not self._keychain:
            return ""
        code, out = self._runner(
            (
                StateKeySupport.SECURITY,
                "find-generic-password",
                "-s",
                StateKeySupport.KEYCHAIN_SERVICE,
                "-a",
                self._account,
                "-w",
            ),
            None,
        )
        return out.strip() if code == 0 else ""

    def _from_file(self) -> str:
        path = Path(self._settings.key_file)
        if not path.is_file():
            return ""
        if stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise StateKeyMissing(
                f"{path} can be read by others: `chmod 600 {path}`, then sync again"
            )
        return path.read_text(encoding="utf-8").strip()

    def where(self) -> str:
        """Where the key in use was found, or "" when there is none."""
        if self._settings.key:
            return "VIBEY_STATE_KEY"
        if self._from_keychain():
            return f"the keychain ({StateKeySupport.KEYCHAIN_SERVICE}, {self._account})"
        if self._from_file():
            return self._settings.key_file
        return ""

    def text(self) -> str:
        found = self._settings.key or self._from_keychain() or self._from_file()
        if not found:
            raise StateKeyMissing(
                "no state key on this machine: `vibey state key --new` makes one; on another "
                "machine, set VIBEY_STATE_KEY to the key the first one shows"
            )
        StateKey.parse(found)
        return found

    def load(self) -> bytes:
        return StateKey.parse(self.text())

    def create(self) -> str:
        """Make a key and keep it; refuses while one exists. Where it was kept."""
        existing = self.where()
        if existing:
            raise StateKeyMissing(f"a state key already exists ({existing}); it is never replaced")
        key = StateKey.new()
        if self._keychain:
            # Through `security -i` on stdin, so the key is never on an argument vector
            # another user's `ps` could read.
            command = f'add-generic-password -s "{StateKeySupport.KEYCHAIN_SERVICE}" -a "{self._account}" -w "{key}"\n'
            code, _ = self._runner((StateKeySupport.SECURITY, "-i"), command)
            if code == 0:
                return f"the keychain ({StateKeySupport.KEYCHAIN_SERVICE}, {self._account})"
        path = Path(self._settings.key_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(key + "\n")
        return str(path)
