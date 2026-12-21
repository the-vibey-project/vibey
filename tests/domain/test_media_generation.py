# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The immutable values the media-provider port speaks (plan section 14.2)."""

import hashlib

import pytest

from vibey.domain.engine.models.cost_estimate import CostEstimate
from vibey.domain.engine.models.media_artifact import MediaArtifact
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_job import MediaJob
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.media_provider_descriptor import MediaProviderDescriptor
from vibey.domain.engine.models.media_provider_runtime import MediaProviderRuntime
from vibey.domain.engine.models.media_requirement import MediaRequirement
from vibey.domain.engine.models.moderation_result import ModerationResult
from vibey.domain.engine.models.moderation_verdict import ModerationVerdict
from vibey.domain.engine.services.media import Media
from vibey.domain.engine.services.media_generation_request import MediaGenerationRequest


def _descriptor(**overrides: object) -> MediaProviderDescriptor:
    values: dict[str, object] = {
        "provider_id": "p",
        "modalities": frozenset({MediaModality.IMAGE}),
        "reference_input_limit": 2,
        "output_formats": frozenset({"png", "svg"}),
        "region": "local",
        "retention_policy": "none",
        "safety_policy": "default",
        "cost_per_unit": 0.0,
        "long_running": False,
        "external": False,
    }
    values.update(overrides)
    return MediaProviderDescriptor(**values)  # type: ignore[arg-type]


def test_prompt_digest_is_sha256_of_the_prompt() -> None:
    request = MediaGenerationRequest("hero", MediaModality.IMAGE, "a red door")
    assert request.prompt_digest == hashlib.sha256(b"a red door").hexdigest()


def test_provider_idempotency_key_is_stable_and_names_the_asset() -> None:
    one = MediaGenerationRequest("hero", MediaModality.IMAGE, "a red door")
    again = MediaGenerationRequest("hero", MediaModality.IMAGE, "a red door")
    other = MediaGenerationRequest("hero", MediaModality.IMAGE, "a blue door")
    assert one.provider_key(revision=1, provider_id="p") == again.provider_key(
        revision=1, provider_id="p"
    )
    assert one.provider_key(revision=1, provider_id="p") != other.provider_key(
        revision=1, provider_id="p"
    )
    assert one.provider_key(revision=1, provider_id="p") != one.provider_key(
        revision=2, provider_id="p"
    )


def test_job_subject_covers_the_whole_identity_tuple() -> None:
    base = dict(visual_revision=1, asset_id="a", provider_id="p", prompt_digest="d")
    assert Media.media_job_subject(**base) == Media.media_job_subject(**base)  # type: ignore[arg-type]
    for field, value in (
        ("visual_revision", 2),
        ("asset_id", "b"),
        ("provider_id", "q"),
        ("prompt_digest", "e"),
    ):
        changed = {**base, field: value}
        assert Media.media_job_subject(**changed) != Media.media_job_subject(**base)  # type: ignore[arg-type]


def test_artifact_digest_and_size_come_from_content() -> None:
    artifact = MediaArtifact("hero", "p", "png", b"abc")
    assert artifact.size == 3
    assert artifact.digest == hashlib.sha256(b"abc").hexdigest()


def test_cost_estimate_rejects_negative_and_non_finite() -> None:
    assert CostEstimate(0.0).is_free
    assert not CostEstimate(0.25).is_free
    with pytest.raises(ValueError):
        CostEstimate(-0.01)
    with pytest.raises(ValueError):
        CostEstimate(float("nan"))
    with pytest.raises(ValueError):
        CostEstimate(float("inf"))


def test_job_and_moderation_defaults() -> None:
    job = MediaJob("p", "op-1", MediaJobState.RUNNING)
    assert job.detail == ""
    assert ModerationResult(ModerationVerdict.ALLOWED).reason == ""


def test_asset_record_round_trips_through_plain_data() -> None:
    record = MediaAssetRecord(
        asset_id="hero",
        revision=1,
        provider_id="p",
        prompt_digest="d",
        state=MediaAssetState.READY,
        operation_id="op",
        estimated_cost=0.5,
        spend_recorded=True,
        artifact_digest="x",
        artifact_path=".vibey/context/visual/assets/hero/1/hero.png",
        moderation=ModerationResult(ModerationVerdict.BLOCKED, "bad bytes"),
        detail="why",
    )
    assert MediaAssetRecord.from_data(record.to_data()) == record
    bare = MediaAssetRecord("a", 2, "p", "d", MediaAssetState.SUBMITTING)
    assert MediaAssetRecord.from_data(bare.to_data()) == bare


def test_asset_record_reads_forward_compatibly_and_rejects_garbage() -> None:
    data = MediaAssetRecord("a", 1, "p", "d", MediaAssetState.RUNNING).to_data()
    data["future_key"] = "ignored"
    assert MediaAssetRecord.from_data(data).state is MediaAssetState.RUNNING
    for broken in ({}, {**data, "state": "nope"}, {**data, "revision": "x"}):
        with pytest.raises(ValueError):
            MediaAssetRecord.from_data(broken)


def test_paid_provider_never_eligible_without_a_declaration() -> None:
    undeclared = MediaProviderRuntime(_descriptor(cost_per_unit=0.2))
    declared = MediaProviderRuntime(_descriptor(cost_per_unit=0.2, declared_paid=True))
    requirement = MediaRequirement(MediaModality.IMAGE)
    assert Media.eligible([undeclared], requirement=requirement) == ()
    assert Media.eligible([declared], requirement=requirement) == (declared,)


def test_format_and_reference_limits_filter_providers() -> None:
    runtime = MediaProviderRuntime(_descriptor())
    assert Media.eligible(
        [runtime], requirement=MediaRequirement(MediaModality.IMAGE, output_format="png")
    )
    assert not Media.eligible(
        [runtime], requirement=MediaRequirement(MediaModality.IMAGE, output_format="gif")
    )
    assert Media.eligible(
        [runtime], requirement=MediaRequirement(MediaModality.IMAGE, reference_inputs=2)
    )
    assert not Media.eligible(
        [runtime], requirement=MediaRequirement(MediaModality.IMAGE, reference_inputs=3)
    )


def test_asset_id_joins_screen_and_key_and_keeps_file_name_safe() -> None:
    assert Media.media_asset_id("home", "hero") == "home.hero"
    assert Media.media_asset_id("a/b c", "../x") == "a-b-c.---x"
    assert Media.media_asset_id("home", "hero") != Media.media_asset_id("about", "hero")


def test_job_carries_the_asset_it_belongs_to() -> None:
    job = MediaJob("p", "op", MediaJobState.SUCCEEDED, asset_id="a", output_format="png")
    assert (job.asset_id, job.output_format) == ("a", "png")
