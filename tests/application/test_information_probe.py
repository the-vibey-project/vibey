# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The information probe: are the cycle's specification and declared secrets at hand (#787)."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

from tests.fakes.design import InMemoryDesignSpecRepository
from tests.fakes.projects import InMemoryProjectRepository
from vibey.application.engine.services.information_probe import InformationProbe
from vibey.application.engine.services.interfaces.feasibility_probe_interface import (
    FeasibilityProbeInterface,
)
from vibey.application.engine.services.interfaces.information_probe_interface import (
    InformationProbeInterface,
)
from vibey.application.engine.services.interfaces.secrets_port_interface import SecretsPortInterface
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.infrastructure.engine.services.in_memory_secrets import InMemorySecrets

SPEC = DesignSpec(
    objective="greet",
    constraints=(),
    non_goals=(),
    criteria=(),
    nfrs=(),
    walking_skeleton="hello",
)
_PATHS = {Phase.DESIGN: (Phase.DESIGN,), Phase.BUILD: (Phase.DESIGN, Phase.BUILD)}


class _UnreachableSecrets(SecretsPortInterface):
    async def get_secret(self, key: str) -> str:
        raise RuntimeError("OpenBao API error 503: Service Unavailable")

    async def set_secret(self, key: str, value: str) -> None:
        raise RuntimeError("OpenBao API error 503: Service Unavailable")


async def _project(
    projects: InMemoryProjectRepository, path: Path, phase: Phase = Phase.BUILD
) -> UUID:
    record = await projects.create("greeter", path, max_cycles=3, config={})
    current = record.phase
    for step in _PATHS[phase]:
        await projects.transition(record.project_id, expected=current, to=step)
        current = step
    return record.project_id


async def _setup(
    path: Path, *, phase: Phase = Phase.BUILD, spec: bool = True
) -> tuple[InMemoryProjectRepository, InMemoryDesignSpecRepository, UUID]:
    projects = InMemoryProjectRepository()
    specs = InMemoryDesignSpecRepository()
    project_id = await _project(projects, path, phase)
    if spec:
        await specs.save(project_id, 1, SPEC)
    return projects, specs, project_id


async def test_a_stored_spec_with_no_declared_secrets_is_at_hand(tmp_path: Path) -> None:
    projects, specs, project_id = await _setup(tmp_path)
    probe = InformationProbe(projects=projects, specs=specs, secrets=InMemorySecrets())

    (reading,) = await probe.read(project_id)

    assert (reading.material, reading.prop, reading.value) == ("information", "availability", 1.0)
    assert "no required secrets declared ([secrets] required)" in reading.source


async def test_a_missing_spec_is_a_measured_shortfall(tmp_path: Path) -> None:
    projects, specs, project_id = await _setup(tmp_path, spec=False)
    probe = InformationProbe(projects=projects, specs=specs, secrets=InMemorySecrets())

    (reading,) = await probe.read(project_id)

    assert reading.value == 0.0
    assert reading.source.startswith("Run DESIGN for cycle 1")


async def test_a_missing_required_secret_is_a_measured_shortfall(tmp_path: Path) -> None:
    projects, specs, project_id = await _setup(tmp_path)
    secrets = InMemorySecrets()
    await secrets.set_secret("forge-token", "s3cret-value")
    probe = InformationProbe(
        projects=projects,
        specs=specs,
        secrets=secrets,
        required_secrets=("forge-token", "openbao-root"),
    )

    (reading,) = await probe.read(project_id)

    assert reading.value == 0.0
    assert "openbao-root" in reading.source
    assert "s3cret-value" not in reading.source


async def test_every_required_secret_present_is_at_hand(tmp_path: Path) -> None:
    projects, specs, project_id = await _setup(tmp_path)
    secrets = InMemorySecrets()
    await secrets.set_secret("a", "s3cret-a")
    await secrets.set_secret("b", "s3cret-b")
    probe = InformationProbe(
        projects=projects, specs=specs, secrets=secrets, required_secrets=("a", "b")
    )

    (reading,) = await probe.read(project_id)

    assert reading.value == 1.0
    assert "2 required secret(s) present" in reading.source
    assert "s3cret" not in reading.source


async def test_an_unreadable_secrets_manager_leaves_it_unknown(tmp_path: Path) -> None:
    projects, specs, project_id = await _setup(tmp_path)
    probe = InformationProbe(
        projects=projects,
        specs=specs,
        secrets=_UnreachableSecrets(),
        required_secrets=("forge-token",),
    )

    (reading,) = await probe.read(project_id)

    assert reading.value is None
    assert "could not be read" in reading.source
    assert "forge-token" in reading.source


async def test_a_missing_secret_outranks_an_unreadable_one(tmp_path: Path) -> None:
    class _Mixed(InMemorySecrets):
        async def get_secret(self, key: str) -> str:
            if key == "unreadable":
                raise OSError("connection refused")
            return await super().get_secret(key)

    projects, specs, project_id = await _setup(tmp_path)
    probe = InformationProbe(
        projects=projects,
        specs=specs,
        secrets=_Mixed(),
        required_secrets=("unreadable", "absent"),
    )

    (reading,) = await probe.read(project_id)

    assert reading.value == 0.0
    assert "absent" in reading.source
    assert "unreadable" not in reading.source


async def test_before_build_the_spec_is_not_yet_due(tmp_path: Path) -> None:
    projects, specs, project_id = await _setup(tmp_path, phase=Phase.DESIGN, spec=False)
    probe = InformationProbe(projects=projects, specs=specs, secrets=InMemorySecrets())

    (reading,) = await probe.read(project_id)

    assert reading.value is None
    assert "measured from BUILD on" in reading.source


async def test_an_unknown_project_is_unmeasured() -> None:
    probe = InformationProbe(
        projects=InMemoryProjectRepository(),
        specs=InMemoryDesignSpecRepository(),
        secrets=InMemorySecrets(),
    )

    (reading,) = await probe.read(uuid4())

    assert reading.value is None
    assert "is not in the project store" in reading.source


async def test_the_spec_phases_are_a_constructor_argument(tmp_path: Path) -> None:
    projects, specs, project_id = await _setup(tmp_path, phase=Phase.DESIGN)
    probe = InformationProbe(
        projects=projects,
        specs=specs,
        secrets=InMemorySecrets(),
        spec_phases=frozenset({Phase.DESIGN}),
    )

    (reading,) = await probe.read(project_id)

    assert reading.value == 1.0


async def test_the_probe_satisfies_its_ports() -> None:
    probe = InformationProbe(
        projects=InMemoryProjectRepository(),
        specs=InMemoryDesignSpecRepository(),
        secrets=InMemorySecrets(),
    )

    assert isinstance(probe, InformationProbeInterface)
    assert isinstance(probe, FeasibilityProbeInterface)
