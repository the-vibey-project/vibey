# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class TopologyConfig:
    service_type: str
    iac_provider: str
    sku: str
    instances: int = 1
    ingress_enabled: bool = True
    tls_enabled: bool = True
