# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.pdf_safety_interface import (
    PdfSafetyInterface,
)


class PdfSafety(PdfSafetyInterface):
    """PDF action stripping for untrusted pass-through.

    When an app merges customer-uploaded PDFs into an output that will be
    redistributed, the catalog-level OpenAction, AcroForm-field actions, page
    actions, and annotation actions are an exfiltration / phishing risk if the
    viewer renders them. This module strips them in-place before
    ``writer.append(reader)``.

    Best-effort: any exception inside the scrub is caught and the original
    reader passes through. Reason: a malformed PDF that crashes the scrubber
    must not block report generation — the ingress gates already classified
    it as a valid PDF.
    """

    _logger = logging.getLogger(__name__)

    _CATALOG_STRIP_KEYS = ("/OpenAction", "/AA", "/JavaScript", "/Names", "/URI")

    _PAGE_STRIP_KEYS = ("/AA", "/OpenAction")

    _ANNOT_STRIP_KEYS = ("/A", "/AA")

    _FIELD_STRIP_KEYS = ("/A", "/AA")

    @staticmethod
    def _strip_keys(obj: Any, keys: tuple[str, ...]) -> int:
        """Try to delete each key from a PDF dictionary; return count removed."""
        removed = 0
        if obj is None:
            return 0
        for key in keys:
            try:
                if key in obj:
                    del obj[key]
                    removed += 1
            except Exception:
                continue
        return removed

    @staticmethod
    def sanitize_pdf_for_passthrough(
        reader: Any,
        strip_keys: Callable[[Any, tuple[str, ...]], int] | None = None,
        bump: Callable[[str], None] | None = None,
    ) -> Any:
        """Strip executable / network-bearing entries from a PdfReader.

        Mutates the reader in place AND returns it for ergonomic chaining.
        Best-effort: never raises; on any exception during scrub, returns the
        original reader unchanged and skips the counter bump.
        """
        try:
            strip = strip_keys or PdfSafety._strip_keys
            removed_total = 0

            # Catalog-level scrub
            try:
                root = reader.trailer["/Root"]
                removed_total += strip(root, PdfSafety._CATALOG_STRIP_KEYS)
            except Exception:
                pass

            # AcroForm fields
            try:
                acroform = reader.trailer["/Root"].get("/AcroForm")
                if acroform is not None:
                    fields = acroform.get("/Fields") or []
                    for field in fields:
                        try:
                            removed_total += strip(field, PdfSafety._FIELD_STRIP_KEYS)
                        except Exception:
                            continue
            except Exception:
                pass

            # Per-page + per-annotation scrub
            try:
                for page in reader.pages:
                    try:
                        removed_total += strip(page, PdfSafety._PAGE_STRIP_KEYS)
                        annots = page.get("/Annots")
                        if annots is None:
                            continue
                        for annot in annots:
                            try:
                                try:
                                    annot_obj = annot.get_object()
                                except Exception:
                                    annot_obj = annot
                                removed_total += strip(annot_obj, PdfSafety._ANNOT_STRIP_KEYS)
                            except Exception:
                                continue
                    except Exception:
                        continue
            except Exception:
                pass

            if removed_total > 0:
                (bump or Counters.bump_counter)("pdf.sanitized.actions_stripped")
        except Exception:
            PdfSafety._logger.exception(
                "sanitize_pdf_for_passthrough: scrub raised; passing through"
            )
        return reader
