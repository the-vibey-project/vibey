# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""No row gains a hook that a FOSS user needs an account for (#1514; Bill of Rights IV).

`foss_hooks.toml` classifies every class under `src/vibey/infrastructure/` named `*Adapter` or
`InMemory*`. A class named otherwise escapes this census. The paid engines need accounts but are
declared by sub-doctrine 8.b and are not rows of #85, so they are not judged here.
"""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path
from typing import Any

from vibey.domain.engine.models.blob_config import BlobConfig
from vibey.domain.engine.models.cache_config import CacheConfig
from vibey.domain.engine.models.config_store_config import ConfigStoreConfig
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.docs_config import DocsConfig
from vibey.domain.engine.models.email_config import EmailConfig
from vibey.domain.engine.models.files_config import FilesConfig
from vibey.domain.engine.models.messaging_config import MessagingConfig
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.secrets_config import SecretsConfig
from vibey.domain.engine.models.siem_config import SiemConfig
from vibey.domain.engine.models.sms_config import SmsConfig
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.tracker_config import TrackerConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.services.cloud_client_selector import CloudClientSelector
from vibey.infrastructure.engine.services.direct_surface_factory import DirectSurfaceFactory

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("foss_hooks.toml")


def _rows() -> dict[str, dict[str, Any]]:
    return {row["class"]: row for row in tomllib.loads(MANIFEST.read_text("utf-8"))["row"]}


def _modules(source: Path) -> list[tuple[str, ast.Module]]:
    return [
        (
            ".".join(path.relative_to(source).with_suffix("").parts),
            ast.parse(path.read_text(encoding="utf-8")),
        )
        for path in sorted(source.rglob("*.py"))
    ]


def _problems(source: Path, rows: dict[str, dict[str, Any]]) -> list[str]:
    """Every way the tree under `source` disagrees with the manifest."""
    modules = _modules(source)
    found = {
        node.name: module
        for module, tree in modules
        if module.startswith("vibey.infrastructure.") and ".interfaces." not in module
        for node in tree.body
        if isinstance(node, ast.ClassDef)
        and (node.name.endswith("Adapter") or node.name.startswith("InMemory"))
    }
    problems = [f"{name} is not classified" for name in sorted(set(found) - set(rows))]
    problems += [f"{name} has a row but no class" for name in sorted(set(rows) - set(found))]
    problems += [
        f"{name} moved to {module}"
        for name, module in sorted(found.items())
        if name in rows and rows[name]["module"] != module
    ]
    for name, row in sorted(rows.items()):
        if row["kind"] != "declared-only":
            continue
        for module, tree in modules:
            imports = any(
                isinstance(node, ast.ImportFrom) and node.module == row["module"]
                for node in ast.walk(tree)
            )
            if imports and module not in row["imported_by"]:
                problems.append(f"{module} reaches the declared-only {name}")
    return problems


def _kinds(names: set[str]) -> set[str]:
    return {_rows()[name]["kind"] for name in names}


def test_every_adapter_is_classified_and_no_default_path_reaches_a_declared_only_one() -> None:
    assert _problems(ROOT / "src", _rows()) == []


def test_undeclared_surfaces_need_no_service_at_all() -> None:
    factory = DirectSurfaceFactory(None)

    assert _kinds({factory.backend_name(surface) for surface in SurfaceName}) == {"in-memory"}


def test_declaring_a_surface_selects_only_what_a_user_can_host() -> None:
    url = "http://self.hosted"
    factory = DirectSurfaceFactory(
        VibeyConfig(
            project=ProjectConfig(name="demo"),
            tracker=TrackerConfig(url=url, token="t", workspace_slug="w", project_id="p"),
            docs=DocsConfig(url=url, token_id="i", token_secret="s", book_id=3),
            secrets=SecretsConfig(url=url, token="t"),
            files=FilesConfig(url=url, user="u", password="p"),
            email=EmailConfig(smtp_host="smtp", smtp_port=587),
            sms=SmsConfig(url=url, username="u", password="p"),
            messaging=MessagingConfig(url=url, token="t"),
            config_store=ConfigStoreConfig(url=url, token="t", project_id="p"),
            cache=CacheConfig(url="redis://cache:6379"),
            blob=BlobConfig(url=url, access_key="ak", secret_key="sk"),
            siem=SiemConfig(url=url),
        )
    )

    assert _kinds({factory.backend_name(surface) for surface in SurfaceName}) == {"sovereign"}


def test_the_default_cloud_is_self_hostable_and_every_other_is_declared_only() -> None:
    rows = _rows()
    kinds = {
        target: rows[adapter.__name__]["kind"]
        for target, adapter in CloudClientSelector.ADAPTERS.items()
    }

    assert kinds.pop(DeployConfig().target) == "sovereign"
    assert set(kinds.values()) <= {"declared-only"}


def test_the_checker_reports_an_unclassified_adapter_and_a_leaked_declared_only_one(
    tmp_path: Path,
) -> None:
    infrastructure = tmp_path / "vibey" / "infrastructure"
    infrastructure.mkdir(parents=True)
    (infrastructure / "vendor.py").write_text("class VendorAdapter: ...\n", encoding="utf-8")
    (infrastructure / "newcomer.py").write_text("class NewcomerAdapter: ...\n", encoding="utf-8")
    (infrastructure / "default.py").write_text(
        "from vibey.infrastructure.vendor import VendorAdapter\n", encoding="utf-8"
    )
    rows = {
        "VendorAdapter": {
            "module": "vibey.infrastructure.vendor",
            "kind": "declared-only",
            "imported_by": [],
        }
    }

    assert _problems(tmp_path, rows) == [
        "NewcomerAdapter is not classified",
        "vibey.infrastructure.default reaches the declared-only VendorAdapter",
    ]
