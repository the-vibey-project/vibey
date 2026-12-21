# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The shell the guest runs: the provision script that closes its network, and the probes that
prove it did.

`vm` isolation is a separate kernel, but a separate kernel with the host's default NAT is a
machine with the whole internet. What closes it is inside the guest, so it is proved there, at
run time, before the engine starts: the probes below run through `limactl shell` and an exit code
of 0 means the property holds. A probe that cannot run (the guest did not answer) is nonzero, so
every failure to prove fails closed.

The provision script runs once, as root, at first boot (Lima's `provision`, mode `system`):

- it loads an `nftables` output chain that lets the session's user (the guest account Lima
  created, the one `limactl shell` logs in as) reach loopback and the host's egress gate and
  rejects everything else, IPv6 included;
- it refuses the user's DNS and DNS-over-TLS even to loopback, where the distribution's stub
  resolver would forward the query upstream as another user (the proxy resolves names itself);
- it stops the guest's local resolver and empties `resolv.conf`, so no name is resolved in the
  guest at all (a probe proves it);
- it removes that user's `sudo` rights, so the rules cannot be taken down from inside the
  session. Lima grants the user passwordless `sudo`, which would otherwise make every rule
  above advisory.
"""

from __future__ import annotations

import re
from typing import Final

from vibey.infrastructure.engine.services.interfaces.guest_scripts_interface import (
    GuestScriptsInterface,
)


class GuestScripts(GuestScriptsInterface):
    """Declared by nothing: they are text, not a seam."""

    _HOST: Final = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$")

    DIRECT_EGRESS_TARGET: Final = "1.1.1.1"

    """A public address the probe tries to reach directly, bypassing the gate."""

    _PROVISION: Final = """#!/bin/sh
set -eu
user="${LIMA_CIDATA_USER:?the Lima user is unknown}"
uid="$(id -u "$user")"
proxy_ip="$(getent ahostsv4 @HOST@ | awk 'NR==1 {print $1}')"
if [ -z "$proxy_ip" ]; then
  echo "vibey: @HOST@ does not resolve in the guest" >&2
  exit 1
fi
nft -f - <<RULES
table inet vibey_job {
  chain out {
    type filter hook output priority 0; policy accept;
    meta skuid $uid th dport { 53, 853 } reject
    meta skuid $uid oifname "lo" accept
    meta skuid $uid ip daddr $proxy_ip tcp dport @PORT@ accept
    meta skuid $uid reject
  }
}
RULES
# No local resolver at all: the distribution's one (systemd-resolved) answers a query for any
# user, over its socket as well as its stub address, and forwards it upstream as itself.
systemctl disable --now systemd-resolved >/dev/null 2>&1 || true
rm -f /etc/resolv.conf
: > /etc/resolv.conf
for file in /etc/sudoers.d/*; do
  if [ -f "$file" ] && grep -q "$user" "$file"; then rm -f "$file"; fi
done
for group in sudo wheel admin; do gpasswd -d "$user" "$group" >/dev/null 2>&1 || true; done
"""

    @staticmethod
    def provision(proxy_host: str, proxy_port: int) -> str:
        """The first-boot script for a guest whose only way out is `proxy_host:proxy_port`."""
        if not GuestScripts._HOST.match(proxy_host) or not 0 < proxy_port < 65536:
            raise ValueError(f"{proxy_host}:{proxy_port} is not a gate address")
        return GuestScripts._PROVISION.replace("@HOST@", proxy_host).replace(
            "@PORT@", str(proxy_port)
        )

    @staticmethod
    def proxy_reachable(proxy_host: str, proxy_port: int) -> str:
        """Exit 0 when the gate answers a TCP connect: the session can do its work."""
        return f"timeout 10 bash -c 'exec 3<>/dev/tcp/{proxy_host}/{proxy_port}'"

    @staticmethod
    def no_direct_egress() -> str:
        """Exit 0 when a direct connection to a public address is refused."""
        target = f"/dev/tcp/{GuestScripts.DIRECT_EGRESS_TARGET}/443"
        return f"! timeout 10 bash -c 'exec 3<>{target}' 2>/dev/null"

    @staticmethod
    def no_name_resolution() -> str:
        """Exit 0 when the guest cannot resolve a public name: a resolver on loopback (the
        distribution's stub) would forward a query upstream as another user, which is a way out
        that carries data in the names."""
        return "! timeout 10 getent hosts example.com >/dev/null 2>&1"

    @staticmethod
    def cannot_sudo() -> str:
        """Exit 0 when the session's user cannot become root."""
        return "! sudo -n true 2>/dev/null"
