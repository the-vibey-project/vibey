# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.application.engine.services.visual_spec import VisualSpec
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.screen_surface import ScreenSurface
from vibey.domain.engine.models.surface_action import SurfaceAction
from vibey.domain.engine.services.visual_inventory import VisualInventory


def _inventory() -> VisualInventory:
    return VisualInventory(
        surfaces=(
            ScreenSurface(
                screen_id="home",
                name="Home",
                action=SurfaceAction.CREATE,
                responsive_states=("mobile", "desktop"),
                accessibility_requirements=("keyboard navigable",),
                media_manifest=(MediaManifestEntry("hero", MediaModality.IMAGE, "a hero image"),),
            ),
        )
    )


def test_render_visual_artifacts_produces_screen_inventory() -> None:
    artifacts = VisualSpec.render_visual_artifacts(_inventory())

    assert set(artifacts) == {"screen-inventory.md"}
    body = artifacts["screen-inventory.md"]
    assert "home: Home (create)" in body
    assert "mobile" in body
    assert "keyboard navigable" in body
    assert "hero" in body


def test_render_visual_artifacts_rejects_incomplete_inventory() -> None:
    with pytest.raises(ValueError, match="screen surface"):
        VisualSpec.render_visual_artifacts(VisualInventory(()))
