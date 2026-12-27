# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.models.classification_result import ClassificationResult
from vibey.infrastructure.bootstrap.models.oversized_attachment_error import (
    OversizedAttachmentError,
)
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.extension_allowlist import ExtensionAllowlist
from vibey.infrastructure.bootstrap.services.interfaces.attachment_classifier_interface import (
    AttachmentClassifierInterface,
)
from vibey.infrastructure.bootstrap.services.magic_bytes import MagicBytes
from vibey.infrastructure.bootstrap.services.mime_allowlist import MimeAllowlist
from vibey.infrastructure.bootstrap.services.size import Size


class AttachmentClassifier(AttachmentClassifierInterface):
    def __init__(
        self,
        *,
        extension_allowlist: ExtensionAllowlist | None = None,
        mime_allowlist: MimeAllowlist | None = None,
        size_caps: dict[MagicBytes.ClassifiedKind, int] | None = None,
        counter_namespace: str = "attachment",
        allowed_kinds: tuple[MagicBytes.ClassifiedKind, ...] = ("pdf", "zip"),
    ) -> None:
        self._ext = extension_allowlist or ExtensionAllowlist()
        self._mime = mime_allowlist or MimeAllowlist()
        self._size_caps: dict[MagicBytes.ClassifiedKind, int] = size_caps or {
            "pdf": Size.DEFAULT_MAX_PDF_BYTES,
            "zip": Size.DEFAULT_MAX_ZIP_UNCOMPRESSED_BYTES,
        }
        self._namespace = counter_namespace
        self._allowed_kinds = allowed_kinds

    def _reject(self, reason: str, gate: str) -> ClassificationResult:
        Counters.bump_counter(f"{self._namespace}.rejected.{gate}")
        return ClassificationResult(
            allowed=False,
            kind=None,
            reject_reason=reason,
        )

    def classify(
        self,
        *,
        filename: str,
        content_type: str | None,
        size_bytes: int,
        content: bytes,
    ) -> ClassificationResult:
        # 1. Extension
        ext_reason = self._ext.reject_reason(filename)
        if ext_reason:
            return self._reject(ext_reason, "unsupported_type")

        # 2. MIME (advisory)
        mime_reason = self._mime.reject_reason(content_type)
        if mime_reason:
            return self._reject(mime_reason, "mime")

        # 3. Magic-byte classification (also tells us the size cap to apply)
        kind = MagicBytes.classify_bytes(content, allowed=self._allowed_kinds)
        if kind == "reject":
            return self._reject("magic_byte: unknown signature", "magic_byte")

        # 4. Size cap (now we know the kind)
        cap = self._size_caps.get(kind)
        if cap is not None:
            try:
                Size.enforce_size_cap(
                    size_bytes=size_bytes,
                    cap_bytes=cap,
                    filename=filename,
                    counter_name=f"{self._namespace}.rejected.size_cap",
                )
            except OversizedAttachmentError as exc:
                return ClassificationResult(
                    allowed=False,
                    kind=None,
                    reject_reason=f"size_cap: {exc}",
                )

        # 5. Extension/kind audit — pass-through with flag
        extension_mismatch = not MagicBytes.extension_matches_kind(filename, kind)
        if extension_mismatch:
            Counters.bump_counter(f"{self._namespace}.mismatched_extension")

        Counters.bump_counter(f"{self._namespace}.classified.{kind}")
        return ClassificationResult(
            allowed=True,
            kind=kind,
            reject_reason=None,
            extension_mismatch=extension_mismatch,
        )
