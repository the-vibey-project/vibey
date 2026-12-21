# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re

from vibey.domain.engine.models.searxng_provision import SearxngProvision
from vibey.domain.engine.models.supervisor import Supervisor
from vibey.domain.engine.services.interfaces.searxng_plan_interface import SearxngPlanInterface
from vibey.domain.engine.services.searxng import Searxng


class SearxngPlan(SearxngPlanInterface):
    """Declared by `interfaces/searxng_interface.py::SearxngPlanInterface`.

    `pinned` is the one image it accepts (`SEARXNG_IMAGE`); `prefix` names the containers (a test
    run against a real runtime uses its own, so it never touches the person's); `runtime_dirs`
    are the folders a runtime may be in (every platform's trusted folders by default)."""

    def __init__(
        self,
        *,
        pinned: str = Searxng.SEARXNG_IMAGE,
        prefix: str = Searxng.CONTAINER_PREFIX,
        runtime_dirs: tuple[str, ...] | None = None,
    ) -> None:
        if not Searxng.IMAGE_REF.fullmatch(pinned):
            raise ValueError("the pinned image must be docker.io/searxng/searxng by its digest")
        if not Supervisor.LABEL.fullmatch(prefix):
            raise ValueError("a container prefix must be letters, digits, '.', '_' or '-'")
        self._pinned = pinned
        self._prefix = prefix
        self._runtime_dirs = frozenset(
            runtime_dirs
            if runtime_dirs is not None
            else (folder for dirs in Searxng.TRUSTED_RUNTIME_DIRS.values() for folder in dirs)
        )

    def check(self, provision: SearxngProvision) -> None:
        self._image(provision.image)
        self._installed(provision)

    def _installed(self, provision: SearxngProvision) -> None:
        """Every check but the pinned image's equality: what a record of an earlier pin holds."""
        if not isinstance(provision.image, str) or not Searxng.IMAGE_REF.fullmatch(provision.image):
            raise ValueError("the image must be docker.io/searxng/searxng pinned by its digest")
        self._runtime(provision.runtime)
        port = provision.port
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("the port must be a whole number from 1 to 65535")
        if not isinstance(provision.marker, str) or not Searxng.MARKER.fullmatch(provision.marker):
            raise ValueError("the marker must be vibey- and 32 lower-case hex digits")
        if not isinstance(provision.label, str) or not Supervisor.LABEL.fullmatch(provision.label):
            raise ValueError("the label must be letters, digits, '.', '_' or '-'")

    def record(self, provision: SearxngProvision) -> dict[str, object]:
        self.check(provision)
        return {
            "image": provision.image,
            "port": provision.port,
            "marker": provision.marker,
            "label": provision.label,
            "runtime": provision.runtime,
        }

    def parse(self, data: object) -> SearxngProvision:
        provision = self.parse_installed(data)
        self._image(provision.image)
        return provision

    def parse_installed(self, data: object) -> SearxngProvision:
        if not isinstance(data, dict):
            raise ValueError("the provision record is not a JSON object")
        try:
            provision = SearxngProvision(
                image=data["image"],
                port=data["port"],
                marker=data["marker"],
                label=data["label"],
                runtime=data["runtime"],
            )
        except KeyError as exc:
            raise ValueError(f"the provision record has no {exc.args[0]}") from None
        self._installed(provision)
        return provision

    def pinned(self, image: str) -> bool:
        return image == self._pinned

    def digest_of(self, image: str) -> str:
        if not isinstance(image, str) or not Searxng.IMAGE_REF.fullmatch(image):
            raise ValueError("the image must be docker.io/searxng/searxng pinned by its digest")
        return image.rpartition(":")[2][:12]

    def container_name(self, uid: int) -> str:
        return f"{self._prefix}-{self._uid(uid)}"

    def marker_in(self, settings_text: str) -> str | None:
        found = re.search(r'^  instance_name: "(vibey-[0-9a-f]{32})"$', settings_text, re.MULTILINE)
        return found.group(1) if found else None

    def new_marker(self, hex32: str) -> str:
        if not Searxng._HEX32.fullmatch(hex32):
            raise ValueError("a marker is made from 32 lower-case hex digits")
        return f"vibey-{hex32}"

    def settings_text(self, *, secret_key: str, marker: str) -> str:
        if not Searxng._SECRET.fullmatch(secret_key):
            raise ValueError("the secret key must be 64 lower-case hex digits")
        if not Searxng.MARKER.fullmatch(marker):
            raise ValueError("the marker must be vibey- and 32 lower-case hex digits")
        return (
            "# Written by vibey for the SearXNG it runs on loopback (ADR-0102). vibey writes it\n"
            "# once and never again; `vibey searxng uninstall --purge` removes it.\n"
            "use_default_settings: true\n"
            "general:\n"
            f'  instance_name: "{marker}"\n'
            "  donation_url: false\n"
            "  contact_url: false\n"
            "  enable_metrics: false\n"
            "server:\n"
            f'  secret_key: "{secret_key}"\n'
            '  bind_address: "0.0.0.0"\n'
            f"  port: {Searxng.CONTAINER_PORT}\n"
            "  limiter: false\n"
            "  public_instance: false\n"
            "  image_proxy: false\n"
            "search:\n"
            "  formats:\n"
            "    - html\n"
            "    - json\n"
        )

    def run_argv(
        self, provision: SearxngProvision, *, settings_path: str, uid: int, gid: int
    ) -> tuple[str, ...]:
        self.check(provision)
        if not settings_path.startswith("/") or Searxng._UNSAFE_PATH.search(settings_path):
            raise ValueError(
                "the settings file must be an absolute path without ':', ',' or control "
                "characters, which the --volume syntax would misread"
            )
        for value in (uid, gid):
            self._uid(value)
        keep_id = ("--userns=keep-id",) if Searxng._name(provision.runtime) == "podman" else ()
        return (
            provision.runtime,
            "run",
            "--rm",
            "--name",
            self.container_name(uid),
            "--label",
            f"{Searxng.OWNER_LABEL}={uid}",
            "--label",
            f"{Searxng.IMAGE_LABEL}={self.short(provision.image)}",
            "--pull=never",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--pids-limit",
            str(Searxng.PIDS_LIMIT),
            "--memory",
            Searxng.MEMORY_LIMIT,
            *keep_id,
            "--user",
            f"{uid}:{gid}",
            "--publish",
            f"127.0.0.1:{provision.port}:{Searxng.CONTAINER_PORT}",
            "--volume",
            f"{settings_path}:{Searxng.SETTINGS_IN_CONTAINER}:ro",
            *(part for path in Searxng.WRITABLE for part in ("--tmpfs", path)),
            provision.image,
        )

    def pull_argv(self, runtime: str, image: str, *, host: str = "") -> tuple[str, ...]:
        return (*self._at(runtime, host), "pull", self._image(image))

    def image_argv(self, runtime: str, image: str, *, host: str = "") -> tuple[str, ...]:
        return (
            *self._at(runtime, host),
            "image",
            "inspect",
            "--format",
            "{{.Id}}",
            self._image(image),
        )

    def labels_argv(self, runtime: str, uid: int, *, host: str = "") -> tuple[str, ...]:
        return (
            *self._at(runtime, host),
            "container",
            "inspect",
            "--format",
            "{{json .Config.Labels}}",
            self.container_name(uid),
        )

    def remove_argv(self, runtime: str, uid: int, *, host: str = "") -> tuple[str, ...]:
        return (*self._at(runtime, host), "rm", "-f", self.container_name(uid))

    def remove_image_argv(self, runtime: str, image: str, *, host: str = "") -> tuple[str, ...]:
        # An earlier pin's image may be removed too (after an update): SearXNG's by digest
        # only, never a tag and never another repository's.
        if not isinstance(image, str) or not Searxng.IMAGE_REF.fullmatch(image):
            raise ValueError("the image must be docker.io/searxng/searxng pinned by its digest")
        return (*self._at(runtime, host), "rmi", image)

    def info_argv(self, runtime: str) -> tuple[str, ...]:
        return (self._runtime(runtime), "info")

    def context_argv(self, runtime: str) -> tuple[str, ...] | None:
        checked = self._runtime(runtime)
        if Searxng._name(checked) != "docker":
            return None
        return (checked, "context", "inspect", "--format", "{{.Endpoints.docker.Host}}")

    def short(self, image: str) -> str:
        return self._image(image).rpartition(":")[2][:12]

    def _image(self, image: str) -> str:
        if not isinstance(image, str) or not Searxng.IMAGE_REF.fullmatch(image):
            raise ValueError("the image must be docker.io/searxng/searxng pinned by its digest")
        if image != self._pinned:
            raise ValueError(
                "the image is not the one this vibey pins; `vibey searxng install` updates it"
            )
        return image

    @staticmethod
    def _uid(value: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("the container runs as your own user, never root")
        return value

    def _at(self, runtime: str, host: str) -> tuple[str, ...]:
        """The runtime, and with `host` docker's `-H <host>`: the local endpoint a caller checked,
        so the command goes there whatever context is current by then. Only a `unix://` socket
        or an `npipe://` pipe, with no space or control character, is ever named."""
        checked = self._runtime(runtime)
        if not host:
            return (checked,)
        if Searxng._name(checked) != "docker":
            raise ValueError("only docker is pinned to an endpoint")
        if not host.startswith(Searxng.LOCAL_ENDPOINTS) or re.search(r"[\s\x00-\x1f\x7f]", host):
            raise ValueError("the endpoint must be a local socket or pipe")
        return (checked, "-H", host)

    def _runtime(self, runtime: str) -> str:
        if (
            not isinstance(runtime, str)
            or Searxng._name(runtime) not in Searxng.RUNTIMES
            or runtime.rpartition("/")[0] not in self._runtime_dirs
            or re.search(r"[\x00-\x1f\x7f]", runtime)
        ):
            raise ValueError(
                "the runtime must be podman or docker in one of vibey's trusted folders"
            )
        return runtime
