# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import dataclasses
import json
from uuid import uuid4

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.evidence_band import EvidenceBand
from vibey.domain.engine.models.evidence_config import EvidenceConfig
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.services import test_harness_config
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.env_name_patterns import EnvNamePatterns
from vibey.domain.engine.services.interfaces import test_harness_config_interface
from vibey.domain.engine.services.measure_config import MeasureConfig

ARCHITECTURE_DOC_EXAMPLE = """
[project]
name          = "my-app"
repo          = "."
max_cycles    = 10
strict_loopback = false          # true forces REVIEW -> DESIGN always

[isolation]
level         = "container"      # worktree | container | vm
image         = "ghcr.io/example/vibey-job:1"
gate_image    = "python:3.12-slim"
allow_push    = false
egress        = [
    "api.anthropic.com", "api.openai.com", "api.cursor.sh", "generativelanguage.googleapis.com"
]

[budget]
max_dollars_per_cycle = 40.0
max_dollars_total     = 250.0
max_turns_per_item    = 60

[engines]
enabled = ["claudeloop", "codexloop"]

[engines.weights]                # base rotation weights
claudeloop = 3
codexloop  = 2

[phases.design]
effort   = "high"
engines  = ["claudeloop", "codexloop"]     # optional per-phase allow-list

[phases.build]
effort      = "low"
parallelism = 4

[phases.review]
effort = "high"

[provision]
plugins = [
    "software-architecture", "quality-engineering", "security-first-dev", "engineering-process"
]

[deploy]
enabled = false
target  = "azure"
iac     = "bicep"
"""


def test_architecture_doc_example_parses_every_field() -> None:
    config = Config.load_config_from_string(ARCHITECTURE_DOC_EXAMPLE)

    assert config.project.name == "my-app"
    assert config.project.repo == "."
    assert config.project.max_cycles == 10
    assert config.project.strict_loopback is False

    assert config.isolation.level == "container"
    assert config.isolation.allow_push is False
    assert config.isolation.egress == (
        "api.anthropic.com",
        "api.openai.com",
        "api.cursor.sh",
        "generativelanguage.googleapis.com",
    )

    assert config.budget.max_dollars_per_cycle == 40.0
    assert config.budget.max_dollars_total == 250.0
    assert config.budget.max_turns_per_item == 60

    assert config.engines.enabled == ("claudeloop", "codexloop")
    assert config.engines.weights == {"claudeloop": 3, "codexloop": 2}

    assert config.phases.design.effort == "high"
    assert config.phases.design.engines == ("claudeloop", "codexloop")
    assert config.phases.build.effort == "low"
    assert config.phases.build.parallelism == 4
    assert config.phases.review.effort == "high"

    assert config.provision.plugins == (
        "software-architecture",
        "quality-engineering",
        "security-first-dev",
        "engineering-process",
    )

    assert config.deploy.enabled is False
    assert config.deploy.target == "azure"
    assert config.deploy.iac == "bicep"


def test_minimal_config_applies_defaults() -> None:
    config = Config.load_config_from_string('[project]\nname = "tiny"\n')

    assert config.project.name == "tiny"
    assert config.project.max_cycles == 10
    assert config.isolation.level == "worktree"
    assert config.engines.enabled == ("claudeloop",)
    assert config.phases.design.effort == "high"
    assert config.phases.build.effort == "low"
    assert config.phases.review.effort == "high"
    assert config.deploy.enabled is False
    assert config.features.gptossloop is False
    assert config.features.qwenloop is False
    assert config.qwenloop.backend == "auto"
    assert config.notifications.enabled is False
    assert not hasattr(config.notifications, "desktop")
    assert config.notifications.messaging is True
    assert config.notifications.email_to == ()
    assert config.notifications.sms_to == ()
    assert config.notifications.webhooks == ()
    assert config.telemetry.enabled is True
    assert config.telemetry.export_path is None
    assert config.telemetry.max_spans == 10_000
    assert config.telemetry.max_samples == 1_000


def test_telemetry_buffer_caps_load_from_toml() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "capped"\n\n[telemetry]\nmax_spans = 50\nmax_samples = 7\n'
    )

    assert config.telemetry.max_spans == 50
    assert config.telemetry.max_samples == 7


@pytest.mark.parametrize("value", ["true", "false"])
def test_the_retired_desktop_key_is_tolerated_and_ignored(value: str) -> None:
    """The OS desktop channel is retired (ADR-0108 amendment): a vibey.toml that still sets
    `desktop` under `[notifications]` loads, and the key changes nothing."""
    config = Config.load_config_from_string(
        f'[project]\nname = "old"\n\n[notifications]\nenabled = true\ndesktop = {value}\n'
    )

    assert config.notifications.enabled is True
    assert not hasattr(config.notifications, "desktop")


@pytest.mark.parametrize(
    "fragment, match",
    [
        ('[notifications]\nemail_to = "ops@example.test"', "notifications.email_to"),
        ("[notifications]\nsms_to = [1]", "notifications.sms_to"),
        ('[notifications]\nmessaging = "yes"', "notifications.messaging"),
    ],
)
def test_notification_channel_keys_are_typed(fragment: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'[project]\nname = "x"\n\n{fragment}\n')


@pytest.mark.parametrize(
    "fragment, match",
    [
        ("[telemetry]\nmax_spans = 0", "telemetry.max_spans"),
        ("[telemetry]\nmax_samples = 0", "telemetry.max_samples"),
        ("[telemetry]\nmax_spans = -5", "telemetry.max_spans"),
        ('[telemetry]\nmax_samples = "many"', "telemetry.max_samples"),
    ],
)
def test_telemetry_buffer_caps_must_be_at_least_one(fragment: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'[project]\nname = "x"\n\n{fragment}\n')


def test_notifications_and_telemetry_parse_from_toml() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "observable"\n\n'
        '[notifications]\nenabled = true\nmessaging = false\nemail_to = [" ops@example.test ", "  "]\n'
        'sms_to = ["+15550100"]\n\n'
        '[[notifications.webhooks]]\nurl = " https://example.test/hook "\nsecret = "s3cret"\n\n'
        '[telemetry]\nenabled = false\nexport_path = ".vibey/telemetry.json"\n'
    )

    assert config.notifications.enabled is True
    assert config.notifications.messaging is False
    assert config.notifications.email_to == ("ops@example.test",)
    assert config.notifications.sms_to == ("+15550100",)
    assert config.notifications.webhooks[0].url == "https://example.test/hook"
    assert config.notifications.webhooks[0].secret == "s3cret"
    assert config.telemetry.enabled is False
    assert config.telemetry.export_path == ".vibey/telemetry.json"


@pytest.mark.parametrize(
    "fragment, match",
    [
        ('[notifications]\nwebhooks = "bad"', "notifications.webhooks"),
        ("[notifications]\nwebhooks = [1]", "must be a table"),
        ('[[notifications.webhooks]]\nurl = " "', "must not be empty"),
        ('[[notifications.webhooks]]\nurl = "https://x"\nsecret = 7', "must be a str"),
        ('[notifications]\nenabled = "yes"', "notifications.enabled"),
        ('[telemetry]\nenabled = "yes"', "telemetry.enabled"),
        ("[telemetry]\nexport_path = 7", "telemetry.export_path"),
    ],
)
def test_invalid_notification_or_telemetry_config_is_rejected(fragment: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'[project]\nname = "x"\n\n{fragment}\n')


def test_qwenloop_feature_auto_includes_standby() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "x"\n\n[features]\nqwenloop = true\n\n'
        '[qwenloop]\nbackend = "llama.cpp"\n'
    )
    assert "qwenloop" in config.engines.enabled
    assert config.qwenloop.backend == "llama.cpp"


def test_gptossloop_request_needs_its_feature() -> None:
    """The local sovereign runner is off by default: a request for it needs its switch."""
    with pytest.raises(ConfigError, match="features.gptossloop"):
        Config.load_config_from_string(
            '[project]\nname = "x"\n\n[engines]\nenabled = ["gptossloop"]\n'
        )
    config = Config.load_config_from_string(
        '[project]\nname = "x"\n\n[features]\ngptossloop = true\n\n'
        '[engines]\nenabled = ["gptossloop"]\n'
    )
    assert config.engines.enabled == ("gptossloop",)


def test_qwenloop_request_requires_its_feature_and_says_what_it_became() -> None:
    """ADR-0064: qwenloop is the opt-in Qwen engine now, and the gpt-oss one is gptossloop."""
    with pytest.raises(ConfigError, match="features.qwenloop.*gptossloop"):
        Config.load_config_from_string(
            '[project]\nname = "x"\n\n[engines]\nenabled = ["qwenloop"]\n'
        )
    config = Config.load_config_from_string(
        '[project]\nname = "x"\n\n[features]\nqwenloop = true\n\n'
        '[engines]\nenabled = ["qwenloop"]\n'
    )
    assert config.engines.enabled == ("qwenloop",)


def test_gptossloop_is_off_until_its_feature_switches_it_on() -> None:
    """Off by default: the pool is the Claude Code CLI, and gptossloop joins only when its
    switch is declared on."""
    default = Config.load_config_from_string('[project]\nname = "x"\n')
    assert default.engines.enabled == ("claudeloop",)
    assert not default.features.enables("gptossloop")
    on = Config.load_config_from_string('[project]\nname = "x"\n\n[features]\ngptossloop = true\n')
    assert on.features.enables("gptossloop")
    assert on.engines.enabled == ("claudeloop", "gptossloop")


def test_invalid_qwenloop_config_is_rejected() -> None:
    with pytest.raises(ConfigError):
        Config.load_config_from_string(
            '[project]\nname = "x"\n\n[features]\nqwenloop = true\n\n'
            '[qwenloop]\nbackend = "ollama"\n'
        )
    with pytest.raises(ConfigError, match="non-negative"):
        Config.load_config_from_string(
            '[project]\nname = "x"\n\n[features]\nqwenloop = true\n\n'
            "[qwenloop]\nidle_timeout_seconds = -1\n"
        )
    with pytest.raises(ConfigError, match="must be positive"):
        Config.load_config_from_string(
            '[project]\nname = "x"\n\n[features]\nqwenloop = true\n\n'
            "[qwenloop]\ncontext_window = 0\n"
        )


def test_missing_project_table_is_rejected() -> None:
    with pytest.raises(ConfigError):
        Config.load_config_from_string("")


def test_missing_project_name_is_rejected() -> None:
    with pytest.raises(ConfigError):
        Config.load_config_from_string('[project]\nrepo = "."\n')


def test_wrong_type_for_project_name_is_rejected() -> None:
    with pytest.raises(ConfigError):
        Config.load_config_from_string("[project]\nname = 42\n")


def test_invalid_isolation_level_is_rejected() -> None:
    text = '[project]\nname = "x"\n\n[isolation]\nlevel = "chroot"\n'
    with pytest.raises(ConfigError):
        Config.load_config_from_string(text)


def test_invalid_phase_effort_is_rejected() -> None:
    text = '[project]\nname = "x"\n\n[phases.build]\neffort = "extreme"\n'
    with pytest.raises(ConfigError):
        Config.load_config_from_string(text)


def test_unknown_engine_in_enabled_list_is_rejected() -> None:
    text = '[project]\nname = "x"\n\n[engines]\nenabled = ["claudeloop", "chatgpt"]\n'
    with pytest.raises(ConfigError):
        Config.load_config_from_string(text)


def test_unknown_engine_in_weights_is_rejected() -> None:
    text = '[project]\nname = "x"\n\n[engines.weights]\nchatgpt = 1\n'
    with pytest.raises(ConfigError, match=r"unknown engine 'chatgpt'$"):
        Config.load_config_from_string(text)


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
@pytest.mark.parametrize(
    ("table", "path"),
    [
        ('[engines]\nenabled = ["claudeloop", "{engine}"]\n', "engines.enabled"),
        ("[engines.weights]\n{engine} = 1\n", "engines.weights"),
        ('[phases.design]\nengines = ["{engine}"]\n', "phases.design.engines"),
        ('[phases.build]\nengines = ["codexloop", "{engine}"]\n', "phases.build.engines"),
        ('[phases.review]\nengines = ["{engine}"]\n', "phases.review.engines"),
    ],
)
def test_a_vibey_toml_naming_a_retired_engine_is_refused_naming_adr_0078(
    retired: str, table: str, path: str
) -> None:
    """ADR-0078 retired cursorloop and agyloop. A project file still naming one fails
    loudly, at the key that names it and naming the decision -- a phase's engine list
    included, which is otherwise not checked and would drop it without a word (12.e)."""
    text = '[project]\nname = "x"\n\n' + table.format(engine=retired)
    with pytest.raises(ConfigError) as caught:
        Config.load_config_from_string(text)
    assert caught.value.path == path
    assert f"unknown engine {retired!r} -- " in caught.value.message
    assert "ADR-0078" in caught.value.message


def test_a_phase_engine_list_of_known_engines_still_parses() -> None:
    text = '[project]\nname = "x"\n\n[phases.build]\nengines = ["claudeloop", "codexloop"]\n'
    assert Config.load_config_from_string(text).phases.build.engines == ("claudeloop", "codexloop")


def test_wrong_type_for_optional_field_is_rejected() -> None:
    text = '[project]\nname = "x"\n\n[isolation]\negress = "not-a-list"\n'
    with pytest.raises(ConfigError):
        Config.load_config_from_string(text)


@pytest.mark.parametrize("key", ["image", "gate_image"])
def test_an_image_that_could_be_read_as_a_docker_option_is_rejected(key: str) -> None:
    keys = {"image": "a:1", "gate_image": "b:1", key: "--privileged"}
    body = "\n".join(f'{k} = "{v}"' for k, v in keys.items())
    text = f'[project]\nname = "x"\n\n[isolation]\nlevel = "container"\n{body}\n'
    with pytest.raises(ConfigError) as caught:
        Config.load_config_from_string(text)
    assert caught.value.path == f"isolation.{key}"


@pytest.mark.parametrize("missing", ["image", "gate_image"])
def test_container_isolation_needs_both_images_named(missing: str) -> None:
    keys = {"image": "a:1", "gate_image": "b:1"}
    keys[missing] = "  "
    body = "\n".join(f'{k} = "{v}"' for k, v in keys.items())
    text = f'[project]\nname = "x"\n\n[isolation]\nlevel = "container"\n{body}\n'
    with pytest.raises(ConfigError) as caught:
        Config.load_config_from_string(text)
    assert caught.value.path == f"isolation.{missing}"


@pytest.mark.parametrize("entry", ['"*"', '"10.0.0.1"', '"https://github.com"', "443"])
def test_an_egress_entry_that_widens_the_allow_list_is_rejected(entry: str) -> None:
    text = f'[project]\nname = "x"\n\n[isolation]\negress = [{entry}]\n'
    with pytest.raises(ConfigError) as caught:
        Config.load_config_from_string(text)
    assert caught.value.path == "isolation.egress"


def test_require_reports_missing_field_by_path() -> None:
    from vibey.domain.engine.services.config import Config

    with pytest.raises(ConfigError) as exc_info:
        Config._require({}, "name", "project.name", str)

    assert exc_info.value.path == "project.name"


def test_malformed_toml_raises() -> None:
    with pytest.raises(Exception):  # noqa: B017 - tomllib.TOMLDecodeError, not our concern
        Config.load_config_from_string("[project\nname = 'x'")


def test_claudeloop_local_defaults_to_the_local_profile_and_claims_no_verdict() -> None:
    config = Config.load_config_from_string('[project]\nname = "tiny"\n')

    assert config.features.claudeloop_local is False
    assert config.engines.claudeloop_local.profile == "local"
    assert config.engines.claudeloop_local.context_window == 32_768
    assert config.engines.claudeloop_local.structured_verdict is False
    assert "claudeloop-local" not in config.engines.enabled


def test_claudeloop_local_feature_joins_the_default_pool_with_its_profile() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "x"\n\n[features]\nclaudeloop_local = true\n\n'
        '[engines.claudeloop_local]\nprofile = " ollama "\ncontext_window = 65536\n'
        "structured_verdict = true\n"
    )

    assert config.engines.enabled[-1] == "claudeloop-local"
    assert config.engines.claudeloop_local.profile == "ollama"
    assert config.engines.claudeloop_local.context_window == 65_536
    assert config.engines.claudeloop_local.structured_verdict is True
    assert config.features.enables("claudeloop-local")
    assert config.features.enables("claudeloop")  # a paid engine needs no switch
    assert not config.features.enables("qwenloop")


def test_both_local_features_join_the_pool_in_order() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "x"\n\n[features]\nqwenloop = true\nclaudeloop_local = true\n'
    )

    assert config.engines.enabled == ("claudeloop", "qwenloop", "claudeloop-local")


def test_claudeloop_local_request_requires_its_feature() -> None:
    with pytest.raises(ConfigError, match="features.claudeloop_local"):
        Config.load_config_from_string(
            '[project]\nname = "x"\n\n[engines]\nenabled = ["claudeloop-local"]\n'
        )
    with pytest.raises(ConfigError, match="features.claudeloop_local"):
        Config.load_config_from_string(
            '[project]\nname = "x"\n\n[phases.build]\nengines = ["claudeloop-local"]\n'
        )


def test_an_explicit_pool_is_kept_as_written() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "x"\n\n[features]\nclaudeloop_local = true\n\n'
        '[engines]\nenabled = ["claudeloop-local"]\n'
    )

    assert config.engines.enabled == ("claudeloop-local",)


@pytest.mark.parametrize(
    "table, match",
    [
        ('profile = "  "', "must name a claudeloop backend profile"),
        ("profile = 7", "must be a str"),
        ("context_window = 0", "must be a positive integer"),
        ("context_window = true", "must be a positive integer"),
        ('structured_verdict = "yes"', "must be a bool"),
    ],
)
def test_an_invalid_claudeloop_local_table_is_refused(table: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(
            f'[project]\nname = "x"\n\n[engines.claudeloop_local]\n{table}\n'
        )


# -- [queue.priority] (ADR-0054) ----------------------------------------------------


def test_queue_priority_declares_no_source_by_default() -> None:
    from vibey.domain.engine.models.queue_config import QueueConfig

    config = Config.load_config_from_string('[project]\nname = "demo"\n')
    assert config.queue.priority.sources == ()
    assert QueueConfig.from_data({}).priority.sources == ()


def test_queue_priority_sources_parse_in_the_order_written() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "demo"\n[queue.priority]\nsources = ["storm", " nightly "]\n'
    )
    assert config.queue.priority.sources == ("storm", "nightly")


def test_the_queue_table_parses_without_a_project_table() -> None:
    """`vibey queue` reads only `[queue]`: a vibey.toml holding nothing else is valid
    for it, so the reader must not demand `[project].name`."""
    from vibey.domain.engine.models.queue_config import QueueConfig
    from vibey.domain.engine.services.config import Config

    data = Config.parse_toml_string('[queue.priority]\nsources = ["storm"]\n')
    assert QueueConfig.from_data(data).priority.sources == ("storm",)


@pytest.mark.parametrize(
    ("fragment", "match"),
    [
        ("queue = 3", "queue: 'queue' must be a dict"),
        ("[queue]\npriority = 3", "queue.priority: 'priority' must be a dict"),
        ("[queue.priority]\nsources = 'storm'", "queue.priority.sources: 'sources' must be a list"),
        ("[queue.priority]\nsources = [3]", r"queue.priority.sources\[0\]: must be a string"),
        ("[queue.priority]\nsources = ['  ']", r"queue.priority.sources\[0\]: must name a source"),
        (
            "[queue.priority]\nsources = ['operator']",
            r"queue.priority.sources\[0\]: 'operator' is reserved",
        ),
        (
            "[queue.priority]\nsources = ['storm', 'storm']",
            r"queue.priority.sources\[1\]: 'storm' is declared twice",
        ),
    ],
)
def test_an_invalid_queue_priority_table_is_refused(fragment: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'{fragment}\n[project]\nname = "demo"\n')


# -- [queue.reap] (ADR-0056) ---------------------------------------------------------


def test_queue_reap_defaults_are_the_declared_ones() -> None:
    from vibey.domain.engine.models.reap_thresholds import ReapThresholds
    from vibey.domain.engine.services.interfaces.queue_reap_config_interface import (
        QueueReapConfigInterface,
    )
    from vibey.domain.engine.services.queue_reap_config import QueueReapConfig

    reap = Config.load_config_from_string('[project]\nname = "demo"\n').queue.reap
    assert reap == QueueReapConfig()
    assert isinstance(reap, QueueReapConfigInterface)
    assert reap.enabled is True
    assert reap.interval_seconds == 60
    assert reap.dead_letter_peek_limit == 100
    assert reap.thresholds() == ReapThresholds()
    policy = reap.broker_policy()
    assert policy.name == "vibey-reap"
    assert [d.body() for d in policy.documents()] == [
        {
            "pattern": r"^vibey\.",
            "definition": {"consumer-timeout": 21_600_000, "delivery-limit": 20},
            "priority": 0,
            "apply-to": "quorum_queues",
        },
        {
            "pattern": r"^vibey\.",
            "definition": {"consumer-timeout": 21_600_000},
            "priority": 0,
            "apply-to": "classic_queues",
        },
        {
            "pattern": r"^(?=.*(?:(\.dlq|\.dead)$))(?=.*(?:^vibey\.))",
            "definition": {"consumer-timeout": 21_600_000},
            "priority": 1,
            "apply-to": "quorum_queues",
        },
    ]
    assert policy.is_dead_letter("vibey.jobs.dead")


def test_queue_reap_reads_every_key() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "demo"\n'
        "[queue.reap]\n"
        "enabled = false\n"
        "interval_seconds = 30\n"
        "lease_grace_seconds = 5\n"
        "stale_ready_seconds = 120\n"
        "dead_letter_min_depth = 2\n"
        "dead_letter_peek_limit = 10\n"
        "owned_queue_pattern = '^mine\\.'\n"
        "dead_letter_queue_pattern = '\\.parked$'\n"
        "policy_name = 'mine'\n"
        "policy_priority = 4\n"
        "consumer_timeout_seconds = 7200\n"
        "delivery_limit = 3\n"
    )
    reap = config.queue.reap
    assert reap.enabled is False
    assert reap.thresholds().lease_grace_seconds == 5
    assert reap.thresholds().stale_ready_seconds == 120
    assert reap.thresholds().dead_letter_min_depth == 2
    policy = reap.broker_policy()
    assert policy.owns("mine.q") and not policy.owns("vibey.q")
    assert policy.is_dead_letter("x.parked")
    quorum, classic, dead = policy.documents()
    assert quorum.definition == {"consumer-timeout": 7_200_000, "delivery-limit": 3}
    assert (quorum.name, classic.name, quorum.priority) == ("mine", "mine-classic", 4)
    assert (dead.name, dead.priority) == ("mine-dead", 5)


@pytest.mark.parametrize(
    ("fragment", "match"),
    [
        ("[queue]\nreap = 3", "queue.reap: 'reap' must be a dict"),
        ("[queue.reap]\ninterval_seconds = 0", r"queue.reap.interval_seconds: must be at least 1"),
        ("[queue.reap]\ndelivery_limit = -1", r"queue.reap.delivery_limit: must be at least 1"),
        (
            "[queue.reap]\nlease_grace_seconds = -1",
            r"queue.reap.lease_grace_seconds: must be from 0 to 86400",
        ),
        ("[queue.reap]\nstale_ready_seconds = true", r"must be a int, got bool"),
        ("[queue.reap]\nenabled = 1", r"queue.reap.enabled: must be a bool, got int"),
        ("[queue.reap]\npolicy_name = 3", r"must be a str, got int"),
        ("[queue.reap]\nsurprise = 1", r"queue.reap.surprise: is not a \[queue.reap\] key"),
        ("[queue.reap]\nowned_queue_pattern = '('", r"queue.reap: pattern is not a regular"),
        ("[queue.reap]\npolicy_name = ' '", r"queue.reap: a broker policy needs a name"),
    ],
)
def test_an_invalid_queue_reap_table_is_refused(fragment: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'{fragment}\n[project]\nname = "demo"\n')


def test_the_bus_vhost_defaults_to_the_root_and_reads_as_written() -> None:
    assert Config.load_config_from_string('[project]\nname = "demo"\n').bus.vhost == "/"
    config = Config.load_config_from_string('[project]\nname = "demo"\n[bus]\nvhost = "vibey"\n')
    assert config.bus.vhost == "vibey"


def test_bus_dispatch_policy_is_configurable_and_validated() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "demo"\n[bus]\nmode = "hybrid"\nhybrid_concurrency = 3\n'
    )
    assert (config.bus.mode, config.bus.hybrid_concurrency) == ("hybrid", 3)
    with pytest.raises(ConfigError, match="bus.mode"):
        Config.load_config_from_string('[project]\nname = "demo"\n[bus]\nmode = "other"\n')
    with pytest.raises(ConfigError, match="bus.hybrid_concurrency"):
        Config.load_config_from_string('[project]\nname = "demo"\n[bus]\nhybrid_concurrency = 0\n')


@pytest.mark.parametrize(
    ("fragment", "match"),
    [
        ("owned_queue_pattern = ''", r"pattern '' matches every queue name"),
        ("owned_queue_pattern = '.*'", r"pattern '\.\*' matches every queue name"),
        ("owned_queue_pattern = 'cel'", r"would own 'celery', a queue vibey does not own"),
        ("owned_queue_pattern = '^amq\\.'", r"would own 'amq.gen-canary'"),
        ("dead_letter_queue_pattern = ''", r"dead_letter_pattern '' matches every queue name"),
        ("dead_letter_queue_pattern = 'x*'", r"matches every queue name"),
        ("policy_priority = -5", r"queue.reap.policy_priority: must not be negative"),
        ("dead_letter_peek_limit = 10000000", r"dead_letter_peek_limit: must be at most 1000"),
        ("lease_grace_seconds = 1000000000", r"lease_grace_seconds: must be from 0 to 86400"),
        ("consumer_timeout_seconds = 1", r"consumer_timeout_seconds: must be at least 7200"),
    ],
)
def test_the_review_found_values_are_refused(fragment: str, match: str) -> None:
    """#1108 review, finding 6 (probe_config.py): every one of these was accepted."""
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'[queue.reap]\n{fragment}\n[project]\nname = "demo"\n')


def test_the_bounds_themselves_are_accepted() -> None:
    reap = Config.load_config_from_string(
        '[project]\nname = "demo"\n[queue.reap]\nlease_grace_seconds = 86400\n'
        "dead_letter_peek_limit = 1000\nconsumer_timeout_seconds = 7200\npolicy_priority = 0\n"
    ).queue.reap
    assert (reap.lease_grace_seconds, reap.dead_letter_peek_limit) == (86_400, 1_000)


# -- gate notices ([notifications] reminders) and [queue.defect] ----------------------


def test_gate_reminder_defaults_are_the_declared_ones() -> None:
    from vibey.domain.engine.services.interfaces.notifications_config_interface import (
        NotificationsConfigInterface,
    )
    from vibey.domain.engine.services.reminder_schedule import ReminderSchedule

    notifications = Config.load_config_from_string('[project]\nname = "demo"\n').notifications
    assert isinstance(notifications, NotificationsConfigInterface)
    assert notifications.enabled is False  # no zero-configuration channel exists
    assert (
        notifications.remind_after_seconds,
        notifications.remind_every_seconds,
        notifications.max_reminders,
        notifications.sweep_interval_seconds,
    ) == (86_400, 86_400, 7, 300)
    assert notifications.reminders() == ReminderSchedule(
        after_seconds=86_400, every_seconds=86_400, max_reminders=7
    )


def test_gate_reminders_read_every_key() -> None:
    notifications = Config.load_config_from_string(
        '[project]\nname = "demo"\n[notifications]\nremind_after_seconds = 3600\n'
        "remind_every_seconds = 7200\nmax_reminders = 0\nsweep_interval_seconds = 60\n"
    ).notifications
    assert notifications.reminders().after_seconds == 3600
    assert notifications.reminders().every_seconds == 7200
    assert notifications.reminders().max_reminders == 0
    assert notifications.sweep_interval_seconds == 60


def test_notifications_read_from_a_stored_project_configuration() -> None:
    from vibey.domain.engine.services.notifications_config import NotificationsConfig

    stored = {"notifications": {"enabled": True, "max_reminders": 2}, "project": {"name": "x"}}
    assert NotificationsConfig.from_data(stored).max_reminders == 2
    assert NotificationsConfig.from_data({}).enabled is False


@pytest.mark.parametrize(
    ("fragment", "match"),
    [
        ("remind_after_seconds = 0", r"notifications.remind_after_seconds: must be at least 1"),
        ("remind_every_seconds = 0", r"notifications.remind_every_seconds: must be at least 1"),
        ("sweep_interval_seconds = 0", r"notifications.sweep_interval_seconds: must be at least"),
        ("max_reminders = -1", r"notifications.max_reminders: must not be negative"),
        ("max_reminders = true", r"notifications.max_reminders: must be a int, got bool"),
        ('remind_after_seconds = "1d"', r"must be a int, got str"),
    ],
)
def test_an_invalid_gate_reminder_key_is_refused(fragment: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'[project]\nname = "demo"\n[notifications]\n{fragment}\n')


def test_queue_defect_defaults_and_reads() -> None:
    from vibey.domain.engine.models.queue_config import QueueConfig
    from vibey.domain.engine.models.queue_defect_config import (
        QueueDefectConfig,
    )

    queue = Config.load_config_from_string('[project]\nname = "demo"\n').queue
    assert isinstance(queue, QueueConfig)
    assert isinstance(queue.defect, QueueDefectConfig)
    assert queue.defect.identical_failures == 3
    configured = Config.load_config_from_string(
        '[project]\nname = "demo"\n[queue.defect]\nidentical_failures = 5\n'
    )
    assert configured.queue.defect.identical_failures == 5
    assert QueueConfig.from_data({"queue": {"defect": {"identical_failures": 0}}}).defect == (
        QueueDefectConfig(identical_failures=0)
    )


@pytest.mark.parametrize(
    ("fragment", "match"),
    [
        ("identical_failures = 1", r"queue.defect.identical_failures: must be 0 \(off\) or at"),
        ("identical_failures = -2", r"queue.defect.identical_failures: must be 0"),
        ("identical_failures = true", r"queue.defect.identical_failures: must be a int, got bool"),
        ("surprise = 1", r"queue.defect.surprise: is not a \[queue.defect\] key"),
    ],
)
def test_an_invalid_queue_defect_table_is_refused(fragment: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'[queue.defect]\n{fragment}\n[project]\nname = "demo"\n')


def test_a_queue_defect_that_is_not_a_table_is_refused() -> None:
    with pytest.raises(ConfigError, match="queue.defect"):
        Config.load_config_from_string('[queue]\ndefect = 3\n[project]\nname = "demo"\n')


def test_design_research_waits_for_a_person_unless_told_otherwise() -> None:
    from vibey.domain.engine.models.design_config import (
        DesignConfig,
    )
    from vibey.domain.engine.models.design_research_config import (
        DesignResearchConfig,
    )
    from vibey.domain.engine.models.research_on_unavailable import ResearchOnUnavailable

    design = Config.load_config_from_string('[project]\nname = "demo"\n').design
    assert isinstance(design, DesignConfig)
    assert isinstance(design.research, DesignResearchConfig)
    assert design.research.on_unavailable is ResearchOnUnavailable.GATE
    configured = Config.load_config_from_string(
        '[project]\nname = "demo"\n[design.research]\non_unavailable = "record_gap"\n'
    )
    assert configured.design.research.on_unavailable is ResearchOnUnavailable.RECORD_GAP
    assert DesignConfig.from_data({"design": {"research": {"on_unavailable": "gate"}}}) == (
        DesignConfig(research=DesignResearchConfig(on_unavailable=ResearchOnUnavailable.GATE))
    )


@pytest.mark.parametrize(
    ("fragment", "match"),
    [
        (
            '[design.research]\non_unavailable = "skip"',
            r"design.research.on_unavailable: must be one of \('gate', 'record_gap'\), got 'skip'",
        ),
        (
            '[design.research]\non_unavailable = "RECORD_GAP"',
            r"design.research.on_unavailable: must be one of",
        ),
        ("[design.research]\non_unavailable = true", r"design.research.on_unavailable: .* True"),
        (
            "[design.research]\nsurprise = 1",
            r"design.research.surprise: is not a \[design.research",
        ),
        ("[design.elsewhere]\nx = 1", r"design.elsewhere: is not a \[design\] table"),
        ("[design]\nresearch = 3", r"design.research"),
        ('design = "record_gap"', r"design"),
    ],
)
def test_a_malformed_design_research_table_is_refused_at_load(fragment: str, match: str) -> None:
    """A policy that cannot be read is never taken for one of the two it could have meant:
    `record_gap` lets DESIGN proceed without a person, so a typo must not turn into it --
    nor silently into the default."""
    with pytest.raises(ConfigError, match=match):
        Config.load_config_from_string(f'{fragment}\n[project]\nname = "demo"\n')


def test_a_local_engine_on_by_default_joins_the_pool_unless_its_switch_is_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The mechanism for a local engine that ships on: it joins the pool when its switch is on,
    and an explicit pool that already names it keeps it once. Nothing ships on today."""
    from vibey.domain.engine.services.config import Config

    monkeypatch.setattr(Config, "LOCAL_ENGINES_ON_BY_DEFAULT", frozenset({"gptossloop"}))
    head = '[project]\nname = "x"\n\n'
    joined = Config.load_config_from_string(head + "[features]\ngptossloop = true\n")
    assert joined.engines.enabled == ("claudeloop", "gptossloop")
    kept = Config.load_config_from_string(
        head + '[features]\ngptossloop = true\n\n[engines]\nenabled = ["gptossloop"]\n'
    )
    assert kept.engines.enabled == ("gptossloop",)
    off = Config.load_config_from_string(head + "[features]\ngptossloop = false\n")
    assert off.engines.enabled == ("claudeloop",)


def _vm(body: str) -> str:
    return f'[project]\nname = "x"\n\n[isolation]\nlevel = "vm"\n{body}\n'


def test_vm_isolation_reads_its_template_and_sizes() -> None:
    config = Config.load_config_from_string(
        _vm('vm_template = "ubuntu-lts"\nvm_cpus = 4\nvm_memory_gib = 8\nvm_disk_gib = 40')
    )
    assert config.isolation.level == "vm"
    assert config.isolation.vm_template == "ubuntu-lts"
    assert (config.isolation.vm_cpus, config.isolation.vm_memory_gib) == (4, 8)
    assert config.isolation.vm_disk_gib == 40


def test_vm_sizes_default_when_unset() -> None:
    isolation = Config.load_config_from_string(_vm('vm_template = "ubuntu-lts"')).isolation
    assert (isolation.vm_cpus, isolation.vm_memory_gib, isolation.vm_disk_gib) == (2, 4, 20)


@pytest.mark.parametrize("template", ["", "  "])
def test_vm_isolation_needs_a_template_named(template: str) -> None:
    with pytest.raises(ConfigError) as caught:
        Config.load_config_from_string(_vm(f'vm_template = "{template}"'))
    assert caught.value.path == "isolation.vm_template"


@pytest.mark.parametrize(
    "template", ["--plain", "https://example.com/x.yaml", "a b", "../x.yaml", "x;y"]
)
def test_a_vm_template_that_could_be_an_option_or_a_download_is_rejected(template: str) -> None:
    with pytest.raises(ConfigError) as caught:
        Config.load_config_from_string(_vm(f'vm_template = "{template}"'))
    assert caught.value.path == "isolation.vm_template"


@pytest.mark.parametrize("value", ["0", "-1", "true", '"2"'])
def test_a_vm_size_must_be_a_positive_whole_number(value: str) -> None:
    with pytest.raises(ConfigError) as caught:
        Config.load_config_from_string(_vm(f'vm_template = "ubuntu-lts"\nvm_cpus = {value}'))
    assert caught.value.path == "isolation.vm_cpus"


def test_vm_limactl_is_declared_and_defaults_to_the_name_on_path() -> None:
    assert (
        Config.load_config_from_string(_vm('vm_template = "t"')).isolation.vm_limactl == "limactl"
    )
    declared = Config.load_config_from_string(
        _vm('vm_template = "t"\nvm_limactl = "/opt/lima/limactl"')
    )
    assert declared.isolation.vm_limactl == "/opt/lima/limactl"


@pytest.mark.parametrize("value", ['""', '"--help"'])
def test_vm_limactl_cannot_be_empty_or_an_option(value: str) -> None:
    with pytest.raises(ConfigError) as caught:
        Config.load_config_from_string(_vm(f'vm_template = "t"\nvm_limactl = {value}'))
    assert caught.value.path == "isolation.vm_limactl"


def test_visual_table_defaults_and_overrides() -> None:
    from vibey.domain.engine.models.visual_config import VisualConfig  # noqa: PLC0415

    assert VisualConfig.from_data({}) == VisualConfig(3, 2000, True)
    custom = VisualConfig.from_data(
        {
            "visual": {
                "max_regenerations": 0,
                "max_feedback_chars": 5,
                "require_assets_accepted": False,
            }
        }
    )
    assert custom == VisualConfig(0, 5, False)


@pytest.mark.parametrize(
    "table",
    [
        "nope",
        {"surprise": 1},
        {"max_regenerations": -1},
        {"max_regenerations": True},
        {"max_feedback_chars": 0},
        {"require_assets_accepted": "yes"},
    ],
)
def test_a_bad_visual_table_names_its_key(table: object) -> None:
    from vibey.domain.engine.models.visual_config import VisualConfig  # noqa: PLC0415

    with pytest.raises(ConfigError):
        VisualConfig.from_data({"visual": table})


# -- [queue] backend, [queue.rabbitmq], [bus] amqp_url/prefix, [engines] invocation (#348) --

_MIN = '[project]\nname = "demo"\n'


def test_queue_defaults_to_postgres_and_subprocess() -> None:
    config = Config.load_config_from_string(_MIN)
    assert config.queue.backend == "postgres"
    assert config.engines.invocation == "subprocess"
    assert (config.bus.amqp_url, config.bus.vhost, config.bus.prefix) == (None, "/", "vibey")
    rabbit = config.queue.rabbitmq
    assert rabbit.delivery_limit == 20
    assert rabbit.consumer_timeout_seconds == 21600
    assert rabbit.wait_tiers_seconds == (1, 5, 30, 120, 600, 3600)
    assert rabbit.reconcile_interval_seconds == 30
    assert rabbit.redispatch_after_seconds == 900
    assert rabbit.first_claim_wait_seconds == 2.0
    assert rabbit.relay_reclaim_seconds == 60
    assert rabbit.relay_batch == 100
    assert rabbit.relay_flush_batch == 20
    assert rabbit.sweep_batch == 500
    assert rabbit.dead_drain_batch == 100


def test_queue_backend_reads_both_values_and_rejects_unknown() -> None:
    assert Config.load_config_from_string(
        f'{_MIN}[queue]\nbackend = "rabbitmq"\n'
    ).queue.backend == ("rabbitmq")
    with pytest.raises(ConfigError, match=r"queue\.backend"):
        Config.load_config_from_string(f'{_MIN}[queue]\nbackend = "sqlite"\n')
    with pytest.raises(ConfigError, match=r"queue\.backend"):
        Config.load_config_from_string(f"{_MIN}[queue]\nbackend = 1\n")


@pytest.mark.parametrize("tiers", ["[1, 5, 5]", "[30, 5]"])
def test_wait_tiers_must_ascend(tiers: str) -> None:
    with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.wait_tiers_seconds"):
        Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\nwait_tiers_seconds = {tiers}\n")


@pytest.mark.parametrize("tiers", ["[]", "[0, 5]", "[-1]", '["a"]', "[true]", "5"])
def test_wait_tiers_must_be_non_empty_and_positive(tiers: str) -> None:
    with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.wait_tiers_seconds"):
        Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\nwait_tiers_seconds = {tiers}\n")


def test_wait_tiers_are_stored_as_a_tuple() -> None:
    config = Config.load_config_from_string(
        f"{_MIN}[queue.rabbitmq]\nwait_tiers_seconds = [2, 9]\n"
    )
    assert config.queue.rabbitmq.wait_tiers_seconds == (2, 9)


@pytest.mark.parametrize("value", [0, 1001])
def test_delivery_limit_bounds(value: int) -> None:
    with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.delivery_limit"):
        Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\ndelivery_limit = {value}\n")
    for ok in (1, 1000):
        config = Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\ndelivery_limit = {ok}\n")
        assert config.queue.rabbitmq.delivery_limit == ok


def test_consumer_timeout_floor() -> None:
    with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.consumer_timeout_seconds"):
        Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\nconsumer_timeout_seconds = 59\n")
    config = Config.load_config_from_string(
        f"{_MIN}[queue.rabbitmq]\nconsumer_timeout_seconds = 60\n"
    )
    assert config.queue.rabbitmq.consumer_timeout_seconds == 60


@pytest.mark.parametrize(
    ("key", "low", "high"),
    [
        ("relay_reclaim_seconds", 0, None),
        ("relay_batch", 0, 10_001),
        ("relay_flush_batch", 0, 10_001),
        ("sweep_batch", 0, 100_001),
        ("dead_drain_batch", 0, 10_001),
    ],
)
def test_relay_and_sweep_batches_are_bounded(key: str, low: int, high: int | None) -> None:
    for bad in (low, high):
        if bad is None:
            continue
        with pytest.raises(ConfigError, match=rf"queue\.rabbitmq\.{key}"):
            Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\n{key} = {bad}\n")
    config = Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\n{key} = 1\n")
    assert getattr(config.queue.rabbitmq, key) == 1


@pytest.mark.parametrize(
    ("key", "bad", "good"),
    [
        ("reconcile_interval_seconds", -1, 0),
        ("redispatch_after_seconds", 59, 60),
        ("first_claim_wait_seconds", -0.5, 0),
    ],
)
def test_the_remaining_rabbitmq_floors(key: str, bad: float, good: float) -> None:
    with pytest.raises(ConfigError, match=rf"queue\.rabbitmq\.{key}"):
        Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\n{key} = {bad}\n")
    config = Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\n{key} = {good}\n")
    assert getattr(config.queue.rabbitmq, key) == good


def test_rabbitmq_values_have_the_right_types_and_no_unknown_keys() -> None:
    for fragment in ('delivery_limit = "20"', "delivery_limit = true", "delivery_limit = 2.5"):
        with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.delivery_limit"):
            Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\n{fragment}\n")
    for fragment in ('first_claim_wait_seconds = "2"', "first_claim_wait_seconds = true"):
        with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.first_claim_wait_seconds"):
            Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\n{fragment}\n")
    with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.surprise"):
        Config.load_config_from_string(f"{_MIN}[queue.rabbitmq]\nsurprise = 1\n")
    config = Config.load_config_from_string(
        f"{_MIN}[queue.rabbitmq]\nfirst_claim_wait_seconds = 3\n"
    )
    assert config.queue.rabbitmq.first_claim_wait_seconds == 3.0


def test_a_directly_built_rabbitmq_config_is_validated_too() -> None:
    from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig

    with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.relay_batch"):
        QueueRabbitMqConfig(relay_batch=0)
    with pytest.raises(ConfigError, match=r"queue\.rabbitmq\.wait_tiers_seconds"):
        QueueRabbitMqConfig(wait_tiers_seconds=())


@pytest.mark.parametrize("prefix", ["a", "vibey", "acme-1_x", "a" * 32])
def test_bus_prefix_accepts_the_pattern(prefix: str) -> None:
    config = Config.load_config_from_string(f'{_MIN}[bus]\nprefix = "{prefix}"\n')
    assert config.bus.prefix == prefix


@pytest.mark.parametrize("prefix", ["", "Vibey", "1abc", "-a", "a b", "a.b", "a" * 33])
def test_bus_prefix_pattern(prefix: str) -> None:
    with pytest.raises(ConfigError, match=r"bus\.prefix"):
        Config.load_config_from_string(f'{_MIN}[bus]\nprefix = "{prefix}"\n')


def test_bus_amqp_url_is_read_and_must_be_text() -> None:
    config = Config.load_config_from_string(f'{_MIN}[bus]\namqp_url = "amqp://u:p@h:5672/"\n')
    assert config.bus.amqp_url == "amqp://u:p@h:5672/"
    with pytest.raises(ConfigError, match=r"bus\.amqp_url"):
        Config.load_config_from_string(f"{_MIN}[bus]\namqp_url = 5\n")


def test_engines_invocation_values() -> None:
    for value in ("subprocess", "service"):
        config = Config.load_config_from_string(f'{_MIN}[engines]\ninvocation = "{value}"\n')
        assert config.engines.invocation == value
    with pytest.raises(ConfigError, match=r"engines\.invocation"):
        Config.load_config_from_string(f'{_MIN}[engines]\ninvocation = "thread"\n')


def test_invocation_survives_the_default_pool_rebuild() -> None:
    # No `enabled` key: parse_config rebuilds EnginesConfig, and must carry the new field.
    config = Config.load_config_from_string(f'{_MIN}[engines]\ninvocation = "service"\n')
    assert config.engines.invocation == "service"
    # With a local engine switched on the rebuild really changes `enabled`.
    switched = Config.load_config_from_string(
        f'{_MIN}[features]\nqwenloop = true\n[engines]\ninvocation = "service"\n'
    )
    assert switched.engines.invocation == "service"
    assert "qwenloop" in switched.engines.enabled


def test_new_config_values_satisfy_their_interfaces() -> None:
    from vibey.domain.engine.models.queue_config import QueueConfig
    from vibey.domain.engine.models.queue_rabbit_mq_config import (
        QueueRabbitMqConfig,
    )

    config = Config.load_config_from_string(_MIN)
    assert isinstance(config.queue, QueueConfig)
    assert isinstance(config.queue.rabbitmq, QueueRabbitMqConfig)


# -- [test_harness] (#448, sub-doctrine 8.e) ---------------------------------------------------


def _harness(table: str) -> object:
    return Config.load_config_from_string(f'[project]\nname = "x"\n[test_harness]\n{table}')


def test_test_harness_defaults() -> None:
    harness = Config.parse_config({"project": {"name": "x"}}).test_harness

    assert harness == test_harness_config.TestHarnessConfig()
    assert harness.backend == "auto"
    assert harness.state_dir is None and harness.instance is None
    assert harness.command == ("uv", "run", "--no-sync", "pytest")
    assert harness.coverage_command == ("uv", "run", "--no-sync", "coverage")
    assert harness.pass_ttl_seconds == 86400 and harness.output_tail_bytes == 65536
    assert harness.route_engines == "queue" and harness.engine_wait_seconds == 110


_EVERY_HARNESS_KEY: dict[str, object] = {
    "backend": "rabbitmq",
    "state_dir": "~/harness",
    "root": "/srv",
    "instance": "ci-1",
    "command": ["pytest"],
    "coverage_command": ["coverage"],
    "base_env": ["PATH"],
    "pass_env": ["CI_*"],
    "database_env": "",
    "tree_exclude": [".cache/"],
    "pass_ttl_seconds": 0,
    "fail_ttl_seconds": 1,
    "run_bound_seconds": 60,
    "queue_wait_seconds": 2,
    "wait_seconds": 3,
    "output_tail_bytes": 1024,
    "retention_days": 4,
    "delivery_limit": 100,
    "reconcile_interval_seconds": 5,
    "route_engines": " Queue ",
    "engine_wait_seconds": 6,
}


def test_test_harness_reads_every_key_from_the_table() -> None:
    table = "\n".join(f"{key} = {json.dumps(value)}" for key, value in _EVERY_HARNESS_KEY.items())

    harness = Config.load_config_from_string(
        f'[project]\nname = "x"\n[test_harness]\n{table}'
    ).test_harness

    assert set(_EVERY_HARNESS_KEY) == {f.name for f in dataclasses.fields(harness)}
    for key, value in _EVERY_HARNESS_KEY.items():
        expected = tuple(value) if isinstance(value, list) else value
        assert getattr(harness, key) == ("queue" if key == "route_engines" else expected), key


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("backend", "kafka"),
        ("state_dir", "relative/path"),
        ("root", "relative"),
        ("instance", "-leading"),
        ("instance", "a" * 64),
        ("command", []),
        ("command", [""]),
        ("command", ["pytest", 1]),
        ("coverage_command", []),
        ("base_env", ["9BAD"]),
        ("pass_env", ["has space"]),
        ("database_env", "9BAD"),
        ("tree_exclude", [""]),
        ("tree_exclude", ["/abs"]),
        ("pass_ttl_seconds", -1),
        ("fail_ttl_seconds", -1),
        ("run_bound_seconds", 59),
        ("queue_wait_seconds", 0),
        ("wait_seconds", 0),
        ("output_tail_bytes", 1023),
        ("output_tail_bytes", 10485761),
        ("retention_days", 0),
        ("delivery_limit", 0),
        ("delivery_limit", 101),
        ("delivery_limit", True),
        ("reconcile_interval_seconds", 0),
        ("route_engines", "sometimes"),
        ("engine_wait_seconds", 0),
    ],
)
def test_test_harness_rejects_each_bad_value(key: str, value: object) -> None:
    built = tuple(value) if isinstance(value, list) else value

    with pytest.raises(ConfigError) as parsed:
        _harness(f"{key} = {json.dumps(value)}")
    with pytest.raises(ConfigError) as constructed:
        test_harness_config.TestHarnessConfig(**{key: built})

    assert parsed.value.path == constructed.value.path == f"test_harness.{key}"


@pytest.mark.parametrize(
    ("key", "value"), [("command", "pytest"), ("backend", 1), ("database_env", 1)]
)
def test_test_harness_refuses_a_value_of_the_wrong_type(key: str, value: object) -> None:
    with pytest.raises(ConfigError) as parsed:
        _harness(f"{key} = {json.dumps(value)}")
    with pytest.raises(ConfigError) as constructed:
        test_harness_config.TestHarnessConfig(**{key: value})

    assert parsed.value.path == constructed.value.path == f"test_harness.{key}"


@pytest.mark.parametrize("pattern", ["VIBEY_*", "VIBEY_HARNESS_FRESH", "VIBEY_HARNESS_RUN"])
def test_test_harness_pass_env_may_not_reach_the_run_marker(pattern: str) -> None:
    with pytest.raises(ConfigError) as refused:
        _harness(f'pass_env = ["{pattern}"]')

    assert refused.value.path == "test_harness.pass_env"


def test_test_harness_config_satisfies_its_interface() -> None:
    assert isinstance(
        test_harness_config.TestHarnessConfig(),
        test_harness_config_interface.TestHarnessConfigInterface,
    )


def test_secrets_required_parses_a_list_of_keys() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "w"\n[secrets]\nrequired = ["forge-token", "openbao-root"]\n'
    )
    assert config.secrets.required == ("forge-token", "openbao-root")


def test_secrets_required_defaults_to_none_declared() -> None:
    config = Config.load_config_from_string('[project]\nname = "w"\n')
    assert config.secrets.required == ()


@pytest.mark.parametrize("entry", ['[""]', '["  "]', "[3]"])
def test_secrets_required_refuses_a_blank_or_non_string_entry(entry: str) -> None:
    with pytest.raises(ConfigError, match="secrets.required"):
        Config.load_config_from_string(f'[project]\nname = "w"\n[secrets]\nrequired = {entry}\n')


# ── [measure] (vibey#645) ────────────────────────────────────────────────────

_PROJECT = '[project]\nname = "p"\n'


def test_measure_defaults() -> None:
    measure = Config.load_config_from_string(_PROJECT).measure

    assert measure == MeasureConfig()
    assert measure.fleet_project_id == MeasurementScope.FLEET_PROJECT_ID
    assert measure.sample_seconds == 60
    assert (measure.family_telemetry, measure.family_spans) == (True, False)
    assert measure.logs == (".vibey/measurements.jsonl",)
    assert measure.amqp_queues == ()


def test_measure_keys_parse_from_toml() -> None:
    project_id = uuid4()

    measure = Config.load_config_from_string(
        f'{_PROJECT}[measure]\nfleet_project_id = "{project_id}"\nsample_seconds = 5\n'
        "family_telemetry = false\nfamily_spans = true\n"
        'logs = [" a.jsonl ", "b.jsonl"]\namqp_queues = []\n'
    ).measure

    assert measure == MeasureConfig(
        fleet_project_id=project_id,
        sample_seconds=5,
        family_telemetry=False,
        family_spans=True,
        logs=("a.jsonl", "b.jsonl"),
        amqp_queues=(),
    )


@pytest.mark.parametrize(
    ("line", "key"),
    [
        ('fleet_project_id = "nope"', "fleet_project_id"),
        ("sample_seconds = 0", "sample_seconds"),
        ("sample_seconds = true", "sample_seconds"),
        ("sample_seconds = 1.5", "sample_seconds"),
        ('logs = [""]', "logs"),
        ("logs = 3", "logs"),
        ("amqp_queues = [1]", "amqp_queues"),
        ('family_spans = "yes"', "family_spans"),
    ],
)
def test_invalid_measure_config_is_rejected(line: str, key: str) -> None:
    with pytest.raises(ConfigError) as refused:
        Config.load_config_from_string(f"{_PROJECT}[measure]\n{line}\n")

    assert refused.value.path == f"measure.{key}"


def test_a_measure_table_that_is_not_a_table_is_refused() -> None:
    with pytest.raises(ConfigError) as refused:
        Config.load_config_from_string("measure = 1\n" + _PROJECT)

    assert refused.value.path == "measure"


def test_measure_lists_accept_comma_separated_text() -> None:
    measure = MeasureConfig.from_data({"measure": {"logs": "a, b"}})

    assert measure.logs == ("a", "b")
    with pytest.raises(ConfigError):
        MeasureConfig.from_data({"measure": {"logs": "a,,b"}})


def test_engines_evidence_defaults() -> None:
    evidence = Config.parse_config({"project": {"name": "x"}}).engines.evidence

    assert evidence == EvidenceConfig()
    assert evidence.to_band() == EvidenceBand()
    assert evidence.enabled is True
    assert evidence.window == 50


def test_engines_evidence_parses_and_validates() -> None:
    table = {
        "enabled": False,
        "floor": 0.8,
        "ceiling": 2,
        "min_samples": 5,
        "success_share": 1,
        "window": 1000,
    }

    evidence = Config.parse_config(
        {"project": {"name": "x"}, "engines": {"evidence": table}}
    ).engines.evidence

    assert evidence.enabled is False
    assert evidence.to_band() == EvidenceBand(
        floor=0.8, ceiling=2.0, min_samples=5, success_share=1.0
    )
    assert evidence.window == 1000


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("floor", 1.2),
        ("floor", "low"),
        ("floor", True),
        ("ceiling", 0.5),
        ("min_samples", 0),
        ("min_samples", True),
        ("success_share", 1.5),
        ("window", 0),
        ("window", 1001),
        ("window", True),
        ("enabled", "yes"),
    ],
)
def test_engines_evidence_refuses_a_value_outside_its_limits(key: str, value: object) -> None:
    with pytest.raises(ConfigError) as refused:
        Config.parse_config({"project": {"name": "x"}, "engines": {"evidence": {key: value}}})

    assert refused.value.path == f"engines.evidence.{key}"


def test_test_harness_passes_what_a_ci_run_depends_on() -> None:
    """A run through the harness gets only the names declared (#736). Without `VIBEY_SHARD` every
    CI shard runs the whole suite; without `CI` a test that must fail in CI skips instead."""
    passed = EnvNamePatterns(test_harness_config.TestHarnessConfig().pass_env)

    assert passed.matches("CI") and passed.matches("VIBEY_SHARD")
