# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from vibey.domain.engine.services.interfaces.input_store_location_interface import (
    InputStoreLocationInterface,
)
from vibey.domain.engine.services.run_input import RunInput


@dataclass(frozen=True, slots=True)
class InputStoreLocation(InputStoreLocationInterface):
    """Where a person's run inputs are stored (`[inputs] store` and its keys; ADR-0105).

    `local` is the person's state folder, or the absolute `store_dir` they name. `seaweedfs` is a
    bucket on an S3 endpoint they name, reached with the two credentials held in the environment
    variables `access_key_env` and `secret_key_env` -- never in `vibey.toml`. Every field is a
    key and these are its defaults (ADR-0018). Constructing one that breaks a rule raises
    `ValueError`, and no message carries a credential or an endpoint's user info."""

    kind: RunInput.StoreKind = "local"
    store_dir: str | None = None
    endpoint: str | None = None
    bucket: str | None = None
    prefix: str = "vibey/inputs"
    region: str = "us-east-1"
    access_key_env: str = "VIBEY_INPUTS_ACCESS_KEY"
    secret_key_env: str = "VIBEY_INPUTS_SECRET_KEY"
    timeout_seconds: float = 10.0
    max_listed_rows: int = 1024
    """The most index rows one listing of a project reads from a SeaweedFS store: a bound on the
    requests a run makes when another writer of a shared bucket plants rows (16 times the
    default `max_items`). A listing past it is refused, never read in part."""

    def __post_init__(self) -> None:
        if self.kind not in RunInput.STORE_KINDS:
            raise ValueError(
                f"[inputs] store must be one of {', '.join(RunInput.STORE_KINDS)}, not "
                f"{ascii(self.kind)[:64]}"
            )
        if self.kind == "local":
            if self.endpoint is not None or self.bucket is not None:
                raise ValueError(
                    '[inputs] endpoint and bucket are for store = "seaweedfs"; a local store '
                    "has neither"
                )
            if self.store_dir is not None and not self.store_dir.startswith("/"):
                raise ValueError(
                    f"[inputs] store_dir must be an absolute path, not {ascii(self.store_dir)[:128]}"
                )
        else:
            if self.store_dir is not None:
                raise ValueError('[inputs] store_dir is for store = "local" only')
            if self.endpoint is None or self.bucket is None:
                raise ValueError('[inputs] store = "seaweedfs" needs an endpoint and a bucket')
            RunInput._check_endpoint(self.endpoint)
            if RunInput._BUCKET.fullmatch(self.bucket) is None:
                raise ValueError(
                    f"[inputs] bucket {ascii(self.bucket)[:72]} is not an S3 bucket name "
                    "(3 to 63 of a-z, 0-9, '.' and '-', starting and ending with a letter or digit)"
                )
        for segment in self.prefix.split("/"):
            if segment in {"", ".", ".."} or RunInput._PREFIX_SEGMENT.fullmatch(segment) is None:
                raise ValueError(
                    f"[inputs] prefix {ascii(self.prefix)[:128]} must be '/'-separated segments "
                    "of A-Z, a-z, 0-9, '.', '_' and '-', none empty, '.' or '..'"
                )
        if RunInput._REGION.fullmatch(self.region) is None:
            raise ValueError(f"[inputs] region {ascii(self.region)[:72]} is not a region name")
        for key, name in (
            ("access_key_env", self.access_key_env),
            ("secret_key_env", self.secret_key_env),
        ):
            if RunInput._ENV_NAME.fullmatch(name) is None or RunInput._looks_like_a_key(name):
                # The value is never repeated: a person who wrote the credential itself where
                # its variable's name belongs would otherwise see it in an error and a log.
                raise ValueError(
                    f"[inputs] {key} must name an environment variable (A-Z, 0-9 and '_', not "
                    "starting with a digit, and not a key itself); the value given is not shown"
                )
        timeout = self.timeout_seconds
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, int | float)
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError(
                f"[inputs] timeout_seconds must be a positive number, not {ascii(timeout)[:32]}"
            )

        rows = self.max_listed_rows
        if isinstance(rows, bool) or not isinstance(rows, int) or rows < 1:
            raise ValueError(
                f"[inputs] max_listed_rows must be a positive integer, not {ascii(rows)[:32]}"
            )

    def describe(self) -> str:
        """The store in words for doctor and errors: scheme, host, bucket and prefix, or the
        local folder. Never a credential (none is held here) and never user info (refused)."""
        if self.kind == "local":
            where = self.store_dir if self.store_dir is not None else "your state folder"
            return f"local store at {where}"
        endpoint = cast(str, self.endpoint).rstrip("/")
        return f"seaweedfs store {endpoint}/{self.bucket}/{self.prefix}"

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> InputStoreLocation:
        """The location an `[inputs]` table's store keys declare, each missing key its default.
        A key that would do nothing for the chosen store is refused, so a typo cannot hide."""
        store = table.get("store", "local")
        if not isinstance(store, str) or store not in RunInput.STORE_KINDS:
            raise ValueError(
                f"[inputs] store must be one of {', '.join(RunInput.STORE_KINDS)}, not {ascii(store)[:64]}"
            )
        present = sorted(key for key in table if key in RunInput._STORE_KEYS - {"store"})
        idle = (
            [key for key in present if key in RunInput._REMOTE_KEYS]
            if store == "local"
            else [key for key in present if key == "store_dir"]
        )
        if idle:
            raise ValueError(
                f"[inputs] {', '.join(idle)} does nothing with store = {store!r}; remove it or "
                "change store"
            )
        values: dict[str, object] = {"kind": store}
        for key in ("store_dir", "endpoint", "bucket", "prefix", "region"):
            if key in table:
                value = table[key]
                if not isinstance(value, str):
                    raise ValueError(f"[inputs] {key} must be a string")
                values[key] = value.rstrip("/") if key == "endpoint" else value
        for key in ("access_key_env", "secret_key_env"):
            if key in table:
                value = table[key]
                if not isinstance(value, str):
                    raise ValueError(f"[inputs] {key} must be a string")
                values[key] = value
        for key in ("timeout_seconds", "max_listed_rows"):
            if key in table:
                values[key] = table[key]
        return cls(**values)  # type: ignore[arg-type]  # each value is checked in __post_init__
