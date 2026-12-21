# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A run input: one pasted text or one file a person gives every BUILD run of a project
(SP-LOOPS Phase 3; design Goal 4 and Decision 6).

A run input is stored once under its digest, the lowercase hex SHA-256 of its bytes, and the
ledger records that digest, its kind and its size, never its content. Its name is what a run
sees it as (the file's base name; `paste` for a paste), so a name is held to one path segment:
not empty, not `.` or `..`, no `/`, `\\` or NUL, writable as UTF-8 and at most `NAME_MAX_BYTES`
UTF-8 bytes. Any other character, a control character included, is allowed and escaped wherever
it is shown.

Pure: no I/O. Declared by `interfaces/run_input_interface.py::RunInputRuleInterface`.
"""

from __future__ import annotations

import functools
import ipaddress
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Literal
from urllib.parse import urlsplit

from vibey.domain.engine.services.interfaces.run_input_interface import RunInputInterface

if TYPE_CHECKING:
    from collections.abc import Callable

    from vibey.domain.engine.services.run_input_rule import RunInputRule


@dataclass(frozen=True, slots=True)
class RunInput(RunInputInterface):
    """One stored run input as the index records it: no content."""

    InputKind = Literal["paste", "file"]

    INPUT_KINDS: ClassVar[tuple[InputKind, ...]] = ("paste", "file")

    NAME_MAX_BYTES: ClassVar = 255

    """The longest a run input's name may be, in UTF-8 bytes: the common file-name limit."""

    _DIGEST: ClassVar = re.compile(r"[0-9a-f]{64}")

    GIVEN_ARTIFACT_TYPE: ClassVar = "vibey_run_inputs_given"

    """The artifact type of the ledger event recording the digests one BUILD run was given."""

    HANDOFF_INPUTS_KEY: ClassVar = "handoff_input_digests"

    """The key of a wind-down follow-up's payload that pins the digests the outgoing run was given,
so the handed-off run is given exactly those (SP-LOOPS Phase 3c, Task 7)."""

    StoreKind = Literal["local", "seaweedfs"]

    STORE_KINDS: ClassVar[tuple[StoreKind, ...]] = ("local", "seaweedfs")

    _BUCKET: ClassVar = re.compile(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]")

    _PREFIX_SEGMENT: ClassVar = re.compile(r"[A-Za-z0-9._-]+")

    _ENV_NAME: ClassVar = re.compile(r"[A-Z_][A-Z0-9_]*")

    _REGION: ClassVar = re.compile(r"[A-Za-z0-9_-]{1,64}")

    _LOOPBACK_NAMES: ClassVar = frozenset({"localhost"})

    _CREDENTIAL_KEYS: ClassVar = frozenset({"access_key", "secret_key", "password", "token"})

    _LIMIT_KEYS: ClassVar = frozenset(
        {"max_item_bytes", "max_project_bytes", "max_items", "max_prompt_bytes"}
    )

    _REMOTE_KEYS: ClassVar = frozenset(
        {
            "endpoint",
            "bucket",
            "prefix",
            "region",
            "access_key_env",
            "secret_key_env",
            "timeout_seconds",
            "max_listed_rows",
        }
    )

    _STORE_KEYS: ClassVar = frozenset({"store", "store_dir"}) | _REMOTE_KEYS

    @staticmethod
    def _check_endpoint(endpoint: str) -> None:
        """Refuses an endpoint that is not `http(s)://host[:port]`. Module-level: one rule used by
        one constructor, with no state; a class would add a name and nothing else. The messages never
        repeat the endpoint, which could carry user info (a credential)."""
        rule = "[inputs] endpoint must be http(s)://host[:port] with no user info, path, query or fragment"
        try:
            parts = urlsplit(endpoint)
            _ = parts.port  # read only so that a port that is not a number raises here
        except ValueError:
            raise ValueError(rule) from None
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ValueError(rule)
        if "@" in parts.netloc or parts.path not in {"", "/"} or parts.query or parts.fragment:
            raise ValueError(rule)
        if parts.scheme == "http" and not RunInput._is_loopback(parts.hostname):
            raise ValueError(
                "[inputs] endpoint may use plain http only for localhost, 127.0.0.1 or ::1; "
                "credentials are never sent over plain http to another host"
            )

    @staticmethod
    def _looks_like_a_key(name: str) -> bool:
        """Whether a would-be variable name looks like a credential instead: 16 or more characters
        with no `_` (an access key id such as `AKIA...` is 20 upper-case letters and digits), or more
        than 64. Module-level for the same reason as `_check_endpoint`: one rule, one caller."""
        return (len(name) >= 16 and "_" not in name) or len(name) > 64

    @staticmethod
    def _is_loopback(host: str) -> bool:
        """Whether `host` is this machine by name or address. Module-level for the same reason as
        `_check_endpoint`, which is its one caller."""
        if host in RunInput._LOOPBACK_NAMES:
            return True
        try:
            return ipaddress.ip_address(host) in {
                ipaddress.ip_address("127.0.0.1"),
                ipaddress.ip_address("::1"),
            }
        except ValueError:
            return False

    digest: str
    kind: InputKind
    name: str
    size: int

    @classmethod
    @functools.cache
    def run_input_rule(cls) -> RunInputRule:
        from vibey.domain.engine.services.run_input_rule import RunInputRule

        return RunInputRule()

    """The one rule. Annotated with the interface so `mypy --strict` checks the class against it."""

    @classmethod
    @functools.cache
    def digest_of_instance(cls) -> Callable[..., str]:
        return RunInput.run_input_rule().digest_of

    """`RUN_INPUT_RULE.digest_of`, under the name the run input plan gives it."""

    @classmethod
    @functools.cache
    def valid_name_instance(cls) -> Callable[..., str | None]:
        return RunInput.run_input_rule().valid_name

    """`RUN_INPUT_RULE.valid_name`, under the name the run input plan gives it."""
