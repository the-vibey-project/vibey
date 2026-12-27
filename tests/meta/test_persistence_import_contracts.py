# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ORM and the database drivers stay out of domain, application and tui (#767).

Persistence is an infrastructure concern (ADR-0016, sub-doctrine 9.b): the application talks
to ports and the TUI talks to the application. These pin the generated `.importlinter`, so a
line cannot be dropped from the layout unnoticed; that a planted import breaks the contract is
proved in test_importlinter_contracts.py.

Module-level test functions for the reason tests/meta/test_adr_counts.py gives: pytest
collects `test_*` functions, and ADR-0016's class rule is about production code.
"""

import configparser
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PERSISTENCE = {"asyncpg", "psycopg", "sqlalchemy", "sqlmodel", "alembic"}


def _config() -> configparser.ConfigParser:
    parser = configparser.ConfigParser()
    parser.read(REPO / ".importlinter", encoding="utf-8")
    return parser


def _modules(section: str, key: str) -> set[str]:
    return set(_config()[f"importlinter:contract:{section}"][key].split())


def test_domain_forbids_the_orm_and_every_driver() -> None:
    assert _modules("domain-independence", "forbidden_modules") >= PERSISTENCE


def test_application_and_tui_forbid_the_orm_and_every_driver() -> None:
    contract = _config()["importlinter:contract:persistence-free"]

    assert contract["type"] == "forbidden"
    assert _modules("persistence-free", "source_modules") == {"vibey.application", "vibey.tui"}
    assert _modules("persistence-free", "forbidden_modules") == PERSISTENCE


def test_external_packages_are_in_the_graph() -> None:
    # Without this, forbidding an external package checks nothing.
    assert _config()["importlinter"]["include_external_packages"] == "True"


def test_only_the_named_modules_import_the_driver() -> None:
    contract = _config()["importlinter:contract:driver-confined"]

    assert contract["type"] == "forbidden"
    assert _modules("driver-confined", "source_modules") == {"vibey"}
    assert _modules("driver-confined", "forbidden_modules") == {"asyncpg"}
    assert (
        "vibey.infrastructure.engine.repositories.postgres_job_ready_notifier"
        in contract["ignore_imports"]
    )
