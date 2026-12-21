# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The moderation inspector and the sovereign placeholder provider."""

import pytest

from vibey.domain.engine.models.media_artifact import MediaArtifact
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.moderation_verdict import ModerationVerdict
from vibey.domain.engine.services.media_generation_request import MediaGenerationRequest
from vibey.infrastructure.engine.services.artifact_inspector import ArtifactInspector
from vibey.infrastructure.engine.services.placeholder_media_provider import PlaceholderMediaProvider

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def _inspect(fmt: str, content: bytes, **kwargs: int) -> tuple[ModerationVerdict, str]:
    result = ArtifactInspector(**kwargs).inspect(MediaArtifact("a", "p", fmt, content))
    return result.verdict, result.reason


@pytest.mark.parametrize(
    ("fmt", "content"),
    [
        ("png", PNG),
        ("jpeg", b"\xff\xd8\xff\xe0" + b"0" * 10),
        ("jpg", b"\xff\xd8\xff\xe0" + b"0" * 10),
        ("gif", b"GIF89a" + b"0" * 10),
        ("webp", b"RIFF\x00\x00\x00\x00WEBPVP8 "),
        ("mp3", b"ID3\x03" + b"0" * 10),
        ("wav", b"RIFF\x00\x00\x00\x00WAVEfmt "),
        ("ogg", b"OggS" + b"0" * 10),
        ("mp4", b"\x00\x00\x00\x18ftypisom"),
        ("webm", b"\x1a\x45\xdf\xa3" + b"0" * 10),
        ("PNG", PNG),
        ("svg", b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"></svg>'),
        ("svg", b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'),
        (
            "svg",
            b'<svg xmlns:x="http://www.w3.org/1999/xlink"><use x:href="#a"/><rect fill="url(#g)" style="fill:red"/><style>.a{fill:red}</style></svg>',
        ),
    ],
)
def test_a_file_that_is_what_it_says_is_allowed(fmt: str, content: bytes) -> None:
    assert _inspect(fmt, content)[0] is ModerationVerdict.ALLOWED


@pytest.mark.parametrize(
    ("fmt", "content", "reason"),
    [
        ("png", b"", "empty"),
        ("png", b"not a png", "not a png"),
        ("exe", b"MZ", "not a format"),
        ("svg", b"<html></html>", "not an svg"),
        ("svg", b"<svg><script>alert(1)</script></svg>", "active content"),
        ("svg", b'<svg onload="x()"></svg>', "event handler"),
        ("svg", b'<svg><a href="javascript:x()"/></svg>', "outside itself"),
        (
            "svg",
            b'<svg xmlns:x="http://www.w3.org/1999/xlink"><a x:href="https://e.test"/></svg>',
            "outside itself",
        ),
        ("svg", b'<svg><a href="#ok" title="javascript :x()"/></svg>', "script URL"),
        (
            "svg",
            b'<svg xmlns="http://www.w3.org/2000/svg"><SCRIPT>1</SCRIPT></svg>',
            "active content",
        ),
        ("svg", b'<svg ONLOAD="x()"/>', "event handler"),
        ("svg", b"<svg><foreignObject/></svg>", "active content"),
        ("svg", b'<!DOCTYPE svg [<!ENTITY a "b">]><svg>&a;</svg>', "doctype"),
        ("svg", b"<svg><!ENTITY x></svg>", "doctype"),
        ("svg", b"<svg>\x00</svg>", "doctype"),
        ("svg", b"<svg><unclosed></svg>", "well-formed"),
        ("svg", b"<svg><style>@import url(http://e.test/x.css);</style></svg>", "stylesheet"),
        ("svg", b'<svg><rect style="fill:url(http://e.test/x)"/></svg>', "unsafe style"),
        ("svg", b'<svg><rect style="behavior:url(#x)"/></svg>', "unsafe style"),
        ("svg", b'<svg><rect fill="url(https://e.test/x)"/></svg>', "outside itself"),
        ("svg", b'<?xml-stylesheet href="http://e.test/x.css"?><svg/>', "processing instruction"),
        ("svg", b"<svg><!-- c --></svg>", "comment"),
        ("svg", b"<svg><![CDATA[x]]></svg>", "CDATA"),
        ("svg", b"<svg><style>.a{background:u\\72l(http://e.test)}</style></svg>", "stylesheet"),
        ("svg", b"<svg><style>.a{b:url(http://e.test)}</style></svg>", "stylesheet"),
        ("svg", b'<svg><a href="#x" title="java\tscript:x()"/></svg>', "script URL"),
        ("svg", b'<svg><rect style="b:u\\72l(x)"/></svg>', "unsafe style"),
    ],
)
def test_a_file_that_is_not_is_blocked_with_a_reason(fmt: str, content: bytes, reason: str) -> None:
    verdict, why = _inspect(fmt, content)
    assert verdict is ModerationVerdict.BLOCKED and reason in why


def test_a_file_over_the_ceiling_is_blocked() -> None:
    verdict, why = _inspect("png", PNG, max_bytes=10)
    assert verdict is ModerationVerdict.BLOCKED and "limit" in why


async def test_the_placeholder_is_always_on_free_and_local() -> None:
    provider = PlaceholderMediaProvider()
    descriptor = provider.descriptor
    assert descriptor.provider_id == PlaceholderMediaProvider.PLACEHOLDER_ID
    assert not descriptor.external and descriptor.cost_per_unit == 0
    assert descriptor.modalities == frozenset({MediaModality.IMAGE})
    assert await provider.is_available()
    request = MediaGenerationRequest("home.hero", MediaModality.IMAGE, "a red door")
    assert (await provider.estimate_cost(request)).is_free


async def test_the_placeholder_draws_a_deterministic_moderated_svg() -> None:
    provider = PlaceholderMediaProvider()
    request = MediaGenerationRequest("home.hero", MediaModality.IMAGE, "<script>x</script>")
    job = await provider.generate(request, idempotency_key="k" * 64)
    assert job.state is MediaJobState.SUCCEEDED and job.operation_id == "k" * 32
    polled = await provider.poll_or_resume(job)
    assert polled.state is MediaJobState.SUCCEEDED and polled.output_format == "svg"
    first = await provider.download(polled)
    second = await provider.download(polled)
    assert first.content == second.content and first.output_format == "svg"
    assert b"home.hero" in first.content
    assert b"script" not in first.content  # the prompt never reaches the file
    assert (await provider.moderate(first)).verdict is ModerationVerdict.ALLOWED


async def test_the_placeholder_escapes_the_asset_id() -> None:
    provider = PlaceholderMediaProvider()
    job = await provider.generate(
        MediaGenerationRequest('"><b>', MediaModality.IMAGE, "p"), idempotency_key="k"
    )
    artifact = await provider.download(job)
    assert b"<b>" not in artifact.content
