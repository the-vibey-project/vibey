# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Moderation of a generated file, the same for every provider.

Not a content classifier: it is the structural half of the check, the half that needs no
model. A file is allowed only when it is non-empty, within the size ceiling, of a format
vibey knows, and its leading bytes agree with the format it claims. An SVG is a document
that can carry script, so one that does is blocked. A provider that wants more (a hosted
safety service) adds to this; it never replaces it.
"""

from vibey.domain.media import MediaArtifact, ModerationResult, ModerationVerdict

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
_ACTIVE_SVG = (b"<script", b"javascript:", b"<foreignobject", b"onload=", b"onerror=", b"<!entity")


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
        lowered = content.lower()
        if b"<svg" not in lowered[:4096]:
            return self._blocked("the bytes are not an svg document")
        for marker in _ACTIVE_SVG:
            if marker in lowered:
                return self._blocked(f"the svg carries active content ({marker.decode()})")
        return ModerationResult(ModerationVerdict.ALLOWED)

    @staticmethod
    def _blocked(reason: str) -> ModerationResult:
        return ModerationResult(ModerationVerdict.BLOCKED, reason)
