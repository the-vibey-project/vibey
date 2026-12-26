# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The documentation site declares its crawler policy, and CI proves the build ships it.

`docs/robots.txt` is copied into the built site unchanged. It names the sitemap by a
full URL, a second copy of `site_url` in properdocs.yml, so the two are held equal here.
`sitemap.xml` comes from the site generator; the CI `docs` job builds the site and
checks both files, because a build needs a toolchain this suite does not install.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
ROBOTS = ROOT / "docs" / "robots.txt"


def _robots_lines() -> list[str]:
    return [line for line in ROBOTS.read_text(encoding="utf-8").splitlines() if line.strip()]


def _site_url() -> str:
    # properdocs.yml carries Python tags that only the site generator can load, so read the
    # one plain scalar by its line instead of parsing the whole file.
    text = (ROOT / "properdocs.yml").read_text(encoding="utf-8")
    line = next(line for line in text.splitlines() if line.startswith("site_url:"))
    return str(yaml.safe_load(line)["site_url"])


def test_robots_txt_declares_allow_all() -> None:
    lines = _robots_lines()
    assert lines[0] == "User-agent: *"
    assert "Allow: /" in lines


def test_robots_txt_sitemap_line_matches_site_url() -> None:
    assert _robots_lines()[-1] == f"Sitemap: {_site_url().rstrip('/')}/sitemap.xml"


def test_the_ci_docs_job_checks_the_built_sitemap_and_robots() -> None:
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text("utf-8"))
    script = "\n".join(step.get("run", "") for step in workflow["jobs"]["docs"]["steps"])
    assert 'site / "sitemap.xml"' in script
    assert 'site / "robots.txt"' in script
