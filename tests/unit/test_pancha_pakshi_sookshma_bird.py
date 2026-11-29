"""Check Sarasvati Mahal's printed bird, activity and clock columns together."""

from dataclasses import replace
from fractions import Fraction

import pytest

import moira
from moira import facade, pancha_pakshi as pp, vedic
from moira._facade_vedic import VedicFacadeMixin


_PROFILE = "sarasvati_mahal_thanjavur_2014_sookshma_bird_selector"
_TIMING_PROFILE = "sarasvati_mahal_thanjavur_2014_sookshma_temporal_selector"
_Policy = pp.PanchaPakshiSookshmaSelectorPolicyId

# Two consecutive samams per printed table. The minute bounds are transcribed
# from the clock column as offsets from that row's starting time.
_TABLES = (
    (
        _Policy.SARASVATI_WAXING_DAY,
        73,
        "vulture owl crow cock peacock",
        (
            ("eat walk rule sleep die", (0, 30, 66, 114, 132, 144)),
            ("walk rule sleep die eat", (0, 36, 84, 102, 114, 144)),
        ),
    ),
    (
        _Policy.SARASVATI_WAXING_DAY,
        95,
        "crow cock peacock vulture owl",
        (
            ("walk rule sleep die eat", (0, 36, 84, 102, 114, 144)),
            ("rule sleep die eat walk", (0, 48, 66, 78, 108, 144)),
        ),
    ),
    (
        _Policy.SARASVATI_WAXING_NIGHT,
        74,
        "vulture peacock cock crow owl",
        (
            ("die walk sleep eat rule", (0, 36, 66, 90, 120, 144)),
            ("walk sleep eat rule die", (0, 30, 54, 84, 108, 144)),
        ),
    ),
    (
        _Policy.SARASVATI_WAXING_NIGHT,
        98,
        "crow owl vulture peacock cock",
        (
            ("die walk sleep eat rule", (0, 36, 66, 90, 120, 144)),
            ("walk sleep eat rule die", (0, 30, 54, 84, 108, 144)),
        ),
    ),
    (
        _Policy.SARASVATI_WANING_DAY,
        145,
        "cock owl peacock crow vulture",
        (
            ("eat die sleep rule walk", (0, 48, 78, 90, 108, 144)),
            ("die sleep rule walk eat", (0, 30, 42, 60, 96, 144)),
        ),
    ),
    (
        _Policy.SARASVATI_WANING_DAY,
        173,
        "peacock crow vulture cock owl",
        (
            ("rule walk eat die sleep", (0, 18, 54, 102, 132, 144)),
            ("walk eat die sleep rule", (0, 36, 84, 114, 126, 144)),
        ),
    ),
    (
        _Policy.SARASVATI_WANING_NIGHT,
        146,
        "cock crow owl vulture peacock",
        (
            ("walk die rule eat sleep", (0, 42, 66, 84, 126, 144)),
            ("die rule eat sleep walk", (0, 24, 42, 84, 102, 144)),
        ),
    ),
    (
        _Policy.SARASVATI_WANING_NIGHT,
        174,
        "peacock cock crow owl vulture",
        (
            ("eat sleep walk die rule", (0, 42, 60, 102, 126, 144)),
            ("sleep walk die rule eat", (0, 18, 60, 84, 102, 144)),
        ),
    ),
)


@pytest.mark.parametrize(
    ("policy", "page", "birds", "activities", "minutes"),
    [
        pytest.param(policy, page, birds, activities, minutes, id=f"p{page}-samam{row}")
        for policy, page, birds, samams in _TABLES
        for row, (activities, minutes) in enumerate(samams, start=1)
    ],
)
def test_exact_bird_and_activity_match_each_printed_interval(
    policy, page, birds, activities, minutes
) -> None:
    birds = tuple(pp.PanchaPakshiBird(value) for value in birds.split())
    activities = tuple(pp.PanchaPakshiActivity(value) for value in activities.split())
    bounds = tuple(Fraction(minute, 24) for minute in minutes)
    for i, (start, end) in enumerate(zip(bounds[:-1], bounds[1:], strict=True)):
        for elapsed in (start, end - Fraction(1, 1440)):
            result = pp.pancha_pakshi_sookshma_bird_selection(
                _PROFILE,
                policy_id=policy,
                subject_bird=birds[0],
                parent_activity=activities[0],
                elapsed_nazhigai=elapsed,
            )
            assert result.birds_by_ordinal == birds
            assert result.selected_bird is birds[i]
            assert result.timing.selected_ordinal == i + 1
            assert (
                tuple(cell.activity for cell in result.timing.intervals) == activities
            )
            assert (
                tuple(cell.start_nazhigai for cell in result.timing.intervals)
                == bounds[:-1]
            )
            assert (
                tuple(cell.end_nazhigai for cell in result.timing.intervals)
                == bounds[1:]
            )
            assert result.timing.profile_id == _TIMING_PROFILE
            assert result.source_locators[0].url.endswith("#page=302")
            assert any(
                locator.url.endswith(f"#page={page + 77}")
                for locator in result.source_locators
            )


def test_bird_selection_requires_its_own_profile_and_explicit_subject() -> None:
    kwargs = dict(
        policy_id=_Policy.SARASVATI_WAXING_NIGHT,
        subject_bird=pp.PanchaPakshiBird.VULTURE,
        parent_activity=pp.PanchaPakshiActivity.DIE,
        elapsed_nazhigai=Fraction(3, 2),
    )
    result = pp.pancha_pakshi_sookshma_bird_selection(_PROFILE, **kwargs)
    assert (
        VedicFacadeMixin.pancha_pakshi_sookshma_bird_selection(
            object(), _PROFILE, **kwargs
        )
        == result
    )
    for surface in (moira, facade, vedic):
        assert (
            surface.PanchaPakshiSookshmaBirdSelection
            is pp.PanchaPakshiSookshmaBirdSelection
        )
        assert (
            surface.pancha_pakshi_sookshma_bird_selection
            is pp.pancha_pakshi_sookshma_bird_selection
        )
    with pytest.raises(ValueError, match="sookshma_bird_selection"):
        pp.pancha_pakshi_sookshma_bird_selection(_TIMING_PROFILE, **kwargs)
    with pytest.raises(ValueError, match="requires a Sarasvati Mahal policy"):
        pp.pancha_pakshi_sookshma_bird_selection(
            _PROFILE, **{**kwargs, "policy_id": _Policy.WEIGHTED_SOOKSHMA}
        )
    with pytest.raises(TypeError, match="subject_bird"):
        pp.pancha_pakshi_sookshma_bird_selection(
            _PROFILE, **{**kwargs, "subject_bird": "vulture"}
        )
    with pytest.raises(ValueError, match="half-open"):
        pp.pancha_pakshi_sookshma_bird_selection(
            _PROFILE, **{**kwargs, "elapsed_nazhigai": Fraction(6)}
        )
    with pytest.raises(ValueError, match="bird cycle"):
        replace(result, birds_by_ordinal=result.birds_by_ordinal[::-1])
