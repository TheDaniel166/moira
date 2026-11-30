"""Compare the Sarasvati Mahal selector with the edition's printed clocks."""

from fractions import Fraction
import json
from pathlib import Path

import pytest

from moira import pancha_pakshi as pp


_PROFILE_ID = "sarasvati_mahal_thanjavur_2014_sookshma_temporal_selector"
_AGASTYA_PROFILE_ID = "agastya_madras_1879_akshara_fixed_clock"
_BOGAMUNI_PROFILE_ID = "bogamuni_chennai_2024_sookshma_temporal_selector"
_Policy = pp.PanchaPakshiSookshmaSelectorPolicyId


@pytest.mark.parametrize(
    ("policy_id", "printed_page", "activities", "elapsed_minutes"),
    [
        (
            _Policy.SARASVATI_WAXING_DAY,
            73,
            ("eat", "walk", "rule", "sleep", "die"),
            (0, 30, 66, 114, 132, 144),
        ),
        (
            _Policy.SARASVATI_WAXING_NIGHT,
            74,
            ("die", "walk", "sleep", "eat", "rule"),
            (0, 36, 66, 90, 120, 144),
        ),
        (
            _Policy.SARASVATI_WANING_DAY,
            145,
            ("eat", "die", "sleep", "rule", "walk"),
            (0, 48, 78, 90, 108, 144),
        ),
        (
            _Policy.SARASVATI_WANING_NIGHT,
            146,
            ("walk", "die", "rule", "eat", "sleep"),
            (0, 42, 66, 84, 126, 144),
        ),
    ],
)
def test_first_samam_matches_printed_activity_and_clock(
    policy_id, printed_page, activities, elapsed_minutes
) -> None:
    """Use the first worked samam on each page, with 24 minutes per nāḻigai."""
    bounds = tuple(Fraction(minute, 24) for minute in elapsed_minutes)
    for index, (start, end) in enumerate(zip(bounds[:-1], bounds[1:], strict=True)):
        for elapsed in (start, end - Fraction(1, 1440)):
            result = pp.pancha_pakshi_sookshma_temporal_selection(
                _PROFILE_ID,
                policy_id=policy_id,
                parent_activity=pp.PanchaPakshiActivity(activities[0]),
                elapsed_nazhigai=elapsed,
            )
            assert (
                tuple(cell.activity.value for cell in result.intervals) == activities
            ), printed_page
            assert (
                tuple(cell.start_nazhigai for cell in result.intervals) == bounds[:-1]
            )
            assert tuple(cell.end_nazhigai for cell in result.intervals) == bounds[1:]
            assert result.selected_interval == result.intervals[index]
            assert result.provenance.source.publication_year == 2014
            assert result.policy.automatic_policy_selection == "forbidden"
            assert tuple(locator.locator_id for locator in result.source_locators) == (
                "sarasvati_2014_p12",
                "sarasvati_2014_p59" if printed_page < 100 else "sarasvati_2014_p132",
            )


def test_selector_requires_its_own_profile_and_does_not_compose() -> None:
    kwargs = dict(
        policy_id=_Policy.SARASVATI_WAXING_NIGHT,
        parent_activity=pp.PanchaPakshiActivity.DIE,
        elapsed_nazhigai=Fraction(0),
    )
    with pytest.raises(ValueError, match="has no selector policy"):
        pp.pancha_pakshi_sookshma_temporal_selection(_BOGAMUNI_PROFILE_ID, **kwargs)
    with pytest.raises(ValueError, match="half-open"):
        pp.pancha_pakshi_sookshma_temporal_selection(
            _PROFILE_ID, **{**kwargs, "elapsed_nazhigai": Fraction(6)}
        )
    with pytest.raises(ValueError, match="Sarasvati Mahal schedule-to-Sookshma"):
        pp.pancha_pakshi_schedule_sookshma_temporal_selection(
            _AGASTYA_PROFILE_ID,
            _PROFILE_ID,
            profile_paksha=pp.PanchaPakshiPaksha.PURVA,
            half=pp.PanchaPakshiHalf.NIGHT,
            weekday=pp.PanchaPakshiWeekday.SUNDAY,
            samam_index=1,
            subject_bird=pp.PanchaPakshiBird.VULTURE,
            selector_policy_id=_Policy.SARASVATI_WAXING_NIGHT,
            elapsed_nazhigai=Fraction(0),
        )
    with pytest.raises(ValueError, match="civil-time selection"):
        pp.pancha_pakshi_civil_time_sookshma_selection_at(
            _AGASTYA_PROFILE_ID,
            _PROFILE_ID,
            2451545.0,
            0.0,
            0.0,
            profile_paksha=pp.PanchaPakshiPaksha.PURVA,
            subject_bird=pp.PanchaPakshiBird.VULTURE,
            timing_policy_id=pp.PanchaPakshiSookshmaTimingPolicyId.FIXED_CLOCK,
            selector_policy_id=_Policy.SARASVATI_WAXING_NIGHT,
        )


@pytest.mark.parametrize("schema_version", [3, 2.0, True])
def test_timing_loader_rejects_an_unrecognized_schema(schema_version):
    from moira._pancha_pakshi import (
        _parse_sookshma_selector_profile_document,
        load_pancha_pakshi_profile,
    )

    admitted = load_pancha_pakshi_profile(_PROFILE_ID)
    data = Path(pp.__file__).parent / "data" / f"pancha_pakshi_{_PROFILE_ID}.json"
    document = json.loads(data.read_text(encoding="utf-8"))
    assert document["schema_version"] == 2
    document["schema_version"] = schema_version
    with pytest.raises(pp.PanchaPakshiDataError, match="schema"):
        _parse_sookshma_selector_profile_document(
            document,
            admission_status=admitted.admission_status,
            default_selection_allowed=admitted.default_selection_allowed,
            capabilities=admitted.capabilities,
            admission_decision_id=admitted.admission_decision_id,
        )
