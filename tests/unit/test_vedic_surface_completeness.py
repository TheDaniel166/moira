"""Identity and curation gates for existing Vedic subsystem imports."""
import importlib
import pytest
import moira
import moira.facade as facade
import moira.vedic as vedic

_FAMILIES = (
    "varga", "ashtakavarga", "shadbala", "yogas", "avasthas",
    "jaimini_extended", "muhurta", "muhurta_search", "upagrahas", "sade_sati", "gochara", "gochara_dated",
    "sayanadi_dated", "named_muhurta", "special_muhurta",
)


@pytest.mark.parametrize("family", _FAMILIES)
def test_vedic_covers_every_already_curated_family_name(family):
    owner = importlib.import_module("moira." + family)
    admitted = set(owner.__all__) & (set(moira.__all__) | set(facade.__all__))
    assert admitted <= set(vedic.__all__)
    for name in admitted:
        assert getattr(vedic, name) is getattr(owner, name)


def test_varga_root_and_facade_share_all_existing_curated_names():
    owner = importlib.import_module("moira.varga")
    for name in set(owner.__all__) & set(facade.__all__):
        assert name in moira.__all__
        assert getattr(moira, name) is getattr(facade, name)


def test_vedic_star_import_is_unique_and_includes_admitted_sayanadi():
    assert len(vedic.__all__) == len(set(vedic.__all__))
    namespace = {}
    exec("from moira.vedic import *", {}, namespace)
    assert set(namespace) == set(vedic.__all__)
    assert namespace["sayanadi_avastha"] is moira.sayanadi_avastha
    assert namespace["avasthas_for_datetime"] is moira.avasthas_for_datetime
    assert "FiniteNumber" not in namespace


@pytest.mark.parametrize(("owner", "symbols"), [
    ("moira.dasha", ("VimshottariNakshatraTimeResult", "vimshottari_by_nakshatra_time")),
    ("moira.shadbala", ("RamanStrengthInputs",)),
])
def test_recent_vedic_witnesses_are_curated_on_all_public_surfaces(owner, symbols):
    module = importlib.import_module(owner)
    for name in symbols:
        for public in (moira, facade, vedic):
            assert name in public.__all__
            assert getattr(public, name) is getattr(module, name)
