# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The checkout DECOMPOSE judges a plan's file references against."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.checkout_locator_interface import (
    CheckoutLocatorInterface,
)
from vibey.application.engine.services.interfaces.checkout_view_interface import (
    CheckoutViewInterface,
)
from vibey.infrastructure.engine.services.filesystem_checkout import FilesystemCheckout
from vibey.infrastructure.engine.services.interfaces.filesystem_checkout_interface import (
    FilesystemCheckoutInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_checkout_locator_interface import (
    ProjectCheckoutLocatorInterface,
)
from vibey.infrastructure.engine.services.project_checkout_locator import ProjectCheckoutLocator


def test_a_path_in_the_checkout_exists_and_one_outside_it_never_does(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "check.py").write_text("print(1)\n")
    (tmp_path / "secret.txt").write_text("x")
    checkout = FilesystemCheckout(root)

    assert isinstance(checkout, FilesystemCheckoutInterface)
    assert isinstance(checkout, CheckoutViewInterface)
    assert checkout.root == root.resolve()
    assert checkout.exists("scripts/check.py")
    assert checkout.exists("scripts")
    assert checkout.exists(".")
    assert not checkout.exists("generate_toc.py")
    assert not checkout.exists("../secret.txt")


class Refusing(type(Path())):  # type: ignore[misc]
    def open(self, *_: object, **__: object) -> None:
        raise PermissionError("no")


class Unreadable(FilesystemCheckout):
    """A checkout whose files are there and cannot be opened."""

    def _inside(self, path: str) -> Path:
        return Refusing(self.root / path)


def test_a_file_is_read_bounded_and_only_from_inside_the_checkout(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "Makefile").write_bytes(b"test:\n\xff" + b"x" * FilesystemCheckout.MAX_READ_CHARS)
    (tmp_path / "secret.txt").write_text("x")
    checkout = FilesystemCheckout(root)

    text = checkout.read_text("Makefile")

    assert text is not None and text.startswith("test:")
    assert len(text) == FilesystemCheckout.MAX_READ_CHARS
    assert checkout.read_text("scripts") is None
    assert checkout.read_text("missing") is None
    assert checkout.read_text("../secret.txt") is None
    assert Unreadable(root).read_text("Makefile") is None


class Projects:
    def __init__(self, repo_path: Path | None) -> None:
        self.repo_path = repo_path

    async def get(self, project_id: UUID) -> SimpleNamespace | None:
        if self.repo_path is None:
            return None
        return SimpleNamespace(
            project_id=project_id, repo_path=self.repo_path, created_at=datetime.now(UTC)
        )


async def test_the_locator_finds_the_project_working_tree(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# x\n")
    locator = ProjectCheckoutLocator(Projects(tmp_path))  # type: ignore[arg-type]

    assert isinstance(locator, ProjectCheckoutLocatorInterface)
    assert isinstance(locator, CheckoutLocatorInterface)
    view = await locator.checkout(uuid4())
    assert view is not None
    assert view.exists("README.md")


async def test_no_project_or_no_tree_is_no_checkout(tmp_path: Path) -> None:
    assert await ProjectCheckoutLocator(Projects(None)).checkout(uuid4()) is None  # type: ignore[arg-type]
    gone = ProjectCheckoutLocator(Projects(tmp_path / "gone"))  # type: ignore[arg-type]
    assert await gone.checkout(uuid4()) is None
