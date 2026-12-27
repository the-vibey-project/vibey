# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.run_profile import RunProfile
from vibey.domain.engine.services.interfaces.run_profile_digest_interface import (
    RunProfileDigestInterface,
)
from vibey.domain.engine.services.run_profile_digest import RunProfileDigest
from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation
from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.interfaces.engine_environment_policy_interface import (
    EngineEnvironmentPolicyInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_run_profiles_interface import (
    LoopRunProfilesInterface,
)


class LoopRunProfiles(LoopRunProfilesInterface):
    """The profiles a loop service declares, read once when it is composed, so a malformed
    one stops the service at start (ADR-0139, 12.h)."""

    def __init__(
        self,
        profiles: Mapping[str, RunProfile],
        *,
        runner: EgressGateLifecycle.DockerRunner | None = None,
        digest: RunProfileDigestInterface | None = None,
    ) -> None:
        digest = digest or RunProfileDigest()
        self._digests: dict[str, str] = {}
        self._policies: dict[str, EngineEnvironmentPolicyInterface] = {}
        self._launchers: dict[str, EngineLauncherInterface | None] = {}
        for name, profile in profiles.items():
            record: dict[str, object] = {"engine_environment": dict(profile.engine_environment)}
            if profile.isolation:
                record["isolation"] = dict(profile.isolation)
            self._policies[name] = EngineEnvironmentPolicy.from_config(record)
            self._launchers[name] = ContainerIsolation.from_config(record, runner=runner).launcher
            self._digests[name] = digest.digest(profile.isolation, profile.engine_environment)
        self._default = EngineEnvironmentPolicy()

    def reason_to_reject(self, request: RunRequest) -> str | None:
        if request.profile is None:
            return None
        if request.profile not in self._digests:
            return f"this loop declares no profile {request.profile!r}"
        if request.profile_digest != self._digests[request.profile]:
            return (
                f"profile {request.profile!r} of this loop does not declare what the project "
                "declares: make [loop_services.profiles] match the project's isolation and "
                "engine_environment"
            )
        return None

    def environment_for(self, request: RunRequest) -> EngineEnvironmentPolicyInterface:
        return self._default if request.profile is None else self._policies[request.profile]

    def launcher_for(self, request: RunRequest) -> EngineLauncherInterface | None:
        return None if request.profile is None else self._launchers[request.profile]
