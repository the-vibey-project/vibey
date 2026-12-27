# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Final

from vibey.domain.engine.services.hub_scope_support import HubScopeSupport


class GatePermission:
    """Which open gates an ACP client may answer with `session/request_permission`, and how (SP-ACP).

    A gate the hub reports becomes a set of permission options: one per answer the operator may
    pick in the editor, then the agent's own "Leave it open", which answers nothing. Every gate
    offered has that way out.

    Gate text is untrusted data written by workers and models. Three rules keep it data:

    - An answer is built from an option's label alone (`{"choice": label}`, `{"verdict": label}`).
      The label is never parsed, so a label that looks like JSON cannot become structure in the
      answer the hub records.
    - Every option the gate supplies is shown under vibey's own prefix, "Answer: <label>", whatever
      it says, so none can pass for one of vibey's options ("Leave it open" above all).
    - An option sends exactly what it shows, and no two options read alike. A choice or verdict
      gate is refused whole as ambiguous -- offering the others alone could hide the very option
      the operator meant -- when any label:
      - holds a character outside an allowlist: letters, numbers, punctuation and symbols, with
        one plain space (U+0020) between words. Marks, controls, format, private-use, unassigned
        and surrogate code points, every other space and separator, and the glyphs known to render
        blank (`_BLANK_GLYPHS`) are all outside it;
      - holds a right-to-left character or a bidirectional control (`_BIDI_REFUSED`): such text
        can display in another order than it is sent, and vibey's own gate labels are English, so
        refusing it fails safe;
      - mixes scripts inside one word (Latin "o" beside a Cyrillic "о"), read from the Unicode
        character names, with Han, Hiragana and Katakana counted as one script; or
      - reads the same as another label once normalised (NFKC, then case-folded): "no" and a
        full-width "ＮＯ", "Stop" and "stop".
      Only an exact repeat of a label is folded into one. Whole words that are lookalikes in
      another single script (a Cyrillic "сор" for "cop") are not caught: a parked follow-up.
    - A choice or verdict gate listing more options than `[acp] gate_options_max`, or any label
      longer than `gate_label_chars_max`, is refused the same way (SP-ACP Task 11a): a client shows
      every option, and a wall of them, or one label that runs off the dialog, could hide the one
      the operator meant.
    - A gate id must be a UUID. Anything else is never offered and never repeated back, and a
      refusal names a gate's kind only when it is shaped like one (`_KIND_SHAPE`).

    Some gates are never offered, and `refusal_text` tells the operator where to answer them:

    - **A spend gate.** Its kind is in `SPEND_GATE_KINDS`, or the hub flags it (`is_spend`, or
      `requires_scope == "spend"`). A lost or forged flag can only make a gate stricter.
    - **The REVIEW phase's deployment opt-in.** A `choice` gate offering a
      `DEPLOYMENT_OPT_IN_OPTIONS` option. One click on it would opt a project into provisioning
      real infrastructure (the ADR-0067 gap, and CLAUDE.md: no irreversible real-world act without
      a person).
    - **A gate whose answer is a value** (a new cap). A permission option cannot carry a value.
    - **A kind this mapper does not know.**

    Pure: no I/O. Declared by `interfaces/gate_permission_interface.py`.
    """

    LEAVE_OPEN: Final = "Leave it open"

    """The agent's option that answers nothing; every offered gate ends with it."""

    ACCEPT_DEFAULTS: Final = "Accept the defaults"

    ACKNOWLEDGE: Final = "Acknowledge"

    GATE_OPTION_PREFIX: Final = "Answer: "

    """Shown before every option a gate supplies; vibey's own options never carry it."""

    _ALLOWED_CATEGORIES: Final = frozenset(
        {"Lu", "Ll", "Lt", "Lm", "Lo", "Nd", "Nl", "No"}
        | {"Pc", "Pd", "Ps", "Pe", "Pi", "Pf", "Po", "Sm", "Sc", "Sk", "So"}
    )

    """Letters, numbers, punctuation and symbols: the only categories a gate label may use."""

    _BLANK_GLYPHS: Final = frozenset("\u115f\u1160\u2800\u3164\uffa0")

    """Allowed by category, but drawn as nothing: the Hangul fillers and the Braille blank."""

    _BIDI_REFUSED: Final = frozenset(
        {"R", "AL", "AN", "RLE", "RLO", "RLI", "FSI", "LRE", "LRO", "LRI", "PDF", "PDI"}
    )

    """Bidirectional classes that let a label display in another order than it is sent."""

    _ONE_SCRIPT: Final[Mapping[str, str]] = {
        "CJK": "HAN",
        "HIRAGANA": "HAN",
        "KATAKANA": "HAN",
        "KATAKANA-HIRAGANA": "HAN",
        "IDEOGRAPHIC": "HAN",
    }

    """Scripts written together within one word, read as one: Japanese mixes all of these."""

    _OPT_IN: Final = frozenset(
        option.casefold() for option in HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS
    )

    _ON_THE_HOST: Final = "Answer it on the host by running `vibey answer {gate_id}` there."

    _KIND_SHAPE: Final = re.compile(r"[a-z][a-z0-9_]{0,63}")

    """What a gate kind looks like (`budget_exhausted`, `publish_interview`): only a kind of this
shape is repeated back. Anything else could carry a line break, a bidi control or a sentence
of its own, so it is shown as `UNKNOWN_KIND`."""

    UNKNOWN_KIND: Final = "unknown kind"

    NOT_A_UUID: Final = (
        "The hub listed a gate whose id is not a UUID, so I did not offer it. "
        "Check `vibey gates` on the host."
    )
