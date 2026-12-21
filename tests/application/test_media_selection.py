# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections import Counter
from uuid import uuid4

from tests.application.media_fakes import FakeCursors, FakeProvider, descriptor
from vibey.application.engine.models.no_provider import NoProvider
from vibey.application.engine.services.media_provider_selector import MediaProviderSelector
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.media_requirement import MediaRequirement
from vibey.domain.engine.services.media_config import MediaConfig

IMAGE = MediaRequirement(MediaModality.IMAGE)


def _config(**weights: int) -> MediaConfig:
    providers = {
        name: {"url": "http://127.0.0.1:1", "weight": weight} for name, weight in weights.items()
    }
    return MediaConfig.from_data({"media": {"providers": providers}})


async def test_rotates_fairly_across_the_eligible_providers_and_persists_the_cursor() -> None:
    cursors = FakeCursors()
    selector = MediaProviderSelector(cursors=cursors)
    project = uuid4()
    providers = (
        FakeProvider(descriptor("a")),
        FakeProvider(descriptor("b")),
    )
    config = _config(a=1, b=2)
    seen: Counter[str] = Counter()
    for _ in range(9):
        choice = await selector.choose(
            project, 1, requirement=IMAGE, providers=providers, config=config
        )
        assert choice.provider is not None
        seen[choice.provider.descriptor.provider_id] += 1
    assert seen == {"a": 3, "b": 6}
    assert cursors.saves == 9


async def test_a_new_selector_resumes_from_the_stored_cursor() -> None:
    cursors = FakeCursors()
    project = uuid4()
    providers = (FakeProvider(descriptor("a")), FakeProvider(descriptor("b")))
    config = _config(a=1, b=1)
    first = await MediaProviderSelector(cursors=cursors).choose(
        project, 1, requirement=IMAGE, providers=providers, config=config
    )
    second = await MediaProviderSelector(cursors=cursors).choose(
        project, 1, requirement=IMAGE, providers=providers, config=config
    )
    assert first.provider is not second.provider


async def test_each_modality_keeps_its_own_cursor() -> None:
    cursors = FakeCursors()
    selector = MediaProviderSelector(cursors=cursors)
    project = uuid4()
    both = frozenset({MediaModality.IMAGE, MediaModality.AUDIO})
    providers = (
        FakeProvider(descriptor("a", modalities=both)),
        FakeProvider(descriptor("b", modalities=both)),
    )
    config = _config(a=1, b=1)
    await selector.choose(project, 1, requirement=IMAGE, providers=providers, config=config)
    audio = await selector.choose(
        project,
        1,
        requirement=MediaRequirement(MediaModality.AUDIO),
        providers=providers,
        config=config,
    )
    assert audio.provider is providers[0]
    assert {key[2] for key in cursors.state} == {MediaModality.IMAGE, MediaModality.AUDIO}


async def test_a_provider_that_is_down_or_whose_probe_raises_is_skipped() -> None:
    selector = MediaProviderSelector(cursors=FakeCursors())
    providers = (
        FakeProvider(descriptor("down"), available=False),
        FakeProvider(descriptor("boom"), probe_raises=True),
        FakeProvider(descriptor("up")),
    )
    choice = await selector.choose(
        uuid4(), 1, requirement=IMAGE, providers=providers, config=_config(down=1, boom=1, up=1)
    )
    assert choice.provider is providers[2]


async def test_declared_but_unreachable_says_unavailable_and_leaves_the_cursor() -> None:
    cursors = FakeCursors()
    selector = MediaProviderSelector(cursors=cursors)
    choice = await selector.choose(
        uuid4(),
        1,
        requirement=IMAGE,
        providers=(FakeProvider(descriptor("down"), available=False),),
        config=_config(down=1),
    )
    assert (choice.provider, choice.missing) == (None, NoProvider.UNAVAILABLE)
    assert cursors.saves == 0


async def test_nothing_that_could_serve_says_none_declared() -> None:
    selector = MediaProviderSelector(cursors=FakeCursors())
    audio_only = FakeProvider(descriptor("a", modalities=frozenset({MediaModality.AUDIO})))
    paid_undeclared = FakeProvider(descriptor("p", cost_per_unit=1.0))
    hosted = FakeProvider(descriptor("h", external=True))
    for providers in ((), (audio_only,), (paid_undeclared,), (hosted,)):
        choice = await selector.choose(
            uuid4(), 1, requirement=IMAGE, providers=providers, config=_config()
        )
        assert (choice.provider, choice.missing) == (None, NoProvider.NONE_DECLARED)


async def test_every_eligible_provider_at_weight_zero_is_none_declared() -> None:
    selector = MediaProviderSelector(cursors=FakeCursors())
    choice = await selector.choose(
        uuid4(),
        1,
        requirement=IMAGE,
        providers=(FakeProvider(descriptor("a")),),
        config=_config(a=0),
    )
    assert choice.missing is NoProvider.NONE_DECLARED
