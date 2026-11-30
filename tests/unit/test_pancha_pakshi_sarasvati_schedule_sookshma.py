"""Source fixtures for the same-edition nominal schedule and Sookshma join."""

from dataclasses import replace
from fractions import Fraction

import pytest

import moira
from moira import facade, pancha_pakshi as pp, vedic

_SCHEDULE = "sarasvati_mahal_thanjavur_2014_nominal_schedule"
_SELECTOR = "sarasvati_mahal_thanjavur_2014_sookshma_bird_selector"
_AGASTYA = "agastya_madras_1879_akshara_fixed_clock"
_BOGAMUNI = "bogamuni_chennai_2024_sookshma_temporal_selector"


@pytest.mark.parametrize(
    ("paksha", "half", "samam_index", "birds", "activities", "minutes"),
    [
        pytest.param(
            "purva",
            "day",
            2,
            "vulture owl crow cock peacock",
            "walk rule sleep die eat",
            (0, 36, 84, 102, 114, 144),
            id="p73-waxing-day",
        ),
        pytest.param(
            "purva",
            "night",
            1,
            "vulture peacock cock crow owl",
            "die walk sleep eat rule",
            (0, 36, 66, 90, 120, 144),
            id="p74-waxing-night",
        ),
        pytest.param(
            "amara",
            "day",
            4,
            "cock owl peacock crow vulture",
            "rule walk eat die sleep",
            (0, 18, 54, 102, 132, 144),
            id="p145-waning-day-corrected-fourth",
        ),
        pytest.param(
            "amara",
            "day",
            5,
            "cock owl peacock crow vulture",
            "walk eat die sleep rule",
            (0, 36, 84, 114, 126, 144),
            id="p145-waning-day-corrected-fifth",
        ),
        pytest.param(
            "amara",
            "night",
            1,
            "cock crow owl vulture peacock",
            "walk die rule eat sleep",
            (0, 42, 66, 84, 126, 144),
            id="p146-waning-night",
        ),
        pytest.param(
            "amara",
            "day",
            3,
            "cock owl peacock crow vulture",
            "sleep rule walk eat die",
            (0, 12, 30, 66, 114, 144),
            id="p145-waning-day-corrected-third-clock",
        ),
        pytest.param(
            "amara",
            "night",
            3,
            "cock crow owl vulture peacock",
            "rule eat sleep walk die",
            (0, 18, 60, 78, 120, 144),
            id="p146-waning-night-corrected-third-clock",
        ),
        pytest.param(
            "purva",
            "day",
            1,
            "owl crow cock peacock vulture",
            "walk rule sleep die eat",
            (0, 36, 84, 102, 114, 144),
            id="p226-owl-subject-vulture-adhikara",
        ),
    ],
)
def test_source_samams_derive_parent_and_select_at_printed_boundaries(
    paksha: str,
    half: str,
    samam_index: int,
    birds: str,
    activities: str,
    minutes: tuple[int, ...],
) -> None:
    expected_birds = birds.split()
    expected_activities = activities.split()
    subject = pp.PanchaPakshiBird(expected_birds[0])
    for ordinal, (start, end) in enumerate(
        zip(minutes[:-1], minutes[1:], strict=True), start=1
    ):
        for elapsed in (Fraction(start, 24), Fraction(end * 60 - 1, 1440)):
            result = pp.pancha_pakshi_sarasvati_schedule_sookshma_selection(
                _SCHEDULE,
                _SELECTOR,
                profile_paksha=pp.PanchaPakshiPaksha(paksha),
                half=pp.PanchaPakshiHalf(half),
                weekday=pp.PanchaPakshiWeekday.SUNDAY,
                samam_index=samam_index,
                subject_bird=subject,
                elapsed_nazhigai=elapsed,
            )
            selected = result.sookshma_selection
            timing = selected.timing
            assert result.samam_index == samam_index
            assert selected.subject_bird is subject
            assert timing.parent_activity.value == expected_activities[0]
            assert timing.elapsed_nazhigai == elapsed
            assert timing.selected_ordinal == ordinal
            assert selected.selected_bird.value == expected_birds[ordinal - 1]
            assert (
                timing.selected_interval.activity.value
                == expected_activities[ordinal - 1]
            )
            assert [bird.value for bird in selected.birds_by_ordinal] == expected_birds
            assert [
                interval.activity.value for interval in timing.intervals
            ] == expected_activities
            assert [
                interval.start_nazhigai * 24 for interval in timing.intervals
            ] == list(minutes[:-1])
            assert [
                interval.end_nazhigai * 24 for interval in timing.intervals
            ] == list(minutes[1:])


def test_public_composition_preserves_source_and_rejects_mismatched_inputs() -> None:
    compute = pp.pancha_pakshi_sarasvati_schedule_sookshma_selection
    kwargs = dict(
        profile_paksha=pp.PanchaPakshiPaksha.PURVA,
        half=pp.PanchaPakshiHalf.DAY,
        weekday=pp.PanchaPakshiWeekday.SUNDAY,
        samam_index=1,
        subject_bird=pp.PanchaPakshiBird.OWL,
        elapsed_nazhigai=Fraction(0),
    )
    result = compute(_SCHEDULE, _SELECTOR, **kwargs)
    selected = result.sookshma_selection
    assert result.schedule.profile_id == _SCHEDULE
    assert selected.profile_id == _SELECTOR
    assert result.schedule.adhikara_bird is pp.PanchaPakshiBird.VULTURE
    assert selected.selected_bird is pp.PanchaPakshiBird.OWL
    assert (
        selected.provenance.source.witness_id
        == result.schedule.provenance.source.witness_id
    )
    assert any(
        locator.url.endswith("#page=302") for locator in result.schedule.source_locators
    )
    for surface in (moira, facade, vedic):
        assert surface.pancha_pakshi_sarasvati_schedule_sookshma_selection is compute
        assert surface.PanchaPakshiSarasvatiScheduleSookshmaSelection is type(result)
    assert (
        moira.Moira.pancha_pakshi_sarasvati_schedule_sookshma_selection(
            object(), _SCHEDULE, _SELECTOR, **kwargs
        )
        == result
    )
    with pytest.raises(ValueError, match="sarasvati_nominal_schedule"):
        compute(_AGASTYA, _SELECTOR, **kwargs)
    with pytest.raises(ValueError, match="sookshma_bird_selection"):
        compute(_SCHEDULE, _BOGAMUNI, **kwargs)
    with pytest.raises(TypeError, match="samam_index"):
        compute(_SCHEDULE, _SELECTOR, **{**kwargs, "samam_index": True})
    with pytest.raises(ValueError, match="samam_index"):
        compute(_SCHEDULE, _SELECTOR, **{**kwargs, "samam_index": 0})
    with pytest.raises(TypeError, match="exact Fraction"):
        compute(_SCHEDULE, _SELECTOR, **{**kwargs, "elapsed_nazhigai": 0.5})
    with pytest.raises(ValueError, match="half-open"):
        compute(_SCHEDULE, _SELECTOR, **{**kwargs, "elapsed_nazhigai": Fraction(6)})
    with pytest.raises(ValueError, match="selected samam"):
        replace(result, samam_index=2)
    night = compute(
        _SCHEDULE, _SELECTOR, **{**kwargs, "half": pp.PanchaPakshiHalf.NIGHT}
    )
    with pytest.raises(ValueError, match="schedule regime"):
        replace(result, sookshma_selection=night.sookshma_selection)
