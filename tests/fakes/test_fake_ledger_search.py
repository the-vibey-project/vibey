# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What only the in-memory `LedgerSearch` has to show; its behaviour is
`tests/contracts/test_ledger_search_contract.py`.
"""

from tests.fakes.ledger_publication import InMemoryLedgerSearch
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.services.interfaces.ledger_search_interface import (
    LedgerSearchInterface,
)


def test_fake_the_repository_is_the_application_port() -> None:
    search = InMemoryLedgerSearch(InMemoryLedgerRepository(None))
    assert isinstance(search, LedgerSearchInterface)


def test_fake_jsonb_text_orders_keys_like_postgres() -> None:
    render = InMemoryLedgerSearch.jsonb_text

    assert render({"bb": 1, "a": [True, None]}) == '{"a": [true, null], "bb": 1}'
    # A numeric has no negative zero.
    assert render(-0.0) == "0.0"
    # By length in bytes, then by the bytes: two-byte "é" sorts after "z".
    assert render({"é": 1, "z": 2, "aa": False}) == '{"z": 2, "aa": false, "é": 1}'
    assert render(['q"uo\\te\n', 1.5, 1e-07, 1e20]) == (
        '["q\\"uo\\\\te\\n", 1.5, 0.0000001, 100000000000000000000]'
    )
