# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import logging
import re
from pathlib import Path
from uuid import uuid4

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.measure_config import MeasureConfig
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.interfaces.measure_config_loader_interface import (
    MeasureConfigLoaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.startup_config_resolver_interface import (
    StartupConfigResolverInterface,
)
from vibey.infrastructure.engine.services.startup_config_resolver import StartupConfigResolver


def test_load_config_from_path_reads_and_parses(tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n')

    config = ConfigLoader.load_config_from_path(config_path)

    assert config.project.name == "from-disk"


def test_environment_enables_qwenloop(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n')
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "yes")
    assert ConfigLoader.load_config_from_path(config_path).features.qwenloop


def test_invalid_environment_override_is_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n')
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "maybe")
    with pytest.raises(ValueError, match="boolean"):
        ConfigLoader.load_config_from_path(config_path)


def test_environment_rejects_non_table_features(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('features = "bad"\n[project]\nname = "from-disk"\n')
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "true")
    with pytest.raises(ValueError, match="table"):
        ConfigLoader.load_config_from_path(config_path)


def test_environment_switches_every_local_engine_the_same_way(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """One table of switches for the loader and the worker's resolver alike."""
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n\n[features]\nqwenloop = true\n')
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "off")
    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "on")

    config = ConfigLoader.load_config_from_path(config_path)

    assert config.features.qwenloop is False
    assert config.features.claudeloop_local is False
    assert "claudeloop-local" not in config.engines.enabled


def test_runtime_tables_are_loaded_for_project_creation(tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        "[notifications]\nenabled = true\n\n"
        '[[notifications.webhooks]]\nurl = "https://example.test/hook"\n\n'
        "[telemetry]\nenabled = false\n"
    )

    assert ConfigLoader.load_runtime_config_from_path(config_path) == {
        "notifications": {
            "enabled": True,
            "webhooks": [{"url": "https://example.test/hook"}],
        },
        "telemetry": {"enabled": False},
    }


def test_runtime_tables_ignore_missing_files_and_unrelated_config(tmp_path: Path) -> None:
    assert ConfigLoader.load_runtime_config_from_path(tmp_path / "missing.toml") == {}

    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "x"\n\n[features]\nqwenloop = true\n')
    assert ConfigLoader.load_runtime_config_from_path(config_path) == {}


@pytest.mark.parametrize(
    "toml, path",
    [
        ('[notifications]\nenabled = "yes"\n', "notifications.enabled"),
        ("[notifications]\nwebhooks = [1]\n", "notifications.webhooks[0]"),
        ('[telemetry]\nenabled = "yes"\n', "telemetry.enabled"),
    ],
)
def test_runtime_tables_are_validated_before_persistence(
    tmp_path: Path, toml: str, path: str
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text(toml)

    with pytest.raises(ConfigError, match=re.escape(path)):
        ConfigLoader.load_runtime_config_from_path(config_path)


def test_surface_env_overlay_wires_a_cluster_without_a_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """In a cluster the chart renders endpoint URLs from its values and
    injects tokens from Secrets: no vibey.toml has to exist at all."""
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n')
    monkeypatch.setenv("VIBEY_TRACKER_URL", "http://plane:3000")
    monkeypatch.setenv("VIBEY_TRACKER_TOKEN", "tok")
    monkeypatch.setenv("VIBEY_TRACKER_WORKSPACE_SLUG", "ws")
    monkeypatch.setenv("VIBEY_TRACKER_PROJECT_ID", "pid")
    monkeypatch.setenv("VIBEY_CACHE_URL", "redis://cache:6379")
    monkeypatch.setenv("VIBEY_BUS_URL", "http://bus:15672")
    monkeypatch.setenv("VIBEY_BUS_USERNAME", "u")
    monkeypatch.setenv("VIBEY_BUS_PASSWORD", "p")
    monkeypatch.setenv("VIBEY_BLOB_URL", "http://blob:3900")
    monkeypatch.setenv("VIBEY_BLOB_ACCESS_KEY", "ak")
    monkeypatch.setenv("VIBEY_BLOB_SECRET_KEY", "sk")
    monkeypatch.setenv("VIBEY_SIEM_URL", "http://siem:9200")
    monkeypatch.setenv("VIBEY_DOCS_BOOK_ID", "7")
    monkeypatch.setenv("VIBEY_EMAIL_SMTP_PORT", "587")
    monkeypatch.setenv("VIBEY_SMS_SENDER", "alerts")

    config = ConfigLoader.load_config_from_path(config_path)

    assert config.tracker.url == "http://plane:3000"
    assert config.tracker.workspace_slug == "ws"
    assert config.cache.url == "redis://cache:6379"
    assert config.bus.password == "p"
    assert config.blob.secret_key == "sk"
    assert config.blob.region == "us-east-1"
    assert config.siem.index == "vibey-audit"
    assert config.docs.book_id == 7
    assert config.email.smtp_port == 587
    assert config.sms.sender == "alerts"


def test_surface_env_overlay_beats_the_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "x"\n\n[tracker]\nurl = "http://file"\n')
    monkeypatch.setenv("VIBEY_TRACKER_URL", "http://env")

    assert ConfigLoader.load_config_from_path(config_path).tracker.url == "http://env"


def test_surface_env_overlay_ignores_empty_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "x"\n')
    monkeypatch.setenv("VIBEY_TRACKER_URL", "   ")

    assert ConfigLoader.load_config_from_path(config_path).tracker.url is None


def test_surface_env_overlay_rejects_bad_integers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "x"\n')
    monkeypatch.setenv("VIBEY_DOCS_BOOK_ID", "many")

    with pytest.raises(ValueError, match="VIBEY_DOCS_BOOK_ID must be an integer"):
        ConfigLoader.load_config_from_path(config_path)


def test_surface_env_overlay_rejects_non_table_sections(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('tracker = "nope"\n[project]\nname = "x"\n')
    monkeypatch.setenv("VIBEY_TRACKER_URL", "http://env")

    with pytest.raises(ValueError, match="tracker must be a table"):
        ConfigLoader.load_config_from_path(config_path)


# -- QueueConfigLoader (ADR-0054) ----------------------------------------------------


def test_queue_config_reads_declared_sources_without_a_project_table(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader
    from vibey.infrastructure.engine.services.interfaces.queue_config_loader_interface import (
        QueueConfigLoaderInterface,
    )

    path = tmp_path / "vibey.toml"
    path.write_text('[queue.priority]\nsources = ["storm"]\n')

    assert isinstance(ConfigLoader.queue_config(), QueueConfigLoaderInterface)
    assert ConfigLoader.queue_config().load(path).priority.sources == ("storm",)


def test_a_missing_file_declares_no_source(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.services.queue_config_loader import QueueConfigLoader

    assert QueueConfigLoader().load(tmp_path / "absent.toml").priority.sources == ()


def test_a_malformed_file_is_an_error_never_an_empty_declaration(tmp_path: Path) -> None:
    from vibey.domain.engine.models.config_error import ConfigError
    from vibey.infrastructure.engine.services.queue_config_loader import QueueConfigLoader

    path = tmp_path / "vibey.toml"
    path.write_text("[queue.priority\nsources = [")

    with pytest.raises(ConfigError, match="is not valid TOML"):
        QueueConfigLoader().load(path)


# ── [gates] and [engine_environment]: declared in vibey.toml, never hand-edited ──


def test_the_child_environment_tables_are_runtime_tables(tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        '[gates]\nisolate_python_env = false\nenv_allow = ["TEST_DATABASE_URL"]\n\n'
        "[engine_environment.engines]\n"
        'claudeloop = ["GH_TOKEN"]\n'
        '"claudeloop-local" = ["GH_TOKEN"]\n'
    )

    assert "gates" in ConfigLoader.RUNTIME_CONFIG_KEYS
    assert "engine_environment" in ConfigLoader.RUNTIME_CONFIG_KEYS
    assert ConfigLoader.load_runtime_config_from_path(config_path) == {
        "gates": {"isolate_python_env": False, "env_allow": ["TEST_DATABASE_URL"]},
        "engine_environment": {
            "engines": {"claudeloop": ["GH_TOKEN"], "claudeloop-local": ["GH_TOKEN"]}
        },
    }


@pytest.mark.parametrize(
    "toml, message",
    [
        ('[gates]\nenv_allow = ["VIBEY_PG_URL"]\n', "gates.env_allow: VIBEY_PG_URL"),
        ('[gates]\nenv_allow = ["GIT_DIR"]\n', "gates.env_allow: GIT_DIR"),
        ("[gates]\ntimeout_seconds = -1\n", "gates.timeout_seconds"),
        ('[engine_environment]\nallow = ["PGPASSWORD"]\n', "engine_environment.allow: PG"),
        (
            '[engine_environment.engines]\ncodexloop = ["APP_DATABASE_URL"]\n',
            "engine_environment.engines.codexloop: APP_DATABASE_URL",
        ),
        (
            '[engine_environment.engines]\nnot-an-engine = ["X"]\n',
            "unknown engine 'not-an-engine'",
        ),
        ('[engine_environment]\nsurprise = ["X"]\n', "unknown key 'surprise'"),
    ],
)
def test_a_malformed_or_forbidden_declaration_is_refused_before_persistence(
    tmp_path: Path, toml: str, message: str
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text(toml)

    with pytest.raises(ValueError, match=re.escape(message)):
        ConfigLoader.load_runtime_config_from_path(config_path)


# -- [queue.reap] and the environment alone (ADR-0056) --------------------------------


def test_the_queue_reap_overlay_reaches_a_nested_table_with_its_types() -> None:
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader

    data: dict[str, object] = {"queue": {"priority": {"sources": ["storm"]}}}
    ConfigLoader.apply_env_overrides(
        data,
        {
            "VIBEY_QUEUE_REAP_ENABLED": " Off ",
            "VIBEY_QUEUE_REAP_STALE_READY_SECONDS": "120",
            "VIBEY_QUEUE_REAP_OWNED_QUEUE_PATTERN": r"^mine\.",
            "VIBEY_BUS_VHOST": "vibey",
        },
    )
    assert data == {
        "queue": {
            "priority": {"sources": ["storm"]},
            "reap": {
                "enabled": False,
                "stale_ready_seconds": 120,
                "owned_queue_pattern": r"^mine\.",
            },
        },
        "bus": {"vhost": "vibey"},
    }


@pytest.mark.parametrize(
    ("environ", "match"),
    [
        ({"VIBEY_QUEUE_REAP_ENABLED": "maybe"}, "VIBEY_QUEUE_REAP_ENABLED must be a boolean"),
        (
            {"VIBEY_QUEUE_REAP_DELIVERY_LIMIT": "x"},
            "VIBEY_QUEUE_REAP_DELIVERY_LIMIT must be an int",
        ),
    ],
)
def test_a_malformed_queue_reap_variable_names_itself(environ: dict[str, str], match: str) -> None:
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader

    with pytest.raises(ValueError, match=match):
        ConfigLoader.apply_env_overrides({}, environ)


def test_a_nested_overlay_refuses_a_non_table_parent() -> None:
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader

    with pytest.raises(ValueError, match="queue.reap must be a table"):
        ConfigLoader.apply_env_overrides({"queue": 3}, {"VIBEY_QUEUE_REAP_ENABLED": "1"})


def test_the_environment_alone_declares_the_bus_and_the_reaper() -> None:
    """A cluster pod has no vibey.toml; the chart puts everything in its environment."""
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader
    from vibey.infrastructure.engine.services.environment_config_loader import (
        EnvironmentConfigLoader,
    )
    from vibey.infrastructure.engine.services.interfaces.environment_config_loader_interface import (
        EnvironmentConfigLoaderInterface,
    )

    assert isinstance(ConfigLoader.environment_config(), EnvironmentConfigLoaderInterface)
    config = ConfigLoader.environment_config().load(
        {
            "VIBEY_BUS_URL": "http://bus:15672",
            "VIBEY_BUS_USERNAME": "u",
            "VIBEY_BUS_PASSWORD": "p",
            "VIBEY_QUEUE_REAP_INTERVAL_SECONDS": "30",
        }
    )
    assert config.project.name == EnvironmentConfigLoader.PLACEHOLDER_PROJECT
    assert (config.bus.url, config.bus.username, config.bus.password, config.bus.vhost) == (
        "http://bus:15672",
        "u",
        "p",
        "/",
    )
    assert config.queue.reap.interval_seconds == 30
    assert ConfigLoader.environment_config().load({}).bus.url is None


def test_the_environment_alone_refuses_a_threshold_out_of_range() -> None:
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader

    with pytest.raises(ConfigError, match="queue.reap.interval_seconds"):
        ConfigLoader.environment_config().load({"VIBEY_QUEUE_REAP_INTERVAL_SECONDS": "0"})


def test_the_environment_alone_declares_the_defect_threshold() -> None:
    """A cluster pod has no vibey.toml; `[queue.defect]` comes from its environment."""
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader

    declared = ConfigLoader.environment_config().load(
        {"VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES": " 5 "}
    )
    assert declared.queue.defect.identical_failures == 5
    assert ConfigLoader.environment_config().load({}).queue.defect.identical_failures == 3
    with pytest.raises(ValueError, match="VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES must be an int"):
        ConfigLoader.environment_config().load({"VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES": "three"})


def test_the_environment_declares_the_design_research_policy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An unattended driver opts a worker into recording research gaps without writing a
    vibey.toml; set, the variable beats the file; malformed, it fails the start."""
    from vibey.domain.engine.models.research_on_unavailable import ResearchOnUnavailable
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader

    variable = "VIBEY_DESIGN_RESEARCH_ON_UNAVAILABLE"
    assert (
        ConfigLoader.environment_config().load({}).design.research.on_unavailable
        is ResearchOnUnavailable.GATE
    )
    declared = ConfigLoader.environment_config().load({variable: " record_gap "})
    assert declared.design.research.on_unavailable is ResearchOnUnavailable.RECORD_GAP
    with pytest.raises(ConfigError, match=r"design.research.on_unavailable: must be one of"):
        ConfigLoader.environment_config().load({variable: "yes"})

    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        '[project]\nname = "demo"\n[design.research]\non_unavailable = "record_gap"\n'
    )
    monkeypatch.setenv(variable, "gate")
    assert ConfigLoader.load_config_from_path(config_path).design.research.on_unavailable is (
        ResearchOnUnavailable.GATE
    )
    monkeypatch.setenv(variable, "")  # empty is unset: the file's declaration stands
    assert ConfigLoader.load_config_from_path(config_path).design.research.on_unavailable is (
        ResearchOnUnavailable.RECORD_GAP
    )


def test_vibey_new_copies_a_declared_gate_timeout(tmp_path: Path) -> None:
    """A gate may resolve to its default only where the project declared it; the
    declaration reaches the worker through the project record `vibey new` writes."""
    config_path = tmp_path / "vibey.toml"
    config_path.write_text("[human_gates.timeout_defaults]\nchoice = 1440\n")

    assert "human_gates" in ConfigLoader.RUNTIME_CONFIG_KEYS
    assert ConfigLoader.load_runtime_config_from_path(config_path) == {
        "human_gates": {"timeout_defaults": {"choice": 1440}}
    }


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        ("[human_gates.timeout_defaults]\napproval = 60\n", "approval"),
        ("[human_gates.timeout_defaults]\nchoice = 0\n", "positive"),
    ],
)
def test_vibey_new_refuses_a_gate_timeout_it_cannot_honour(
    tmp_path: Path, toml: str, message: str
) -> None:
    from vibey.domain.engine.models.config_error import ConfigError

    config_path = tmp_path / "vibey.toml"
    config_path.write_text(toml)

    with pytest.raises(ConfigError, match=message):
        ConfigLoader.load_runtime_config_from_path(config_path)


def test_a_publish_table_reaches_the_project_and_is_what_the_publisher_reads(
    tmp_path: Path,
) -> None:
    """`vibey new` stores only the tables on the allow-list. Without `publish` there, a
    `[publish]` the operator wrote would be dropped and nothing would ever publish."""
    from vibey.domain.engine.services.publish_config import PublishConfig

    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        '[project]\nname = "x"\n\n[publish]\nmode = "interview"\nbase = "develop"\n'
        'visibility = "private"\ndraft = true\n'
    )

    stored = ConfigLoader.load_runtime_config_from_path(config_path)

    assert "publish" in ConfigLoader.RUNTIME_CONFIG_KEYS
    assert stored == {
        "publish": {
            "mode": "interview",
            "base": "develop",
            "visibility": "private",
            "draft": True,
        }
    }
    assert PublishConfig.from_data(stored) == PublishConfig(
        mode="interview", visibility="private", draft=True, base="develop"
    )


def test_a_publish_table_that_is_wrong_is_refused_when_the_project_is_created(
    tmp_path: Path,
) -> None:
    from vibey.domain.engine.models.config_error import ConfigError

    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[publish]\nmode = "sometimes"\n')

    with pytest.raises(ConfigError, match="publish.mode"):
        ConfigLoader.load_runtime_config_from_path(config_path)


_TRACKER = {
    "VIBEY_TRACKER_URL": "https://plane.test",
    "VIBEY_TRACKER_TOKEN": "t",
    "VIBEY_TRACKER_WORKSPACE_SLUG": "ws",
    "VIBEY_TRACKER_PROJECT_ID": "p1",
}


def test_environment_only_config_carries_a_complete_tracker() -> None:
    tracker = ConfigLoader.load_config_from_environment(_TRACKER).tracker
    assert (tracker.url, tracker.token, tracker.workspace_slug, tracker.project_id) == (
        "https://plane.test",
        "t",
        "ws",
        "p1",
    )


def test_environment_only_config_without_variables_leaves_every_surface_unset() -> None:
    config = ConfigLoader.load_config_from_environment({})
    assert not (config.tracker.url or config.docs.url or config.secrets.url or config.files.url)
    assert not (config.email.smtp_host or config.sms.url or config.messaging.url)
    assert not (config.config_store.url or config.cache.url or config.bus.url)
    assert not (config.blob.url or config.siem.url)


def test_environment_only_config_rejects_a_non_integer_book_id() -> None:
    with pytest.raises(ValueError):
        ConfigLoader.load_config_from_environment({"VIBEY_DOCS_BOOK_ID": "abc"})


def test_resolver_prefers_the_file_when_present(tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text('[project]\nname = "from-file"\n')
    resolver = StartupConfigResolver(environ=_TRACKER)
    config = resolver.resolve(tmp_path)
    assert config is not None
    assert config.project.name == "from-file"
    assert config.tracker.url == "https://plane.test"  # the environment still wins over the file
    assert not resolver.skipped_file


def test_resolver_warns_and_falls_back_on_a_malformed_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "vibey.toml").write_text("[project\nname =")
    resolver = StartupConfigResolver(environ=_TRACKER)
    with caplog.at_level(
        logging.WARNING, logger="vibey.bootstrap.engine.services.bootstrap_support"
    ):
        config = resolver.resolve(tmp_path)
    assert config is not None and config.tracker.project_id == "p1"
    assert resolver.skipped_file
    assert [r.getMessage() for r in caplog.records if "vibey.toml" in r.getMessage()]


def test_resolver_returns_none_and_warns_on_a_bad_variable(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    resolver = StartupConfigResolver(environ={"VIBEY_DOCS_BOOK_ID": "abc"})
    with caplog.at_level(
        logging.WARNING, logger="vibey.bootstrap.engine.services.bootstrap_support"
    ):
        assert resolver.resolve(tmp_path) is None
    assert len(caplog.records) == 1


def test_resolver_uses_the_environment_when_there_is_no_file(tmp_path: Path) -> None:
    config = StartupConfigResolver(environ=_TRACKER).resolve(tmp_path)
    assert config is not None and config.tracker.workspace_slug == "ws"


def test_resolver_logs_to_the_named_logger_by_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(
        logging.WARNING, logger="vibey.bootstrap.engine.services.bootstrap_support"
    ):
        StartupConfigResolver(environ={"VIBEY_DOCS_BOOK_ID": "abc"}).resolve(tmp_path)
    assert caplog.records[0].name == "vibey.bootstrap.engine.services.bootstrap_support"


def test_path_loader_reads_switches_from_the_given_environ(tmp_path: Path) -> None:
    path = tmp_path / "vibey.toml"
    path.write_text('[project]\nname = "x"\n')
    config = ConfigLoader.load_config_from_path(path, {"VIBEY_FEATURE_QWENLOOP": "on"})
    assert config.features.qwenloop


def test_environment_only_config_reads_switches_from_the_given_environ() -> None:
    assert ConfigLoader.load_config_from_environment(
        {"VIBEY_FEATURE_QWENLOOP": "on"}
    ).features.qwenloop


def test_resolver_satisfies_its_interface() -> None:
    assert isinstance(StartupConfigResolver(environ={}), StartupConfigResolverInterface)


def test_isolation_is_a_runtime_table_the_worker_reads_off_the_record(tmp_path: Path) -> None:
    """`vibey new` copies `[isolation]`, so the worker (`ContainerIsolation.from_config`) can
    read it off the project record; without the key the table was dropped and container
    isolation could never be on."""
    from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation

    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        '[isolation]\nlevel = "container"\nimage = "job:1"\ngate_image = "py:3"\n'
        'egress = ["api.anthropic.com"]\n'
    )

    assert "isolation" in ConfigLoader.RUNTIME_CONFIG_KEYS
    stored = ConfigLoader.load_runtime_config_from_path(config_path)
    assert stored["isolation"]["image"] == "job:1"
    assert ContainerIsolation.from_config(stored)._launcher is not None


def test_a_container_level_without_its_images_is_refused_when_the_project_is_created(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[isolation]\nlevel = "container"\n')
    with pytest.raises(ConfigError, match="isolation.image"):
        ConfigLoader.load_runtime_config_from_path(config_path)


# -- [bus] amqp_url/prefix, [queue] backend, [engines] invocation (#348) ------------------


def test_amqp_and_queue_env_overrides_win() -> None:
    import tomllib

    from vibey.domain.engine.services.config import Config
    from vibey.infrastructure.engine.services.config_loader import ConfigLoader

    data = tomllib.loads(
        '[project]\nname = "x"\n[bus]\namqp_url = "amqp://file/"\nprefix = "fromfile"\n'
        '[queue]\nbackend = "postgres"\n[engines]\ninvocation = "subprocess"\n'
    )
    ConfigLoader.apply_env_overrides(
        data,
        {
            "VIBEY_QUEUE_BACKEND": "rabbitmq",
            "VIBEY_BUS_AMQP_URL": "amqp://u:p@h:5672/",
            "VIBEY_BUS_PREFIX": "acme",
            "VIBEY_ENGINE_INVOCATION": "service",
        },
    )
    assert data["queue"]["backend"] == "rabbitmq"
    assert data["bus"] == {"amqp_url": "amqp://u:p@h:5672/", "prefix": "acme"}
    assert data["engines"]["invocation"] == "service"
    assert (
        Config.load_config_from_string(
            '[project]\nname = "x"\n[queue]\nbackend = "rabbitmq"\n'
        ).queue.backend
        == "rabbitmq"
    )


def test_empty_amqp_env_value_is_unset() -> None:
    import tomllib

    from vibey.infrastructure.engine.services.config_loader import ConfigLoader

    data = tomllib.loads('[bus]\namqp_url = "amqp://file/"\n[queue]\nbackend = "rabbitmq"\n')
    ConfigLoader.apply_env_overrides(
        data,
        {"VIBEY_BUS_AMQP_URL": "", "VIBEY_QUEUE_BACKEND": "  ", "VIBEY_BUS_PREFIX": ""},
    )
    assert data == {"bus": {"amqp_url": "amqp://file/"}, "queue": {"backend": "rabbitmq"}}


def test_the_deploy_table_is_stored_for_project_creation(tmp_path: Path) -> None:
    path = tmp_path / "vibey.toml"
    path.write_text('[deploy]\ntarget = "azure"\n')

    assert ConfigLoader.load_runtime_config_from_path(path) == {"deploy": {"target": "azure"}}


def test_a_deploy_target_without_an_adapter_is_refused_before_persistence(tmp_path: Path) -> None:
    path = tmp_path / "vibey.toml"
    path.write_text('[deploy]\ntarget = "aws"\n')

    with pytest.raises(ConfigError, match=re.escape("deploy.target")):
        ConfigLoader.load_runtime_config_from_path(path)


_SURFACE_KEYS = {
    "VIBEY_SURFACES_TRANSPORT": ("transport", "queue", "queue"),
    "VIBEY_SURFACES_READ_TIMEOUT_SECONDS": ("read_timeout_seconds", "6", 6),
    "VIBEY_SURFACES_WRITE_TIMEOUT_SECONDS": ("write_timeout_seconds", "31", 31),
    "VIBEY_SURFACES_OPERATION_TIMEOUT_SECONDS": ("operation_timeout_seconds", "61", 61),
    "VIBEY_SURFACES_DELIVERY_LIMIT": ("delivery_limit", "7", 7),
    "VIBEY_SURFACES_READ_PREFETCH": ("read_prefetch", "32", 32),
    "VIBEY_SURFACES_INLINE_MAX_BYTES": ("inline_max_bytes", "2048", 2048),
}


def test_surfaces_env_overrides_win_over_the_file() -> None:
    data: dict[str, object] = {"surfaces": {"transport": "direct", "read_prefetch": 8}}

    ConfigLoader.apply_env_overrides(
        data, {variable: raw for variable, (_, raw, _value) in _SURFACE_KEYS.items()}
    )

    assert data["surfaces"] == {key: value for key, _raw, value in _SURFACE_KEYS.values()}


def test_a_dotted_table_nests() -> None:
    environ = {"VIBEY_SURFACES_CACHE_MEMO_MAX_ENTRIES": "7"}

    assert ConfigLoader.apply_env_overrides({}, environ) == {
        "surfaces": {"cache": {"memo_max_entries": 7}}
    }


@pytest.mark.parametrize("data", [{"surfaces": "x"}, {"surfaces": {"cache": 3}}])
def test_a_non_table_level_is_refused_by_its_dotted_name(data: dict[str, object]) -> None:
    with pytest.raises(ValueError, match=r"^surfaces\.cache must be a table$"):
        ConfigLoader.apply_env_overrides(data, {"VIBEY_SURFACES_CACHE_MEMO_MAX_ENTRIES": "7"})


@pytest.mark.parametrize(
    "variable",
    [
        *[v for v in _SURFACE_KEYS if v != "VIBEY_SURFACES_TRANSPORT"],
        "VIBEY_SURFACES_CACHE_MEMO_MAX_ENTRIES",
    ],
)
def test_surfaces_integer_variables_must_be_integers(variable: str) -> None:
    with pytest.raises(ValueError, match=f"{variable} must be an integer"):
        ConfigLoader.apply_env_overrides({}, {variable: "many"})


def test_an_empty_surfaces_variable_is_unset() -> None:
    data: dict[str, object] = {"surfaces": {"transport": "direct"}}

    ConfigLoader.apply_env_overrides(data, {"VIBEY_SURFACES_TRANSPORT": "  "})

    assert data == {"surfaces": {"transport": "direct"}}


# ── [measure] (vibey#645) ────────────────────────────────────────────────────


def test_measure_environment_overrides_the_file(tmp_path: Path) -> None:
    path = tmp_path / "vibey.toml"
    path.write_text("[measure]\nsample_seconds = 30\nfamily_spans = true\n")

    measure = ConfigLoader.measure_config().load(path, {"VIBEY_MEASURE_SAMPLE_SECONDS": "5"})

    assert (measure.sample_seconds, measure.family_spans) == (5, True)


def test_measure_without_a_file_reads_the_environment(tmp_path: Path) -> None:
    project_id = uuid4()

    measure = ConfigLoader.measure_config().load(
        tmp_path / "missing.toml",
        {
            "VIBEY_MEASURE_FLEET_PROJECT_ID": str(project_id),
            "VIBEY_MEASURE_SAMPLE_SECONDS": "5",
            "VIBEY_MEASURE_FAMILY_TELEMETRY": " Off ",
            "VIBEY_MEASURE_LOGS": "a.jsonl, b.jsonl",
            "VIBEY_MEASURE_AMQP_QUEUES": "jobs",
        },
    )

    assert measure.fleet_project_id == project_id
    assert (measure.sample_seconds, measure.family_telemetry) == (5, False)
    assert (measure.logs, measure.amqp_queues) == (("a.jsonl", "b.jsonl"), ("jobs",))


def test_measure_boolean_environment_rejects_garbage(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="VIBEY_MEASURE_FAMILY_SPANS"):
        ConfigLoader.measure_config().load(
            tmp_path / "missing.toml", {"VIBEY_MEASURE_FAMILY_SPANS": "maybe"}
        )


def test_the_measure_loader_ignores_unrelated_malformed_variables(tmp_path: Path) -> None:
    measure = ConfigLoader.measure_config().load(
        tmp_path / "missing.toml", {"VIBEY_ENGINES_PAID_DAILY_CAP": "many"}
    )

    assert measure == MeasureConfig()


def test_the_measure_loader_is_its_declared_seam() -> None:
    assert isinstance(ConfigLoader.measure_config(), MeasureConfigLoaderInterface)


def test_the_environment_overlay_carries_the_measure_variables() -> None:
    data = ConfigLoader.apply_env_overrides({}, {"VIBEY_MEASURE_LOGS": "a.jsonl"})

    assert MeasureConfig.from_data(data).logs == ("a.jsonl",)


def test_engines_evidence_environment_overrides(tmp_path: Path) -> None:
    path = tmp_path / "vibey.toml"
    path.write_text(
        '[project]\nname = "x"\n\n[engines.evidence]\nwindow = 50\nfloor = 0.6\nceiling = 1.6\n'
    )

    evidence = ConfigLoader.load_config_from_path(
        path,
        {
            "VIBEY_ENGINES_EVIDENCE_ENABLED": "off",
            "VIBEY_ENGINES_EVIDENCE_FLOOR": "0.9",
            "VIBEY_ENGINES_EVIDENCE_MIN_SAMPLES": "3",
            "VIBEY_ENGINES_EVIDENCE_SUCCESS_SHARE": "0.25",
            "VIBEY_ENGINES_EVIDENCE_WINDOW": "10",
        },
    ).engines.evidence

    assert evidence.enabled is False
    assert evidence.window == 10
    assert (evidence.floor, evidence.ceiling) == (0.9, 1.6)
    assert (evidence.min_samples, evidence.success_share) == (3, 0.25)


def test_a_malformed_evidence_number_names_its_variable() -> None:
    with pytest.raises(ValueError, match="VIBEY_ENGINES_EVIDENCE_CEILING must be a number"):
        ConfigLoader.load_config_from_environment({"VIBEY_ENGINES_EVIDENCE_CEILING": "high"})


def test_only_the_build_parallelism_of_phases_reaches_a_project(tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        '[phases.build]\neffort = "standard"\nparallelism = 3\n\n[phases.design]\neffort = "max"\n'
    )

    assert ConfigLoader.load_runtime_config_from_path(config_path) == {
        "phases": {"build": {"parallelism": 3}}
    }


def test_a_parallelism_below_one_is_refused_before_persistence(tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text("[phases.build]\nparallelism = 0\n")

    with pytest.raises(ValueError, match="phases.build.parallelism"):
        ConfigLoader.load_runtime_config_from_path(config_path)
