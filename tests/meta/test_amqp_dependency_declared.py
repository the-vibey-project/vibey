# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests related to the AMQP client dependency.

These tests follow the TDD plan from the issue description.
"""

import configparser
import pathlib
import tomllib

ROOT_PYPROJECT = pathlib.Path("pyproject.toml")
IMPORTLINTER = pathlib.Path(".importlinter")


def _load_toml(path: pathlib.Path) -> dict:
    return tomllib.loads(path.read_text())


def test_root_distribution_requires_aio_pika():
    data = _load_toml(ROOT_PYPROJECT)
    deps = data["project"]["dependencies"]
    assert any("aio-pika" in dep for dep in deps), "aio-pika not in root dependencies"


def test_bootstrap_amqp_is_a_base_dependency_beneath_the_aggregate_extra():
    """vibey-bootstrap is a context of the one package now (ADR-0115): its AMQP client is the
    package's own base dependency, so the aggregate `bootstrap-all` extra resolves it too
    without repeating it, and a plain install carries it."""
    data = _load_toml(ROOT_PYPROJECT)
    deps = data["project"]["dependencies"]
    assert any("aio-pika" in dep for dep in deps), "aio-pika not in the package's dependencies"
    extras = data["project"]["optional-dependencies"]
    assert "bootstrap-all" in extras, "missing 'bootstrap-all' extra"
    assert not any("aio-pika" in dep for dep in extras["bootstrap-all"]), (
        "aio-pika is a base dependency; repeating it in the extra lets the two floors drift"
    )


def test_domain_forbids_the_amqp_client():
    conf = configparser.ConfigParser()
    conf.read(IMPORTLINTER)
    forb = set(conf["importlinter:contract:domain-independence"]["forbidden_modules"].splitlines())
    for mod in ("aio_pika", "aiormq", "pamqp"):
        assert mod in forb, f"{mod} not forbidden in domain contract"
