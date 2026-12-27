# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every forge verb, on every adapter, against that adapter's fake transport (#1028).

The verbs are read from `ForgeAdapterInterface` and the adapters from `ForgeSelector`, so a
new verb or a new forge is held to the contract the day it is declared, with nothing to add
here unless a verb takes a new kind of argument (see `ForgeContract.argument`).

The contract is the one the interface states: each adapter implements each verb, or refuses it
with a sentence; every verb answers `(value, problem)`; and a forge that could not be asked, or
answered nonsense, is a problem beside an empty value, never an exception.
"""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable
from typing import Any

import pytest

from tests.fakes.gh_transport import ScriptedGhTransport
from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)


class UnaskableTransport(RoutedTransport):
    """An HTTP forge that answers no request."""

    def survey(self, args: Any, *, cwd: Any = None, stdin: str | None = None) -> tuple[Any, str]:
        del cwd, stdin
        self.calls.append(tuple(args))
        return [], "the forge could not be asked"


class AnsweringTransport(RoutedTransport):
    """An HTTP forge that gives every request the same answer."""

    def __init__(self, answer: Callable[[], Any]) -> None:
        super().__init__()
        self.answer = answer

    def survey(self, args: Any, *, cwd: Any = None, stdin: str | None = None) -> tuple[Any, str]:
        del cwd, stdin
        self.calls.append(tuple(args))
        return self.answer(), ""


class ForgeContract:
    """The adapters, the verbs, and a plausible call of each."""

    ADAPTERS: dict[ForgeKind, type] = {
        ForgeKind.GITHUB: GitHubForge,
        ForgeKind.GITLAB: GitLabForge,
        ForgeKind.FORGEJO: ForgejoForge,
        ForgeKind.BITBUCKET: BitbucketForge,
    }

    # `for_repository` rebinds the adapter and asks the forge nothing.
    NOT_A_QUESTION = frozenset({"for_repository"})

    # An adapter may answer these from its own binding, without asking the forge.
    ANSWERED_LOCALLY = frozenset({"repository_name", "fork_clone_url"})

    VERBS = tuple(
        sorted(
            name
            for name, member in vars(ForgeAdapterInterface).items()
            if inspect.isfunction(member) and not name.startswith("_")
        )
    )

    DOCUMENT = {
        "name": "protect",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/main"], "exclude": []}},
        "rules": [{"type": "deletion"}],
    }

    # A parameter whose value matters beyond its type.
    BY_NAME: dict[str, Any] = {
        "forge_class": "issue",
        "method": "squash",
        "cursor": "",
        "repository": "o/r",
        "comment": {"id": "1", "url": "https://forge.invalid/o/r/issues/1#issuecomment-1"},
        "document": DOCUMENT,
        "add": ("added",),
        "remove": ("removed",),
    }

    BY_ANNOTATION: dict[str, Any] = {
        "int": 1,
        "str": "x",
        "bool": False,
        "str | None": None,
        "Sequence[str]": ("x",),
    }

    @classmethod
    def argument(cls, parameter: inspect.Parameter) -> Any:
        if parameter.name in cls.BY_NAME:
            return cls.BY_NAME[parameter.name]
        annotation = str(parameter.annotation)
        assert annotation in cls.BY_ANNOTATION, (
            f"give ForgeContract a value for the new argument {parameter.name}: {annotation}"
        )
        return cls.BY_ANNOTATION[annotation]

    @classmethod
    def call(cls, adapter: ForgeAdapterInterface, verb: str) -> Any:
        positional: list[Any] = []
        keywords: dict[str, Any] = {}
        parameters = inspect.signature(getattr(ForgeAdapterInterface, verb)).parameters
        for parameter in list(parameters.values())[1:]:
            if parameter.default is not inspect.Parameter.empty:
                continue
            if parameter.kind is inspect.Parameter.KEYWORD_ONLY:
                keywords[parameter.name] = cls.argument(parameter)
            else:
                positional.append(cls.argument(parameter))
        return getattr(adapter, verb)(*positional, **keywords)

    @staticmethod
    def build(kind: ForgeKind, answer: Callable[[], Any] | None) -> ForgeAdapterInterface:
        """The adapter of `kind` over a fake forge. `answer` is what every request returns;
        `None` is a forge that cannot be asked."""
        if kind is ForgeKind.GITHUB:
            code, out, err = (1, "", "boom") if answer is None else (0, json.dumps(answer()), "")
            transport = ScriptedGhTransport(respond=lambda _args: (code, out, err))
            return GitHubForge(root=".", repository="o/r", transport=transport)
        http = UnaskableTransport() if answer is None else AnsweringTransport(answer)
        adapter = ForgeContract.ADAPTERS[kind](root=".", repository="o/r", transport=http)
        return adapter  # type: ignore[no-any-return]


@pytest.fixture(autouse=True)
def _no_ambient_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GH_REPO", raising=False)


def test_the_contract_covers_every_forge_the_selector_can_build() -> None:
    assert set(ForgeContract.ADAPTERS) == ForgeSelector().kinds
    assert set(ForgeContract.ADAPTERS) == set(ForgeKind)


@pytest.mark.parametrize("verb", ForgeContract.VERBS)
@pytest.mark.parametrize("kind", ForgeContract.ADAPTERS)
def test_the_adapter_writes_the_verb_itself(kind: ForgeKind, verb: str) -> None:
    """An adapter subclasses the Protocol, so a verb it forgot would be inherited as a
    stub that answers `None`."""
    adapter = ForgeContract.ADAPTERS[kind]
    owner = next(klass for klass in adapter.__mro__ if verb in vars(klass))

    assert owner is not ForgeAdapterInterface and not getattr(owner, "_is_protocol", False), (
        f"{adapter.__name__} does not implement {verb}"
    )


@pytest.mark.parametrize("verb", ForgeContract.VERBS)
@pytest.mark.parametrize("kind", ForgeContract.ADAPTERS)
def test_the_adapter_takes_the_arguments_the_interface_declares(kind: ForgeKind, verb: str) -> None:
    declared = inspect.signature(getattr(ForgeAdapterInterface, verb)).parameters
    written = inspect.signature(getattr(ForgeContract.ADAPTERS[kind], verb)).parameters

    assert [(p.name, p.kind) for p in written.values()] == [
        (p.name, p.kind) for p in declared.values()
    ]


@pytest.mark.parametrize(
    "verb", [v for v in ForgeContract.VERBS if v not in ForgeContract.NOT_A_QUESTION]
)
@pytest.mark.parametrize("kind", ForgeContract.ADAPTERS)
def test_a_forge_that_cannot_be_asked_is_a_problem_and_no_value(kind: ForgeKind, verb: str) -> None:
    value, problem = ForgeContract.call(ForgeContract.build(kind, None), verb)

    if verb in ForgeContract.ANSWERED_LOCALLY and not problem:
        assert value
        return
    assert isinstance(problem, str) and problem
    assert not value, f"{verb} answered {value!r} beside the problem {problem!r}"


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(lambda: {}, id="empty-object"),
        pytest.param(lambda: [], id="empty-list"),
        pytest.param(lambda: ["nonsense"], id="list-of-strings"),
        pytest.param(lambda: {"message": "Not Found"}, id="error-envelope"),
    ],
)
@pytest.mark.parametrize(
    "verb", [v for v in ForgeContract.VERBS if v not in ForgeContract.NOT_A_QUESTION]
)
@pytest.mark.parametrize("kind", ForgeContract.ADAPTERS)
def test_an_unexpected_answer_is_still_an_answer(
    kind: ForgeKind, verb: str, answer: Callable[[], Any]
) -> None:
    result = ForgeContract.call(ForgeContract.build(kind, answer), verb)

    assert isinstance(result, tuple) and len(result) == 2
    assert isinstance(result[1], str)
