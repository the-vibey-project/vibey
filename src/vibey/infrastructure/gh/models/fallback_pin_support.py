# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path


class FallbackPinSupport:
    """Which release `[install] pin_version` pins the managed workflows' fallback install to.

    The promise the key makes is "install the exact release that rendered this file". It used
    to be kept with `vibey.domain.engine.models.vibey_version.VibeyVersion.CURRENT`, back when the tooling was its own distribution. It
    is not one any more (ADR-0037): `vibey_gh` is a package inside `<fallback_package>`, and
    `__version__` numbers the package (0.4.0), not any release an index can serve.

    For a while that was taken to mean the release is unknowable outside the repository that
    publishes it, so every adopter's pin was dropped and their workflows floated. The release
    is knowable. When `vibey-gh` runs from an installed distribution, that distribution's own
    metadata names it: `vibey-gh` from `vibey` 1.0.0 is running release 1.0.0 — the same fact
    `importlib.metadata` already records for every installed package. Dropping it silently
    turned a configuration key into a no-op on ten adopting repositories, against decision 5
    of ADR-0037 ("`[install] pin_version` keeps its meaning") and sub-doctrine 12.c.

    So the pin resolves, in order:

    0. **`[install] pin` is set.** That exact release, declared. It exists for the window a
       repository's own `[project] version` names a release no index has yet (a renumbering):
       pinning to it would break every install, and floating would give privileged workflows
       whatever is newest.
    1. **The repository IS the fallback distribution.** It declares the release it
       publishes, and that wins: name and version are read from one `[project]` table in one
       parse, so the version cannot belong to a different distribution than the name just
       verified. This is the only case a version bump moves the pin.
    2. **The running `vibey-gh` came from an installed `<fallback_package>` release.** Its
       installed version, provided three things hold: the distribution is the configured
       `fallback_package`, it was built rather than installed from a source tree, and its
       RECORD lists the very file that is running. A source tree — an editable workspace
       sync above all — carries the last release's number while its templates may be ahead
       of that release, so pinning to it would render a requirement whose templates do not
       match what it installs.
    3. **Otherwise, floating** — which always resolves — with a notice saying why, because a
       key that silently does nothing is the defect this module exists to end.
    """

    RUNNING_PACKAGE = Path(__file__).parent.parent / "__init__.py"
