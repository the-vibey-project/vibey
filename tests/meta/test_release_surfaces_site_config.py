# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The site configuration script embedded in release-surfaces.yml, run for real.

It broke on every push once the governance corpus moved inside `docs/`: the step copies each
document to `<docs_dir>/governance`, which had become the document itself.
"""

import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
import yaml

_REPO = Path(__file__).resolve().parents[2]
_CORPUS = _REPO / "docs" / "governance"


def _script() -> str:
    workflow = (_REPO / ".github" / "workflows" / "release-surfaces.yml").read_text()
    body = workflow.split("""python - "$config" <<'PY'\n""", 1)[1]
    return textwrap.dedent(body.split("\n          PY\n", 1)[0])


@pytest.mark.parametrize("docs_dir", ["docs", "site-source"])
def test_the_governance_corpus_is_published_from_inside_or_outside_the_docs_folder(
    tmp_path: Path, docs_dir: str
) -> None:
    shutil.copytree(_CORPUS, tmp_path / "docs" / "governance")
    shutil.copytree(
        _REPO / ".github" / "vibey-gh" / "release", tmp_path / ".github/vibey-gh/release"
    )
    (tmp_path / "properdocs.yml").write_text(f"site_name: t\ndocs_dir: {docs_dir}\n")

    run = subprocess.run(
        [sys.executable, "-", "properdocs.yml"],
        input=_script(),
        cwd=tmp_path,
        env={
            "CHANNEL": "develop",
            "RELEASE_BRANCH": "develop",
            "GITHUB_REPOSITORY": "o/r",
            "GITHUB_SERVER_URL": "https://github.com",
            "RELEASE_SHA": "0" * 40,
        },
        capture_output=True,
        text=True,
    )

    assert run.returncode == 0, run.stderr
    built = yaml.safe_load((tmp_path / ".properdocs-channel.yml").read_text())
    pages = [next(iter(page.values())) for page in built["nav"][-1]["Governance"]]
    assert pages[0] == "governance/constitution.md"
    for page in pages:
        assert (tmp_path / docs_dir / page).read_text() == (_CORPUS / Path(page).name).read_text()
