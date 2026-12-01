"""Compose spatial transport requests through the public engine facade."""

from __future__ import annotations

from moira import Chart, Moira
from moira.chart import ChartContext
from moira.constants import Body
from moira.geodetic_inputs import GeodeticBodySnapshot
from moira.julian import utc_to_tt, utc_to_ut1
from moira.relationship_astrocartography import CompositeAstrocartographyFrame, RelationshipAstrocartographyLayer
from moira.small_body_identity import resolve_small_body_identity
from moira.synastry import CompositeChart

from ..models.locational_geometry import (
    AspectBirthTimeRequest,
    AspectLinesRequest,
    AspectLinesResponse,
    AspectLocusEvaluation,
    BirthTimeRequest,
    BirthTimeResponse,
    CompositeMapRequest,
    CompositeMapResponse,
    CompositeMapNatal,
    CompositeNatalSource,
    DatedAspectSource,
    DatedMidpointSource,
    DavisonMapRequest,
    DavisonMapResponse,
    GeodeticAspectLinesRequest,
    GeodeticAspectLinesResponse,
    GeodeticEpochSource,
    GeodeticLocusEvaluation,
    GeodeticMidpointLinesRequest,
    GeodeticMidpointLinesResponse,
    GeodeticPositionsSource,
    LocusSampling,
    MidpointBirthTimeRequest,
    MidpointLinesRequest,
    MidpointLinesResponse,
    MidpointLocusEvaluation,
    PhysicalMapChart,
    PhysicalMapLayerResponse,
    PlacidianAspectSource,
    SynastryMapRequest,
    SynastryMapResponse,
)
from ..models.relationship import CompositeChartRequest, DavisonChartRequest
from ..serializers.astrocartography import serialize_astrocartography_line
from ._shared import require_engine_reader, require_supported_chart_bodies
from .relationship import _pair_charts, compute_composite_chart, compute_davison_chart


def _sampling_options(sampling: LocusSampling | None, locus_count: int) -> dict[str, float | int]:
    if sampling is None:
        return {}
    if locus_count * sampling.max_evaluations > 65_536:
        raise ValueError("sampling budget across all loci may not exceed 65536 latitude evaluations")
    return sampling.model_dump()


def compute_aspect_lines(engine: Moira, request: AspectLinesRequest) -> AspectLinesResponse:
    source = request.source
    options = {"angles": request.angles, "aspects": request.aspects}
    if isinstance(source, DatedAspectSource):
        require_engine_reader(engine)
        figure = engine.aspect_to_angle_lines_at(source.body, source.jd_ut1, geometry=source.geometry, **options)
    elif isinstance(source, PlacidianAspectSource):
        figure = engine.placidian_aspect_to_angle_lines(
            source.body, source.right_ascension_deg, source.declination_deg, source.gast_deg, **options,
        )
    else:
        figure = engine.zodiacal_aspect_to_angle_lines(
            source.body, source.ecliptic_longitude_deg, source.gast_deg, obliquity_deg=source.obliquity_deg, **options,
        )
    sampling = _sampling_options(request.sampling, len(figure.loci))
    evaluations = [
        AspectLocusEvaluation(
            locus_index=index,
            points=[engine.aspect_angle_point_at(locus, latitude) for latitude in request.latitudes],
            samples=engine.sample_aspect_angle_locus(locus, **sampling) if sampling else None,
        )
        for index, locus in enumerate(figure.loci)
    ] if request.latitudes or sampling else []
    return AspectLinesResponse(figure=figure, evaluations=evaluations)


def compute_midpoint_lines(engine: Moira, request: MidpointLinesRequest) -> MidpointLinesResponse:
    source = request.source
    if isinstance(source, DatedMidpointSource):
        require_engine_reader(engine)
        figure = engine.zodiacal_midpoint_to_angle_lines_at(request.pairs, source.jd_ut1, angles=request.angles)
    else:
        figure = engine.zodiacal_midpoint_to_angle_lines(
            source.ecliptic_longitudes_deg, request.pairs, source.gast_deg,
            obliquity_deg=source.obliquity_deg, angles=request.angles,
        )
    sampling = _sampling_options(request.sampling, sum(len(axis.loci) for axis in figure.axes))
    evaluations = [
        MidpointLocusEvaluation(
            axis_index=axis_index,
            locus_index=locus_index,
            points=[engine.midpoint_angle_point_at(locus, latitude) for latitude in request.latitudes],
            samples=engine.sample_midpoint_angle_locus(locus, **sampling) if sampling else None,
        )
        for axis_index, axis in enumerate(figure.axes)
        for locus_index, locus in enumerate(axis.loci)
    ] if request.latitudes or sampling else []
    return MidpointLinesResponse(figure=figure, evaluations=evaluations)


def _geodetic_snapshot(engine: Moira, source: GeodeticPositionsSource | GeodeticEpochSource) -> GeodeticBodySnapshot:
    options = source.model_dump(exclude={"kind"})
    if isinstance(source, GeodeticEpochSource):
        require_engine_reader(engine)
        return engine.geodetic_snapshot_at(**options)
    return engine.geodetic_snapshot_from_positions(**options)


def compute_geodetic_aspect_lines(engine: Moira, request: GeodeticAspectLinesRequest) -> GeodeticAspectLinesResponse:
    figure = engine.geodetic_aspect_to_angle_lines(
        _geodetic_snapshot(engine, request.source), obliquity=request.obliquity, aspects=request.aspects,
        angles=request.angles,
    )
    evaluations = [
        GeodeticLocusEvaluation(
            locus_index=index, latitude_intervals_deg=locus.latitude_intervals_deg,
            points=[engine.geodetic_angle_point_at(locus, latitude) for latitude in request.latitudes],
        )
        for index, locus in enumerate(figure.loci)
    ]
    return GeodeticAspectLinesResponse(figure=figure, evaluations=evaluations)


def compute_geodetic_midpoint_lines(engine: Moira, request: GeodeticMidpointLinesRequest) -> GeodeticMidpointLinesResponse:
    snapshot = _geodetic_snapshot(engine, request.source)
    aliases = {
        label: record.body_id
        for record in (*snapshot.positions, *snapshot.failures)
        for label in (record.requested_name, record.body_id)
    }
    planets = {body.casefold(): body for body in Body.ALL_PLANETS if body in aliases}

    def body_id(name: str) -> str:
        if name in aliases:
            return aliases[name]
        if (identity := resolve_small_body_identity(name)) is not None:
            return identity.qualified_name
        return planets.get(name.casefold(), name)

    pairs = [(body_id(first), body_id(second)) for first, second in request.pairs]
    figure = engine.geodetic_midpoint_to_angle_lines(
        snapshot, pairs, obliquity=request.obliquity, angles=request.angles,
    )
    evaluations = [
        GeodeticLocusEvaluation(
            axis_index=axis_index, locus_index=locus_index, latitude_intervals_deg=locus.latitude_intervals_deg,
            points=[engine.geodetic_angle_point_at(locus, latitude) for latitude in request.latitudes],
        )
        for axis_index, axis in enumerate(figure.axes)
        for locus_index, locus in enumerate(axis.loci)
    ]
    return GeodeticMidpointLinesResponse(figure=figure, evaluations=evaluations)


def compute_geodetic_birth_time(engine: Moira, request: BirthTimeRequest) -> BirthTimeResponse:
    options = {
        "start_jd_ut1": request.start_jd_ut1, "end_jd_ut1": request.end_jd_ut1,
        "obliquity": request.obliquity, "range_margin_deg": request.range_margin_deg,
    }
    require_engine_reader(engine)
    if isinstance(request, AspectBirthTimeRequest):
        if any(abs(query.signed_aspect_deg) not in request.aspects for query in request.queries):
            raise ValueError("membership queries must select one of the requested signed aspect branches")
        loci = engine.geodetic_aspect_birth_time_loci(request.body, aspects=request.aspects, **options)
        membership = [
            engine.geodetic_aspect_birth_time_membership(loci, *query.site, query.angle,
                                                         signed_aspect_deg=query.signed_aspect_deg)
            for query in request.queries
        ]
    elif isinstance(request, MidpointBirthTimeRequest):
        loci = engine.geodetic_midpoint_birth_time_loci(request.pair, **options)
        membership = [
            engine.geodetic_midpoint_birth_time_membership(loci, *query.site, query.angle, endpoint=query.endpoint)
            for query in request.queries
        ]
    else:
        loci = engine.geodetic_birth_time_loci(request.body, **options)
        membership = [engine.geodetic_birth_time_membership(loci, *query.site, query.angle) for query in request.queries]
    return BirthTimeResponse(kind=request.kind, loci=loci, complete=loci.complete, membership=membership)


def _map_chart(engine: Moira, subject: PhysicalMapChart) -> ChartContext:
    chart = engine.chart(subject.dt, bodies=subject.bodies, include_nodes=False)
    return ChartContext(
        jd_ut=utc_to_ut1(chart.jd_ut), jd_tt=utc_to_tt(chart.jd_ut),
        latitude=subject.latitude, longitude=subject.longitude, planets=chart.planets,
    )


def _physical_layer(layer: RelationshipAstrocartographyLayer) -> PhysicalMapLayerResponse:
    chart = layer.chart
    return PhysicalMapLayerResponse(
        layer_id=layer.layer_id, jd_ut1=chart.jd_ut, jd_tt=chart.jd_tt,
        latitude=chart.latitude, longitude=chart.longitude,
        lines=[serialize_astrocartography_line(line) for line in layer.lines],
    )


def compute_synastry_map(engine: Moira, request: SynastryMapRequest) -> SynastryMapResponse:
    if request.layer_ids[0] == request.layer_ids[1]:
        raise ValueError("layer_ids must contain two distinct labels")
    for subject in (request.first, request.second):
        require_supported_chart_bodies(subject.bodies)
        body_ids = set()
        for body in subject.bodies or ():
            identity = None if body in Body.ALL_PLANETS else resolve_small_body_identity(body)
            body_id = body if identity is None else identity.qualified_name
            if body_id in body_ids:
                raise ValueError(f"body selections must identify distinct bodies within each layer: {body_id}")
            body_ids.add(body_id)
    require_engine_reader(engine)
    result = engine.synastry_astrocartography(
        _map_chart(engine, request.first), _map_chart(engine, request.second),
        layer_ids=request.layer_ids, lat_step=request.lat_step, refraction=request.refraction,
    )
    first, second = result.layers
    return SynastryMapResponse(
        layers=(_physical_layer(first), _physical_layer(second)), lat_step=result.lat_step, refraction=result.refraction,
    )


def compute_davison_map(engine: Moira, request: DavisonMapRequest) -> DavisonMapResponse:
    require_engine_reader(engine)
    source = compute_davison_chart(engine, DavisonChartRequest.model_validate(request.chart.model_dump()))
    result = engine.davison_astrocartography(source, bodies=request.bodies, lat_step=request.lat_step,
                                           refraction=request.refraction)
    return DavisonMapResponse(
        layer=_physical_layer(result.layer), source_jd_utc=result.source.info.jd_midpoint,
        construction_truth=result.source.info.computation_truth, lat_step=result.lat_step, refraction=result.refraction,
    )


def _composite_natal_source(
    chart: Chart, subject: CompositeMapNatal, selected_longitudes: dict[str, float],
) -> CompositeNatalSource:
    return CompositeNatalSource(
        jd_utc=chart.jd_ut, time_unknown=subject.time_unknown,
        observer_lat=subject.observer_lat, observer_lon=subject.observer_lon,
        observer_elev_m=subject.observer_elev_m if subject.observer_lat is not None else None,
        body_origins={
            name: "topocentric" if name in chart.planets and chart.planets[name].is_topocentric else "geocentric"
            for name in selected_longitudes
        },
    )


def compute_composite_map(engine: Moira, request: CompositeMapRequest) -> CompositeMapResponse:
    recipe = request.chart
    source_charts = None
    if request.supplied is not None:
        source = CompositeChart(
            request.supplied.planets, request.supplied.nodes, (), None, None, request.supplied.jd_mean,
        )
    else:
        require_engine_reader(engine)
        chart_request = CompositeChartRequest.model_validate(recipe.model_dump())
        source_charts = _pair_charts(engine, chart_request)
        if recipe.method == "midpoint":
            source = engine.composite_chart(*source_charts)
        else:
            source = compute_composite_chart(engine, chart_request, source_charts=source_charts)
    result = engine.composite_astrocartography(
        source, frame=CompositeAstrocartographyFrame(**request.frame.model_dump()), bodies=request.bodies,
        lat_step=request.lat_step, refraction=request.refraction,
    )
    longitudes = result.source.longitudes()
    selected_longitudes = {line.planet: longitudes[line.planet] for line in result.lines if line.line_type == "MC"}
    natal_sources = None if source_charts is None else (
        _composite_natal_source(source_charts[0], recipe.first, selected_longitudes),
        _composite_natal_source(source_charts[1], recipe.second, selected_longitudes),
    )
    return CompositeMapResponse(
        frame=result.frame, jd_mean=result.source.jd_mean, construction_truth=result.source.computation_truth,
        natal_sources=natal_sources, tropical_longitudes=selected_longitudes,
        lines=[serialize_astrocartography_line(line) for line in result.lines],
        lat_step=result.lat_step, refraction=result.refraction,
    )
