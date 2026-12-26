# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The agency material, read through the forge adapter before a run (#784, #134).

It asks the forge whether this identity may merge into each branch a merge stage on the
path merges into, whether it may bypass the rules there, and which scopes its token holds.
Ruleset bypass is reported in the source and never changes the number. Paid credit is
agency too, but it is the conductor's engine-health record and is not read here, and the
source says so.

A forge on this machine (a loopback `[platform] host`) is asked even offline; any other
forge only when the estimate is online.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.interfaces.agency_probe_interface import (
    AgencyProbeInterface,
)
from vibey.infrastructure.gh.services.operation_estimator import OperationEstimator

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.branch_access import BranchAccess
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.stage_interface import StageInterface


class AgencyProbe(AgencyProbeInterface):
    """Reads `agency.availability` from the forge. Construction reads nothing."""

    _UNREAD_AGENCY = "(push, deployment credentials, local write)"
    _PAID_CREDIT = "paid credit is read by the conductor's preflight, not by vibey-gh"

    def __init__(self, cfg: GhConfig, *, forge: ForgeAdapterInterface | None = None) -> None:
        self._cfg = cfg
        self._forge = forge

    def measure(
        self, stages: Sequence[StageInterface], *, offline: bool, at: float
    ) -> tuple[Coordinate, ...]:
        needing = [
            stage.name
            for stage in stages
            if any(
                need.material == "agency" and need.prop == "availability"
                for need in stage.requirements
            )
        ]
        if not needing:
            return ()
        cfg = self._cfg
        host = cfg.platform.host
        local = bool(host) and OperationEstimator.is_local(f"https://{host}")
        if offline and not local:
            return self._coordinate(
                None,
                f"not read: the forge ({cfg.platform.kind} at {host or 'its default host'}) is"
                " not on this machine and the estimate is offline (pass --online, or set"
                " [estimate] offline = false)",
                at,
            )
        roles = dict(cfg.estimate.merge_stages)
        merging = [name for name in needing if name in roles]
        others = [name for name in needing if name not in roles]
        if not merging:
            return self._coordinate(
                None,
                f"no merge stage on this path; {', '.join(others)} need agency vibey-gh does not"
                f" read {self._UNREAD_AGENCY}",
                at,
            )
        forge = self._forge if self._forge is not None else ForgeSelector().select(cfg)
        branches = dict.fromkeys(
            cfg.integration_branch if roles[name] == "integration" else cfg.release_branch
            for name in merging
        )

        held: list[str] = []
        missing: list[str] = []
        unread: list[str] = []
        notes: list[str] = []
        for branch in branches:
            access, problem = forge.branch_access(branch)
            if problem:
                unread.append(f"{branch}: {problem}")
            elif access is None:
                unread.append(f"{branch}: the forge has no such branch")
            elif access.can_merge is True:
                held.append(branch)
            elif access.can_merge is False:
                missing.append(branch)
            else:
                unread.append(f"{branch}: the forge did not say whether this identity may merge")
            if access is not None:
                notes.append(self.bypass_note(access))

        scopes, scope_problem = forge.token_scopes()
        if scope_problem:
            scope_text = f"token scopes not read: {scope_problem}"
        elif scopes is None:
            scope_text = "the token publishes no scope list"
        else:
            scope_text = f"token scopes: {', '.join(sorted(scopes)) or 'none'}"
        required = cfg.estimate.required_token_scopes
        lacking: list[str] = []
        if required and scopes is not None and not scope_problem:
            lacking = sorted(set(required) - scopes)
        scopes_unread = bool(required) and (bool(scope_problem) or scopes is None)

        value: float | None = 1.0
        only_others = False
        if lacking:
            value = 0.0
        elif missing:
            value = round(len(held) / len(branches), 4)
        elif unread or scopes_unread:
            value = None
        elif others:
            value = None
            only_others = True

        parts: list[str] = []
        if lacking:
            parts.append(f"the token lacks required scope(s) {', '.join(lacking)}")
        parts.append(f"merge rights held on {', '.join(held) or 'no branch'}")
        if missing:
            parts.append(f"absent on {', '.join(missing)}")
        parts.extend(f"not read: {entry}" for entry in unread)
        if scopes_unread:
            parts.append("required scopes could not be checked")
        if only_others:
            parts.append(
                f"{', '.join(others)} also need agency vibey-gh does not read {self._UNREAD_AGENCY}"
            )
        parts.extend(notes)
        parts.append(scope_text)
        parts.append(self._PAID_CREDIT)
        return self._coordinate(value, "; ".join(parts), at)

    @staticmethod
    def bypass_note(access: BranchAccess) -> str:
        """What `access` states about bypassing the rules on its branch."""
        if access.rules_apply is False:
            return f"no rules govern {access.branch}"
        if access.can_bypass is True:
            return f"ruleset bypass present on {access.branch}"
        if access.can_bypass is False:
            return f"rules on {access.branch} can refuse a merge this identity cannot bypass"
        return f"bypass on {access.branch} not stated ({access.basis})"

    @staticmethod
    def _coordinate(value: float | None, source: str, at: float) -> tuple[Coordinate]:
        return (Coordinate("agency", "availability", value, source, at),)
