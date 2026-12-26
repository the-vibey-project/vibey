# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The worker's surface environment lives in one helper (ADR-0047 §14, issue #1016).

`vibey.surfaceEnv` renders the surface variables of every enabled surface, or of one, so a
lane Deployment can later carry only its own surface's credentials. Moving the block changed
no rendered byte: the `chart` CI job keeps every golden equal to what the chart renders
(deploy/helm/golden/render.sh), so this reads the sources and needs no helm binary.
"""

import re
from pathlib import Path

import pytest

TEMPLATES = Path(__file__).resolve().parents[2] / "deploy" / "helm" / "vibey" / "templates"
HELPERS = (TEMPLATES / "_helpers.tpl").read_text()
WORKER = (TEMPLATES / "worker.yaml").read_text()

# The twelve surface names the helper guards, each beside the chart value it switches.
SURFACES = {
    "tracker": "plane",
    "docs": "bookstack",
    "secrets": "openbao",
    "files": "nextcloud",
    "email": "postfix",
    "sms": "kannel",
    "messaging": "synapse",
    "configuration": "infisical",
    "cache": "redis",
    "bus": "rabbitmq",
    "blob": "garage",
    "siem": "wazuh",
}


def _helper() -> str:
    start = HELPERS.index('{{- define "vibey.surfaceEnv" -}}')
    return HELPERS[start:]


@pytest.mark.parametrize(("name", "value"), SURFACES.items())
def test_the_helper_guards_each_surface_name(name: str, value: str) -> None:
    guard = (
        f'{{{{- if and (or (eq $only "") (eq $only "{name}")) '
        f"$root.Values.surfaces.{value}.enabled }}}}"
    )
    assert guard in _helper()


def test_the_helper_guards_all_twelve_surface_names() -> None:
    guards = re.findall(
        r'\(eq \$only "(\w+)"\)\) \$root\.Values\.surfaces\.\w+\.enabled', _helper()
    )
    assert sorted(guards) == sorted(SURFACES)


def test_the_worker_includes_the_helper_for_all_surfaces() -> None:
    assert '{{- include "vibey.surfaceEnv" (dict "root" . "only" "") }}' in WORKER
    # The block moved: the worker no longer renders any surface variable itself.
    assert "VIBEY_TRACKER_URL" not in WORKER
    assert ".Values.surfaces.plane" not in WORKER


def test_an_unknown_surface_fails_the_render() -> None:
    helper = _helper()
    assert '{{- fail (printf "vibey.surfaceEnv: unknown surface %q" $only) -}}' in helper
    allowed = re.search(r'has \$only \(list "" ([^)]*)\)', helper)
    assert allowed is not None
    assert sorted(re.findall(r'"(\w+)"', allowed.group(1))) == sorted(SURFACES)


def test_the_queue_reaper_is_the_workers_own_not_a_surfaces() -> None:
    helper = _helper()
    reaper = helper.index("VIBEY_QUEUE_REAP_ENABLED")
    # Only the all-surfaces render, or one that asks for them (the worker's, when the surfaces
    # run in lanes; #1017): a lane's own narrowed render never carries them.
    opened = helper.rindex('{{- if or (eq $only "") .reaper }}', 0, reaper)
    assert helper.index("{{- end }}", reaper) > reaper > opened
