# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re

from vibey.domain.engine.models.default_scope import DefaultScope
from vibey.domain.engine.models.scope_classification import ScopeClassification
from vibey.domain.engine.models.scoped_default import ScopedDefault
from vibey.domain.engine.services.interfaces.design_default_scope_guard_interface import (
    DesignDefaultScopeGuardInterface,
)


class DesignDefaultScopeGuard(DesignDefaultScopeGuardInterface):
    """Rewrites a scope-widening question's affirmative default to the minimal one.

    Pure and stateless: the question, the model's default, the intake text and the
    declared policy in; the default to record out.
    """

    def classify(self, question: str, *, intake: str) -> ScopeClassification:
        from vibey.domain.engine.services.design_default_scope import DesignDefaultScope

        named = tuple(
            name for name, pattern in DesignDefaultScope._ARTEFACTS if pattern.search(question)
        )
        return ScopeClassification(
            yes_no=DesignDefaultScope._YES_NO.search(question) is not None,
            extends=DesignDefaultScope._EXTENSION.search(question) is not None,
            artefacts=named,
            beyond_intake=tuple(
                name
                for name, pattern in DesignDefaultScope._ARTEFACTS
                if name in named and not pattern.search(intake)
            ),
            delivers=self._delivers(question, intake=intake),
        )

    @staticmethod
    def _delivers(question: str, *, intake: str) -> bool:
        """Whether the question asks to deliver the requested change, or to use a thing
        the intake names as provided -- any significant word after "the provided" that
        the intake also contains."""
        from vibey.domain.engine.services.design_default_scope import DesignDefaultScope

        if DesignDefaultScope._DELIVERS.search(question):
            return True
        provided = (
            word
            for match in DesignDefaultScope._PROVIDED.finditer(question)
            for word in re.findall(r"[A-Za-z][\w+-]*", match.group(1))
            if len(word) > 2 and word.lower() not in DesignDefaultScope._NOT_NAMES
        )
        return any(re.search(rf"\b{re.escape(word)}\b", intake, re.IGNORECASE) for word in provided)

    def declines(self, default: str) -> bool:
        from vibey.domain.engine.services.design_default_scope import DesignDefaultScope

        return DesignDefaultScope._NEGATIVE.search(default) is not None

    def scope(
        self, question: str, default: str, *, intake: str, policy: DefaultScope
    ) -> ScopedDefault:
        from vibey.domain.engine.services.design_default_scope import DesignDefaultScope

        if policy is DefaultScope.MODEL or self.declines(default):
            return ScopedDefault(default=default)
        found = self.classify(question, intake=intake)
        if not found.widening:
            return ScopedDefault(default=default)
        return ScopedDefault(
            default=DesignDefaultScope.NARROWEST_DEFAULT,
            model_default=default,
            reason=(
                "narrowest-scope default: the question proposes "
                f"{', '.join(found.beyond_intake)}, which the intake does not ask for, "
                f"so the model's default {default!r} was narrowed"
            ),
        )
