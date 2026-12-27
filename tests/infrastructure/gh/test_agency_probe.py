# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`AgencyProbe`: the agency material as the forge states it (#784)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.infrastructure.gh.models.branch_access import BranchAccess
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.agency_probe import AgencyProbe
from vibey.infrastructure.gh.services.feasibility_evaluator import FeasibilityEvaluator
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.agency_probe_interface import (
    AgencyProbeInterface,
)
from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)
from vibey.infrastructure.gh.services.pipeline import Pipeline
from vibey.infrastructure.gh.services.platform_config import PlatformConfig
from vibey.infrastructure.gh.services.state_vector import StateVector

PAID = "paid credit is read by the conductor's preflight, not by vibey-gh"


def access(
    branch: str, merge: bool | None = True, rules: bool = True, bypass: bool | None = None
) -> BranchAccess:
    return BranchAccess(branch, merge, rules, bypass, "stated by the test")


def forge(
    scopes: tuple[frozenset[str] | None, str] = (frozenset({"repo", "workflow"}), ""),
    **by_branch: BranchAccess,
) -> RecordingForge:
    return RecordingForge(
        branch_access=lambda branch: (by_branch.get(branch), ""), token_scopes=scopes
    )


def read(
    cfg: GhConfig, f: RecordingForge, start: str, operation: str, *, offline: bool = False
) -> Coordinate:
    (coordinate,) = AgencyProbe(cfg, forge=f).measure(
        Pipeline().path(operation, start), offline=offline, at=1.0
    )
    return coordinate


def test_the_probe_declares_its_seams(tmp_path: Path) -> None:
    probe = AgencyProbe(GhConfig(root=tmp_path))

    assert isinstance(probe, AgencyProbeInterface)
    assert isinstance(probe, MaterialProbeInterface)


def test_a_path_that_needs_no_agency_says_nothing(tmp_path: Path) -> None:
    f = forge()

    found = AgencyProbe(GhConfig(root=tmp_path), forge=f).measure(
        Pipeline().path("interview", "interview"), offline=False, at=1.0
    )

    assert found == ()
    assert f.calls == []


def test_offline_never_asks_a_remote_forge(tmp_path: Path) -> None:
    f = forge()

    found = read(GhConfig(root=tmp_path), f, "main", "main", offline=True)

    assert (found.material, found.prop, found.value) == ("agency", "availability", None)
    assert found.source == (
        "not read: the forge (forgejo at its default host) is not on this machine and the"
        " estimate is offline (pass --online, or set [estimate] offline = false)"
    )
    assert f.calls == []


def test_a_forge_on_this_machine_is_asked_even_offline(tmp_path: Path) -> None:
    cfg = GhConfig(root=tmp_path, platform=PlatformConfig(kind="forgejo", host="localhost:3000"))
    f = forge(main=access("main"))

    assert read(cfg, f, "main", "main", offline=True).value == 1.0
    assert ("branch_access", "main") in f.calls


def test_merge_rights_on_every_merge_branch_make_agency_available(tmp_path: Path) -> None:
    f = forge(main=access("main", bypass=True))

    found = read(GhConfig(root=tmp_path), f, "main", "main")

    assert found.value == 1.0
    assert found.measured_at == 1.0
    assert "merge rights held on main" in found.source
    assert "ruleset bypass present on main" in found.source
    assert "token scopes: repo, workflow" in found.source
    assert found.source.endswith(PAID)


def test_a_missing_merge_right_blocks_the_path_and_is_reported_first(tmp_path: Path) -> None:
    f = forge(develop=access("develop"), main=access("main", merge=False, bypass=False))
    stages = Pipeline().path("main", "develop")

    found = AgencyProbe(GhConfig(root=tmp_path), forge=f).measure(stages, offline=False, at=1.0)

    (coordinate,) = found
    assert coordinate.value == 0.5
    assert "absent on main" in coordinate.source
    assert "rules on main can refuse a merge this identity cannot bypass" in coordinate.source
    verdict = FeasibilityEvaluator().evaluate(
        StateVector.unknown().with_measurements(found), stages
    )
    assert (verdict.verdict, verdict.blocked_at) == ("no", "develop")
    assert verdict.shortfalls[0].name == "agency.availability"


def test_other_agency_stages_leave_it_unknown_even_when_every_right_is_held(
    tmp_path: Path,
) -> None:
    f = forge(develop=access("develop"))

    found = read(GhConfig(root=tmp_path), f, "develop", "develop-deployment")

    assert found.value is None
    assert "develop-deployment need agency vibey-gh does not read" in found.source


def test_a_path_with_no_merge_stage_says_so_and_asks_nothing(tmp_path: Path) -> None:
    f = forge()

    found = read(GhConfig(root=tmp_path), f, "install", "install")

    assert found.value == 1.0
    assert found.source == f"the checkout at {tmp_path} is writable; {PAID}"
    assert f.calls == []


def test_an_unwritable_checkout_reads_zero_even_offline(tmp_path: Path) -> None:
    probe = AgencyProbe(GhConfig(root=tmp_path), forge=forge(), writable=lambda _: False)

    (alone,) = probe.measure(Pipeline().path("install", "install"), offline=True, at=1.0)
    (whole,) = probe.measure(Pipeline().path("develop", "install"), offline=True, at=1.0)

    assert (alone.value, whole.value) == (0.0, 0.0)
    assert f"the checkout at {tmp_path} is not writable" in whole.source
    assert "the estimate is offline" in whole.source


def test_a_stage_nothing_reads_stays_unknown_and_is_named(tmp_path: Path) -> None:
    f = forge()

    deploy = read(GhConfig(root=tmp_path), f, "develop-deployment", "develop-deployment")
    both = AgencyProbe(GhConfig(root=tmp_path), forge=f).measure(
        Pipeline().path("interview", "install")
        + Pipeline().path("develop-deployment", "develop-deployment"),
        offline=False,
        at=1.0,
    )[0]

    assert deploy.value is None
    assert deploy.source == (
        "develop-deployment need agency vibey-gh does not read (deployment credentials)"
    )
    assert both.value is None
    assert "is writable; develop-deployment need agency" in both.source
    assert f.calls == []


@pytest.mark.parametrize(
    ("can_push", "value", "said"),
    [(True, 1.0, "held"), (False, 0.0, "absent"), (None, None, "not stated")],
)
def test_a_path_up_to_develop_reads_merge_push_and_write(
    tmp_path: Path, can_push: bool | None, value: float | None, said: str
) -> None:
    f = forge(develop=replace(access("develop"), can_push=can_push))

    found = read(GhConfig(root=tmp_path), f, "install", "develop")

    assert found.value == value
    assert f"push rights {said}" in found.source
    assert f"the checkout at {tmp_path} is writable" in found.source


def test_a_pushing_stage_asks_the_integration_branch_for_nothing_else(tmp_path: Path) -> None:
    f = forge(develop=replace(access("develop", merge=False), can_push=True))

    found = read(GhConfig(root=tmp_path), f, "feature-branch", "feature-branch")

    assert found.value == 1.0
    assert "merge rights" not in found.source
    assert "push rights held" in found.source


def test_the_push_and_write_stages_are_configuration(tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text(
        '[estimate]\npush_stages = ["build"]\nwrite_stages = []\n', encoding="utf-8"
    )

    loaded = InfrastructureGhConfig.load_config(tmp_path).estimate

    assert (loaded.push_stages, loaded.write_stages) == (("build",), ())
    assert EstimateConfig().push_stages == ("feature-branch",)
    assert EstimateConfig().write_stages == ("install",)
    with pytest.raises(ValueError, match="entries must be unique"):
        EstimateConfig(push_stages=("a", "a"))


def test_one_branch_is_asked_once_however_many_stages_merge_into_it(tmp_path: Path) -> None:
    cfg = GhConfig(
        root=tmp_path,
        estimate=EstimateConfig(merge_stages=(("develop", "integration"), ("main", "integration"))),
    )
    f = forge(develop=access("develop"))

    read(cfg, f, "develop", "main")

    assert [call for call in f.calls if call[0] == "branch_access"] == [
        ("branch_access", "develop")
    ]


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ((None, "boom"), "not read: main: boom"),
        ((None, ""), "not read: main: the forge has no such branch"),
        (
            (access("main", merge=None), ""),
            "not read: main: the forge did not say whether this identity may merge",
        ),
    ],
)
def test_what_the_forge_could_not_say_is_unknown(
    tmp_path: Path, answer: tuple[BranchAccess | None, str], expected: str
) -> None:
    f = RecordingForge(branch_access=answer, token_scopes=(frozenset(), ""))

    found = read(GhConfig(root=tmp_path), f, "main", "main")

    assert found.value is None
    assert expected in found.source
    assert "token scopes: none" in found.source


def test_a_token_lacking_a_required_scope_reads_zero(tmp_path: Path) -> None:
    cfg = GhConfig(
        root=tmp_path, estimate=EstimateConfig(required_token_scopes=("repo", "admin:org"))
    )

    lacking = read(cfg, forge(main=access("main")), "main", "main")
    unlisted = read(cfg, forge((None, ""), main=access("main")), "main", "main")
    unsupported = read(
        cfg,
        forge((None, "forgejo does not support token_scopes: x"), main=access("main")),
        "main",
        "main",
    )

    assert lacking.value == 0.0
    assert lacking.source.startswith("the token lacks required scope(s) admin:org")
    assert unlisted.value is None
    assert "required scopes could not be checked" in unlisted.source
    assert "the token publishes no scope list" in unlisted.source
    assert unsupported.value is None
    assert "token scopes not read: forgejo does not support token_scopes: x" in unsupported.source


def test_bypass_is_reported_but_never_invented() -> None:
    notes = [
        AgencyProbe.bypass_note(found)
        for found in (
            access("b", rules=False),
            access("b", bypass=True),
            access("b", bypass=False),
            access("b"),
        )
    ]

    assert notes == [
        "no rules govern b",
        "ruleset bypass present on b",
        "rules on b can refuse a merge this identity cannot bypass",
        "bypass on b not stated (stated by the test)",
    ]


def test_an_unreachable_forge_on_this_machine_is_unknown(tmp_path: Path) -> None:
    cfg = GhConfig(
        root=tmp_path,
        platform=PlatformConfig(kind="forgejo", host="127.0.0.1:9", repository="o/r"),
    )

    (found,) = AgencyProbe(cfg).measure(Pipeline().path("main", "main"), offline=True, at=1.0)

    assert found.value is None
    assert "not read: main: Forgejo transport failure" in found.source


def test_the_merge_stages_and_scopes_are_configuration(tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text(
        '[estimate]\nrequired_token_scopes = ["repo"]\n'
        '[estimate.merge_stages]\ndevelop = "integration"\nrelease-candidate = "release"\n',
        encoding="utf-8",
    )

    loaded = InfrastructureGhConfig.load_config(tmp_path).estimate

    assert loaded.merge_stages == (("develop", "integration"), ("release-candidate", "release"))
    assert loaded.required_token_scopes == ("repo",)
    assert EstimateConfig().merge_stages == (("develop", "integration"), ("main", "release"))
    assert EstimateConfig().required_token_scopes == ()


def test_malformed_agency_configuration_is_refused() -> None:
    with pytest.raises(ValueError, match="must be 'integration' or 'release'"):
        EstimateConfig(merge_stages=(("develop", "trunk"),))
    with pytest.raises(TypeError, match="estimate.merge_stages must be a table"):
        EstimateConfig.from_table({"merge_stages": "x"})
    with pytest.raises(ValueError, match="entries must be unique"):
        EstimateConfig(required_token_scopes=("repo", "repo"))
    with pytest.raises(ValueError, match="entries must be unique"):
        EstimateConfig(merge_stages=(("main", "release"), ("main", "release")))
