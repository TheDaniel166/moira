"""Ordinary-map parity and independent clocks for physical relationship layers."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import erfa
import pytest

from moira.astrocartography import acg_from_chart
from moira.chart import ChartContext, create_chart
from moira.julian import jd_from_datetime, julian_day, utc_to_tt, utc_to_ut1
from moira.planets import sky_position_at
from moira.relationship_astrocartography import davison_astrocartography, synastry_astrocartography
from moira.synastry import (
    davison_chart_corrected,
    davison_chart_reference_place,
    davison_chart_spherical_midpoint,
    davison_chart_uncorrected,
)


def _check_solar_meridian(layer, reader):
    chart = layer.chart
    sun = sky_position_at("Sun", chart.jd_ut, chart.latitude, chart.longitude, reader=reader)
    gast = math.degrees(erfa.gst06a(chart.jd_ut, 0.0, chart.jd_tt, 0.0))
    line = next(row for row in layer.lines if row.planet == "Sun" and row.line_type == "MC")
    assert math.remainder(line.longitude + gast - sun.right_ascension, 360.0) == pytest.approx(0.0, abs=3e-6)


def test_synastry_maps_two_natal_frames_independently_with_identical_body_names(moira_engine):
    reader = moira_engine._reader
    bodies = ["Sun", "Moon"]
    first = create_chart(utc_to_ut1(julian_day(1990, 4, 3, 11)), 51.5, -0.1, bodies=bodies, reader=reader)
    second = create_chart(utc_to_ut1(julian_day(1993, 10, 29, 7)), 40.7, -74.0, bodies=bodies, reader=reader)
    result = synastry_astrocartography(first, second, layer_ids=("first", "second"), lat_step=20.0, reader=reader)
    assert tuple(layer.layer_id for layer in result.layers) == ("first", "second")
    for layer, chart in zip(result.layers, (first, second), strict=True):
        assert layer.chart is chart
        assert {line.planet for line in layer.lines} == {"Sun", "Moon"}
        assert layer.lines == tuple(acg_from_chart(chart, lat_step=20.0, reader=reader))
        _check_solar_meridian(layer, reader)
    assert result.layers[0].lines != result.layers[1].lines


def test_uncorrected_davison_windsor_arithmetic_and_direct_map(moira_engine):
    # Davison, Synastry, ch. 9. Convert both printed LMT times using their
    # printed longitudes. The relationship LMT is 01:43:30 at 38°21½′ W.
    duke_lon, duchess_lon = -5 / 60, -(76 + 38 / 60)
    duke = datetime(1894, 6, 23, 22, 12, tzinfo=timezone.utc) - timedelta(hours=duke_lon / 15)
    duchess = datetime(1896, 6, 19, 5, 15, tzinfo=timezone.utc) - timedelta(hours=duchess_lon / 15)
    reader = moira_engine._reader
    source = davison_chart_uncorrected(duke, 51 + 32 / 60, duke_lon, duchess, 39 + 18 / 60, duchess_lon, reader=reader)
    midpoint_lon = -(38 + 21.5 / 60)
    midpoint_lat = 45 + 25 / 60
    midpoint_lmt = datetime(1895, 6, 22, 1, 43, 30, tzinfo=timezone.utc)
    expected_jd = jd_from_datetime(midpoint_lmt - timedelta(hours=midpoint_lon / 15))
    assert source.info.jd_midpoint == pytest.approx(expected_jd, abs=1e-9)
    assert source.info.latitude_midpoint == pytest.approx(midpoint_lat, abs=1e-12)
    assert source.info.longitude_midpoint == pytest.approx(midpoint_lon, abs=1e-12)

    bodies = ["Sun", "Moon"]
    result = davison_astrocartography(source, bodies=bodies, lat_step=25.0, reader=reader)
    assert result.source is source and result.source.method == "uncorrected"
    direct = ChartContext(
        utc_to_ut1(source.info.jd_midpoint), utc_to_tt(source.info.jd_midpoint),
        source.info.latitude_midpoint, source.info.longitude_midpoint,
        planets=source.chart.planets, nodes=source.chart.nodes, houses=source.houses,
    )
    assert result.layer.chart == direct
    assert result.layer.lines == tuple(acg_from_chart(direct, bodies, lat_step=25.0, reader=reader))
    _check_solar_meridian(result.layer, reader)


def test_corrected_davison_map_uses_the_corrected_epoch(moira_engine):
    reader = moira_engine._reader
    first = datetime(1988, 1, 4, 10, tzinfo=timezone.utc)
    second = datetime(1991, 7, 13, 19, tzinfo=timezone.utc)
    source = davison_chart_corrected(first, 51.5, -0.1, second, 40.7, -74.0, reader=reader)
    truth = source.info.computation_truth
    assert source.method == "corrected" and abs(truth.used_jd - truth.raw_midpoint_jd) > 1e-5
    result = davison_astrocartography(source, bodies=("Sun",), lat_step=30.0, reader=reader)
    assert result.source is source
    assert result.layer.chart.jd_ut == utc_to_ut1(truth.used_jd)
    assert result.layer.chart.jd_tt == utc_to_tt(truth.used_jd)
    assert result.layer.lines == tuple(acg_from_chart(result.layer.chart, ["Sun"], lat_step=30.0, reader=reader))
    _check_solar_meridian(result.layer, reader)


@pytest.mark.parametrize("method", ["reference_place", "spherical_midpoint"])
def test_davison_maps_keep_the_site_from_the_selected_method(moira_engine, method):
    reader = moira_engine._reader
    first = datetime(1988, 1, 4, 10, tzinfo=timezone.utc)
    second = datetime(1991, 7, 13, 19, tzinfo=timezone.utc)
    if method == "reference_place":
        source = davison_chart_reference_place(first, second, -33.86, 151.2, reader=reader)
        assert (source.info.latitude_midpoint, source.info.longitude_midpoint) == (-33.86, 151.2)
    else:
        source = davison_chart_spherical_midpoint(first, 51.5, -0.1, second, 40.7, -74.0, reader=reader)
        assert abs(source.info.latitude_midpoint - (51.5 + 40.7) / 2) > 1.0
    result = davison_astrocartography(source, bodies=("Sun",), lat_step=30.0, reader=reader)
    assert result.source.method == method
    assert result.layer.chart.latitude == source.info.latitude_midpoint
    assert result.layer.chart.longitude == source.info.longitude_midpoint
    _check_solar_meridian(result.layer, reader)
