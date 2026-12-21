# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class Tls:
    """The hub's own TLS certificate, and the fingerprint a paired device pins (ADR-0068).

    No public authority can vouch for a laptop on a home network, so the hub makes its own
    certificate on first run: a P-256 key and a self-signed certificate naming the names this
    computer answers to. A device does not trust it because of who signed it; it trusts it
    because the pairing QR code, which the person holding the device scanned off the host's
    own screen, carries its SHA-256 fingerprint (`fingerprint`). Any other certificate on the
    same address -- a rebinding page's, a neighbour's -- is refused by the device.

    Both files are written owner-only (0600) into the hub's 0700 state directory, created
    exclusively and never through a symlink, beside the host token. ADR-0068 names OpenBao
    (`SecretsPort`) as where the key should live; until a store is wired into `vibey serve`,
    the file has the host token's protection and no less.

    vibey's own clients of the hub -- `vibey hub pair | devices | revoke` and the MCP/ACP gateway --
    trust it the same way: `client_context` is a TLS context whose only authority is this one
    certificate (never the system's store), with the name checked, read without following a link
    and only while it is this account's alone (SP-ACP Task 11b; it replaces passing the file's path
    as httpx's `verify`, which httpx deprecates).
    """

    CERT_FILE: Final = "hub-cert.pem"

    KEY_FILE: Final = "hub-key.pem"

    VALID_DAYS: Final = 825

    """How long the certificate is valid: the longest a client platform accepts for a leaf."""
