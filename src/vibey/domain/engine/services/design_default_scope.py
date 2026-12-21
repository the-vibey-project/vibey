# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.default_scope import DefaultScope
from vibey.domain.engine.services.interfaces.design_default_scope_interface import (
    DesignDefaultScopeInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.design_default_scope_guard import DesignDefaultScopeGuard


class DesignDefaultScope(DesignDefaultScopeInterface):
    """The narrowest-scope default for a DESIGN interview question.

    A DESIGN question carries a default the model wrote itself, and "accept the
    defaults" is the designed zero-touch path through the interview. When the same
    model writes both the question and its default, accepting defaults means accepting
    the model's appetite. Measured live on 2026-09-29 (project 9692abab, issue #998, a
    pure insertion into README.md): 22 questions, most of the form "Should we also add
    X?" defaulting to "Yes", grew a table of contents into a generator script, unit
    tests and a CI check -- and the CI change touches `.github/**`, which the delegated
    approver may never approve, so an issue deliverable unattended became one that
    must end at a person.

    The prompt now asks for the narrowest default, but a model can ignore prose. This
    module is the deterministic half: it recognises a yes/no question that proposes a
    new artefact beyond the intake and, when the declared default is not already
    negative, rewrites it to the minimal answer. The rule is deliberately small enough
    to state in one sentence, so every rewrite can be explained from the record alone:

        a yes/no question that proposes to add, include, extend, enforce or automate
        something, naming an artefact the intake does not name, defaults to "No" --
        unless it asks whether to deliver the change the intake asks for.

    The exception is the deliverable itself (measured live on 2026-09-30, project
    893c4fc1, issue #963, again a README insertion): "Should the lane commit the change to
    README.md?" and "Should the lane generate the table of contents using the provided
    Python script ...?" were both declared "No". Declining to commit the requested change is
    not a narrower scope, it is no deliverable, and a script the intake itself supplies is
    part of what it asks for. Those two were the model's own defaults -- the guard never
    rewrites to "Yes" -- but a question of either shape is never narrowed here: one that
    proposes to commit, deliver, apply, push, land or merge *the change* (or edit, fix,
    update ...), and one that proposes to use *the provided* X where X is named in the intake.

    It is conservative by construction. A question about *how* to do what the intake
    asks ("Should the anchor generation follow GitHub's algorithm exactly?") names no
    artefact and is left alone, and so is one about the granularity of the requested
    deliverable ("Do we need to include sub-headings?"): a sub-heading is part of a
    table of contents, not a new thing beside it. A false negative leaves the model's
    default standing, which is where things were before; a false positive only makes a
    proposed default narrower, and a person answering explicitly is never overridden.
    """

    DEFAULT_SCOPE: Final[DefaultScope] = DefaultScope.NARROWEST

    """The default when nothing is declared. Narrowest is safe as a default: it only
ever proposes less work, preserves the model's original, and never overrides an
answer a person gives."""

    NARROWEST_DEFAULT: Final[str] = "No (the intake does not ask for this; out of scope)"

    """The default a scope-widening question is given. Worded for the synthesiser that
reads the ledger next, so the refusal lands as a non-goal rather than a bare "No"."""

    _YES_NO = re.compile(
        r"^\W*(?:should|shall|do|does|did|will|would|can|could|is|are|must|may|need)\b",
        re.IGNORECASE,
    )

    _EXTENSION = re.compile(
        r"\b(?:add(?:s|ed|ing)?|also|additional(?:ly)?|as\s+well|as\s+part\s+of"
        r"|includ(?:e|es|ed|ing)|extend(?:s|ed|ing)?|enforc(?:e|es|ed|ing)"
        r"|automat(?:e|es|ed|ing|ically)|introduc(?:e|es|ed|ing)|creat(?:e|es|ed|ing)"
        r"|commit(?:s|ted|ting)?|integrat(?:e|es|ed|ing)|provid(?:e|es|ed|ing))\b",
        re.IGNORECASE,
    )

    _DELIVERS = re.compile(
        r"\b(?:commit|deliver|apply|push|land|merge|submit|ship)\w*\s+"
        r"(?:the|this|these|that|its|their|our)\s+(?:[\w.`'-]+\s+){0,3}?"
        r"(?:change|changes|edit|edits|fix|fixes|update|updates|insertion|modification"
        r"|modifications|deliverable|diff|patch)\b",
        re.IGNORECASE,
    )

    _PROVIDED = re.compile(
        r"\b(?:use|uses|using|run|runs|running|follow|following|apply|applying|with)\s+"
        r"the\s+(?:provided|given|supplied)\s+((?:[\w.+-]+\s+){0,2}[\w.+-]+)",
        re.IGNORECASE,
    )

    _NOT_NAMES: Final[frozenset[str]] = frozenset({"and", "the", "for", "with", "that", "this"})

    _ARTEFACTS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
        ("test", re.compile(r"\b(?:unit[\s-]?)?tests?\b|\btesting\b", re.IGNORECASE)),
        ("ci", re.compile(r"\bci\b|\bcontinuous\s+integration\b", re.IGNORECASE)),
        ("pipeline", re.compile(r"\bpipelines?\b", re.IGNORECASE)),
        ("workflow", re.compile(r"\bworkflows?\b|\bgithub\s+actions?\b", re.IGNORECASE)),
        ("script", re.compile(r"\bscripts?\b", re.IGNORECASE)),
        ("hook", re.compile(r"\bhooks?\b|\bpre-commit\b", re.IGNORECASE)),
        ("lint", re.compile(r"\blint(?:s|er|ers|ing)?\b", re.IGNORECASE)),
        ("check", re.compile(r"\bchecks?\b", re.IGNORECASE)),
        ("comment", re.compile(r"\bcomments?\b", re.IGNORECASE)),
        ("badge", re.compile(r"\bbadges?\b", re.IGNORECASE)),
        ("changelog", re.compile(r"\bchangelog\b", re.IGNORECASE)),
        ("generator", re.compile(r"\bgenerators?\b", re.IGNORECASE)),
        ("tool", re.compile(r"\btool(?:s|ing)?\b", re.IGNORECASE)),
        ("automation", re.compile(r"\bautomation\b", re.IGNORECASE)),
        ("configuration", re.compile(r"\bconfig(?:uration)?s?\b", re.IGNORECASE)),
        ("dependency", re.compile(r"\bdependenc(?:y|ies)\b|\bpackages?\b", re.IGNORECASE)),
        ("makefile", re.compile(r"\bmakefile\b|\bmake\s+targets?\b", re.IGNORECASE)),
    )

    _NEGATIVE = re.compile(
        r"^\W*(?:no|none|not|never|nothing|neither|false|n/?a|skip|omit|leave|without"
        r"|don'?t|do\s+not|out\s+of\s+scope)\b",
        re.IGNORECASE,
    )

    @classmethod
    @functools.cache
    def design_default_scope(cls) -> DesignDefaultScopeGuard:
        from vibey.domain.engine.services.design_default_scope_guard import DesignDefaultScopeGuard

        return DesignDefaultScopeGuard()

    """The guard every DESIGN interview declares its defaults through. Stateless."""
