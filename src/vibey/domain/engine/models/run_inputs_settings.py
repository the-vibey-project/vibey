# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.domain.engine.services.input_store_location import InputStoreLocation
from vibey.domain.engine.services.run_input import RunInput


@dataclass(frozen=True, slots=True)
class RunInputsSettings:
    """`[inputs]`: how much a project's run inputs may hold (ADR-0018: each a key, these its
    defaults). Read only from the person's own `vibey.toml`; a project's file is never heard."""

    max_item_bytes: int = 1_048_576
    """The largest one pasted text or file may be (1 MiB)."""
    max_project_bytes: int = 8_388_608
    """The most all of one project's inputs may hold together (8 MiB)."""
    max_items: int = 64
    """The most inputs one project may have."""
    max_prompt_bytes: int = 65_536
    """The most pasted text (UTF-8 bytes, all pastes together) inlined into a run's prompt; a
    paste past it is named, with its path in the run's `paste.md`, instead (64 KiB: a 32k-token
    model's context stays usable)."""
    store: InputStoreLocation = field(default_factory=InputStoreLocation)
    """Where the inputs are stored: `store` and its keys (ADR-0105)."""

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> RunInputsSettings:
        """The settings an `[inputs]` table declares, each missing key its default. Raises
        `ValueError` naming the key for an unknown key, a value that is not a positive integer
        (a bool is not one), a `max_item_bytes` over `max_project_bytes`, and every store rule of
        `InputStoreLocation`. A credential key is refused first, and its value is never echoed."""
        defaults = cls()
        held = sorted(key for key in table if key in RunInput._CREDENTIAL_KEYS)
        if held:
            raise ValueError(
                f"[inputs] holds no credential ({', '.join(held)}); name the environment "
                "variable in access_key_env / secret_key_env"
            )
        known = RunInput._LIMIT_KEYS | RunInput._STORE_KEYS
        for key in table:
            if key not in known:
                raise ValueError(
                    f"[inputs] {ascii(key)[:64]} is not a setting; the keys are "
                    f"{', '.join(sorted(known))}"
                )
        store = InputStoreLocation.from_table(
            {key: value for key, value in table.items() if key in RunInput._STORE_KEYS}
        )
        values: dict[str, int] = {}
        for key in sorted(RunInput._LIMIT_KEYS):
            value = table.get(key, getattr(defaults, key))
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"[inputs] {key} must be a positive integer, not {value!r}")
            values[key] = value
        if values["max_item_bytes"] > values["max_project_bytes"]:
            raise ValueError(
                f"[inputs] max_item_bytes ({values['max_item_bytes']}) is more than "
                f"max_project_bytes ({values['max_project_bytes']})"
            )
        return cls(**values, store=store)
