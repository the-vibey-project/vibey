# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Moderation of a generated file, the same for every provider.

Not a content classifier: it is the structural half of the check, the half that needs no
model. A file is allowed only when it is non-empty, within the size ceiling, of a format
vibey knows, and its leading bytes agree with the format it claims. An SVG is a document
that can carry script, so one that does is blocked. A provider that wants more (a hosted
safety service) adds to this; it never replaces it.
"""

import re
from xml.etree import ElementTree  # nosec B405 - doctype/entity never reach the parser

from vibey.domain.engine.media import MediaArtifact, ModerationResult, ModerationVerdict

MAX_ARTIFACT_BYTES = 256 * 1024 * 1024

_SIGNATURES: dict[str, tuple[tuple[int, bytes], ...]] = {
    "png": ((0, b"\x89PNG\r\n\x1a\n"),),
    "jpeg": ((0, b"\xff\xd8\xff"),),
    "jpg": ((0, b"\xff\xd8\xff"),),
    "gif": ((0, b"GIF87a"), (0, b"GIF89a")),
    "webp": ((8, b"WEBP"),),
    "mp3": ((0, b"ID3"), (0, b"\xff\xfb"), (0, b"\xff\xf3"), (0, b"\xff\xf2")),
    "wav": ((8, b"WAVE"),),
    "ogg": ((0, b"OggS"),),
    "mp4": ((4, b"ftyp"),),
    "webm": ((0, b"\x1a\x45\xdf\xa3"),),
}
# An SVG is a document that can run script. It is accepted only when it is well-formed XML
# whose parsed tree carries none of the things below; a denylist over the raw bytes is not
# enough, because the bytes a scanner sees and the tree a renderer builds can differ
# (case, entities, namespaces, whitespace inside a name).
_DANGEROUS_ELEMENTS = frozenset(
    {"script", "foreignobject", "iframe", "embed", "object", "audio", "video", "canvas", "handler"}
)
_PROCESSING = re.compile(rb"<\?(?!xml\s)|<!--|<!\[CDATA\[", re.IGNORECASE)
_NOISE = re.compile(r"[\s\x00-\x1f\x7f]+")
_DOCTYPE = re.compile(rb"<!\s*(doctype|entity|element|attlist)", re.IGNORECASE)
_EXTERNAL_URL = re.compile(r"url\(\s*['\"]?\s*(?!#)", re.IGNORECASE)
_BAD_STYLE = re.compile(r"@import|javascript:|expression\(|behavior:|-moz-binding", re.IGNORECASE)


def _local(name: str) -> str:
    return name.rsplit("}", 1)[-1].lower()


class ArtifactInspector:
    """Declared by ``application/interfaces/media.py::MediaProvider.moderate``'s contract."""

    def __init__(self, *, max_bytes: int = MAX_ARTIFACT_BYTES) -> None:
        self._max_bytes = max_bytes

    def inspect(self, artifact: MediaArtifact) -> ModerationResult:
        if not artifact.content:
            return self._blocked("the file is empty")
        if artifact.size > self._max_bytes:
            return self._blocked(
                f"the file is {artifact.size} bytes, over the {self._max_bytes} limit"
            )
        fmt = artifact.output_format.lower()
        if fmt == "svg":
            return self._svg(artifact.content)
        signatures = _SIGNATURES.get(fmt)
        if signatures is None:
            return self._blocked(f"{fmt!r} is not a format vibey stores")
        head = artifact.content[:32]
        if not any(head[offset : offset + len(magic)] == magic for offset, magic in signatures):
            return self._blocked(f"the bytes are not a {fmt} file")
        return ModerationResult(ModerationVerdict.ALLOWED)

    def _svg(self, content: bytes) -> ModerationResult:
        if b"\x00" in content or _DOCTYPE.search(content):
            return self._blocked("the svg carries a doctype or entity declaration")
        if _PROCESSING.search(content):
            # The parser below drops processing instructions, comments and CDATA markers
            # from the tree it hands back, a renderer may not: what is not in the tree is
            # not checked, so none of it is accepted.
            return self._blocked("the svg carries a processing instruction, comment or CDATA")
        try:
            # No DOCTYPE or ENTITY reaches the parser (rejected above), so nothing is
            # expanded and nothing is fetched.
            root = ElementTree.fromstring(content)  # noqa: S314  # nosec B314
        except (ElementTree.ParseError, ValueError):
            return self._blocked("the bytes are not a well-formed svg document")
        if _local(root.tag) != "svg":
            return self._blocked("the bytes are not an svg document")
        for element in root.iter():
            tag = _local(element.tag)
            if tag in _DANGEROUS_ELEMENTS:
                return self._blocked(f"the svg carries active content (<{tag}>)")
            if tag == "style":
                sheet = _NOISE.sub("", "".join(element.itertext()))
                if "\\" in sheet or _BAD_STYLE.search(sheet) or _EXTERNAL_URL.search(sheet):
                    return self._blocked("the svg carries an unsafe stylesheet")
            for name, raw in element.attrib.items():
                attribute = _local(name)
                value = _NOISE.sub("", raw)
                if attribute.startswith("on"):
                    return self._blocked(f"the svg carries an event handler ({attribute})")
                if attribute == "href" and not value.strip().startswith("#"):
                    return self._blocked("the svg references something outside itself")
                if attribute == "style" and (
                    "\\" in value or _BAD_STYLE.search(value) or _EXTERNAL_URL.search(value)
                ):
                    return self._blocked("the svg carries an unsafe style")
                if "javascript:" in value.lower():
                    return self._blocked("the svg carries a script URL")
                if _EXTERNAL_URL.search(value) and attribute in {
                    "fill",
                    "stroke",
                    "filter",
                    "mask",
                    "clip-path",
                }:
                    return self._blocked("the svg references something outside itself")
        return ModerationResult(ModerationVerdict.ALLOWED)

    @staticmethod
    def _blocked(reason: str) -> ModerationResult:
        return ModerationResult(ModerationVerdict.BLOCKED, reason)
