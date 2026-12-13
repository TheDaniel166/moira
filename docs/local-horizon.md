# Local observations in Moira

[Source dossier and historical controls](observer-horizon-sources.md)

Use these opt-in calls to ask when a direction or a circular disc clears
a local boundary. Existing rise/set, chart, eclipse and calendar calls
retain their numerical conventions. All distances and observer heights
have explicit units. No weather, geoid or terrain data are downloaded.

## A solar center crossing a two-degree ridge

```python
from moira import LocalCrossingRequest, LocalHorizon, Moira, ObserverSite
from moira.julian import utc_datetime_from_ut1

engine = Moira(kernel_path="de441.bsp")  # Supply the installed SPK path.
start = 2461119.5000006654  # 20 March 2026 at midnight UTC, expressed in UT1
site = ObserverSite(40, 0, ellipsoidal_height_m=0, orthometric_height_m=0)
request = LocalCrossingRequest(
    "Sun", site, LocalHorizon("constant", 2), start, start + 1,
)
result = engine.find_local_crossings(request)
for contact in result.contacts:
    print(contact.kind, utc_datetime_from_ut1(contact.point.jd_ut1))
for span in result.unresolved:
    print(span.reason, span.start_jd_ut1, span.end_jd_ut1)
instant = engine.local_clearance_at(request, start + 0.25)
```

The same functions are available in `moira.sky.events`. For a kernel-bound
search without the façade pass an explicit `reader=` or use the active
reader context. The first entries for this test site are shown below.
The water experiment changes the boundary alone. It holds station geometry
fixed and specifies a separate eye-to-water height of 100 m.

| Center criterion at 40° N, 0° E | Entry UTC | Moira minus interpolated JPL time |
|---|---|---|
| Airless sphere over water, radius 6,371,000 m | 06:06:19.375 | +0.022 s |
| Airless level | 06:07:59.837 | +0.022 s |
| Apparent 2° ridge | 06:16:50.704 | +0.021 s |
| Geometric 2° ridge | 06:18:25.850 | +0.021 s |

These checks use independent reductions of the same DE441 ephemeris.
The [minute brackets and optical control](../tests/fixtures/observer_horizon/sources.json)
give a 2 s acceptance tolerance. For the optical row, use
`LocalHorizon("constant", 2, angle_type="apparent")` with
`atmosphere=Atmosphere(1005, 7, 0.8, "Note 63 control", reference=True)`.
That row uses an independently integrated ray to obtain the geometric
comparison target. The times quantify numerical agreement. Survey error,
atmospheric variability and visibility contrast require separate evidence.

## Observer, products and boundaries

* Supply geodetic latitude and east-positive longitude in degrees. Longitude
  wraps to [−180°, 180°). The vertical is the WGS 84 ellipsoid normal.
  `observer_from_geodetic` requires an explicit compatible frame and latitude
  kind. Coordinate epoch is retained as metadata. No velocities, vertical
  deflections or datum transformations are inferred.
* The given ellipsoidal height `h` and orthometric height `H` refer to the same
  mark. Supply either independently or use `geoid_undulation_m=N` with a
  named `geoid_source` for `h = H + N`. An explicit triple must agree to
  0.000001 m. The upward instrument offset is applied once. Unknown, zero
  and negative heights have distinct meanings. The input screen admits eye
  heights from −12,000 to 100,000 m. This is a dimensional guard only. Use `site.chart_arguments()` for the existing scalar
  and batch chart keywords.
* Sun, Moon and planets use the dated topocentric sky reducer with `h`,
  aberration, deflection and nutation enabled and bending disabled. Distance
  is in kilometres. Keep the dated polar-motion and apparent sidereal
  rotations. Stars use the existing event products and local sidereal
  projection. The astrometric default needs no kernel. The apparent stellar
  product uses Earth's center and the planetary kernel. Neither stellar
  product adds station-height parallax. The request explicitly selects
  `star_product="apparent"` for the latter.
* `LocalHorizon()` is level. A constant signed angle excludes the poles.
  `LocalHorizon("sea", eye_above_water_m=100, sphere_radius_m=6371000)`
  selects airless spherical tangency. With `q = eye / radius`, dip is
  `atan(sqrt(q(2+q)))` and the signed boundary is negative. There is no
  automatic sea dip or fixed almanac threshold.
* Register a tuple of `GeometricHorizonSample(azimuth_deg, altitude_deg)`
  with `RegisteredSkyline(site, resolution_deg, uncertainty_deg, profile_id,
  source_id, source_receipt_sha256, samples)`. Use
  `LocalHorizon("profile", skyline=survey)`. For an existing apparent
  `PhysicalHorizonProfile`, use `register_apparent_skyline(profile, site,
  resolution_deg=..., uncertainty_deg=...)` and declare an apparent horizon.
  The source digest identifies the survey supplied by the caller. The caller
  owns survey authentication. The site and sightline origin
  must match. Bearings are true north clockwise with unique normalized
  azimuths, circular linear interpolation, gaps ≤10°, altitudes in [−5°, 90°)
  and at most 4,096 samples. Incomplete surveys are rejected.
* `Atmosphere` takes station hPa, °C, fractional humidity, a source and
  either an aware measurement timestamp or an explicit reference flag.
  The fixed Sinclair model uses `H` at the eye, 0 < pressure ≤ 1,100 hPa,
  −60 to 50 °C, 0–1 humidity and −500 to 9,000 m. Water vapor pressure must
  be below station pressure. Sea-level pressure is never converted.
  There is no terrestrial refraction, visibility threshold or extinction
  term in the crossing. Negative apparent boundaries and unsupported
  model environments return unresolved spans. A geometric comparison can
  be requested separately.

## Event and day ownership

A request owns the half-open UT1 interval `[start, end)`. A positive
clearance at the start is an initial condition. A touch does not change
sides. The search keeps every witnessed entry, exit and touch, together
with the intervals of positive clearance. End state is evaluated at the
right endpoint for comparison with the next window. A zero there belongs
to that next window. Use the full contact list for repeated crossings.

* `local_rise_set` selects one rise or set per direction only when unique.
  Ambiguous, partial, missing and unresolved cases have distinct statuses.
* `observed_local_space` keeps the airless zero-altitude flag separate from
  the observer's selected boundary.
* `local_contact_report` attaches clearance at the epochs already supplied
  by local eclipse or nominal lunar occultation results. The solar bundle
  carries greatest eclipse. The lunar bundle also carries its available
  phase contacts. A nominal occultation stores no station, so supply its
  original site. No ingress or egress time is adjusted.
* `local_observing_window` gives line-of-sight intervals inside the requested
  interval with the original heliacal or phasis result. For Yallop crescents
  it intersects that interval with the sunset and moonset bounds. The
  original best time, score and classification remain intact. Clearance
  alone cannot establish visibility to the eye.
* `observed_parans` matches every entry and exit for each body with the
  other body's crossings and the conventional upper and lower meridians in
  the same UT1 day. All times are owned by that day. Touches are excluded.
  An unresolved search prevents a definitive match list.
* `observed_solar_day` requires an explicit two-day solar request starting
  at the caller's chosen day boundary. Each consecutive 24-hour UT1 bin
  must contain one entry. The first entry must be followed by exactly one
  exit before the second entry. A repeated entry is ambiguous. A missing
  contact or an unresolved span yields no alternative hours. An accepted
  day owns `[entry, next entry)`. It retains Moira's local mean solar
  weekday and Chaldean hour sequence, dividing daylight and night separately
  into twelve. The result can accompany a conventional Daily Panchanga.
  Neither it nor terrain rewrites Panchanga, Sayanadi or Pancha Pakshi.
  These fixed 24-hour bins are an explicit observing convention. They do
  not derive civil time-zone transitions.

## Geometry, uncertainty and search limits

Angles are in degrees. Geometric center clearance is altitude less boundary
altitude at the center bearing. A positive value means clear. At zenith
or nadir the center azimuth is null and the reported vertical margin uses
the limiting profile extremum. For a directional center search the scalar
solver uses the equivalent cone signal
`sin(alt) − cos(alt) tan(boundary)` scaled by 180/π. Its sign survives
the azimuth singularity. The reported angular residual is always in the
geometric comparison space.

For the Sun and Moon, `criterion="any_disc"` adds and `"full_disc"`
subtracts `asin(physical_radius / topocentric_distance)` from the signed
shortest angular distance to the whole boundary. On a level or constant
boundary that distance is the signed vertical clearance. The radius uses
Moira's existing constants in km. These are circular discs. Lunar relief,
the lit portion of a crescent, differential extinction and cloud cover
remain separate. A disc may clear at a bearing different from its center.
The returned `limiting_ray` gives both geometric bearings and altitudes.

For a survey the distance solver bounds every segment and its endpoints.
In radians the unit-vector curve for linear azimuth and altitude has second
derivative norm at most `(|Δaz| + |Δalt|)²` in the unit segment parameter.
Subtract one eighth of this bound from the minimum chord distance to get
a lower bound. Actual rays give upper bounds. Bisect promising segments
until the angular gap is at most 2 × 10⁻⁸ degree or 4,096 splits are
exhausted. The latter gives an unresolved result.

For apparent surveys first interpolate in apparent altitude. Invert each
candidate by tracing the supported outgoing ray. For one quadrature term
`w cos(a) / sqrt(x + sin²(a))`, positive weights give a monotone map
from apparent to geometric altitude. Its derivative and curvature bounds
are computed in [the optical adapter](../moira/_local_optics.py).
The distance bound also includes the inverse map's interpolation error.
A center below the modeled horizontal ray has null apparent altitude and
a domain status. The mapped boundary can still establish an upper-limb
contact. The airless fallback is never substituted for an apparent ray.

### Conditional motion envelope

A request fixes the station, horizon, weather, product and reader. Its
cache lives only for that request. The scalar solver encloses possible
zeros under the following **assumed limits**. These are conservative search
parameters. Their validity depends on the serving ephemeris.
The existing heliacal certificate is specific to its own data pack.

| Product | Topocentric relative speed ceiling | Distance floor |
|---|---|---|
| Sun | 40 km/s | 140,000,000 km |
| Moon | 3 km/s | 300,000 km |
| Other supported planets | 130 km/s | 20,000,000 km |
| Stellar event products | 16° per day of non-rotational motion | Direction only |

Take 362°/day for rotation and 2°/day of additional reduction allowance.
For speed `v` and floor `d`, add `(180/π) 86400 v/d` for directional
motion. For discs add this last term times `R/sqrt(d²−R²)`, from the
derivative of angular radius. Signed spherical distance to a fixed
boundary is 1-Lipschitz in angular displacement. For the center cone
multiply the center rate by `1 + hypot(T, (1+T²) S)`, where `T` is the
maximum absolute boundary tangent and `S` bounds absolute altitude slope
per azimuth including the optical map. The horizontal projection cancels
the singular azimuth derivative. A sampled violation of the rate or
distance limits invalidates the search.

The result `enclosed_under_rate_bound` describes containment under these
hypotheses and numerical tolerances. It cannot prove that a survey resolves
real features between samples or that a time enclosure contains only one
zero. The solver starts at a maximum 30-minute spacing, recursively
subdivides non-excluded intervals and merges adjacent candidate leaves.
The 0.02 s tolerance applies to individual leaves. Reported enclosures
can be wider, especially at grazing incidence. Numerically ambiguous
minima, data gaps and exhausted limits produce `unresolved` spans.
An exhausted time-evaluation budget invalidates the whole interval.
A null timing uncertainty means no estimate is offered. At simple
profile crossings the estimate divides survey angular uncertainty by
the local clearance rate, allowing for optical slope. It omits weather,
clock, position and body-model uncertainty.

## Local REST API

`POST /v1/rise-set/local-crossings` takes a separate strict request. The
following body matches the geometric ridge example.

```json
{
  "body": "Sun",
  "site": {
    "latitude_deg": 40,
    "longitude_deg": 0,
    "ellipsoidal_height_m": 0,
    "orthometric_height_m": 0
  },
  "horizon": {"kind": "constant", "altitude_deg": 2},
  "criterion": "center",
  "start_jd_ut1": 2461119.5000006654,
  "end_jd_ut1": 2461120.5000006654
}
```

For a profile, `horizon.skyline` contains its own `site`, profile and
source IDs, source SHA-256, resolution, uncertainty and a list of
`azimuth_deg`, `altitude_deg` objects. Set the horizon's `angle_type` to
`apparent` when the angles include local optical effects and supply a
station `atmosphere`. Measurement times are ISO 8601 strings with offsets.
The response echoes the input and includes `contacts`, `clear_intervals`,
`unresolved`, endpoint states and directions, evaluation count, completeness
and provenance. Times are Julian days in UT1. Clock and polar-motion
values refer to the start. A pooled reader reports the planetary solution
and a file hash when a unique serving SPK is identifiable.

Python and HTTP requests cover at most two days. The default cap is
8,192 time evaluations. Python permits up to 32,768. The HTTP ceiling is
8,192 with at most 512 skyline samples. Invalid inputs yield HTTP 422.
Valid searches containing unresolved spans return those spans in the
normal result. The existing `/v1/rise-set/phenomena` contract is unchanged.
See [transport parity tests](../tests/server/test_local_crossings_api.py).
