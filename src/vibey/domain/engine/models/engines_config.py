# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.engine.models.claudeloop_local_config import ClaudeloopLocalConfig
from vibey.domain.engine.models.evidence_config import EvidenceConfig
from vibey.domain.engine.services.config import Config


@dataclass(frozen=True, slots=True)
class EnginesConfig:
    enabled: tuple[str, ...] = Config.DEFAULT_ENGINES
    weights: dict[str, int] = field(default_factory=dict)
    claudeloop_local: ClaudeloopLocalConfig = field(default_factory=ClaudeloopLocalConfig)
    evidence: EvidenceConfig = field(default_factory=EvidenceConfig)
    invocation: str = "subprocess"
    """How vibey invokes a loop engine: `subprocess` (today) or `service` (ADR-0044 §14)."""
