# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import datetime
import html as html_lib
import uuid
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from vibey.infrastructure.gh.models.book_chapter import BookChapter
from vibey.infrastructure.gh.services.book import Book
from vibey.infrastructure.gh.services.interfaces.epub_package_interface import EpubPackageInterface
from vibey.infrastructure.gh.services.table_of_contents import TableOfContents


class EpubPackage(EpubPackageInterface):
    """The EPUB 3 container: package document, navigation, and one XHTML per chapter.

    Its seam is declared beside it in `vibey_gh/interfaces/book_interface.py`, per
    ADR-0016.
    """

    def __init__(self, *, stylesheet: str = Book.DEFAULT_EPUB_CSS) -> None:
        self._stylesheet = stylesheet

    def identifier(self, meta: Mapping[str, str]) -> str:
        """The package's `dc:identifier`: stable across builds of the same book.

        It used to be a fresh random UUID on every build, so every release looked to a
        reader -- and to a library that syncs highlights and positions by identifier --
        like a different book. EPUB wants the unique identifier to outlive revisions; the
        release is told apart by `dcterms:modified`. So it is derived from what makes the
        book this book -- title, author, language and edition -- and a new edition, or a
        translation, is a new identity. An explicit `identifier` (an ISBN URN, once one
        is chosen) is used as given.
        """
        explicit = meta.get("identifier", "")
        if explicit:
            return explicit
        identity = "\x1f".join(
            (
                meta.get("title", ""),
                meta.get("author", ""),
                meta.get("language", "en"),
                meta.get("edition", ""),
            )
        )
        return f"urn:uuid:{uuid.uuid5(Book._BOOK_IDENTITY_NAMESPACE, identity)}"

    def write(
        self,
        path: Path,
        meta: Mapping[str, str],
        chapters: Sequence[BookChapter],
        bodies: Mapping[str, str],
        now: datetime.datetime,
    ) -> None:
        language = meta.get("language", "en")
        with zipfile.ZipFile(path, "w") as z:
            # The EPUB contract: `mimetype` first, STORED, no extra field — readers sniff
            # bytes 30..58 of the archive for this exact string.
            z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", zipfile.ZIP_STORED)
            z.writestr(
                "META-INF/container.xml",
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<container version="1.0"'
                ' xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
                '<rootfiles><rootfile full-path="OEBPS/content.opf"'
                ' media-type="application/oebps-package+xml"/></rootfiles>\n'
                "</container>\n",
            )
            z.writestr("OEBPS/content.opf", self._package(meta, chapters, now))
            z.writestr("OEBPS/style.css", self._stylesheet)
            z.writestr("OEBPS/toc.xhtml", self._navigation(chapters, language))
            for chapter in chapters:
                z.writestr(
                    f"OEBPS/{chapter.slug}.xhtml",
                    self._document(chapter.title, bodies[chapter.slug], language),
                )

    def _document(self, title: str, body: str, language: str) -> str:
        """One XHTML content document, carrying the book's language for its readers.

        `xml:lang` is what a reading system hyphenates and a screen reader pronounces by;
        without it every chapter is in no language at all.
        """
        e = html_lib.escape
        return (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            "<!DOCTYPE html>\n"
            '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"'
            f' xml:lang="{e(language)}" lang="{e(language)}">\n'
            f"<head><title>{e(title)}</title>"
            '<link rel="stylesheet" type="text/css" href="style.css"/></head>\n'
            f"<body>{body}</body>\n</html>\n"
        )

    def _navigation(self, chapters: Sequence[BookChapter], language: str) -> str:
        """The navigation document: the grouped contents, and the landmarks readers jump by.

        Landmarks are how a reading system finds "go to the beginning" and "go to the
        contents" -- without them, a Kindle opens the book on whatever the spine lists
        first and has nothing to offer from its menu.
        """
        e = html_lib.escape
        contents = TableOfContents(chapters).ordered_list(lambda chapter: f"{chapter.slug}.xhtml")
        first = chapters[0]
        return self._document(
            "Table of Contents",
            '<nav epub:type="toc" id="toc"><h1>Table of Contents</h1>\n'
            f"{contents}\n</nav>\n"
            '<nav epub:type="landmarks" id="landmarks" hidden="hidden"><h2>Landmarks</h2><ol>'
            '<li><a epub:type="toc" href="toc.xhtml">Table of Contents</a></li>'
            f'<li><a epub:type="bodymatter" href="{first.slug}.xhtml">{e(first.title)}</a></li>'
            "</ol></nav>",
            language,
        )

    def _package(
        self,
        meta: Mapping[str, str],
        chapters: Sequence[BookChapter],
        now: datetime.datetime,
    ) -> str:
        manifest = [
            '<item id="css" href="style.css" media-type="text/css"/>',
            '<item id="toc" href="toc.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        ]
        spine = ['<itemref idref="toc"/>']
        for chapter in chapters:
            manifest.append(
                f'<item id="{chapter.slug}" href="{chapter.slug}.xhtml"'
                ' media-type="application/xhtml+xml"/>'
            )
            spine.append(f'<itemref idref="{chapter.slug}"/>')
        e = html_lib.escape
        language = e(meta.get("language", "en"))
        published = meta.get("date") or now.date().isoformat()
        description = (
            f"<dc:description>{e(meta['description'])}</dc:description>\n"
            if meta.get("description")
            else ""
        )
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid"'
            f' xml:lang="{language}">\n'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
            f'<dc:identifier id="uid">{e(self.identifier(meta))}</dc:identifier>\n'
            f"<dc:title>{e(meta['title'])}</dc:title>\n"
            f"<dc:creator>{e(meta['author'])}</dc:creator>\n"
            f"<dc:language>{language}</dc:language>\n"
            f"<dc:date>{e(published)}</dc:date>\n"
            f"{description}"
            f"<dc:publisher>{e(meta.get('publisher', meta['author']))}</dc:publisher>\n"
            f'<meta property="dcterms:modified">{now.strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>\n'
            "</metadata>\n"
            "<manifest>\n" + "\n".join(manifest) + "\n</manifest>\n"
            "<spine>\n" + "\n".join(spine) + "\n</spine>\n"
            "</package>\n"
        )
