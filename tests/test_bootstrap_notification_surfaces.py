# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for wiring notification services with sovereign surface ports in build_app."""

from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.app import InMemoryResourcesFactory
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.messaging_config import MessagingConfig
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.in_memory_sms import InMemorySms


@pytest.mark.asyncio
async def test_build_app_hands_the_sovereign_ports_to_notifications() -> None:
    cfg = VibeyConfig(
        project=ProjectConfig(name="demo"),
        surfaces=SurfacesConfig(transport="direct"),
        messaging=MessagingConfig(room_id="!ops:matrix.test"),
    )
    async with BootstrapSupport.build_app(
        config=cfg, resources_factory=InMemoryResourcesFactory()
    ) as resources:
        assert isinstance(resources.messaging.inner, InMemoryMessaging)
        assert isinstance(resources.email.inner, InMemoryEmail)
        assert isinstance(resources.sms.inner, InMemorySms)

        project_config = {
            "notifications": {
                "enabled": True,
                "messaging": True,
                "email_to": ["ops@example.org"],
                "sms_to": ["+15551234567"],
            }
        }
        res = await resources.notifications.notify(
            project_id=uuid4(),
            kind="run_completed",
            title="Run Completed",
            message="done",
            config=project_config,
        )
        assert res == {
            "webhooks": [],
            "messaging": True,
            "email": [True],
            "sms": [True],
        }
        assert len(resources.messaging.inner.sent) == 1
        assert resources.messaging.inner.sent[0]["channel_id"] == "!ops:matrix.test"
        assert "[vibey] Run Completed\ndone" in resources.messaging.inner.sent[0]["message"]
        assert len(resources.email.inner.sent) == 1
        assert resources.email.inner.sent[0]["to"] == "ops@example.org"
        assert len(resources.sms.inner.sent_sms) == 1
        assert resources.sms.inner.sent_sms[0]["phone_number"] == "+15551234567"


@pytest.mark.asyncio
async def test_build_app_without_a_room_sends_no_matrix_message() -> None:
    cfg = VibeyConfig(
        project=ProjectConfig(name="demo"),
        surfaces=SurfacesConfig(transport="direct"),
    )
    async with BootstrapSupport.build_app(
        config=cfg, resources_factory=InMemoryResourcesFactory()
    ) as resources:
        project_config = {
            "notifications": {
                "enabled": True,
                "messaging": True,
            }
        }
        res = await resources.notifications.notify(
            project_id=uuid4(),
            kind="run_completed",
            title="Run Completed",
            message="done",
            config=project_config,
        )
        assert res == {"enabled": False, "webhooks": []}
        assert resources.messaging.inner.sent == []


@pytest.mark.asyncio
async def test_the_room_is_declared_by_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VIBEY_MESSAGING_ROOM_ID", "!env:matrix.test")
    async with BootstrapSupport.build_app(
        resources_factory=InMemoryResourcesFactory()
    ) as resources:
        project_config = {
            "notifications": {
                "enabled": True,
                "messaging": True,
            }
        }
        res = await resources.notifications.notify(
            project_id=uuid4(),
            kind="run_completed",
            title="Run Completed",
            message="done",
            config=project_config,
        )
        assert res == {
            "webhooks": [],
            "messaging": True,
        }
        assert len(resources.messaging.inner.sent) == 1
        assert resources.messaging.inner.sent[0]["channel_id"] == "!env:matrix.test"
