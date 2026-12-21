# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import unicodedata
from collections.abc import Mapping
from typing import Any, Self
from uuid import UUID

from vibey.domain.engine.models.gate_permission import GatePermission
from vibey.domain.engine.models.permission_kind import PermissionKind
from vibey.domain.engine.models.settings import Settings
from vibey.domain.engine.services.acp_settings import AcpSettings
from vibey.domain.engine.services.hub_chat import HubChat
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.interfaces.gate_permission_mapper_interface import (
    GatePermissionMapperInterface,
)
from vibey.domain.engine.services.permission_choice import PermissionChoice
from vibey.domain.engine.services.untrusted_text import UntrustedText


class GatePermissionMapper(GatePermissionMapperInterface):
    """Declared by `interfaces/gate_permission_interface.py::GatePermissionMapperInterface`."""

    def __init__(
        self,
        reject_words: tuple[str, ...],
        *,
        options_max: int = Settings.DEFAULT_GATE_OPTIONS_MAX,
        label_chars_max: int = Settings.DEFAULT_GATE_LABEL_CHARS_MAX,
    ) -> None:
        self._reject_words = frozenset(reject_words)
        self._options_max = options_max
        self._label_chars_max = label_chars_max

    @classmethod
    def from_settings(cls, settings: AcpSettings) -> Self:
        """The mapper `[acp]` describes: its reject words and its caps on a gate's options."""
        return cls(
            settings.reject_words,
            options_max=settings.gate_options_max,
            label_chars_max=settings.gate_label_chars_max,
        )

    def gate_id(self, gate: Mapping[str, Any]) -> str | None:
        raw = gate.get("gate_id")
        if not isinstance(raw, str):
            return None
        try:
            canonical = str(UUID(raw))
        except ValueError:
            return None
        # `UUID()` also accepts braces, a `urn:uuid:` prefix and no hyphens; only the
        # canonical spelling, in either case, is a gate id.
        return canonical if raw.lower() == canonical else None

    def options_for(self, gate: Mapping[str, Any]) -> tuple[PermissionChoice, ...]:
        gate_id = self.gate_id(gate)
        kind = str(gate.get("kind") or "")
        if (
            gate_id is None
            or self.spends(gate)
            or self._opts_in(gate)
            or self._over_caps(gate)
            or self._ambiguous(gate)
        ):
            return ()
        if kind in HubChat.VERDICT_GATE_KINDS:
            return self._per_option(gate_id, "verdict", gate.get("options"))
        if kind in HubChat.CHOICE_GATE_KINDS:
            return self._per_option(gate_id, "choice", gate.get("options"))
        if kind == "question":
            accept = PermissionChoice(
                f"{gate_id}:0",
                GatePermission.ACCEPT_DEFAULTS,
                PermissionKind.ALLOW_ONCE,
                {"accept_defaults": True},
            )
            return self._with_leave_open(gate_id, [accept])
        if kind in HubChat.ANY_ANSWER_GATE_KINDS:
            acknowledge = PermissionChoice(
                f"{gate_id}:0", GatePermission.ACKNOWLEDGE, PermissionKind.ALLOW_ONCE, {}
            )
            return self._with_leave_open(gate_id, [acknowledge])
        return ()

    def refusal_text(self, gate: Mapping[str, Any]) -> str:
        gate_id = self.gate_id(gate)
        if gate_id is None:
            return (
                GatePermission.NOT_A_UUID
            )  # an id that is not a UUID could say anything: never echoed
        kind = gate.get("kind")
        host = GatePermission._ON_THE_HOST.format(gate_id=gate_id)
        shaped = isinstance(kind, str) and GatePermission._KIND_SHAPE.fullmatch(kind)
        # Shaped like a kind, and still shown as untrusted text: one rule for all hub text.
        shown = (
            UntrustedText.untrusted_text().escape(kind)
            if shaped and isinstance(kind, str)
            else GatePermission.UNKNOWN_KIND
        )
        if self.spends(gate):
            return f"Gate {gate_id} ({shown}) spends money, so I cannot answer it. {host}"
        if self._opts_in(gate):
            return (
                f"Gate {gate_id} ({shown}) opts the project into deployment, which can provision "
                f"real infrastructure, so I cannot answer it. {host}"
            )
        if self._over_caps(gate):
            return (
                f"Gate {gate_id} ({shown}) lists more options, or a longer label, than I show "
                f"([acp] gate_options_max = {self._options_max}, gate_label_chars_max = "
                f"{self._label_chars_max}), so I cannot offer it. {host}"
            )
        if self._ambiguous(gate):
            return (
                f"Gate {gate_id} ({shown}) has options I cannot show unambiguously (unusual or "
                "hidden characters, irregular spacing, mixed scripts, or labels that read "
                f"alike), so I cannot offer it. {host}"
            )
        if (
            kind in HubChat.VERDICT_GATE_KINDS
            or kind in HubChat.CHOICE_GATE_KINDS
            or kind in HubChat.GRANT_GATE_KEYS
        ):
            return (
                f"Gate {gate_id} ({shown}) needs a value. Answer it with "
                f"`/answer {gate_id} <value>`."
            )
        return f"Gate {gate_id} ({shown}) is not a kind I can answer from here. {host}"

    @staticmethod
    def spends(gate: Mapping[str, Any]) -> bool:
        return (
            str(gate.get("kind") or "") in HubScopeSupport.SPEND_GATE_KINDS
            or bool(gate.get("is_spend"))
            or gate.get("requires_scope") == "spend"
        )

    @staticmethod
    def _opts_in(gate: Mapping[str, Any]) -> bool:
        options = gate.get("options")
        if str(gate.get("kind") or "") not in HubChat.CHOICE_GATE_KINDS or not isinstance(
            options, list
        ):
            return False
        return any(str(option).strip().casefold() in GatePermission._OPT_IN for option in options)

    def _per_option(self, gate_id: str, key: str, options: Any) -> tuple[PermissionChoice, ...]:
        if not isinstance(options, list):
            return ()
        choices: list[PermissionChoice] = []
        seen: set[str] = set()
        for index, option in enumerate(options):
            label = str(option).strip()
            if not label or label in seen:
                continue  # nothing an operator could mean, or an exact repeat
            seen.add(label)
            rejects = self._normal(label) in self._reject_words
            choices.append(
                PermissionChoice(
                    option_id=f"{gate_id}:{index}",
                    name=f"{GatePermission.GATE_OPTION_PREFIX}{label}",
                    kind=PermissionKind.REJECT_ONCE if rejects else PermissionKind.ALLOW_ONCE,
                    answer={key: label},
                )
            )
        return self._with_leave_open(gate_id, choices) if choices else ()

    def _over_caps(self, gate: Mapping[str, Any]) -> bool:
        """Whether a choice or verdict gate lists more options, or a longer label, than `[acp]`
        lets the editor show. Measured before any label is read further."""
        options = gate.get("options")
        kind = str(gate.get("kind") or "")
        if kind not in HubChat.VERDICT_GATE_KINDS and kind not in HubChat.CHOICE_GATE_KINDS:
            return False
        if not isinstance(options, list):
            return False
        return len(options) > self._options_max or any(
            len(str(option).strip()) > self._label_chars_max for option in options
        )

    @classmethod
    def _ambiguous(cls, gate: Mapping[str, Any]) -> bool:
        """Whether a choice or verdict gate has a label the operator could misread."""
        options = gate.get("options")
        kind = str(gate.get("kind") or "")
        if kind not in HubChat.VERDICT_GATE_KINDS and kind not in HubChat.CHOICE_GATE_KINDS:
            return False
        if not isinstance(options, list):
            return False
        read: dict[str, str] = {}
        for option in options:
            label = str(option).strip()
            if not label:
                continue
            if not cls._plain(label):
                return True
            normal = cls._normal(label)
            if read.setdefault(normal, label) != label:
                return True  # two different labels that read alike
        return False

    @staticmethod
    def _normal(label: str) -> str:
        return unicodedata.normalize("NFKC", label).casefold()

    @classmethod
    def _plain(cls, label: str) -> bool:
        """Allowlisted characters only, one U+0020 between words, one script within a word."""
        words = label.split(" ")
        return all(word and cls._plain_word(word) for word in words)

    @staticmethod
    def _plain_word(word: str) -> bool:
        if any(
            unicodedata.category(ch) not in GatePermission._ALLOWED_CATEGORIES
            or ch in GatePermission._BLANK_GLYPHS
            or unicodedata.bidirectional(ch) in GatePermission._BIDI_REFUSED
            for ch in word
        ):
            return False
        scripts = {
            GatePermission._ONE_SCRIPT.get(head, head)
            for ch in unicodedata.normalize("NFKC", word)
            if unicodedata.category(ch).startswith("L")
            for head in (unicodedata.name(ch, "?").split()[0],)
        }
        return len(scripts) <= 1

    @staticmethod
    def _with_leave_open(
        gate_id: str, choices: list[PermissionChoice]
    ) -> tuple[PermissionChoice, ...]:
        leave = PermissionChoice(
            f"{gate_id}:open", GatePermission.LEAVE_OPEN, PermissionKind.REJECT_ONCE, None
        )
        return (*choices, leave)
