# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The sovereign VISUAL_DESIGN producer: the screen inventory from the local model (8.b)."""

import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import pytest

from tests.fakes.http import ScriptedOllamaTransport
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.services.interfaces.visual_inventory_producer_interface import (
    VisualInventoryProducerInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.model_answer_rejected import ModelAnswerRejected
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.screen_surface import ScreenSurface
from vibey.domain.engine.models.surface_action import SurfaceAction
from vibey.domain.engine.services.visual_inventory import VisualInventory
from vibey.infrastructure.engine.services.gptossloop_visual_provider import (
    GptossloopVisualProvider,
)
from vibey.infrastructure.engine.services.interfaces.gptossloop_visual_provider_interface import (
    GptossloopVisualProviderInterface,
)
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient

DROP = object()


def _changed(base: dict[str, Any], changes: Mapping[str, object]) -> dict[str, Any]:
    out = dict(base)
    for key, value in changes.items():
        if value is DROP:
            del out[key]
        else:
            out[key] = value
    return out


def _entry(**changes: object) -> dict[str, Any]:
    return _changed({"asset_key": "hero", "modality": "image", "prompt": "a calm hero"}, changes)


def _surface(**changes: object) -> dict[str, Any]:
    base = {
        "screen_id": "home",
        "name": "Home",
        "action": "create",
        "responsive_states": ["mobile", "desktop"],
        "accessibility_requirements": ["keyboard navigable"],
        "media_manifest": [_entry()],
    }
    return _changed(base, changes)


VALID: dict[str, Any] = {"surfaces": [_surface()]}
EXPECTED = VisualInventory(
    (
        ScreenSurface(
            "home",
            "Home",
            SurfaceAction.CREATE,
            ("mobile", "desktop"),
            ("keyboard navigable",),
            (MediaManifestEntry("hero", MediaModality.IMAGE, "a calm hero"),),
        ),
    )
)


def _transport(*answers: object) -> ScriptedOllamaTransport:
    bodies = [a if isinstance(a, str) else json.dumps(a) for a in answers]
    return ScriptedOllamaTransport(*({"message": {"content": body}} for body in bodies))


def _provider(*answers: object, **options: Any) -> tuple[Any, ScriptedOllamaTransport]:
    transport = _transport(*answers)
    chat = OllamaChatClient(transport=transport)
    return GptossloopVisualProvider(chat=chat, **options), transport


def _events() -> list[DesignEvent]:
    return [
        DesignEvent(
            kind=EventKind.ANSWER_GIVEN,
            provenance=Provenance.TRUSTED,
            produced_at=datetime.now(UTC),
            payload={"answer": "a greeting page"},
        )
    ]


def _messages(transport: ScriptedOllamaTransport, call: int) -> list[dict[str, str]]:
    return transport.payloads[call]["messages"]  # type: ignore[return-value]


async def test_a_valid_inventory_decodes_whole_from_the_design_ledger() -> None:
    provider, transport = _provider(VALID)

    assert await provider.inventory(_events()) == EXPECTED

    system, user = (m["content"] for m in _messages(transport, 0))
    assert "screen inventory" in system
    assert '"enum": ["create", "update"]' in system
    assert user.startswith("Design ledger events: ")
    assert '"answer": "a greeting page"' in user


async def test_the_provider_meets_its_declared_seams() -> None:
    provider = GptossloopVisualProvider()

    assert isinstance(provider, VisualInventoryProducerInterface)
    assert isinstance(provider, GptossloopVisualProviderInterface)
    assert provider.max_attempts == 3


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ({}, "inventory is missing ['surfaces']"),
        ({**VALID, "extra": 1}, "inventory has unexpected keys ['extra']"),
        ({"surfaces": "home"}, "surfaces must be a list"),
        ({"surfaces": ["home"]}, "every surfaces item must be an object"),
        ({"surfaces": []}, "at least one screen surface is required"),
        ({"surfaces": [_surface(name=DROP)]}, "surfaces[0] is missing ['name']"),
        ({"surfaces": [_surface(notes="x")]}, "surfaces[0] has unexpected keys ['notes']"),
        ({"surfaces": [_surface(screen_id="Home Page")]}, "screen_id must be a lowercase id"),
        ({"surfaces": [_surface(screen_id=7)]}, "screen_id must be a non-empty string"),
        ({"surfaces": [_surface(name="   ")]}, "surfaces[0].name must be a non-empty string"),
        ({"surfaces": [_surface(action="delete")]}, "action must be one of ['create', 'update']"),
        ({"surfaces": [_surface(responsive_states="m")]}, "responsive_states must be a list"),
        (
            {"surfaces": [_surface(responsive_states=["mobile", 3])]},
            "surfaces[0].responsive_states[1] must be a non-empty string",
        ),
        ({"surfaces": [_surface(responsive_states=[])]}, "has no responsive states"),
        (
            {"surfaces": [_surface(accessibility_requirements=[])]},
            "has no accessibility requirements",
        ),
        ({"surfaces": [_surface(media_manifest=[])]}, "has no media manifest entries"),
        (
            {"surfaces": [_surface(media_manifest=["hero"])]},
            "every surfaces[0].media_manifest item must be an object",
        ),
        (
            {"surfaces": [_surface(media_manifest=[_entry(prompt=DROP)])]},
            "surfaces[0].media_manifest[0] is missing ['prompt']",
        ),
        (
            {"surfaces": [_surface(media_manifest=[_entry(modality="gif")])]},
            "modality must be one of ['image', 'audio', 'video'], got 'gif'",
        ),
        (
            {"surfaces": [_surface(media_manifest=[_entry(asset_key="Hero Image")])]},
            "asset_key must be a lowercase id",
        ),
        (
            {"surfaces": [_surface(media_manifest=[_entry(), _entry()])]},
            "surfaces[0] repeats asset_key 'hero'",
        ),
        ({"surfaces": [_surface(), _surface()]}, "duplicate screen_id 'home'"),
    ],
)
def test_an_invalid_answer_is_rejected(answer: dict[str, object], expected: str) -> None:
    provider, _ = _provider(VALID)

    with pytest.raises(ValueError, match=re.escape(expected)):
        provider.decode(answer)


async def test_a_rejected_answer_is_asked_again_with_the_reason() -> None:
    provider, transport = _provider({"surfaces": [_surface(action="delete")]}, VALID)

    assert await provider.inventory(_events()) == EXPECTED

    assert len(transport.calls) == 2
    retry = _messages(transport, 1)[1]["content"]
    assert retry.startswith(_messages(transport, 0)[1]["content"])
    assert "surfaces[0].action must be one of" in retry


async def test_attempts_are_bounded_and_the_last_reason_is_named() -> None:
    provider, transport = _provider({"surfaces": [_surface(action="delete")]}, max_attempts=2)

    with pytest.raises(ModelAnswerRejected, match=re.escape("surfaces[0].action")):
        await provider.inventory(_events())

    assert len(transport.calls) == 2


async def test_one_attempt_means_no_re_ask() -> None:
    provider, transport = _provider({"surfaces": []}, max_attempts=1)

    with pytest.raises(ModelAnswerRejected):
        await provider.inventory(_events())

    assert len(transport.calls) == 1


@pytest.mark.parametrize("attempts", [0, 11])
def test_max_attempts_outside_1_to_10_is_a_config_error(attempts: int) -> None:
    with pytest.raises(ConfigError) as raised:
        GptossloopVisualProvider(max_attempts=attempts)

    assert raised.value.path == "VIBEY_VISUAL_MAX_ATTEMPTS"
    assert raised.value.message == f"must be between 1 and 10, got {attempts}"


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        ({}, 3),
        ({"VIBEY_VISUAL_MAX_ATTEMPTS": ""}, 3),
        ({"VIBEY_VISUAL_MAX_ATTEMPTS": "5"}, 5),
    ],
)
def test_max_attempts_comes_from_the_environment(environ: dict[str, str], expected: int) -> None:
    assert GptossloopVisualProvider.from_environment(environ).max_attempts == expected


def test_a_non_numeric_max_attempts_is_a_config_error() -> None:
    with pytest.raises(ConfigError) as raised:
        GptossloopVisualProvider.from_environment({"VIBEY_VISUAL_MAX_ATTEMPTS": "many"})

    assert raised.value.message == "must be a whole number, got 'many'"
