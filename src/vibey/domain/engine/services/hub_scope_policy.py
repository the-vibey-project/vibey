# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence

from vibey.domain.engine.models.hub_action import HubAction
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.services.interfaces.hub_scope_policy_interface import (
    HubScopePolicyInterface,
)


class HubScopePolicy(HubScopePolicyInterface):
    """Decides whether a set of granted scopes permits an action. Pure.

    Declared by `interfaces/hub_scope_interface.py::HubScopePolicyInterface`."""

    def permits(self, granted: frozenset[HubScope], action: HubAction) -> bool:
        """True only when `granted` holds the scope `action` needs."""
        from vibey.domain.engine.services.hub_scope_support import HubScopeSupport

        return HubScopeSupport.required_scope()[action] in granted

    def action_for_gate(self, kind: str, options: Sequence[str] = ()) -> HubAction:
        """The action answering a gate of `kind` is: a spending one for the kinds in
        `SPEND_GATE_KINDS` and for the deployment opt-in, which a generic `choice` gate
        carries and only its `options` give away; a plain answer for every other."""
        from vibey.domain.engine.services.hub_scope_support import HubScopeSupport

        spends = kind in HubScopeSupport.SPEND_GATE_KINDS or set(options) == set(
            HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS
        )
        return HubAction.ANSWER_SPEND_GATE if spends else HubAction.ANSWER_GATE

    def reserved(self, capability: str) -> bool:
        """True when `capability` is one the hub never offers (`NEVER_FROM_THE_HUB`)."""
        from vibey.domain.engine.services.hub_scope_support import HubScopeSupport

        return capability in HubScopeSupport.NEVER_FROM_THE_HUB

    @staticmethod
    def command_words(argv: tuple[str, ...]) -> tuple[str, ...]:
        """A vibey command line's command, read after its leading global options (whose
        values are skipped) and up to its first option."""
        words: list[str] = []
        skip = False
        for arg in argv:
            if skip:
                skip = False
            elif arg in ("--log-level", "--log-file"):
                skip = True
            elif not arg.startswith("-"):
                words.append(arg)
            elif words:
                break
        return tuple(words)

    def reserved_command(self, argv: tuple[str, ...]) -> str | None:
        """The `NEVER_FROM_THE_HUB` capability a vibey command line reaches, or None."""
        from vibey.domain.engine.services.hub_scope_support import HubScopeSupport

        words = self.command_words(argv)
        for prefix, capability in HubScopeSupport.RESERVED_COMMANDS.items():
            if words[: len(prefix)] == prefix:
                return capability
        return None

    def scopes_for_command(self, argv: tuple[str, ...]) -> frozenset[HubScope]:
        """Every scope a caller must hold to send `argv` to the workflows: `workflows`, and
        the scope of each action the command performs; every scope for a command
        `COMMAND_ACTIONS` does not name. The longest matching prefix decides."""
        from vibey.domain.engine.services.hub_scope_support import HubScopeSupport

        words = self.command_words(argv)
        matches = [
            p
            for p in HubScopeSupport.command_actions()
            if words[: len(p)] == p and (p or not words)
        ]
        if not matches:
            return frozenset(HubScope)
        prefix = max(matches, key=len)
        if prefix in HubScopeSupport.READ_COMMANDS and not self._only_safe_options(
            argv, HubScopeSupport.READ_COMMANDS[prefix]
        ):
            return frozenset(HubScope)
        actions = HubScopeSupport.command_actions()[prefix]
        return frozenset(
            {HubScope.WORKFLOWS} | {HubScopeSupport.required_scope()[a] for a in actions}
        )

    def _only_safe_options(self, argv: tuple[str, ...], safe: frozenset[str]) -> bool:
        """True when every option after the command is `--help` or one of `safe`. An option's
        `=value` is set aside; any token that is not exactly a declared option (`-n5`) is
        not one of them."""
        words = self.command_words(argv)
        if not words:
            return True
        after = argv[argv.index(words[-1]) + 1 :]
        return all(
            arg.split("=", 1)[0] in safe | {"--help"} for arg in after if arg.startswith("-")
        )

    def parse(self, values: frozenset[str]) -> frozenset[HubScope]:
        """The scopes `values` names. An unknown name raises `ValueError`: a grant that
        names a scope this version does not know is refused, never read as a narrower one."""
        return frozenset(HubScope(value) for value in values)
