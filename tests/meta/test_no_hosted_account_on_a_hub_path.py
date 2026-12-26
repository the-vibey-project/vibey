# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1587: the hub and the engine need no account on a hosted platform, save as declared.

A list of names catches what it names and nothing else: a new vendor belongs in `_HOSTS` or
`_PACKAGES`. Only code is read (string literals outside docstrings, and imports), so prose that
mentions a platform is not a dependency on it.
"""

import ast
import re
import tomllib
from pathlib import Path

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.config import Config

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "vibey"
_DECLARED = tomllib.loads(
    Path(__file__).with_name("hosted_platform_exceptions.toml").read_text(encoding="utf-8")
)
_EXCEPTIONS = {entry["where"]: entry for entry in _DECLARED["exception"]}

# The files that serve the hub and the ones that reach a forge on its behalf.
_SURFACE = re.compile(r"hub|pairing|mdns|workflow|remote|session_web|web_|github|git_hub|gh_")
_HOSTS = re.compile(
    r"^gh$|api\.github\.com|https://github\.com|amazonaws\.com|azure\.com|googleapis\.com"
    r"|tailscale|ngrok|trycloudflare|sentry\.io|exp\.host|push\.apple\.com|slack\.com"
)
_PACKAGES = frozenset(
    {"azure", "boto3", "firebase_admin", "google", "sentry_sdk", "slack_sdk", "stripe", "twilio"}
)


def _surface() -> list[Path]:
    # `gh` is the forge suite itself: talking to a forge is what it is for (Forgejo by default).
    return sorted(
        path
        for path in SRC.rglob("*.py")
        if _SURFACE.search(path.name)
        and "gh" not in path.relative_to(SRC).parts
        # A library of its own: its "event hubs" are Azure's, not this hub.
        and path.relative_to(SRC).parts[:2] != ("infrastructure", "bootstrap")
        and "interfaces" not in path.parts
    )


def _imports(tree: ast.Module) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def _hosted(source: str) -> list[str]:
    """What in `source` reaches a hosted platform: literals and imports, never prose."""
    tree = ast.parse(source)
    prose = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    }
    found = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in prose
        and _HOSTS.search(node.value)
    ]
    found += [name for name in _imports(tree) if name.split(".")[0] in _PACKAGES]
    return found


def _module(path: str) -> str:
    return path.removeprefix("src/").removesuffix(".py").replace("/", ".")


def test_the_checker_notices_a_call_an_sdk_and_nothing_in_prose() -> None:
    assert _hosted('run(("gh", "auth", "status"))') == ["gh"]
    assert _hosted('URL = "https://api.github.com/user"') == ["https://api.github.com/user"]
    assert _hosted("from sentry_sdk import init") == ["sentry_sdk"]
    assert _hosted('"""See https://github.com/the-vibey-project/vibey."""') == []


def test_no_hub_path_reaches_a_hosted_platform_outside_the_declared_places() -> None:
    surface = _surface()
    assert len(surface) > 50
    undeclared = {
        name: found
        for path in surface
        if (name := path.relative_to(ROOT).as_posix()) not in _EXCEPTIONS
        and (found := _hosted(path.read_text(encoding="utf-8")))
    }
    assert undeclared == {}, "declare it, with why it is not a requirement, or remove it"


def test_every_declared_exception_still_matches_and_says_why() -> None:
    for where, entry in _EXCEPTIONS.items():
        assert entry["why"].endswith("."), where
        assert _hosted((ROOT / where).read_text(encoding="utf-8")), f"{where} no longer does"


def test_only_the_declared_modules_import_a_hosted_one() -> None:
    wanted = {_module(where): where for where in _EXCEPTIONS}
    importers: dict[str, list[str]] = {where: [] for where in _EXCEPTIONS}
    for path in sorted(SRC.rglob("*.py")):
        for name in _imports(ast.parse(path.read_text(encoding="utf-8"))) & set(wanted):
            importers[wanted[name]].append(path.relative_to(ROOT).as_posix())
    assert importers == {where: entry["importers"] for where, entry in _EXCEPTIONS.items()}


def test_the_default_engine_is_the_declared_one_and_an_account_free_engine_exists() -> None:
    engine = _DECLARED["engine"]
    assert (engine["default"],) == Config.DEFAULT_ENGINES
    assert engine["account_free"] in {member.value for member in EngineId}
