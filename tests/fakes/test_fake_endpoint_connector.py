# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from tests.fakes.endpoint_connector import ScriptedEndpointConnector
from vibey.infrastructure.gh.services.interfaces.endpoint_connector_interface import (
    EndpointConnectorInterface,
)


def test_the_endpoint_connector_fake_answers_in_order_and_repeats_the_last() -> None:
    connector = ScriptedEndpointConnector({"tcp://a:1": [0.1, None]})

    answers = [connector.attempt("tcp://a:1", timeout_s=1.0) for _ in range(3)]

    assert isinstance(connector, EndpointConnectorInterface)
    assert answers == [0.1, None, None]
    assert connector.attempt("tcp://b:2", timeout_s=2.0) is None
    assert connector.calls == [("tcp://a:1", 1.0)] * 3 + [("tcp://b:2", 2.0)]
