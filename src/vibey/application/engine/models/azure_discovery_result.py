# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AzureDiscoveryResult:
    tenant_id: str
    subscription_id: str
    resource_group: str
    location: str
    existing_resources: Sequence[Mapping[str, object]] = ()
    policies: Sequence[str] = ()
