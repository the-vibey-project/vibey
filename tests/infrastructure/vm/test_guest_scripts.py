# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import shutil
import subprocess

import pytest

from vibey.infrastructure.engine.services.guest_scripts import GuestScripts


def test_provision_names_the_gate_and_rejects_everything_else() -> None:
    script = GuestScripts.provision("host.lima.internal", 4321)
    assert "getent ahostsv4 host.lima.internal" in script
    assert "tcp dport 4321 accept" in script
    assert 'oifname "lo" accept' in script
    assert "meta skuid $uid reject" in script
    # DNS is refused before loopback is allowed, so a stub resolver is no way out.
    assert script.index("dport { 53, 853 } reject") < script.index('oifname "lo" accept')
    assert "systemctl disable --now systemd-resolved" in script
    assert ": > /etc/resolv.conf" in script
    assert "gpasswd -d" in script and "/etc/sudoers.d/" in script
    assert "@HOST@" not in script and "@PORT@" not in script


@pytest.mark.skipif(shutil.which("sh") is None, reason="needs a POSIX sh to parse the script")
def test_provision_is_valid_shell() -> None:
    script = GuestScripts.provision("host.lima.internal", 4321)
    assert subprocess.run(["sh", "-n"], input=script, text=True, check=False).returncode == 0  # noqa: S603,S607


@pytest.mark.parametrize(
    ("host", "port"),
    [("", 1), ("a b", 1), ("h;rm", 1), ("host", 0), ("host", 70000), ("$(x)", 80)],
)
def test_provision_refuses_an_address_that_is_not_a_gate(host: str, port: int) -> None:
    with pytest.raises(ValueError, match="not a gate address"):
        GuestScripts.provision(host, port)


def test_probes_state_what_they_prove() -> None:
    assert "/dev/tcp/host.lima.internal/99" in GuestScripts.proxy_reachable(
        "host.lima.internal", 99
    )
    assert GuestScripts.no_direct_egress().startswith("! timeout")
    assert "/dev/tcp/1.1.1.1/443" in GuestScripts.no_direct_egress()
    assert "getent hosts example.com" in GuestScripts.no_name_resolution()
    assert GuestScripts.no_name_resolution().startswith("! timeout")
    assert GuestScripts.cannot_sudo().startswith("! sudo -n")
