# Geodetic Backend Standard

Version: 0.7
Date: 2026-10-28
Status: Active contract for the admitted Phase 10 REST subset
Scope: `moira.geodetic`

This standard records the backend truth exposed by the four bounded P10-03
Geodetic routes. The expanded Python-only analysis surface is specified in
[Geodetic Analysis Standard](GEODETIC_ANALYSIS_STANDARD.md). That expansion
does not widen REST admission or add map-rendering/projection products.

It is downstream of:

- `wiki/00_foundations/ENGINE_VS_SERVICE_BOUNDARY.md`
- `docs/architecture/MOIRA_SERVER_ROUTE_ADMISSION_CHECKLIST.md`
- `docs/architecture/MOIRA_SERVER_PHASE10_LEDGER.md`
- `wiki/03_validation/VALIDATION_EXPERIMENTAL.md`

---

## 1. Governing Object

The governing object is the geodetic zodiac mapping for a terrestrial
location:

- geographic longitude maps to native Geodetic MC
- caller-supplied geographic latitude plus obliquity derives the Geodetic
  Ascendant; latitude is passed through unchanged with no inferred datum or
  geodetic/geocentric conversion
- tropical and sidereal zodiac policies are explicit
- planet ecliptic longitudes may be inverted into geographic equivalent
  longitudes

These are geodetic astrology products. They are not map projections, rendered
maps, local-space horizon products, Astrocartography lines, or relocation chart
synthesis.

---

## 2. Public Engine Surface

Authoritative module:

- `moira/geodetic.py`

Public vessel:

- `GeodeticChart`
- `GeodeticChartProvenance`
- `GeodeticLocation` and `GeodeticLatitudeKind`
- `GeodeticEquivalentPosition`, `GeodeticEquivalentsResult`, and provenance
- caller-controlled `GeodeticInputUncertainty` and sensitivity result vessels

Public functions:

- `geodetic_mc(geo_longitude, ayanamsa_deg=0.0)`
- `geodetic_asc(geo_longitude, geo_latitude, obliquity, ayanamsa_deg=0.0)`
- `geodetic_chart(geo_longitude, geo_latitude, obliquity, ayanamsa_deg=None, zodiac="tropical")`
- `geodetic_chart_at_location(location, obliquity, ayanamsa_deg=None, zodiac="tropical")`
- `geodetic_chart_from_chart(chart, zodiac="tropical", ayanamsa_system=None)`
- `geodetic_equivalents(planet_longitudes, ayanamsa_deg=0.0)`
- `geodetic_equivalents_from_chart(chart, bodies=None, zodiac="tropical", ayanamsa_system=None)`
- `geodetic_equivalents_result_from_chart(chart, bodies=None, zodiac="tropical", ayanamsa_system=None)`
- `geodetic_chart_sensitivity(chart, uncertainty)`

Facade exposure:

- `SpatialFacadeMixin.geodetic(...)`
- `SpatialFacadeMixin.geodetic_planet_equivalents(...)`

Both wrappers read `jd_ut`, `jd_tt`, `latitude`, `longitude` and `planets`, so
their argument is a `moira.chart.ChartContext` (as returned by
`Moira.relocated_chart(...)`). The lighter `moira.facade.Chart` returned by
`Moira.chart(...)` carries only `jd_ut` — which there denotes the civil UTC
input, not UT1 — and is not an accepted vessel for these wrappers.

---

## 3. Frame And Input Truth

Direct chart inputs:

- geographic longitude
- geographic latitude
- true obliquity of the ecliptic
- zodiac policy: `tropical` or `sidereal`
- ayanamsa offset in degrees for sidereal policy

Chart-backed chart inputs:

- datetime
- geographic latitude
- geographic longitude
- zodiac policy
- ayanamsa system when zodiac is `sidereal`

Direct equivalent inputs:

- body name
- ecliptic longitude in degrees
- ayanamsa offset in degrees when direct input is sidereal

Chart-backed equivalent inputs:

- datetime
- geographic latitude and longitude for chart construction
- optional selected bodies
- zodiac policy
- ayanamsa system when zodiac is `sidereal`

Frame doctrine:

- tropical Geodetic MC is geographic longitude modulo 360.
- sidereal Geodetic MC is `(geographic longitude - ayanamsa) mod 360`.
- the ARMC for a location is derived from its tropical Geodetic MC; the
  sidereal Ascendant is the tropical rising Ascendant reduced by the same
  ayanamsa: `(tropical_asc - ayanamsa) mod 360`.
- the rising horizon root is selected by local hour angle, not by comparing
  ecliptic longitude with right ascension. With `H = ARMC - RA`, altitude's
  vertical rate under increasing local sidereal time has the sign of
  `-sin(H)` at non-polar latitudes; the Ascendant is the root with positive
  rate (`sin(H) < 0`).
- at exactly either geographic pole, the rising-rate branch is undefined; the
  shared low-level helper retains its principal-root tie for callers that need
  a deterministic algebraic result. Public geodetic chart functions refuse a
  margin of `1e-6` degrees around the poles.
- coincident ecliptic/horizon planes and zero-rising-rate meridional ties are
  also undefined. With tropical MC `L`, the latter boundary follows from the
  altitude equation as `cos(phi - asin(sin(epsilon) sin(L))) = 0`; it is not
  restricted to the 90/270-degree meridians. `geodetic_geometry` retains the
  plane-intersection and rising-rate witnesses; chart/ASC calculations refuse
  undefined geometry while MC-only mapping remains independent.
- the tropical lane carries no ayanamsa: neither a direct offset nor a named
  system may accompany `zodiac = tropical`.
- the sidereal lane must name its displacement: `ayanamsa_deg` for direct
  requests (including an explicit `0.0` when intended), `ayanamsa_system` for
  chart-backed requests. An omitted direct offset is not treated as zero.
- an ayanamsa is resolved on the UT scale and obliquity on the TT scale. A
  vessel's TT must never be handed to `moira.sidereal.ayanamsa`, which performs
  its own UT→TT step; the duplicate shift grows with Delta-T and crosses the
  1e-6 degree longitude covenant at historical epochs.
- a geographic meridian is zodiac-independent, so every lane returns the same
  geographic anchor. `geodetic_equivalents` reads a nonzero ayanamsa as "these
  input longitudes are sidereal", so a chart vessel holding tropical positions
  must be converted into the sidereal lane before inversion, not inverted with
  the ayanamsa applied twice.
- geodetic equivalents invert MC mapping and return geographic longitudes in
  `[-180, 180]`.
- chart-backed sidereal policy must resolve and serialize the ayanamsa system
  and ayanamsa offset.
- chart-backed obliquity must be derived from the chart epoch.
- latitude is the caller-supplied geographic latitude, north-positive, passed
  unchanged into the Ascendant geometry. The engine does not infer a geodetic,
  geocentric, or astronomical source convention, datum, or conversion.
- `GeodeticLocation` makes that source convention and optional datum, frame,
  coordinate epoch, ellipsoidal height, and source explicit. Its typed adapter
  retains those values as immutable provenance and still passes supported
  numeric latitude through unchanged. `geocentric` is representable as input
  metadata but is refused by the adapter until a conversion is explicitly
  selected and implemented. Metadata does not trigger datum or coordinate
  conversion.
- This pass-through policy is distinct from Astrocartography's declared WGS-84
  geometry: `moira.astrocartography` explicitly converts geodetic site latitude
  to geocentric latitude for horizon sampling and converts geocentric
  declination to a matching WGS-84 geodetic zenith latitude. Those conversions
  belong to that module's ellipsoid model and must not be inferred by
  `moira.geodetic`.
- Earth obliquity must be finite and in `[22, 25]` degrees, a guarded envelope
  around [NASA's reported 22.1–24.5° range](https://science.nasa.gov/science-research/earth-science/climate-science/milankovitch-orbital-cycles-and-their-role-in-earths-climate/)
  over the last million years; this is an input plausibility guard, not a claim
  about the epoch-validity span of the IAU 2006 P03 model. Chart-backed
  obliquity is produced by the engine's TT model.

---

## 4. Result Semantics

`GeodeticChart` preserves:

- `geo_latitude`
- `geo_longitude`
- `mc`
- `asc`
- `obliquity`
- `zodiac`
- `ayanamsa_deg`
- `provenance` (direct-input lane or chart epochs/model identities)
- an optional typed `GeodeticLocation`, including source-coordinate metadata

`geodetic_equivalents_result_from_chart` returns an immutable ordered tuple of
`GeodeticEquivalentPosition` values. Each position preserves its source
tropical longitude, the longitude expressed in the requested zodiac, and the
resulting geographic longitude. `GeodeticEquivalentsProvenance` records the
chart UT/TT, zodiac, resolved ayanamsa and system, UT timescale where used,
source-longitude frame, and named inversion policy. The existing
`geodetic_equivalents_from_chart` mapping remains the compatibility surface and
delegates to this result.

`geodetic_chart_sensitivity` returns analytic first derivatives and a
caller-input-weighted L1 linearization for MC and ASC. The estimate is local,
first order, and explicitly not a guaranteed error bound. Latitude or
obliquity uncertainty ranges that cross the calculation's refusal/envelope
boundaries are rejected. Analytic sine/product intervals also detect branch
boundaries anywhere inside the input box. This estimate does not change the
chart calculation. `diagnose_geodetic_uncertainty` adds explicitly bounded
sampled nonlinear diagnostics without claiming a guaranteed envelope.

Result invariants:

- `mc` is in `[0, 360)`.
- `asc` is in `[0, 360)`.
- stored geographic longitude is wrapped to `[-180, 180]`.
- `zodiac` is either `tropical` or `sidereal`.
- `ayanamsa_deg` is `0.0` exactly when `zodiac` is `tropical`. A tropical
  request carrying an ayanamsa is refused, never silently honoured or dropped.
- transport has a true absent state, so presence is the declaration: supplying
  `ayanamsa_deg` or `ayanamsa_system` on a tropical request is refused even
  when the value is `0.0`.
- public vessel construction enforces finite coordinates and angles, the
  declared polar refusal margin, normalized stored longitude, zodiac policy,
  and chart-provenance consistency.
- chart-backed vessel provenance records the chart Julian Days, TT obliquity
  model identities, and sidereal ayanamsa system/UT lane when used. Direct
  calculations identify the caller-supplied input lane without implying an
  epoch or model.

---

## 5. Bounded Output Policy

First REST admission may expose:

- direct geodetic location charts
- chart-backed geodetic location charts
- direct geodetic equivalent longitudes
- chart-backed geodetic equivalent longitudes

First REST admission must not expose:

- primitive-only MC routes
- primitive-only ASC routes
- rendered maps
- projection products
- geographic search
- relocation synthesis
- unbounded body catalogs

REST transport should bound chart-backed body count before admission.

---

## 6. Validation And Evidence

Existing validation:

- `tests/unit/test_geodetic.py`
- `tests/unit/test_geodetic_geometry.py`
- `tests/unit/test_geodetic_uncertainty.py`

Covered invariants include:

- direct MC wrapping
- sidereal MC and ayanamsa round trip
- ASC range and equatorial cases
- rising-root selection across the full non-polar latitude range, including
  near-polar cases
- sidereal ASC and MC use the same explicitly declared offset from the
  zodiac-independent tropical meridian
- direct sidereal chart requests reject an omitted offset while accepting an
  explicit zero
- GeodeticChart vessel integrity
- geodetic equivalent inversion
- sidereal equivalent wrapping
- rejection of non-finite coordinates, obliquity, ayanamsa, invalid zodiac,
  empty body names, and non-finite equivalent longitudes
- rejection of Earth obliquity outside the guarded `[22, 25]` degree envelope
- an independent horizon-equation root search agrees with the engine's
  Ascendant across hemispheres, longitude wrap, and near-polar samples
- direct `GeodeticChart` construction enforces its structural invariants
- chart-backed result provenance retains the exact chart Julian Days, obliquity
  model identities, and named sidereal ayanamsa lane
- rejection of latitudes within the declared polar margin of |90|, where the
  horizon no longer defines a rising ecliptic degree
- rejection of an ayanamsa offset or system carried on a tropical zodiac, at
  every engine entry point and at REST admission, plus the service-layer
  refusal when transport validation is bypassed
- chart-backed wrappers resolving ayanamsa on the UT scale while obliquity
  stays on the TT scale, with the Delta-T materiality bound recorded
- geographic-equivalent inversion returning one anchor for both zodiac lanes
- typed location metadata is immutable, retained in provenance, and numerically
  pass-through for unspecified, geodetic, and astronomical latitude labels
- geocentric latitude is refused by the typed adapter without an explicit
  conversion policy
- chart-backed detailed equivalents retain body order, source and selected
  zodiac positions, geographic anchors, chart epochs, and UT ayanamsa receipt;
  the compatibility dictionary matches the detailed result
- a broader independent altitude-equation root grid covers longitudes,
  hemispheres, near-polar admitted latitudes, and the guarded obliquity range
- longitude turns satisfy circular metamorphic invariance
- analytic sensitivity derivatives agree with centered-difference validation;
  uncertainty boundary crossings and tangent-horizon singularities are refused
- `wiki/05_research/geodetic/GEODETIC_PHYSICAL_HORIZON_SPEC.md` separates a
  future physical-horizon capability from the current spherical Geodetic
  astrology mapping

---

## 7. REST Admission Position

P10-03 currently admits `POST /v1/geodetic/location-chart`,
`/chart/location-chart`, `/equivalents`, and `/chart/equivalents`. Their models,
service admission, serializers and route counts are unchanged by the Python
analysis expansion. See `moira_server/routers/geodetic.py` and the Phase 10
ledger for the bounded transport contract.

A second, kernel-free step (2026-10-28) admits four direct analysis routes.
Every input is caller-supplied; they never consult the engine or an ephemeris,
and each calls exactly one owning function:

| Route | Owner | Notes |
| --- | --- | --- |
| `POST /v1/geodetic/houses` | `geodetic_analysis.geodetic_house_chart` | Explicit `system`; an absent `policy` means `HousePolicy.strict()` (the owner's default, not the chart routes' fallback); solar systems need `sun_longitude` |
| `POST /v1/geodetic/geometry` | `geodetic.geodetic_geometry` | Admits latitude to ±90 so `polar_refusal` is reportable; no zodiac |
| `POST /v1/geodetic/sensitivity` | `geodetic.geodetic_chart_sensitivity` | `first_order_local_not_a_bound` |
| `POST /v1/geodetic/uncertainty` | `geodetic_uncertainty.diagnose_geodetic_uncertainty` | `max_evaluations` ≤ 4096 (the engine default); sampled maxima are not bounds |

The direct lane law, the polar admission limit (except geometry) and the Earth
obliquity envelope are shared with `/location-chart`. Route output equals the
owning call exactly (`tests/server/test_server_geodetic_analysis_routes.py`).

A third step, P10-03b (`docs/architecture/P10-03B_GEODETIC_ANALYSIS_TRANSPORT_DESIGN.md`),
admits seven analysis routes:
- chart-backed: `/chart/houses`, `/chart/overlay`, `/chart/compare` and `/chart/loci`;
- direct (supplied tropical longitudes in a declared frame): `/overlay`, `/compare` and `/loci`.

That record carries the bounds:
- at most 12 bodies;
- 1 to 24 places, with unique IDs;
- a loci latitude step of 0.5° to 10° and at most 20,000 evaluations.

Failure policy:
- compare isolates each failing place by default;
- body failures are collected only on request, and are then visible.

Parity is tested in `tests/server/test_server_geodetic_analysis_products_routes.py`.

The admitted products are analytic. These remain unadmitted: rendered maps,
projections, GeoJSON or grid variants, geographic search and place scoring,
relocated natal chart synthesis, and primitive MC-only or ASC-only routes.

A fourth step, P10-03c (`docs/architecture/P10-03C_GEODETIC_TIMING_TRANSPORT_DESIGN.md`),
admits `POST /v1/geodetic/chart/transits`, which wraps `find_geodetic_transits`
through `Moira.geodetic_transits`.

**What the route does:**
- Freezes the place's angles at `reference_dt` (a frozen tropical anchor) and
  searches one mover.
- Bounds: span at most 366 days; `step_days` from 0.25 to 5 (default 0.5,
  echoed); 1 to 8 unique aspects with orbs at most 10°; the owner's budget
  defaults as ceilings; `maximum_light_time_days` at most 2.
- Caches by validated request.
- Returns epochs as JD UT1 with a UTC rendering.

**Behaviour:**
- An exhausted budget is HTTP 200 with `complete: false`.
- Admission depended on the orb-window repair in `moira._fixed_aspect_search`:
  windows narrower than the scan step were previously lost.
- Tests: `tests/server/test_server_geodetic_timing_route.py`.

The facade-backed longitude-locus routes add
`POST /v1/geodetic/aspect-lines`, `/midpoint-lines`, and `/birth-time-loci`.
The two fixed-epoch routes accept supplied tropical directions or resolved
engine longitudes, with optional forward checks at specified latitudes.
The birth-time route admits one body or pair over at most 31 days of UT1 and
can evaluate membership for up to 32 site queries. It preserves source gaps,
attained and outer arcs, and the exact rational degrees of derived witnesses.
[REST contracts](../02_services/REST_API_REFERENCE.md#geodetic-routes)
