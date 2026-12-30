# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A model's JSON reply, with and without the loop's done marker after it."""

from __future__ import annotations

import json

import pytest

from vibey.domain.engine.services.interfaces.model_reply_interface import ModelReplyInterface
from vibey.domain.engine.services.model_reply import ModelReply
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)

MARKERS = sorted(
    {
        descriptor.done_marker
        for descriptor in (
            ClaudeloopLocalDescriptors.CLAUDELOOP,
            ClaudeloopLocalDescriptors.CODEXLOOP,
            ClaudeloopLocalDescriptors.QWENLOOP,
            ClaudeloopLocalDescriptors.GPTOSSLOOP,
        )
    }
)
BODY = '{"items": [1, 2]}'
VERDICT = '{"complete": true, "blocked_on": null, "remaining_work": [], "summary": "s"}'


def _read(marker: str, text: str) -> dict[str, object]:
    return ModelReply(marker).object(text)


def test_it_satisfies_its_interface() -> None:
    assert isinstance(ModelReply("M"), ModelReplyInterface)


@pytest.mark.parametrize("marker", MARKERS)
@pytest.mark.parametrize(
    "template",
    [
        "{body}",
        "{body}\n\n{marker}\n{verdict}",
        "{body}\n{marker}",
        "```json\n{body}\n```\n\n{marker}\n{verdict}",
        "```json\n{body}\n\n{marker}\n{verdict}\n```",
        "Here is the plan.\n```json\n{body}\n```",
        # Seen live: commentary between the fence and the marker.
        "```json\n{body}\n```\n\n`Insight`\nthe graph fans out\n\n{marker}\n{verdict}",
    ],
)
def test_the_json_is_read(marker: str, template: str) -> None:
    text = template.format(body=BODY, marker=marker, verdict=VERDICT)

    assert _read(marker, text) == {"items": [1, 2]}


@pytest.mark.parametrize("marker", MARKERS)
def test_the_marker_inside_a_string_does_not_truncate_it(marker: str) -> None:
    body = json.dumps({"text": f"print {marker} when done ``` and stop\n{marker}\n"})

    for text in (body, f"{body}\n\n{marker}\n{VERDICT}", f"```json\n{body}\n```\n{marker}"):
        assert _read(marker, text) == json.loads(body)


@pytest.mark.parametrize(
    "text",
    [
        f"{BODY}\nand one more thing",
        f"{BODY}\nnote\n\nM_DONE\n{VERDICT}",
        f"{BODY}\n{VERDICT}",
        f"{BODY}\nM_DONE_NOT\n{VERDICT}",
        f"{BODY}\nOTHER_DONE\n{VERDICT}",
        f"```json\n{BODY} extra\n```",
        "not json",
        f"M_DONE\n{VERDICT}",
    ],
)
def test_anything_else_after_the_json_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="did not return valid JSON"):
        _read("M_DONE", text)


def test_an_unclosed_fence_and_a_non_object_are_named() -> None:
    with pytest.raises(ValueError, match="fence is not closed"):
        _read("M_DONE", f"```json\n{BODY}")
    with pytest.raises(ValueError, match="must be an object"):
        _read("M_DONE", "[1]\nM_DONE")


def test_a_fence_whose_json_is_broken_says_what_broke() -> None:
    with pytest.raises(ValueError, match="did not return valid JSON"):
        _read("M_DONE", "```json\n{oops}\n```")


def test_a_reply_cut_off_inside_its_fence_is_called_unclosed() -> None:
    with pytest.raises(ValueError, match="fence is not closed"):
        _read("M_DONE", '```json\n{"items": [')
