# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import logging
import re
from pathlib import Path

import pytest

from vibey.domain.engine.config import ConfigError
from vibey.infrastructure.engine.config_loader import (
    RUNTIME_CONFIG_KEYS,
    StartupConfigResolver,
    load_config_from_environment,
    load_config_from_path,
    load_runtime_config_from_path,
)
from vibey.infrastructure.engine.interfaces.config_loader_interface import (
    StartupConfigResolverInterface,
)


def test_load_config_from_path_reads_and_parses(tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n')

    config = load_config_from_path(config_path)

    assert config.project.name == "from-disk"


def test_environment_enables_qwenloop(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n')
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "yes")
    assert load_config_from_path(config_path).features.qwenloop


def test_invalid_environment_override_is_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n')
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "maybe")
    with pytest.raises(ValueError, match="boolean"):
        load_config_from_path(config_path)


def test_environment_rejects_non_table_features(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('features = "bad"\n[project]\nname = "from-disk"\n')
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "true")
    with pytest.raises(ValueError, match="table"):
        load_config_from_path(config_path)


def test_environment_switches_every_local_engine_the_same_way(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """One table of switches for the loader and the worker's resolver alike."""
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n\n[features]\nqwenloop = true\n')
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "off")
    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "on")

    config = load_config_from_path(config_path)

    assert config.features.qwenloop is False
    assert config.features.claudeloop_local is True
    assert config.engines.enabled[-1] == "claudeloop-local"


def test_a_non_boolean_claudeloop_local_switch_names_itself(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "from-disk"\n')
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "sometimes")
    with pytest.raises(ValueError, match="VIBEY_FEATURE_CLAUDELOOP_LOCAL must be a boolean"):
        load_config_from_path(config_path)


def test_runtime_tables_are_loaded_for_project_creation(tmp_path: Path) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        "[notifications]\nenabled = true\n\n"
        '[[notifications.webhooks]]\nurl = "https://example.test/hook"\n\n'
        "[telemetry]\nenabled = false\n"
    )

    assert load_runtime_config_from_path(config_path) == {
        "notifications": {
            "enabled": True,
            "webhooks": [{"url": "https://example.test/hook"}],
        },
        "telemetry": {"enabled": False},
    }


def test_runtime_tables_ignore_missing_files_and_unrelated_config(tmp_path: Path) -> None:
    assert load_runtime_config_from_path(tmp_path / "missing.toml") == {}

    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "x"\n\n[features]\nqwenloop = true\n')
    assert load_runtime_config_from_path(config_path) == {}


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
        load_runtime_config_from_path(config_path)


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

    config = load_config_from_path(config_path)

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

    assert load_config_from_path(config_path).tracker.url == "http://env"


def test_surface_env_overlay_ignores_empty_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "x"\n')
    monkeypatch.setenv("VIBEY_TRACKER_URL", "   ")

    assert load_config_from_path(config_path).tracker.url is None


def test_surface_env_overlay_rejects_bad_integers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[project]\nname = "x"\n')
    monkeypatch.setenv("VIBEY_DOCS_BOOK_ID", "many")

    with pytest.raises(ValueError, match="VIBEY_DOCS_BOOK_ID must be an integer"):
        load_config_from_path(config_path)


def test_surface_env_overlay_rejects_non_table_sections(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('tracker = "nope"\n[project]\nname = "x"\n')
    monkeypatch.setenv("VIBEY_TRACKER_URL", "http://env")

    with pytest.raises(ValueError, match="tracker must be a table"):
        load_config_from_path(config_path)


# -- QueueConfigLoader (ADR-0054) ----------------------------------------------------


def test_queue_config_reads_declared_sources_without_a_project_table(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.config_loader import QUEUE_CONFIG
    from vibey.infrastructure.engine.interfaces import QueueConfigLoaderInterface

    path = tmp_path / "vibey.toml"
    path.write_text('[queue.priority]\nsources = ["storm"]\n')

    assert isinstance(QUEUE_CONFIG, QueueConfigLoaderInterface)
    assert QUEUE_CONFIG.load(path).priority.sources == ("storm",)


def test_a_missing_file_declares_no_source(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.config_loader import QueueConfigLoader

    assert QueueConfigLoader().load(tmp_path / "absent.toml").priority.sources == ()


def test_a_malformed_file_is_an_error_never_an_empty_declaration(tmp_path: Path) -> None:
    from vibey.domain.engine.config import ConfigError
    from vibey.infrastructure.engine.config_loader import QueueConfigLoader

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

    assert "gates" in RUNTIME_CONFIG_KEYS
    assert "engine_environment" in RUNTIME_CONFIG_KEYS
    assert load_runtime_config_from_path(config_path) == {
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
        load_runtime_config_from_path(config_path)


# -- [queue.reap] and the environment alone (ADR-0056) --------------------------------


def test_the_queue_reap_overlay_reaches_a_nested_table_with_its_types() -> None:
    from vibey.infrastructure.engine.config_loader import apply_env_overrides

    data: dict[str, object] = {"queue": {"priority": {"sources": ["storm"]}}}
    apply_env_overrides(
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
    from vibey.infrastructure.engine.config_loader import apply_env_overrides

    with pytest.raises(ValueError, match=match):
        apply_env_overrides({}, environ)


def test_a_nested_overlay_refuses_a_non_table_parent() -> None:
    from vibey.infrastructure.engine.config_loader import apply_env_overrides

    with pytest.raises(ValueError, match="queue.reap must be a table"):
        apply_env_overrides({"queue": 3}, {"VIBEY_QUEUE_REAP_ENABLED": "1"})


def test_the_environment_alone_declares_the_bus_and_the_reaper() -> None:
    """A cluster pod has no vibey.toml; the chart puts everything in its environment."""
    from vibey.infrastructure.engine.config_loader import (
        ENVIRONMENT_CONFIG,
        EnvironmentConfigLoader,
    )
    from vibey.infrastructure.engine.interfaces.class_contracts import (
        EnvironmentConfigLoaderInterface,
    )

    assert isinstance(ENVIRONMENT_CONFIG, EnvironmentConfigLoaderInterface)
    config = ENVIRONMENT_CONFIG.load(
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
    assert ENVIRONMENT_CONFIG.load({}).bus.url is None


def test_the_environment_alone_refuses_a_threshold_out_of_range() -> None:
    from vibey.infrastructure.engine.config_loader import ENVIRONMENT_CONFIG

    with pytest.raises(ConfigError, match="queue.reap.interval_seconds"):
        ENVIRONMENT_CONFIG.load({"VIBEY_QUEUE_REAP_INTERVAL_SECONDS": "0"})


def test_the_environment_alone_declares_the_defect_threshold() -> None:
    """A cluster pod has no vibey.toml; `[queue.defect]` comes from its environment."""
    from vibey.infrastructure.engine.config_loader import ENVIRONMENT_CONFIG

    declared = ENVIRONMENT_CONFIG.load({"VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES": " 5 "})
    assert declared.queue.defect.identical_failures == 5
    assert ENVIRONMENT_CONFIG.load({}).queue.defect.identical_failures == 3
    with pytest.raises(ValueError, match="VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES must be an int"):
        ENVIRONMENT_CONFIG.load({"VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES": "three"})


def test_the_environment_declares_the_design_research_policy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An unattended driver opts a worker into recording research gaps without writing a
    vibey.toml; set, the variable beats the file; malformed, it fails the start."""
    from vibey.domain.engine.research_gap import ResearchOnUnavailable
    from vibey.infrastructure.engine.config_loader import ENVIRONMENT_CONFIG

    variable = "VIBEY_DESIGN_RESEARCH_ON_UNAVAILABLE"
    assert ENVIRONMENT_CONFIG.load({}).design.research.on_unavailable is ResearchOnUnavailable.GATE
    declared = ENVIRONMENT_CONFIG.load({variable: " record_gap "})
    assert declared.design.research.on_unavailable is ResearchOnUnavailable.RECORD_GAP
    with pytest.raises(ConfigError, match=r"design.research.on_unavailable: must be one of"):
        ENVIRONMENT_CONFIG.load({variable: "yes"})

    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        '[project]\nname = "demo"\n[design.research]\non_unavailable = "record_gap"\n'
    )
    monkeypatch.setenv(variable, "gate")
    assert load_config_from_path(config_path).design.research.on_unavailable is (
        ResearchOnUnavailable.GATE
    )
    monkeypatch.setenv(variable, "")  # empty is unset: the file's declaration stands
    assert load_config_from_path(config_path).design.research.on_unavailable is (
        ResearchOnUnavailable.RECORD_GAP
    )


def test_vibey_new_copies_a_declared_gate_timeout(tmp_path: Path) -> None:
    """A gate may resolve to its default only where the project declared it; the
    declaration reaches the worker through the project record `vibey new` writes."""
    config_path = tmp_path / "vibey.toml"
    config_path.write_text("[human_gates.timeout_defaults]\nchoice = 1440\n")

    assert "human_gates" in RUNTIME_CONFIG_KEYS
    assert load_runtime_config_from_path(config_path) == {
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
    from vibey.domain.engine.config import ConfigError

    config_path = tmp_path / "vibey.toml"
    config_path.write_text(toml)

    with pytest.raises(ConfigError, match=message):
        load_runtime_config_from_path(config_path)


def test_a_publish_table_reaches_the_project_and_is_what_the_publisher_reads(
    tmp_path: Path,
) -> None:
    """`vibey new` stores only the tables on the allow-list. Without `publish` there, a
    `[publish]` the operator wrote would be dropped and nothing would ever publish."""
    from vibey.domain.engine.config import PublishConfig

    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        '[project]\nname = "x"\n\n[publish]\nmode = "interview"\nbase = "develop"\n'
        'visibility = "private"\ndraft = true\n'
    )

    stored = load_runtime_config_from_path(config_path)

    assert "publish" in RUNTIME_CONFIG_KEYS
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
    from vibey.domain.engine.config import ConfigError

    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[publish]\nmode = "sometimes"\n')

    with pytest.raises(ConfigError, match="publish.mode"):
        load_runtime_config_from_path(config_path)


_TRACKER = {
    "VIBEY_TRACKER_URL": "https://plane.test",
    "VIBEY_TRACKER_TOKEN": "t",
    "VIBEY_TRACKER_WORKSPACE_SLUG": "ws",
    "VIBEY_TRACKER_PROJECT_ID": "p1",
}


def test_environment_only_config_carries_a_complete_tracker() -> None:
    tracker = load_config_from_environment(_TRACKER).tracker
    assert (tracker.url, tracker.token, tracker.workspace_slug, tracker.project_id) == (
        "https://plane.test",
        "t",
        "ws",
        "p1",
    )


def test_environment_only_config_without_variables_leaves_every_surface_unset() -> None:
    config = load_config_from_environment({})
    assert not (config.tracker.url or config.docs.url or config.secrets.url or config.files.url)
    assert not (config.email.smtp_host or config.sms.url or config.messaging.url)
    assert not (config.config_store.url or config.cache.url or config.bus.url)
    assert not (config.blob.url or config.siem.url)


def test_environment_only_config_rejects_a_non_integer_book_id() -> None:
    with pytest.raises(ValueError):
        load_config_from_environment({"VIBEY_DOCS_BOOK_ID": "abc"})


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
    with caplog.at_level(logging.WARNING, logger="vibey.bootstrap.engine.bootstrap"):
        config = resolver.resolve(tmp_path)
    assert config is not None and config.tracker.project_id == "p1"
    assert resolver.skipped_file
    assert [r.getMessage() for r in caplog.records if "vibey.toml" in r.getMessage()]


def test_resolver_returns_none_and_warns_on_a_bad_variable(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    resolver = StartupConfigResolver(environ={"VIBEY_DOCS_BOOK_ID": "abc"})
    with caplog.at_level(logging.WARNING, logger="vibey.bootstrap.engine.bootstrap"):
        assert resolver.resolve(tmp_path) is None
    assert len(caplog.records) == 1


def test_resolver_uses_the_environment_when_there_is_no_file(tmp_path: Path) -> None:
    config = StartupConfigResolver(environ=_TRACKER).resolve(tmp_path)
    assert config is not None and config.tracker.workspace_slug == "ws"


def test_resolver_logs_to_the_named_logger_by_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="vibey.bootstrap.engine.bootstrap"):
        StartupConfigResolver(environ={"VIBEY_DOCS_BOOK_ID": "abc"}).resolve(tmp_path)
    assert caplog.records[0].name == "vibey.bootstrap.engine.bootstrap"


def test_path_loader_reads_switches_from_the_given_environ(tmp_path: Path) -> None:
    path = tmp_path / "vibey.toml"
    path.write_text('[project]\nname = "x"\n')
    config = load_config_from_path(path, {"VIBEY_FEATURE_QWENLOOP": "on"})
    assert config.features.qwenloop


def test_environment_only_config_reads_switches_from_the_given_environ() -> None:
    assert load_config_from_environment({"VIBEY_FEATURE_QWENLOOP": "on"}).features.qwenloop


def test_resolver_satisfies_its_interface() -> None:
    assert isinstance(StartupConfigResolver(environ={}), StartupConfigResolverInterface)


def test_isolation_is_a_runtime_table_the_worker_reads_off_the_record(tmp_path: Path) -> None:
    """`vibey new` copies `[isolation]`, so the worker (`ContainerIsolation.from_config`) can
    read it off the project record; without the key the table was dropped and container
    isolation could never be on."""
    from vibey.infrastructure.engine.container.isolation import ContainerIsolation

    config_path = tmp_path / "vibey.toml"
    config_path.write_text(
        '[isolation]\nlevel = "container"\nimage = "job:1"\ngate_image = "py:3"\n'
        'egress = ["api.anthropic.com"]\n'
    )

    assert "isolation" in RUNTIME_CONFIG_KEYS
    stored = load_runtime_config_from_path(config_path)
    assert stored["isolation"]["image"] == "job:1"
    assert ContainerIsolation.from_config(stored)._launcher is not None


def test_a_container_level_without_its_images_is_refused_when_the_project_is_created(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "vibey.toml"
    config_path.write_text('[isolation]\nlevel = "container"\n')
    with pytest.raises(ConfigError, match="isolation.image"):
        load_runtime_config_from_path(config_path)


# -- [bus] amqp_url/prefix, [queue] backend, [engines] invocation (#348) ------------------


def test_amqp_and_queue_env_overrides_win() -> None:
    import tomllib

    from vibey.domain.engine.config import load_config_from_string
    from vibey.infrastructure.engine.config_loader import apply_env_overrides

    data = tomllib.loads(
        '[project]\nname = "x"\n[bus]\namqp_url = "amqp://file/"\nprefix = "fromfile"\n'
        '[queue]\nbackend = "postgres"\n[engines]\ninvocation = "subprocess"\n'
    )
    apply_env_overrides(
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
        load_config_from_string(
            '[project]\nname = "x"\n[queue]\nbackend = "rabbitmq"\n'
        ).queue.backend
        == "rabbitmq"
    )


def test_empty_amqp_env_value_is_unset() -> None:
    import tomllib

    from vibey.infrastructure.engine.config_loader import apply_env_overrides

    data = tomllib.loads('[bus]\namqp_url = "amqp://file/"\n[queue]\nbackend = "rabbitmq"\n')
    apply_env_overrides(
        data,
        {"VIBEY_BUS_AMQP_URL": "", "VIBEY_QUEUE_BACKEND": "  ", "VIBEY_BUS_PREFIX": ""},
    )
    assert data == {"bus": {"amqp_url": "amqp://file/"}, "queue": {"backend": "rabbitmq"}}
