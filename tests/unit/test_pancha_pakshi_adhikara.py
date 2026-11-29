"""Replay the Sarasvati Mahal Adhikāra headings collated across both editions."""

from dataclasses import replace

import pytest

import moira
from moira import facade, vedic
from moira import pancha_pakshi as pp
from moira._facade_vedic import VedicFacadeMixin


_PROFILE_ID = "sarasvati_mahal_thanjavur_2014_adhikara_bird_mapping"
_AGASTYA_ID = "agastya_madras_1879_akshara_fixed_clock"

# Sunday through Saturday. Printed 2014 p. 179 replaces the displaced
# Wednesday day scan; the 2011 counterpart is printed p. 149.
_EDITION_CASES = (
    (
        "purva",
        "day",
        "vulture owl vulture owl crow cock peacock",
        (73, 75, 73, 75, 77, 79, 81),
    ),
    (
        "purva",
        "night",
        "crow cock crow cock peacock vulture owl",
        (74, 76, 74, 76, 78, 80, 82),
    ),
    (
        "amara",
        "day",
        "cock peacock cock crow owl vulture peacock",
        (145, 147, 145, 179, 151, 153, 147),
    ),
    (
        "amara",
        "night",
        "vulture cock vulture owl crow peacock cock",
        (146, 148, 146, 150, 152, 154, 148),
    ),
)


@pytest.mark.parametrize(
    ("paksha", "half", "weekday", "bird", "page"),
    [
        (paksha, half, weekday, bird, page)
        for paksha, half, birds, pages in _EDITION_CASES
        for weekday, bird, page in zip(
            pp.PanchaPakshiWeekday, birds.split(), pages, strict=True
        )
    ],
)
def test_adhikara_bird_matches_each_edition_case(
    paksha, half, weekday, bird, page
) -> None:
    result = pp.pancha_pakshi_adhikara_bird_mapping(
        _PROFILE_ID,
        profile_paksha=pp.PanchaPakshiPaksha(paksha),
        half=pp.PanchaPakshiHalf(half),
        weekday=weekday,
    )
    assert result.bird is pp.PanchaPakshiBird(bird)
    assert result.provenance.capabilities == (
        pp.PanchaPakshiCapability.ADHIKARA_BIRD_MAPPING,
    )
    assert result.provenance.source.publication_year == 2014
    assert result.provenance.astronomical_routing_status == "not_performed"
    assert tuple(locator.locator_id for locator in result.source_locators) == (
        "sarasvati_2014_adhikara_definition",
        f"sarasvati_2014_adhikara_p{page}",
    )
    assert result.source_locators[0].url.endswith("#page=90")
    assert result.source_locators[1].url.endswith(f"#page={page + 77}")


def test_adhikara_lookup_has_its_own_profile_and_public_exports() -> None:
    args = {
        "profile_paksha": pp.PanchaPakshiPaksha.PURVA,
        "half": pp.PanchaPakshiHalf.NIGHT,
        "weekday": pp.PanchaPakshiWeekday.SUNDAY,
    }
    result = pp.pancha_pakshi_adhikara_bird_mapping(_PROFILE_ID, **args)
    assert (
        VedicFacadeMixin.pancha_pakshi_adhikara_bird_mapping(
            object(), _PROFILE_ID, **args
        )
        == result
    )
    for surface in (moira, facade, vedic):
        assert (
            surface.PanchaPakshiAdhikaraBirdMapping
            is pp.PanchaPakshiAdhikaraBirdMapping
        )
        assert (
            surface.pancha_pakshi_adhikara_bird_mapping
            is pp.pancha_pakshi_adhikara_bird_mapping
        )
    with pytest.raises(ValueError, match="adhikara_bird_mapping"):
        pp.pancha_pakshi_adhikara_bird_mapping(_AGASTYA_ID, **args)
    with pytest.raises(TypeError, match="half"):
        pp.pancha_pakshi_adhikara_bird_mapping(_PROFILE_ID, **{**args, "half": "night"})
    with pytest.raises(ValueError, match="canonical Adhikara table"):
        replace(result, bird=pp.PanchaPakshiBird.OWL)
    with pytest.raises(ValueError, match="source locators"):
        replace(result, source_locators=result.source_locators[::-1])
