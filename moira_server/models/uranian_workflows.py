"""Bounded transport inputs for Hamburg School charts, pictures, and timing."""

from __future__ import annotations

from fractions import Fraction
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictBool

from moira.declination_aspects import DeclinationAspectKind
from moira.uranian_declination import UranianDeclinationFactor
from moira.uranian_declination_pictures import UranianDeclinationEquationResult, UranianDeclinationValue
from moira.uranian_houses import UranianHouseFrame
from moira.uranian_pictures import UranianFactor, UranianSensitivePoint
from moira.uranian_rectification import UranianRectificationCandidate
from moira.uranian_timing import UranianActivationWindow


MAX_FACTORS = 24
MAX_PAIRS = MAX_FACTORS * (MAX_FACTORS + 1) // 2
MAX_CROSS_HOUSE_COMPARISONS = 50_000
MAX_LUNATION_ORDINAL = 200

Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]
JulianDate = Annotated[Number, Field(ge=-10_000_000, le=10_000_000)]
Latitude = Annotated[Number, Field(ge=-90, le=90)]
Longitude = Annotated[Number, Field(ge=-180, le=180)]
Location = tuple[Latitude, Longitude]
Name = Annotated[str, Field(min_length=1, max_length=96)]
FactorNames = Annotated[tuple[Name, ...], Field(max_length=MAX_FACTORS)]
Layer = Literal["natal", "progressed", "directed", "transiting"]
DeclinationLayer = Literal["natal", "progressed", "directed", "transiting", "reference"]
MeridianMethod = Literal["equatorial", "equal_ecliptic"]
HouseNumber = Annotated[int, Field(strict=True, ge=1, le=12)]
DisplayYear = Annotated[int, Field(strict=True, ge=-13000, le=17000)]
MinimumTerms = Annotated[int, Field(strict=True, ge=2, le=MAX_PAIRS)]
Evaluations = Annotated[int, Field(strict=True, ge=1, le=20_000)]
NamePairs = Annotated[tuple[tuple[Name, Name], ...], Field(max_length=MAX_PAIRS)]


def _exact_number(value: object) -> float | Fraction:
    if type(value) is int:
        try:
            rounded = float(value)
        except OverflowError as exc:
            raise ValueError("the exact angle must be finite") from exc
        return rounded if rounded == value else Fraction(value)
    if type(value) is float or isinstance(value, Fraction):
        return value
    if isinstance(value, str) and ("/" in value or value.strip().lstrip("+-").isdecimal()):
        try:
            return Fraction(value)
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError("use a JSON number or an exact integer or fraction string") from exc
    raise ValueError("use a JSON number or an exact integer or fraction string")


Exact = Annotated[Number | Fraction, BeforeValidator(_exact_number)]


class _Request(BaseModel):
    """Reject fields outside the Hamburg workflow's input contract."""

    model_config = ConfigDict(extra="forbid")


class UranianFactorInput(_Request):
    """A named ecliptic longitude in one chart layer."""

    name: Name
    longitude_deg: Exact
    layer: Layer = "natal"


Factors = Annotated[tuple[UranianFactorInput, ...], Field(max_length=MAX_FACTORS)]
FactorPairs = Annotated[tuple[tuple[UranianFactorInput, UranianFactorInput], ...], Field(max_length=MAX_PAIRS)]


class UranianSensitivePointRequest(_Request):
    """The two added operands and the subtracted operand of a sensitive point."""

    first: UranianFactorInput
    second: UranianFactorInput
    subtract: UranianFactorInput


class UranianSensitivePointResponse(BaseModel):
    """The reusable sensitive-point operands and their full-circle longitude."""

    point: UranianSensitivePoint
    longitude_deg: float


class UranianPictureProfileRequest(_Request):
    """A fixed axis, factor set, and optional sensitive points."""

    axis: Exact | UranianFactorInput
    factors: Factors
    dial_deg: Number = 90.0
    orb_deg: Exact = 1.5
    sensitive_points: Annotated[tuple[UranianSensitivePointRequest, ...], Field(max_length=MAX_FACTORS)] = ()


class UranianSumDifferencePointInput(_Request):
    """One sum or ordered difference used as an axis."""

    first: UranianFactorInput
    second: UranianFactorInput
    kind: Literal["sum", "difference"]
    reference_deg: Exact = 0.0


class UranianSumDifferenceProfileRequest(_Request):
    """A dial axis and factor set under the Aries or Earth reference."""

    axis: Exact | UranianFactorInput | UranianSumDifferencePointInput
    factors: Factors
    dial_deg: Number = 22.5
    orb_deg: Exact = 1.0
    reference: Literal["aries", "witte_earth"] = "aries"
    node_name: Name = "Mean Node"


class UranianDiscoverAxesRequest(_Request):
    """Factors and optional explicit pairs for axis discovery."""

    factors: Factors
    pairs: FactorPairs | None = None
    dial_deg: Number = 90.0
    orb_deg: Exact = 1.5
    min_terms: MinimumTerms = 2


class UranianHouseProfileRequest(_Request):
    """Original tropical longitudes, obliquity, node, and Meridian policy."""

    longitudes: Annotated[dict[Name, Exact], Field(min_length=5, max_length=MAX_FACTORS)]
    obliquity_deg: Number
    node_name: Name = "Mean Node"
    meridian_method: MeridianMethod = "equatorial"


class UranianHouseProfileResponse(BaseModel):
    """The public six-wheel profile with its source references."""

    model_config = ConfigDict(from_attributes=True)

    frames: tuple[UranianHouseFrame, ...]
    meridian_method: MeridianMethod
    sources: tuple[str, str]


class UranianHousePlacementsRequest(UranianHouseProfileRequest):
    """Select the same numbered house across all six wheels."""

    house: HouseNumber


class UranianHouseReflectionsRequest(UranianHouseProfileRequest):
    """Select one wheel, or all six when the frame is omitted."""

    frame: Name | None = None


class UranianPlanetHouseFrameRequest(UranianHouseProfileRequest):
    """Select the factor that anchors the requested wheel."""

    planet: Name


class UranianHousePictureProfileRequest(UranianHousePlacementsRequest):
    """Compare the occupants of a numbered house with a fixed axis."""

    axis_deg: Exact
    dial_deg: Number = 22.5
    orb_deg: Exact = 1.0


class UranianDiscoverHousePicturesRequest(UranianHousePlacementsRequest):
    """Find common axes within one numbered house, optionally restricting the pairs."""

    pairs: NamePairs | None = None
    dial_deg: Number = 22.5
    orb_deg: Exact = 1.0
    min_terms: MinimumTerms = 2


class UranianCrossHouseAxesRequest(UranianHousePlacementsRequest):
    """Search chart-wide pairs around axes seeded in a numbered house."""

    seed_pairs: NamePairs | None = None
    pairs: NamePairs | None = None
    dial_deg: Number = 22.5
    orb_deg: Exact = 1.0


class UranianSiteRequest(_Request):
    """Geographic latitude and east-positive longitude in degrees."""

    latitude_deg: Latitude
    longitude_deg: Longitude


class UranianNatalSiteRequest(UranianSiteRequest):
    """Natal UT1 Julian day and geographic coordinates."""

    natal_jd_ut1: JulianDate


class UranianDatedChartRequest(UranianNatalSiteRequest):
    """Natal and target UT1 epochs with an optional factor selection."""

    target_jd_ut1: JulianDate
    factors: FactorNames | None = None


class UranianDailyLunarChartRequest(UranianSiteRequest):
    """One UT1 epoch and site for the daily lunar wheels."""

    jd_ut1: JulianDate
    factors: FactorNames | None = None


class UranianEarthYearChartRequest(_Request):
    """The Gregorian year after the opening Capricorn ingress and the local site longitude."""

    year: DisplayYear
    longitude_deg: Longitude = 0.0
    factors: FactorNames | None = None


class UranianEarthYearChartResponse(BaseModel):
    """The ingress interval, local Meridian and IC, factors, and fixed Earth wheel."""

    model_config = ConfigDict(from_attributes=True)

    year: int
    start_jd_ut1: float
    end_jd_ut1: float
    ingress_sun_longitude_deg: float
    greenwich_sidereal_deg: float
    obliquity_deg: float
    longitude_deg: float
    local_armc_deg: float
    local_mc_deg: float
    local_ic_deg: float
    factors: tuple[UranianFactor, ...]
    earth_wheel: UranianHouseFrame
    sources: tuple[str, str]


class UranianEarthYearReturnsRequest(_Request):
    """The Earth Year chart input with optional return-chart factors."""

    chart: UranianEarthYearChartRequest
    factors: FactorNames | None = None


class UranianEarthYearActivationRequest(UranianEarthYearReturnsRequest):
    """Activate the Earth Year chart at a UT1 epoch using the ephemeris."""

    target_jd_ut1: JulianDate


class UranianEarthYearGeometryActivationRequest(_Request):
    """Activate the Earth Year chart using supplied event solar geometry."""

    chart: UranianEarthYearChartRequest
    target_jd_ut1: JulianDate
    transit_sun_deg: Exact
    transiting: Factors = ()


class UranianProgressiveYearRequest(UranianNatalSiteRequest):
    """Natal data and the year and optional ephemeris reference for Witte's progressive chart."""

    year: DisplayYear
    target_jd_ut1: JulianDate | None = None
    factors: FactorNames | None = None
    birth_table_noon_jd_ut1: JulianDate | None = None


class UranianForecastRequest(UranianDatedChartRequest):
    """Four-layer timing inputs and optional fixed-axis picture settings."""

    event_location: Location | None = None
    axis: Exact | UranianFactorInput | None = None
    dial_deg: Number = 22.5
    orb_deg: Exact = 1.0
    sensitive_points: Annotated[tuple[UranianSensitivePointRequest, ...], Field(max_length=MAX_FACTORS)] = ()


class UranianPersonalDailyRequest(UranianDatedChartRequest):
    """Personal daily chart inputs and an optional sidereal-table reference year."""

    sidereal_ephemeris_year: DisplayYear | None = None


class UranianSynodicLunationRequest(_Request):
    """Natal epoch and zero-based synodic cycle ordinal."""

    natal_jd_ut1: JulianDate
    ordinal: Annotated[int, Field(strict=True, ge=0, le=MAX_LUNATION_ORDINAL)] = 0


class UranianLunationProfectionRequest(UranianDatedChartRequest):
    """Map a target within a bounded lifespan to its synodic cycle."""

class UranianDifferentiationRequest(UranianDatedChartRequest):
    """Dated differentiation inputs and the selected progressed Meridian method."""

    meridian_method: Literal["solar_shortcut", "sidereal"] = "solar_shortcut"
    progressed_jd_ut1: JulianDate | None = None


class UranianGeometryDifferentiationRequest(_Request):
    """Natal factors and supplied progressed Sun, IC, and optional Moon."""

    natal: Factors
    progressed_sun_deg: Exact
    progressed_ic_deg: Exact
    progressed_moon_deg: Exact | None = None


class UranianBirthChartInput(UranianSiteRequest):
    """One named birth and its UT1 epoch and site."""

    subject: Name
    jd_ut1: JulianDate


class UranianComparisonRadixInput(_Request):
    """One named radix supplied as factor longitudes."""

    subject: Name
    factors: Factors


class _ComparisonPolicy(_Request):
    """The contact angles and inclusive orb for the two rotated radices."""

    aspect_degrees: Annotated[tuple[Number, ...], Field(max_length=MAX_FACTORS)] = (0, 60, 90, 120, 180)
    orb_deg: Exact = 1.0


class UranianComparisonRequest(_ComparisonPolicy):
    """Two dated births with optional event geometry."""

    first: UranianBirthChartInput
    second: UranianBirthChartInput
    factors: FactorNames | None = None
    event_jd_ut1: JulianDate | None = None
    event_location: Location | None = None
    transit_factors: FactorNames | None = None


class UranianGeometryComparisonRequest(_ComparisonPolicy):
    """Two supplied radices with optional supplied event factors."""

    first: UranianComparisonRadixInput
    second: UranianComparisonRadixInput
    transits: Factors = ()


class UranianDeclinationFactorInput(_Request):
    """One natal ecliptic direction with optional independently supplied declination."""

    name: Name
    longitude_deg: Number
    latitude_deg: Latitude
    natal_declination_deg: Exact | None = None


class UranianSolarArcDeclinationRequest(_Request):
    """Dated solar directions with optional angular context and contact orb."""

    natal_jd_ut1: JulianDate
    target_jd_ut1: JulianDate
    factors: FactorNames | None = None
    natal_location: Location | None = None
    orb_deg: Exact = 1.0


class UranianGeometryDeclinationRequest(_Request):
    """Apply a supplied solar arc and obliquity to natal directions."""

    factors: Annotated[tuple[UranianDeclinationFactorInput, ...], Field(max_length=MAX_FACTORS)]
    solar_arc_deg: Exact
    obliquity_deg: Number
    orb_deg: Exact = 1.0


class UranianSolveDeclinationArcsRequest(_Request):
    """Find the forward arcs that reach the requested signed declination."""

    factor: UranianDeclinationFactorInput
    target_declination_deg: Exact
    obliquity_deg: Number


class UranianDeclinationOperandInput(_Request):
    """A named witness in a chart or reference layer."""

    name: Name
    layer: DeclinationLayer = "natal"


class UranianDeclinationValueInput(_Request):
    """Supply the signed declination of one expression operand."""

    operand: UranianDeclinationOperandInput
    declination_deg: Exact


class UranianDeclinationExpressionInput(_Request):
    """Signed addition, subtraction, or a two-factor midpoint."""

    add: Annotated[tuple[UranianDeclinationOperandInput, ...], Field(max_length=MAX_FACTORS)]
    subtract: Annotated[tuple[UranianDeclinationOperandInput, ...], Field(max_length=MAX_FACTORS)] = ()
    midpoint: StrictBool = False


class UranianDeclinationEquationInput(_Request):
    """Compare two signed declination expressions."""

    label: Name
    left: UranianDeclinationExpressionInput
    right: UranianDeclinationExpressionInput


class UranianDeclinationPictureRequest(_Request):
    """Evaluate signed equations using explicit witnesses or a solar-arc input."""

    values: (
        Annotated[tuple[UranianDeclinationValueInput, ...], Field(max_length=MAX_FACTORS * 2)]
        | UranianGeometryDeclinationRequest
        | UranianSolarArcDeclinationRequest
    )
    equations: Annotated[tuple[UranianDeclinationEquationInput, ...], Field(max_length=MAX_FACTORS)]
    latitude_deg: Exact | None = None
    orb_deg: Exact = 1.0


class UranianDirectedDeclinationResponse(BaseModel):
    """Display coordinates and the exact signed declinations used for contacts."""

    model_config = ConfigDict(from_attributes=True)

    natal: UranianDeclinationFactor
    natal_declination_deg: float
    directed_longitude_deg: float
    directed_declination_deg: float
    exact_natal_declination_deg: float | Fraction
    exact_directed_declination_deg: float | Fraction


class UranianDeclinationContactResponse(BaseModel):
    """One directed-to-natal parallel or contra-parallel."""

    model_config = ConfigDict(from_attributes=True)

    directed: UranianDirectedDeclinationResponse
    radix: UranianDirectedDeclinationResponse
    kind: DeclinationAspectKind
    signed_offset_deg: float


class UranianSolarArcDeclinationResponse(BaseModel):
    """Solar-directed positions, signed contacts, and calculation context."""

    model_config = ConfigDict(from_attributes=True)

    solar_arc_deg: float
    obliquity_deg: float
    orb_deg: float
    positions: tuple[UranianDirectedDeclinationResponse, ...]
    contacts: tuple[UranianDeclinationContactResponse, ...]
    natal_jd_ut1: float | None
    target_jd_ut1: float | None
    progressed_jd_ut1: float | None
    natal_sun_deg: float | None
    progressed_sun_deg: float | None
    sources: tuple[str, str]
    natal_location: tuple[float, float] | None


class UranianDeclinationPictureResponse(BaseModel):
    """Signed equations, resolved operands, and any solar-arc source profile."""

    model_config = ConfigDict(from_attributes=True)

    values: tuple[UranianDeclinationValue, ...]
    latitude_deg: float | None
    orb_deg: float
    equations: tuple[UranianDeclinationEquationResult, ...]
    solar_arc_profile: UranianSolarArcDeclinationResponse | None
    source: str


class UranianLongitudeOperandInput(_Request):
    """A named operand in one longitude chart layer."""

    name: Name
    layer: Layer = "natal"


class UranianLongitudeExpressionInput(_Request):
    """An ordered sum, difference, or two-factor midpoint."""

    add: Annotated[tuple[UranianLongitudeOperandInput, ...], Field(max_length=MAX_FACTORS)]
    subtract: Annotated[tuple[UranianLongitudeOperandInput, ...], Field(max_length=MAX_FACTORS)] = ()
    midpoint: StrictBool = False


class UranianLongitudeEquationInput(_Request):
    """Compare two expressions on the selected longitude dial."""

    label: Name
    left: UranianLongitudeExpressionInput
    right: UranianLongitudeExpressionInput | None = None
    angle_deg: Exact = 0.0
    dial_deg: Number = 360.0
    orb_deg: Exact = 1.0


class UranianEvaluateEquationRequest(_Request):
    """Evaluate an equation at a supplied factor snapshot."""

    equation: UranianLongitudeEquationInput
    factors: Factors


class UranianTimingSearchRequest(UranianNatalSiteRequest):
    """A bounded UT1 search window with natal and optional event location."""

    start_jd_ut1: JulianDate
    end_jd_ut1: JulianDate
    event_location: Location | None = None
    max_evaluations: Evaluations = 20_000


class UranianEquationSearchRequest(UranianTimingSearchRequest):
    """A mixed-layer equation and progressed-clock convention."""

    equation: UranianLongitudeEquationInput
    progression_clock: Literal["witte_birthday", "kroncke_index"] = "witte_birthday"


class UranianLongitudeEvidenceInput(_Request):
    """The longitude evidence of an existing planetary-picture term."""

    longitude_deg: Number
    matched_longitude_deg: Number
    dial_longitude_deg: Number
    full_circle_offset_deg: Number
    dial_offset_deg: Number


class UranianAxisTermInput(_Request):
    """A direct or midpoint term supplied from a picture result."""

    factors: Annotated[tuple[UranianFactorInput, ...], Field(min_length=1, max_length=2)]
    geometry: UranianLongitudeEvidenceInput


class UranianActivationSearchRequest(UranianTimingSearchRequest):
    """Search one moving factor or midpoint against a fixed target."""

    target: Exact | UranianSensitivePointRequest | UranianAxisTermInput
    movers: Annotated[tuple[Name, ...], Field(min_length=1, max_length=2)]
    layer: Literal["progressed", "directed", "transiting"] = "transiting"
    dial_deg: Number = 22.5
    orb_deg: Exact = 1.0


class UranianRectificationEquationInput(_Request):
    """One dated event equation with layer-qualified operands."""

    label: Name
    event_jd_ut1: JulianDate
    left: Annotated[tuple[UranianLongitudeOperandInput, ...], Field(max_length=MAX_FACTORS)]
    right: Annotated[tuple[UranianLongitudeOperandInput, ...], Field(max_length=MAX_FACTORS)] = ()
    angle_deg: Exact = 0.0
    dial_deg: Number = 360.0
    orb_deg: Exact = 1.0
    event_location: Location | None = None


class UranianRectificationRequest(UranianSiteRequest):
    """A bounded birth interval and selected event equations."""

    birth_start_jd_ut1: JulianDate
    birth_end_jd_ut1: JulianDate
    equations: Annotated[tuple[UranianRectificationEquationInput, ...], Field(min_length=1, max_length=16)]
    step_minutes: Annotated[Number, Field(gt=0)] = 5.0
    max_evaluations: Annotated[int, Field(strict=True, ge=1, le=5000)] = 5000


class UranianSolarWitnessInput(_Request):
    """The progressed Sun positions and event arcs for one solar witness."""

    label: Name
    progressed_suns_deg: Annotated[tuple[Exact, ...], Field(max_length=MAX_FACTORS)]
    solar_arcs_deg: Annotated[tuple[Exact, ...], Field(max_length=MAX_FACTORS)]


class UranianRectificationSolarEstimateRequest(_Request):
    """A set of selected solar witnesses."""

    witnesses: Annotated[tuple[UranianSolarWitnessInput, ...], Field(max_length=MAX_FACTORS)]


class UranianRectificationContactResponse(BaseModel):
    """One equation's exact contacts, orb windows, and scan completion."""

    equation: UranianRectificationEquationInput
    exact_jd_ut1: tuple[float, ...]
    windows: tuple[UranianActivationWindow, ...]
    evaluations: int
    complete: bool
    reasons: tuple[str, ...]


class UranianRectificationResponse(BaseModel):
    """Birth candidates, equation evidence, and overall scan completion."""

    birth_start_jd_ut1: float
    birth_end_jd_ut1: float
    latitude_deg: float
    longitude_deg: float
    step_minutes: float
    contacts: tuple[UranianRectificationContactResponse, ...]
    candidates: tuple[UranianRectificationCandidate, ...]
    sources: tuple[str, str]
    complete: bool


class UranianRectificationSolarEstimateResponse(BaseModel):
    """Per-witness natal Sun estimates and their combined mean."""

    witnesses: tuple[UranianSolarWitnessInput, ...]
    natal_sun_estimates_deg: tuple[float, ...]
    mean_natal_sun_deg: float
