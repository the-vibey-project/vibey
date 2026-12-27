# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Raw SQL in `src/vibey` only ever shrinks (#771).

The stores speak SQLAlchemy. What is left as SQL text, and what reaches the driver connection
under it, is counted per file in `raw_sql_budget.json`. A new site fails the build, and so does
a removed one until its count is lowered, so the budget is always what the tree holds. The
driver import itself is held by the `driver-confined` contract in `.importlinter`.
"""

from __future__ import annotations

import ast
import json
import re
from collections import Counter
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SOURCE = _REPO / "src" / "vibey"
_BUDGET = Path(__file__).with_name("raw_sql_budget.json")


class RawSqlCensus:
    """Counts SQL strings, `text()`, `DDL()`, `exec_driver_sql` and `get_raw_connection`."""

    STATEMENT = re.compile(
        r"^\s*(SELECT|INSERT\s+INTO|UPDATE|DELETE\s+FROM|WITH|CREATE|ALTER|DROP|NOTIFY|LISTEN"
        r"|LOCK|SHOW|TRUNCATE|GRANT|REVOKE|SET)\s"
    )
    CALLS = frozenset({"text", "DDL", "exec_driver_sql", "get_raw_connection"})
    FROM_SQLALCHEMY = frozenset({"text", "DDL"})

    def count(self, source: str, *, orm_model: bool = False) -> dict[str, int]:
        """An ORM model's `text()` is a column's server default, not a statement."""
        tree = ast.parse(source)
        imported = {
            alias.asname or alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("sqlalchemy")
            for alias in node.names
        }
        skipped = {
            id(node.value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        }
        skipped |= {
            id(part)
            for node in ast.walk(tree)
            if isinstance(node, ast.JoinedStr)
            for part in node.values[1:]
        }
        found: Counter[str] = Counter()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if id(node) not in skipped and self.STATEMENT.match(node.value):
                    found["sql"] += 1
            elif isinstance(node, ast.Call):
                called = ast.unparse(node.func).rsplit(".", 1)[-1]
                if called not in self.CALLS:
                    continue
                if called in self.FROM_SQLALCHEMY and called not in imported:
                    continue
                if called == "text" and orm_model:
                    continue
                found[called] += 1
        return dict(sorted(found.items()))

    def tree(self, root: Path) -> dict[str, dict[str, int]]:
        counted = {
            path.relative_to(root).as_posix(): self.count(
                path.read_text(encoding="utf-8"), orm_model=path.name.endswith("_orm.py")
            )
            for path in root.rglob("*.py")
        }
        return {name: counted[name] for name in sorted(counted) if counted[name]}


def test_the_census_sees_each_kind_of_site() -> None:
    source = (
        '"""SELECT in a docstring is prose."""\n'
        "from sqlalchemy import DDL, text\n"
        "a = 'SELECT 1'\n"
        "b = f'LOCK TABLE {name} SET {other}'\n"
        "c = text(value)\n"
        "d = DDL(value)\n"
        "conn.exec_driver_sql(value)\n"
        "conn.get_raw_connection()\n"
        "e = 'Set the value'\n"
    )

    assert RawSqlCensus().count(source) == {
        "DDL": 1,
        "exec_driver_sql": 1,
        "get_raw_connection": 1,
        "sql": 2,
        "text": 1,
    }


def test_a_server_default_and_another_text_function_are_not_statements() -> None:
    model = "from sqlalchemy import text\nstamp = text('now()')\n"
    other = "from textual import text\nlabel = text('hello')\n"

    assert RawSqlCensus().count(model, orm_model=True) == {}
    assert RawSqlCensus().count(other) == {}


def test_raw_sql_sites_equal_the_budget() -> None:
    now = RawSqlCensus().tree(_SOURCE)
    budget = json.loads(_BUDGET.read_text(encoding="utf-8"))
    changed = [
        f"{name}: budget {budget.get(name)}, now {now.get(name)}"
        for name in sorted(set(now) | set(budget))
        if now.get(name) != budget.get(name)
    ]

    assert changed == [], (
        "write SQLAlchemy statements instead; lower the budget for a removal, never raise it\n"
        + "\n".join(changed)
    )


if __name__ == "__main__":
    print(json.dumps(RawSqlCensus().tree(_SOURCE), indent=2))
