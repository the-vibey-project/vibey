# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge surface is Forgejo, not Gitea (sub-doctrine 8.b).

Read from the committed goldens, which deploy/helm/golden/render.sh keeps equal to
what the chart renders, so this needs no helm.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
GOLDEN = REPO / "deploy" / "helm" / "golden"
VALUES = REPO / "deploy" / "helm" / "vibey" / "values.yaml"
SURFACES = REPO / "deploy" / "helm" / "vibey" / "templates" / "surfaces.yaml"
CI = REPO / ".github" / "workflows" / "ci.yml"
FORGEJO = "vibey-vibey-forgejo"
PINNED = re.compile(r"^data\.forgejo\.org/forgejo/forgejo:[0-9][^@]*@sha256:[0-9a-f]{64}$")


def _docs(profile: str) -> list[dict[str, Any]]:
    text = (GOLDEN / f"{profile}.yaml").read_text(encoding="utf-8")
    return [doc for doc in yaml.safe_load_all(text) if doc]


def _one(docs: list[dict[str, Any]], kind: str, name: str) -> dict[str, Any]:
    found = [d for d in docs if d["kind"] == kind and d["metadata"]["name"] == name]
    assert len(found) == 1, f"expected exactly one {kind}/{name}, found {len(found)}"
    return found[0]


def test_values_name_the_forge_forgejo() -> None:
    surfaces = yaml.safe_load(VALUES.read_text(encoding="utf-8"))["surfaces"]
    assert "gitea" not in surfaces
    assert surfaces["forgejo"]["image"]["repository"] == "data.forgejo.org/forgejo/forgejo"


def test_the_forge_deployment_runs_a_pinned_forgejo_image() -> None:
    for profile in ("default", "ollama"):
        deployment = _one(_docs(profile), "Deployment", FORGEJO)
        container = deployment["spec"]["template"]["spec"]["containers"][0]
        assert PINNED.match(container["image"]), container["image"]
        config = [e["name"] for e in container["env"] if "__" in e["name"]]
        assert config and all(name.startswith("FORGEJO__") for name in config)


def test_the_forge_service_reaches_the_rootful_sshd() -> None:
    service = _one(_docs("default"), "Service", FORGEJO)
    ssh = [p for p in service["spec"]["ports"] if p["name"] == "ssh"]
    assert ssh == [{"name": "ssh", "port": 22, "targetPort": 22, "protocol": "TCP"}]


def test_the_forge_surface_watches_the_forgejo_deployment() -> None:
    surface = _one(_docs("default"), "VibeySurface", "vibey-vibey-forge")
    assert surface["spec"] == {"surface": "forge", "components": [{"deployment": FORGEJO}]}


def test_no_default_render_mentions_gitea() -> None:
    for profile in ("default", "ollama"):
        assert "gitea" not in (GOLDEN / f"{profile}.yaml").read_text(encoding="utf-8").lower()


def test_the_chart_refuses_to_delete_an_unkept_gitea_volume() -> None:
    template = SURFACES.read_text(encoding="utf-8")
    assert 'lookup "v1" "PersistentVolumeClaim" .Release.Namespace $giteaVolume' in template
    assert '"helm.sh/resource-policy"' in template
    assert "this upgrade would delete the old Gitea volume" in template


def test_the_old_surfaces_key_is_rejected() -> None:
    template = SURFACES.read_text(encoding="utf-8")
    assert 'hasKey .Values.surfaces "gitea"' in template
    assert "surfaces.gitea was renamed to surfaces.forgejo" in template


def test_cluster_smoke_waits_for_forgejo_and_proves_it() -> None:
    workflow = CI.read_text(encoding="utf-8")
    assert "vibey-vibey-gitea" not in workflow
    assert "Contract - the forge surface is Forgejo, configured by FORGEJO__ variables" in workflow
    assert "Contract - an upgrade never silently deletes the old Gitea volume" in workflow


def test_the_volume_guard_release_leaves_the_crd_to_the_installed_one() -> None:
    """A server-side dry run of a second release is refused if it renders the owned CRD."""
    steps = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]["cluster-smoke"]["steps"]
    (guard,) = [s for s in steps if "old Gitea volume" in s.get("name", "")]
    script = guard["run"].replace("\\\n", " ")
    renders = [line for line in script.splitlines() if "helm template guard " in line]
    assert len(renders) == 2
    assert all("--set operator.installCRD=false" in line for line in renders)
