"""Main-activity transcriptions from the Sarasvati Mahal 2014 worked tables."""

from itertools import product

import pytest

import moira
from moira import facade, pancha_pakshi as pp, vedic

_PROFILE = "sarasvati_mahal_thanjavur_2014_nominal_schedule"
_ADHIKARA = "sarasvati_mahal_thanjavur_2014_adhikara_bird_mapping"


@pytest.mark.parametrize(
    ("paksha", "half", "weekday", "subject", "page", "sequence", "first_samam"),
    [
        (
            "purva",
            "day",
            "sunday",
            "vulture",
            73,
            "eat walk rule sleep die",
            "eat walk rule sleep die",
        ),
        (
            "purva",
            "night",
            "tuesday",
            "vulture",
            74,
            "die walk sleep eat rule",
            "die rule eat sleep walk",
        ),
        (
            "amara",
            "day",
            "wednesday",
            "peacock",
            169,
            "walk eat die sleep rule",
            "die rule eat sleep walk",
        ),
        (
            "amara",
            "night",
            "sunday",
            "cock",
            146,
            "walk die rule eat sleep",
            "eat rule die walk sleep",
        ),
        (
            "amara",
            "day",
            "tuesday",
            "owl",
            155,
            "die sleep rule walk eat",
            "walk die rule eat sleep",
        ),
    ],
)
def test_worked_main_activities(
    paksha: str,
    half: str,
    weekday: str,
    subject: str,
    page: int,
    sequence: str,
    first_samam: str,
) -> None:
    result = pp.pancha_pakshi_sarasvati_nominal_schedule(
        _PROFILE,
        profile_paksha=pp.PanchaPakshiPaksha(paksha),
        half=pp.PanchaPakshiHalf(half),
        weekday=pp.PanchaPakshiWeekday(weekday),
    )
    assert [
        samam.activity_for(pp.PanchaPakshiBird(subject)).value
        for samam in result.samams
    ] == sequence.split()
    # The first worked samam's paired birds and activities, in enum bird order.
    assert [
        result.samams[0].activity_for(bird).value for bird in pp.PanchaPakshiBird
    ] == first_samam.split()
    assert f"sarasvati_2014_nominal_p{page}" in {
        locator.locator_id for locator in result.source_locators
    }


@pytest.mark.parametrize(
    "weekday", [pp.PanchaPakshiWeekday.SUNDAY, pp.PanchaPakshiWeekday.TUESDAY]
)
def test_page_145_transposition_resolved_from_page_125(
    weekday: pp.PanchaPakshiWeekday,
) -> None:
    result = pp.pancha_pakshi_sarasvati_nominal_schedule(
        _PROFILE,
        profile_paksha=pp.PanchaPakshiPaksha.AMARA,
        half=pp.PanchaPakshiHalf.DAY,
        weekday=weekday,
    )
    assert result.adhikara_bird is pp.PanchaPakshiBird.COCK
    assert [
        samam.activity_for(pp.PanchaPakshiBird.COCK).value for samam in result.samams
    ] == ["eat", "die", "sleep", "rule", "walk"]
    assert {
        bird.value: activity.value
        for bird, activity in result.samams[3].activities_by_bird
    } == {
        "peacock": "eat",
        "owl": "walk",
        "cock": "rule",
        "vulture": "sleep",
        "crow": "die",
    }
    assert {
        bird.value: activity.value
        for bird, activity in result.samams[4].activities_by_bird
    } == {
        "owl": "eat",
        "cock": "walk",
        "vulture": "rule",
        "crow": "sleep",
        "peacock": "die",
    }
    locators = {locator.locator_id: locator for locator in result.source_locators}
    assert locators["sarasvati_2014_nominal_p125"].url.endswith("#page=202")
    assert locators["sarasvati_2014_nominal_p145"].url.endswith("#page=222")
    assert locators["sarasvati_2014_nominal_p155"].url.endswith("#page=232")


@pytest.mark.parametrize(
    ("paksha", "half", "weekday"),
    list(product(pp.PanchaPakshiPaksha, pp.PanchaPakshiHalf, pp.PanchaPakshiWeekday)),
)
def test_complete_half(
    paksha: pp.PanchaPakshiPaksha,
    half: pp.PanchaPakshiHalf,
    weekday: pp.PanchaPakshiWeekday,
) -> None:
    result = pp.pancha_pakshi_sarasvati_nominal_schedule(
        _PROFILE, profile_paksha=paksha, half=half, weekday=weekday
    )
    seed = pp.pancha_pakshi_adhikara_bird_mapping(
        _ADHIKARA, profile_paksha=paksha, half=half, weekday=weekday
    )
    assert result.adhikara_bird is seed.bird
    assert result.samams[0].activity_for(seed.bird) is pp.PanchaPakshiActivity.EAT
    assert set(seed.source_locators) <= set(result.source_locators)
    assert len(result.samams) == 5
    for index, samam in enumerate(result.samams, start=1):
        assert samam.samam_index == index
        assert samam.start_nazhigai == (index - 1) * 6
        assert samam.end_nazhigai == index * 6
        birds, activities = zip(*samam.activities_by_bird, strict=True)
        assert len(birds) == 5
        assert set(birds) == set(pp.PanchaPakshiBird)
        assert set(activities) == set(pp.PanchaPakshiActivity)
    for bird in pp.PanchaPakshiBird:
        assert {samam.activity_for(bird) for samam in result.samams} == set(
            pp.PanchaPakshiActivity
        )


def test_public_exports_facade_and_profile_scope() -> None:
    kwargs = dict(
        profile_paksha=pp.PanchaPakshiPaksha.PURVA,
        half=pp.PanchaPakshiHalf.DAY,
        weekday=pp.PanchaPakshiWeekday.TUESDAY,
    )
    compute = pp.pancha_pakshi_sarasvati_nominal_schedule
    result = compute(_PROFILE, **kwargs)
    for surface in (moira, facade, vedic):
        assert surface.pancha_pakshi_sarasvati_nominal_schedule is compute
        assert surface.PanchaPakshiSarasvatiNominalSchedule is type(result)
        assert surface.PanchaPakshiSarasvatiSamam is type(result.samams[0])
    assert (
        moira.Moira.pancha_pakshi_sarasvati_nominal_schedule(
            object(), _PROFILE, **kwargs
        )
        == result
    )
    info = pp.pancha_pakshi_profile_info(_PROFILE)
    assert info.provenance == result.provenance
    assert result.provenance.capabilities == (
        pp.PanchaPakshiCapability.SARASVATI_NOMINAL_SCHEDULE,
    )
    assert not result.provenance.default_selection_allowed
    with pytest.raises(ValueError, match="sarasvati_nominal_schedule"):
        compute(_ADHIKARA, **kwargs)
    with pytest.raises(TypeError, match="profile_paksha"):
        compute(_PROFILE, **{**kwargs, "profile_paksha": "purva"})
    with pytest.raises(ValueError, match="does not admit 'nominal_schedule'"):
        pp.pancha_pakshi_schedule(
            _PROFILE,
            paksha=kwargs["profile_paksha"],
            half=kwargs["half"],
            weekday=kwargs["weekday"],
        )
