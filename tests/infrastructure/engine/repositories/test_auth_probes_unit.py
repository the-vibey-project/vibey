# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The password-less connection probes over a scripted connector, with no server (#443)."""

from typing import Any

import asyncpg
import pytest

from tests.fakes.scripted_asyncpg import ScriptedPostgres
from vibey.infrastructure.engine.models.auth_verdict import AuthVerdict
from vibey.infrastructure.engine.models.local_auth import LocalAuth
from vibey.infrastructure.engine.models.reach_verdict import ReachVerdict
from vibey.infrastructure.engine.repositories.local_auth_probe import LocalAuthProbe
from vibey.infrastructure.engine.repositories.passwordless_reach_probe import (
    PasswordlessReachProbe,
)
from vibey.infrastructure.engine.services.database_security_checks import DatabaseSecurityChecks

REFUSED = asyncpg.InvalidPasswordError("no")


class _Door:
    """`asyncpg.connect` answering each attempt in turn; the last answer repeats."""

    def __init__(self, *answers: BaseException | None) -> None:
        self._answers = list(answers)
        self.attempts: list[dict[str, Any]] = []

    async def __call__(self, **kwargs: Any) -> ScriptedPostgres:
        self.attempts.append(kwargs)
        answer = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if answer is not None:
            raise answer
        return ScriptedPostgres()


def _app(
    *,
    rules: list[dict[str, Any]] | BaseException | None = None,
    encryption: str = LocalAuth.REQUIRED_METHOD,
    member: bool = False,
    roles: tuple[str, ...] = ("postgres",),
) -> ScriptedPostgres:
    return ScriptedPostgres(
        {
            LocalAuth._PRIVILEGED_ROLES: [{"rolname": role} for role in roles],
            "SELECT current_database()": "vibey",
            LocalAuth._HBA: rules,
            LocalAuth._ENCRYPTION: encryption,
            LocalAuth._MEMBER_OF: member,
        }
    )


def _rule(number: int, *users: str, method: str = "trust") -> dict[str, Any]:
    return {
        "line_number": number,
        "type": "local",
        "database": ["all"],
        "user_name": list(users),
        "auth_method": method,
    }


def _probe(door: _Door) -> LocalAuthProbe:
    return LocalAuthProbe(connect=door, socket_dirs=("/run/pg",))


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgresql://u@localhost:6000/db", (("localhost", 6000), ("/run/pg", 6000))),
        ("postgresql://u@%2Ftmp/db", (("/tmp", 5432), ("/run/pg", 5432))),
        ("postgresql:///db?host=db.internal", (("db.internal", 5432),)),
        ("postgresql:///db", (("/run/pg", 5432),)),
        ("postgresql://u@[2001:db8::1]:5433/db", (("2001:db8::1", 5433),)),
    ],
)
def test_the_probe_knocks_where_the_dsn_and_the_sockets_are(
    url: str, expected: tuple[tuple[str, int], ...]
) -> None:
    assert _probe(_Door(None)).endpoints(url) == expected


async def test_a_database_that_refuses_and_has_no_open_rule_passes() -> None:
    door = _Door(REFUSED)

    finding = await _probe(door).probe(_app(rules=[]), "postgresql://app@db/vibey")  # type: ignore[arg-type]

    assert finding.verdict is AuthVerdict.PASS
    assert door.attempts[0]["password"] == ""


async def test_every_open_way_in_fails() -> None:
    rules = [
        _rule(1, "all"),
        _rule(2, "postgres", method="md5"),
        _rule(3, "nobody"),
        _rule(4, "+admins"),
        _rule(5, "/^post"),
    ]

    finding = await _probe(_Door(None)).probe(
        _app(rules=rules, encryption="md5", member=True),  # type: ignore[arg-type]
        "postgresql://app@db/vibey",
    )

    assert finding.verdict is AuthVerdict.FAIL
    assert "accepted a password-less connection as postgres via db:5432" in finding.detail
    assert "without a password: line 1" in finding.detail
    assert "without scram-sha-256: line 2" in finding.detail
    assert "password_encryption is 'md5'" in finding.detail
    assert "line 3" not in finding.detail


@pytest.mark.parametrize(
    ("door", "rules", "encryption", "only"),
    [
        (None, [], LocalAuth.REQUIRED_METHOD, "accepted a password-less connection"),
        (REFUSED, [_rule(1, "all")], LocalAuth.REQUIRED_METHOD, "without a password"),
        (REFUSED, [_rule(1, "all", method="md5")], LocalAuth.REQUIRED_METHOD, "without scram"),
        (REFUSED, [], "md5", "password_encryption"),
    ],
)
async def test_any_one_weakness_fails_on_its_own(
    door: BaseException | None, rules: list[dict[str, Any]], encryption: str, only: str
) -> None:
    finding = await _probe(_Door(door)).probe(
        _app(rules=rules, encryption=encryption),  # type: ignore[arg-type]
        "postgresql://app@db/vibey",
    )

    assert finding.verdict is AuthVerdict.FAIL
    assert only in finding.detail and " and " not in finding.detail.split(" -- ")[0]


@pytest.mark.parametrize(
    "outcome",
    [asyncpg.TooManyConnectionsError("busy"), OSError("unreachable")],
)
async def test_what_cannot_be_knocked_is_unknown(outcome: BaseException) -> None:
    denied = asyncpg.InsufficientPrivilegeError("no")

    finding = await _probe(_Door(outcome)).probe(_app(rules=denied), "postgresql://app@db/vibey")  # type: ignore[arg-type]

    assert finding.verdict is AuthVerdict.UNKNOWN
    assert "no password-less attempt" in finding.detail
    assert "not readable" in finding.detail


async def test_rules_that_name_users_in_a_file_or_an_unjoined_group_are_judged() -> None:
    rules = [_rule(7, "@admins"), _rule(8, "+admins")]

    finding = await _probe(_Door(REFUSED)).probe(_app(rules=rules), "postgresql://app@db/vibey")  # type: ignore[arg-type]

    assert finding.verdict is AuthVerdict.UNKNOWN
    assert "name users in a file: line 7" in finding.detail
    assert "line 8" not in finding.detail


def test_the_reach_probe_knocks_as_the_dsn_user_and_the_os_user() -> None:
    probe = PasswordlessReachProbe(os_user="me", socket_dirs=("/run/pg",))

    assert probe.roles("postgresql://app@db/x") == ("app", "me")
    assert probe.roles("postgresql://me@db/x") == ("me",)
    assert probe.database("postgresql://app@db/x") == "x"
    assert probe.database("postgresql://app@db") == "app"
    assert probe.database("postgresql://db") == "me"
    assert probe.endpoints("postgresql:///x?host=/tmp") == (("/tmp", 5432), ("/run/pg", 5432))
    assert probe.endpoints("postgresql://db:1/x") == (("db", 1),)
    assert probe.endpoints("postgresql:///x") == (("/run/pg", 5432),)
    assert PasswordlessReachProbe()._os_user


@pytest.mark.parametrize(
    ("answer", "verdict"),
    [
        (None, ReachVerdict.FAIL),
        (REFUSED, ReachVerdict.PASS),
        (OSError("unreachable"), ReachVerdict.UNKNOWN),
    ],
)
async def test_the_reach_probe_reports_what_the_server_did(
    answer: BaseException | None, verdict: ReachVerdict
) -> None:
    probe = PasswordlessReachProbe(connect=_Door(answer), os_user="me", socket_dirs=())

    finding = await probe.probe("postgresql://app@db/vibey")

    assert finding.verdict is verdict


class _Guard:
    class _Status:
        in_force = True

        def describe(self) -> str:
            return "held"

    async def inspect(self, conn: object) -> "_Guard._Status":
        return _Guard._Status()


async def test_doctor_reports_the_guard_and_the_authentication_together() -> None:
    checks = DatabaseSecurityChecks(inspector=_Guard(), probe=_probe(_Door(REFUSED)))  # type: ignore[arg-type]

    guard, auth = await checks.run(_app(rules=[]), "postgresql://app@db/vibey")  # type: ignore[arg-type]

    assert (guard.name, guard.ok, auth.name, auth.ok) == ("ledger-guard", True, "local-auth", True)
