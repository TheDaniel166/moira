"""Typed locational geometry operations on the public engine facade."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from moira import Moira
from moira.angular_line_queries import FixedDirectionAngularLine, LocalSpaceAngularCrossings, NearestAngularLinePoint
from moira.astrocartography import PrimeVerticalLocus, ZenithNadirPoint
from moira.local_space import LocalSpaceDestinationAlignment

from ..dependencies import get_engine
from ..models.locational_geometry import (
    AspectLinesRequest,
    AspectLinesResponse,
    BirthMomentParanRequest,
    BirthMomentParanResponse,
    BirthTimeRequest,
    BirthTimeResponse,
    CompositeMapRequest,
    CompositeMapResponse,
    DavisonMapRequest,
    DavisonMapResponse,
    DirectionsRequest,
    GeodeticAspectLinesRequest,
    GeodeticAspectLinesResponse,
    GeodeticMidpointLinesRequest,
    GeodeticMidpointLinesResponse,
    LocalSpaceAlignmentRequest,
    LocalSpaceCrossingsRequest,
    MidpointLinesRequest,
    MidpointLinesResponse,
    NearestAngularLineRequest,
    PrimeVerticalRequest,
    RelocatedAngleArrivalsRequest,
    RelocatedAngleArrivalsResponse,
    SynastryMapRequest,
    SynastryMapResponse,
)
from ..services._shared import require_engine_reader
from ..services.locational_geometry import (
    compute_aspect_lines,
    compute_composite_map,
    compute_davison_map,
    compute_geodetic_aspect_lines,
    compute_geodetic_birth_time,
    compute_geodetic_midpoint_lines,
    compute_midpoint_lines,
    compute_synastry_map,
)

router = APIRouter(prefix="/v1")


def _directions(request: DirectionsRequest) -> dict[str, tuple[float, float]]:
    return {
        name: (direction.right_ascension_deg, direction.declination_deg)
        for name, direction in request.directions.items()
    }


@router.post("/astrocartography/parans/birth-moment", tags=["astrocartography"])
def birth_moment_parans(
    request: BirthMomentParanRequest, engine: Moira = Depends(get_engine),
) -> BirthMomentParanResponse:
    """Find exact contacts at one epoch using fixed or finite-distance lunar geometry."""
    directions = _directions(request)
    options = {
        "jd_ut1": request.jd_ut1, "gast_deg": request.gast_deg,
        "horizon_altitude_deg": request.horizon_altitude_deg,
    }
    if request.lunar_model == "finite_distance":
        require_engine_reader(engine)
        result = engine.finite_distance_moon_paran_contacts(directions, **options)
    else:
        result = engine.fixed_direction_paran_contacts(directions, **options)
    return BirthMomentParanResponse(result=result, coverage_complete=result.coverage_complete)


@router.post("/astrocartography/zenith-nadir", tags=["astrocartography"])
def zenith_nadir(request: DirectionsRequest) -> tuple[ZenithNadirPoint, ...]:
    """Map surface-normal zenith and nadir points from supplied equatorial directions."""
    return Moira.zenith_nadir_points(_directions(request), request.gast_deg)


@router.post("/astrocartography/prime-vertical", tags=["astrocartography"])
def prime_vertical(request: PrimeVerticalRequest) -> tuple[PrimeVerticalLocus, ...]:
    """Map vertex and antivertex branches with explicit polar endpoints."""
    return Moira.prime_vertical_loci(_directions(request), request.gast_deg, sample_step_deg=request.sample_step_deg)


@router.post("/astrocartography/nearest-point", tags=["astrocartography"])
def nearest_point(request: NearestAngularLineRequest) -> NearestAngularLinePoint:
    """Find the closest point or limiting boundary of an analytic angular line."""
    line = FixedDirectionAngularLine(**request.line.model_dump())
    return Moira.nearest_angular_line_point(line, request.site, sphere_radius_km=request.sphere_radius_km)


@router.post("/local-space/destination-alignment", tags=["local-space"])
def destination_alignment(request: LocalSpaceAlignmentRequest) -> LocalSpaceDestinationAlignment:
    """Compare a destination with a Local Space azimuth on the sphere."""
    return Moira.local_space_destination_alignment(**request.model_dump())


@router.post("/local-space/angular-crossings", tags=["local-space"])
def angular_crossings(request: LocalSpaceCrossingsRequest) -> LocalSpaceAngularCrossings:
    """Intersect a Local Space path with an exact fixed-direction angular line."""
    line = FixedDirectionAngularLine(**request.line.model_dump())
    return Moira.local_space_angular_crossings(line, **request.model_dump(exclude={"line"}))


@router.post("/astrocartography/relocated-angle-arrivals", tags=["astrocartography"])
def relocated_arrivals(
    request: RelocatedAngleArrivalsRequest, engine: Moira = Depends(get_engine),
) -> RelocatedAngleArrivalsResponse:
    """Find transits to frozen relocated angles with continuous coverage evidence."""
    require_engine_reader(engine)
    result = engine.relocated_angle_arrivals(**request.model_dump())
    return RelocatedAngleArrivalsResponse(result=result, complete=result.complete)


@router.post("/astrocartography/aspect-lines", tags=["astrocartography"])
def aspect_lines(request: AspectLinesRequest, engine: Moira = Depends(get_engine)) -> AspectLinesResponse:
    """Construct zodiacal or Placidian aspect lines and evaluate requested latitudes."""
    return compute_aspect_lines(engine, request)


@router.post("/astrocartography/midpoint-lines", tags=["astrocartography"])
def midpoint_lines(request: MidpointLinesRequest, engine: Moira = Depends(get_engine)) -> MidpointLinesResponse:
    """Construct both zodiacal midpoint rays, with optional point and curve queries."""
    return compute_midpoint_lines(engine, request)


@router.post("/geodetic/aspect-lines", tags=["geodetic"])
def geodetic_aspect_lines(
    request: GeodeticAspectLinesRequest, engine: Moira = Depends(get_engine),
) -> GeodeticAspectLinesResponse:
    """Construct signed aspect loci on the fixed-epoch Geodetic grid."""
    return compute_geodetic_aspect_lines(engine, request)


@router.post("/geodetic/midpoint-lines", tags=["geodetic"])
def geodetic_midpoint_lines(
    request: GeodeticMidpointLinesRequest, engine: Moira = Depends(get_engine),
) -> GeodeticMidpointLinesResponse:
    """Construct midpoint axes on the fixed-epoch Geodetic grid."""
    return compute_geodetic_midpoint_lines(engine, request)


@router.post("/geodetic/birth-time-loci", tags=["geodetic"])
def geodetic_birth_time(
    request: BirthTimeRequest, engine: Moira = Depends(get_engine),
) -> BirthTimeResponse:
    """Enclose body, aspect, or midpoint loci and evaluate optional site membership."""
    return compute_geodetic_birth_time(engine, request)


@router.post("/astrocartography/relationships/synastry", tags=["astrocartography"])
def synastry_map(request: SynastryMapRequest, engine: Moira = Depends(get_engine)) -> SynastryMapResponse:
    """Return two named physical natal layers, each in its own frame."""
    return compute_synastry_map(engine, request)


@router.post("/astrocartography/relationships/davison", tags=["astrocartography"])
def davison_map(request: DavisonMapRequest, engine: Moira = Depends(get_engine)) -> DavisonMapResponse:
    """Map the resolved chart for the selected Davison construction."""
    return compute_davison_map(engine, request)


@router.post("/astrocartography/relationships/composite", tags=["astrocartography"])
def composite_map(request: CompositeMapRequest, engine: Moira = Depends(get_engine)) -> CompositeMapResponse:
    """Map symbolic tropical composite rays in the supplied Greenwich orientation."""
    return compute_composite_map(engine, request)
