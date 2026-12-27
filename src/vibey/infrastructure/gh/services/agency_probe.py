# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The agency material, read through the forge adapter before a run (#784, #134).

It asks the forge whether this identity may merge into each branch a merge stage on the
path merges into, whether it may push (`[estimate] push_stages`), whether it may bypass the
rules there, and which scopes its token holds. Whether the checkout may be written
(`[estimate] write_stages`) is read on this machine. Deployment credentials are not read, so
a path with a stage none of those describe stays unknown unless a right is measured absent.
Ruleset bypass is reported in the source and never changes the number. Paid credit is
agency too, but it is the conductor's engine-health record and is not read here, and the
source says so.

A forge on this machine (a loopback `[platform] host`) is asked even offline; any other
forge only when the estimate is online. The local write check runs either way.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from pathlib import Path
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
    """Reads `agency.availability`. Construction reads nothing."""

    _UNREAD_AGENCY = "(deployment credentials)"
    _PAID_CREDIT = "paid credit is read by the conductor's preflight, not by vibey-gh"

    def __init__(
        self,
        cfg: GhConfig,
        *,
        forge: ForgeAdapterInterface | None = None,
        writable: Callable[[Path], bool] | None = None,
    ) -> None:
        self._cfg = cfg
        self._forge = forge
        self._writable = writable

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
        estimate = self._cfg.estimate
        roles = dict(estimate.merge_stages)
        merging = [name for name in needing if name in roles]
        pushing = [name for name in needing if name in estimate.push_stages]
        writing = [name for name in needing if name in estimate.write_stages]
        read = {*merging, *pushing, *writing}
        others = [name for name in needing if name not in read]

        write_held: bool | None = None
        write_text = ""
        if writing:
            root = self._cfg.root
            write_held = (self._writable or self._may_write)(root)
            write_text = f"the checkout at {root} is {'' if write_held else 'not '}writable"
        if not merging and not pushing:
            return self._local_only(write_held, write_text, others, at)

        cfg = self._cfg
        host = cfg.platform.host
        local = bool(host) and OperationEstimator.is_local(f"https://{host}")
        if offline and not local:
            unread_forge = (
                f"not read: the forge ({cfg.platform.kind} at {host or 'its default host'}) is"
                " not on this machine and the estimate is offline (pass --online, or set"
                " [estimate] offline = false)"
            )
            parts = [write_text, unread_forge] if writing else [unread_forge]
            return self._coordinate(0.0 if write_held is False else None, "; ".join(parts), at)
        forge = self._forge if self._forge is not None else ForgeSelector().select(cfg)
        branches = dict.fromkeys(
            cfg.integration_branch if roles[name] == "integration" else cfg.release_branch
            for name in merging
        )
        asked = dict.fromkeys([*branches, *([cfg.integration_branch] if pushing else [])])

        held: list[str] = []
        missing: list[str] = []
        unread: list[str] = []
        notes: list[str] = []
        push_held: bool | None = None
        for branch in asked:
            access, problem = forge.branch_access(branch)
            if access is None:
                unread.append(f"{branch}: {problem or 'the forge has no such branch'}")
                continue
            if pushing and branch == cfg.integration_branch:
                push_held = access.can_push
            if branch not in branches:
                continue
            if access.can_merge is True:
                held.append(branch)
            elif access.can_merge is False:
                missing.append(branch)
            else:
                unread.append(f"{branch}: the forge did not say whether this identity may merge")
            notes.append(self.bypass_note(access))

        scopes, scope_problem = forge.token_scopes()
        if scope_problem:
            scope_text = f"token scopes not read: {scope_problem}"
        elif scopes is None:
            scope_text = "the token publishes no scope list"
        else:
            scope_text = f"token scopes: {', '.join(sorted(scopes)) or 'none'}"
        required = estimate.required_token_scopes
        lacking: list[str] = []
        if required and scopes is not None and not scope_problem:
            lacking = sorted(set(required) - scopes)
        scopes_unread = bool(required) and (bool(scope_problem) or scopes is None)

        value: float | None = 1.0
        only_others = False
        if lacking or write_held is False or (pushing and push_held is False):
            value = 0.0
        elif missing:
            value = round(len(held) / len(branches), 4)
        elif unread or scopes_unread or (pushing and push_held is None):
            value = None
        elif others:
            value = None
            only_others = True

        parts = []
        if lacking:
            parts.append(f"the token lacks required scope(s) {', '.join(lacking)}")
        if merging:
            parts.append(f"merge rights held on {', '.join(held) or 'no branch'}")
        if missing:
            parts.append(f"absent on {', '.join(missing)}")
        if pushing:
            stated = {True: "held", False: "absent", None: "not stated"}[push_held]
            parts.append(f"push rights {stated}")
        if writing:
            parts.append(write_text)
        parts.extend(f"not read: {entry}" for entry in unread)
        if scopes_unread:
            parts.append("required scopes could not be checked")
        if only_others:
            parts.append(self._unread_stages(others))
        parts.extend(notes)
        parts.append(scope_text)
        parts.append(self._PAID_CREDIT)
        return self._coordinate(value, "; ".join(parts), at)

    def _local_only(
        self, write_held: bool | None, write_text: str, others: Sequence[str], at: float
    ) -> tuple[Coordinate]:
        """The reading for a path that neither merges nor pushes: the forge is not asked."""
        if write_held is None:
            return self._coordinate(None, self._unread_stages(others), at)
        parts = [write_text]
        value: float | None = 1.0
        if not write_held:
            value = 0.0
        elif others:
            value = None
            parts.append(self._unread_stages(others))
        parts.append(self._PAID_CREDIT)
        return self._coordinate(value, "; ".join(parts), at)

    def _unread_stages(self, others: Sequence[str]) -> str:
        return f"{', '.join(others)} need agency vibey-gh does not read {self._UNREAD_AGENCY}"

    @staticmethod
    def _may_write(root: Path) -> bool:
        return os.access(root, os.W_OK)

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
