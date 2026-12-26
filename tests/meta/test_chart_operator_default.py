# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The chart runs the kopf operator by default, scoped to the release namespace.

ADR-0043 makes every VibeySurface's health kopf-reconciled and on by default, so a default
install must carry the operator. The goldens are what `helm template` renders
(deploy/helm/golden/render.sh keeps them honest in CI), so they are read here rather than
rendered: this needs no helm.
"""

from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
GOLDEN = REPO / "deploy" / "helm" / "golden"
CI = REPO / ".github" / "workflows" / "ci.yml"
OPERATOR = "vibey-vibey-operator"


def _docs(profile: str) -> list[dict[str, Any]]:
    text = (GOLDEN / f"{profile}.yaml").read_text(encoding="utf-8")
    return [doc for doc in yaml.safe_load_all(text) if doc]


def _one(docs: list[dict[str, Any]], kind: str, name: str) -> dict[str, Any]:
    found = [d for d in docs if d["kind"] == kind and d["metadata"]["name"] == name]
    assert len(found) == 1, f"expected exactly one {kind}/{name}, found {len(found)}"
    return found[0]


def test_every_full_render_carries_the_operator_deployment() -> None:
    for profile in ("default", "ollama", "surfaces-off"):
        docs = _docs(profile)
        assert _one(docs, "Deployment", OPERATOR)
        assert _one(docs, "CustomResourceDefinition", "vibeyprojects.vibey.dev")


def test_the_default_operator_watches_only_the_release_namespace() -> None:
    deployment = _one(_docs("default"), "Deployment", OPERATOR)
    args = deployment["spec"]["template"]["spec"]["containers"][0]["args"]
    assert args == ["operator", "--namespace", "vibey"]


def test_the_cluster_role_is_read_only_discovery() -> None:
    role = _one(_docs("default"), "ClusterRole", OPERATOR)
    groups = sorted(group for rule in role["rules"] for group in rule["apiGroups"])
    assert groups == ["", "apiextensions.k8s.io"]
    verbs = {verb for rule in role["rules"] for verb in rule["verbs"]}
    assert verbs == {"list", "watch"}


def test_the_namespaced_role_grants_the_surfaces_and_deployments() -> None:
    role = _one(_docs("default"), "Role", OPERATOR)
    assert role["metadata"]["namespace"] == "vibey"
    resources = {res for rule in role["rules"] for res in rule["resources"]}
    assert {"vibeysurfaces", "vibeysurfaces/status", "deployments", "events"} <= resources
    assert all("delete" not in rule["verbs"] for rule in role["rules"])


def test_no_default_render_grants_or_mentions_delete() -> None:
    assert "delete" not in (GOLDEN / "default.yaml").read_text(encoding="utf-8")


def test_cluster_smoke_proves_the_operator_reconciles_surfaces() -> None:
    workflow = CI.read_text(encoding="utf-8")
    assert "Contract - the operator marks every VibeySurface Ready" in workflow
    assert "Contract - a scaled-down surface is reported Degraded, then recovers" in workflow
