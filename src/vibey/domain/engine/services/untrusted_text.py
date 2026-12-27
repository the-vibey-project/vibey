# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Hub and ledger text made safe to show to an ACP client (SP-ACP, one rule for all of it).

ACP clients render message text, tool-call titles and tool-call content as Markdown. Text that
workers, models or other people wrote -- ledger events, gate prompts and labels, project names
and paths, the hub chat's reply (which quotes all of those), a refusal's body, a tool's result
-- is shown through this class and nothing else, so it reads as text:

- **Whole characters only.** Every character Python does not count as printable (controls,
  format and bidi characters, line and paragraph separators) becomes a space. In a `block`,
  line breaks are kept; everything else is one line.
- **Cut.** At most `limit` characters as written, ending in "..." when it was cut. The cut
  comes first, so it never splits an escape; defanging and escaping can then make the text a
  little longer than `limit`.
- **No autolinks.** GFM links a URL, a `www.` host or an e-mail address with no Markdown at all,
  and a client that links "fuzzy" domains links a bare host too, so those forms are broken with
  a visible bracket (`AUTOLINK_DEFANGS`): `https[:]//`, `mailto[:]`, `xmpp[:]`, `www[.]`,
  `name[@]host`, and every dot of any dotted name whose last label is a top-level domain's
  shape -- two or more characters starting with a letter of any script, or a punycode
  `xn--` label -- and every Unicode full stop a browser reads as a dot (`FULL_STOPS`): `evil[.]com`,
  `docs[.]evil[.]co[.]uk`, `evil[.]xn--p1ai`, `evil[.]com` from `evil。com`, `README[.]md`.
  The only names left as written are two-label ones whose last label is in `LOCAL_SUFFIXES`,
  suffixes of vibey's own files that are no delegated top-level domain (`vibey.toml`; never
  `evil.com.toml`), and those with no such last label at all (`1.2.3`, `e.g.`).
- **No Markdown.** Every character that could open a link, image, emphasis, code span or
  fence, heading, table cell, strikethrough, HTML tag or entity (`MARKDOWN_SPECIAL`) is
  backslash-escaped. At the start of a line (`line`, and each line of a `block`), leading
  spaces are dropped (no indented code block) and a list, setext, table-delimiter or
  ordered-item marker (`-`, `+`, `=`, `:`, `1.`) is escaped too.
- **A block keeps its lines.** Each line ends in a hard break, so the client shows the lines as
  they were written; a blank line stays a paragraph break.
- **A code span shows a name exactly** (`code_span`): the inline twin of `code`, for a value
  shown in backticks (a unit's label): one line, cut the same way, nothing escaped or defanged
  -- Markdown gives a backslash no meaning inside a code span, so an escape there would only be
  shown -- with a backtick fence longer than any run inside, padded when the text starts or ends
  with a backtick.
- **Code is fenced.** A tool's result (JSON, or the hub's raw answer) is shown as a code block
  (`code`): nothing inside one renders as Markdown or becomes a link, and the fence is longer
  than any run of backticks in the text, so the text cannot close it. Its lines keep their
  indentation; non-printable characters still become spaces.

Pure: no I/O. Declared by `interfaces/untrusted_text_interface.py`.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Final

from vibey.domain.engine.services.interfaces.untrusted_text_interface import UntrustedTextInterface

if TYPE_CHECKING:
    from collections.abc import Callable


class UntrustedText(UntrustedTextInterface):
    """Declared by `interfaces/untrusted_text_interface.py::UntrustedTextInterface`."""

    ELLIPSIS: Final = "..."

    MARKDOWN_SPECIAL: Final = frozenset("\\`*_[]()<>!#|~&")

    """Escaped everywhere in untrusted text: what opens a link, image, emphasis, code span or
fence, heading, table cell, strikethrough, HTML tag or entity, and the escape itself."""

    FULL_STOPS: Final = ".\u3002\uff0e\uff61\u2024\ufe52"

    """The dot, and the Unicode full stops a browser reads as one in a host name (ideographic,
fullwidth, halfwidth ideographic, one dot leader, small full stop: NFKC folds each to `.`)."""

    BARE_HOST: Final = re.compile(rf"(?<![\w-])[\w-]++(?:[{FULL_STOPS}][\w-]++)+")

    """A dotted name: labels joined by single dots (any of `FULL_STOPS`), starting where no label
character comes before it. Possessive, with no alternation, so it is linear in the text's
length; `defang_host` judges it."""

    _DOTS: Final = re.compile(f"[{FULL_STOPS}]")

    LOCAL_SUFFIXES: Final = frozenset(
        {
            *("toml", "env", "json", "yaml", "yml", "lock", "log", "txt", "plist", "service"),
            *("conf", "cfg", "ini", "pem", "sock", "sqlite"),
        }
    )

    """Last labels of a two-label name left as written: suffixes vibey's own files carry, none of
them a delegated top-level domain, so no client links `vibey.toml`. A longer name ending in one
(`evil.com.toml`, a unit label `dev.vibey.hub`) is bracketed like any other."""

    _LINE_MARKER: Final = re.compile(r"[-+=:]|\d+\.")

    """What makes a line a list item, a setext underline, a table delimiter row (`:-`, which needs
no pipe) or an ordered item when it starts it (`*`, `#`, `>`, `|` and `)` are escaped everywhere
already)."""

    _BACKTICKS: Final = re.compile(r"`+")

    HARD_BREAK: Final = "\\\n"

    """A backslash before a line break: CommonMark's hard line break."""

    def line(self, value: Any, *, limit: int) -> str:
        return self._line_start(self.render([(self._one_line(value).lstrip(), True)], limit))

    def block(self, value: Any, *, limit: int) -> str:
        text = self._text(value)
        cut = len(text) > limit
        if cut:
            text = text[: max(limit - len(UntrustedText.ELLIPSIS), 0)]
        lines = [
            self._line_start(self.escape(self._one_line(raw).lstrip())) for raw in text.splitlines()
        ]
        pieces: list[str] = []
        for index, line in enumerate(lines):
            if index:
                # A blank line stays a paragraph break; any other line break is a hard one.
                pieces.append(
                    "\n" if not line or not lines[index - 1] else UntrustedText.HARD_BREAK
                )
            pieces.append(line)
        return "".join(pieces) + (UntrustedText.ELLIPSIS if cut else "")

    def code(self, value: Any, *, limit: int) -> str:
        text = self._text(value)
        if len(text) > limit:
            text = text[: max(limit - len(UntrustedText.ELLIPSIS), 0)] + UntrustedText.ELLIPSIS
        body = "\n".join(self._one_line(raw) for raw in text.splitlines())
        # A fence longer than any run of backticks inside it cannot be closed from inside.
        longest = max((len(run) for run in UntrustedText._BACKTICKS.findall(body)), default=0)
        fence = "`" * max(3, longest + 1)
        return f"{fence}\n{body}\n{fence}"

    def code_span(self, value: Any, *, limit: int) -> str:
        text = self._one_line(value)
        if len(text) > limit:
            text = text[: max(limit - len(UntrustedText.ELLIPSIS), 0)] + UntrustedText.ELLIPSIS
        longest = max((len(run) for run in UntrustedText._BACKTICKS.findall(text)), default=0)
        fence = "`" * (longest + 1)
        padded = f" {text} " if text.startswith("`") or text.endswith("`") else text
        return f"{fence}{padded}{fence}"

    def render(self, segments: Sequence[tuple[str, bool]], limit: int) -> str:
        total = sum(len(text) for text, _ in segments)
        budget = total if total <= limit else max(limit - len(UntrustedText.ELLIPSIS), 0)
        out: list[str] = []
        for text, untrusted in segments:
            piece = text[:budget]
            budget -= len(piece)
            out.append(self.escape(piece) if untrusted else piece)
        if total > limit:
            out.append(UntrustedText.ELLIPSIS)
        return "".join(out)

    def escape(self, text: str) -> str:
        for pattern, replacement in UntrustedText.autolink_defangs():
            text = pattern.sub(replacement, text)
        return "".join(f"\\{ch}" if ch in UntrustedText.MARKDOWN_SPECIAL else ch for ch in text)

    @staticmethod
    def defang_host(found: re.Match[str]) -> str:
        """A dotted name with every dot (any of `FULL_STOPS`) bracketed when its last label has
        a top-level domain's shape (2+ characters from a letter, or `xn--`), unless it is a
        two-label name whose last label is in `LOCAL_SUFFIXES` (`vibey.toml`; never
        `evil.com.toml`, where a host hides before the suffix)."""
        name = found.group(0)
        labels = UntrustedText._DOTS.split(name)
        last = labels[-1].lower()
        shaped = last.startswith("xn--") or (len(last) >= 2 and last[0].isalpha())
        local = len(labels) == 2 and last in UntrustedText.LOCAL_SUFFIXES
        return UntrustedText._DOTS.sub("[.]", name) if shaped and not local else name

    def one_line(self, value: Any) -> str:
        return self._one_line(value)

    @classmethod
    def _one_line(cls, value: Any) -> str:
        return "".join(ch if ch.isprintable() else " " for ch in cls._text(value))

    @staticmethod
    def _text(value: Any) -> str:
        return value if isinstance(value, str) else "?" if value is None else str(value)

    @staticmethod
    def _line_start(line: str) -> str:
        """Escape a list, quote or setext marker that would start the line."""
        marker = UntrustedText._LINE_MARKER.match(line)
        if marker is None:
            return line
        end = marker.end()
        return f"{line[: end - 1]}\\{line[end - 1 :]}"

    @classmethod
    @functools.cache
    def autolink_defangs(
        cls,
    ) -> tuple[
        tuple[re.Pattern[str], str],
        tuple[re.Pattern[str], str],
        tuple[re.Pattern[str], str],
        tuple[re.Pattern[str], str],
        tuple[re.Pattern[str], Callable[..., str]],
    ]:
        return (
            (re.compile(r"(?i)(mailto|xmpp):"), r"\1[:]"),
            (re.compile(r"://"), "[:]//"),
            (re.compile(r"(?i)(www)\."), r"\1[.]"),
            (re.compile(r"(?<=[\w.+-])@(?=[\w-]+\.)"), "[@]"),
            (UntrustedText.BARE_HOST, UntrustedText.defang_host),
        )

    """The forms a client links with no Markdown at all, each broken with a visible bracket. No word
boundary is required: GFM links `www.` after `_`, `*`, `~` or `(` too. The bare host comes last,
so a URL's host or an address's domain is broken too (`https[:]//evil[.]com`)."""

    @classmethod
    @functools.cache
    def untrusted_text(cls) -> UntrustedText:
        return UntrustedText()
