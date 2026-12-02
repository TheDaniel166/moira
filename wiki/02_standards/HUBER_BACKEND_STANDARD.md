# Huber Backend Standard

Version: 0.1
Date: 2026-06-13
Status: backend standard for Phase 12 evaluation

## Scope

This standard governs the Huber Astrological Psychology engine surface:

- `moira.huber`

It covers:

- golden-section house zones
- Age Point position
- Age Point contact scanning
- Dynamic Intensity Curve evaluation
- intensity at a longitude inside a house frame
- chart-wide intensity profile
- House Chart and Moon Node Chart construction
- exact LifeClock timing and Age Point comparisons

It does not govern:

- house-cusp computation itself
- house-system fallback policy
- psychological interpretation text
- counseling claims
- chart rendering
- transits, progressions, or predictive timing outside Age Point mechanics

## Authority And Provenance

The engine documents the Huber method through:

- Bruno and Louise Huber, *Life Clock*
- Bruno Huber, *The Astrological Houses*
- Astrological Psychology Institute tradition

Huber doctrine prescribes Koch houses. The house-zone, timing and intensity
functions accept caller-supplied house frames. House Chart construction requires
a Koch frame without fallback.

### Derived charts

**House Chart.** In tropical natal Koch geometry, let `f` be the forward
zodiacal offset from the opening cusp divided by the house width. House `h`
maps to chart degree `30 * (h - 1 + f)`. The Ascendant is chart degree zero.
Apply this projection to planets, the supplied True North Node, and all
twelve sign boundaries. The remapped positions determine the aspects.
[Huber and Huber, *Transformaciones*, API Ediciones España, 2004, pp. 146–147](https://es.scribd.com/document/577245794/Transformaciones-Bruno-y-Louise-Huber-1990)

**Moon Node Chart.** The natal True North Node opens House 1 and the next
eleven cusps proceed in 30° steps against zodiac order. For a natal longitude
`L`, the chart degree is `(True North Node - L) mod 360`. The natal
Ascendant is carried as the derived chart's North Node and receives aspects
in that role. Natal zodiacal planet positions and planet-to-planet separations
are preserved. [Huber and Huber, *Astrología del Nodo Lunar*, API Ediciones España, 2002, pp. 27–28 and 141–143](https://neoastrologia.es/wp-content/uploads/2021/11/Astrologia-del-Nodo-Lunar-Huber.pdf#page=142)

The chart results carry ecliptic cusps in house order, sign boundaries in
Aries-to-Pisces order expressed in chart degrees, and positions with both
their source ecliptic longitude and derived house degree. Exact cusps open
their houses. Aspect evidence uses the existing Huber endpoint orb table
and records the admitting endpoint for each one-way aspect.
[Huber, Huber and Huber, *Astrología de la figura de aspectos*, API Ediciones España, 2003, pp. 58–61](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/Astrologia_de_la_figura_de_aspectos-Huber.pdf#page=57)

Verification covers the printed 42° house conversion to half a printed
arcsecond, the Herisau case's stated aspect identities using Moira's DE441
positions and Koch cusps, and five positions read independently from Anna's
natal and nodal panels, with a 2° allowance for scan and transcription.
The Herisau replay uses the town centre and CET.
[Herisau case, Figure 1 and discussion](https://www.scribd.com/document/1073403690/Astrology-and-the-Spiritual-Path-Bruno-Huber-Louise-Huber)
· [Anna's chart plate and discussion, pp. 310–311](https://neoastrologia.es/wp-content/uploads/2021/11/Astrologia-del-Nodo-Lunar-Huber.pdf#page=311)

### LifeClock

- **Natal Age Point** advances from the Ascendant through the tropical Koch
  houses in six-year stages. Invert the linear motion inside each house to
  calculate sign entries and the exact aspects to the ten natal planets and
  the supplied True North Node. Each target has twelve contacts in one
  circuit, corresponding to the seven angles from conjunction through
  opposition at 30° increments. The Balance and Low Points occur at the
  complementary golden-section fractions. Exact event ages are geometric
  contacts. The book discusses the duration of an aspect in context.
  [House motion and sign changes](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/El_reloj_de_la_vida-Huber.pdf#page=24) ·
  [Aspect angles and timing](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/El_reloj_de_la_vida-Huber.pdf#page=65)
- **Nodal Age Point** retreats 5° per year from the natal True North Node.
  Its aspects use the natal planets and the natal Ascendant in its role as
  the nodal chart's North Node. K1 and K2 occur at equal tropical longitude
  between the natal and nodal points. Exact oppositions occur at 180°
  separation. Each pair of events recurs 36 years apart. The calculation
  solves the relative motion through the unequal Koch houses.
  [Nodal Age Point and crossings](https://neoastrologia.es/wp-content/uploads/2021/11/Astrologia-del-Nodo-Lunar-Huber.pdf#page=175)
- **Temperament Age Point** follows Houses `1, 5, 9 / 10, 2, 6 / 7, 11, 3 /
  4, 8, 12`. It spends six years moving through each visited house and
  starts the next house at its cusp. The timeline marks each entry.
  [Temperament spiral, plate 224A](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=228)

Timing uses a half-open age window `[start_age, end_age)` with a maximum
span of 144 years. Cusp ties belong to the opening house. `phase_deg`
counts from conjunction along the clock's direction of travel, while
`aspect_angle_deg` is the unsigned aspect angle. If a civil birth date is
supplied, date display interpolates fractional ages between consecutive
Gregorian birth anniversaries and returns the containing date. A February
29 birthday uses March 1 in non-leap years. This display policy retains
the calculated age and does not imply a historical clock-time convention.

Verification includes the 42° row of the published timing table (half an
arcsecond for both golden-section positions), the Mars control from
Michael Huber's rectification example (half an arcminute), the published
nodal age-14 and age-50 illustration, the Cancer crossing in Susanne's
diagram, and every house in the temperament spiral. The Jung replay uses
DE441, Koch cusps, and Bern Mean Time for the stated birth time. Four of the
five dates checked differ by 1–4 days. The Sun conjunction is 18 days
earlier with this replay.
[Printed timing table](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/El_reloj_de_la_vida-Huber.pdf#page=394) ·
[Jung's timing table](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/El_reloj_de_la_vida-Huber.pdf#page=343) ·
[Susanne's chart](https://neoastrologia.es/wp-content/uploads/2021/11/Astrologia-del-Nodo-Lunar-Huber.pdf#page=276) ·
[Mars control calculation](https://astrologicalpsychology.org/wp-content/uploads/2023/12/34cd8-michael_huber_rectification.pdf#page=9)

### Dynamic Intensity Curve

The Dynamic Intensity Curve is documented as a mathematical reconstruction:

- sinusoidal shape
- maximum at cusps
- minimum at the golden-section Low Point
- asymmetric because the Low Point is at phi rather than at 0.5

The module explicitly notes that the exact formula from the primary text has
not been independently verified against this reconstruction. Public transport
must preserve that limitation.

## Governing Objects

The admitted backend objects are:

- `HouseZone`
- `HouseZoneProfile`
- `AgePointPosition`
- `DynamicIntensity`
- `PlanetIntensityScore`
- `ChartIntensityProfile`

The admitted constants are:

- `PHI`
- `PHI_COMPLEMENT`
- `CYCLE_YEARS`
- `YEARS_PER_HOUSE`

The admitted computations are:

- `house_zones(house_cusps)`
- `age_point(age_years, house_cusps)`
- `age_point_contacts(house_cusps, planet_longitudes, orb=2.0, start_age=0.0, end_age=72.0, step_years=1.0 / 12.0)`
- `dynamic_intensity(house, fraction)`
- `intensity_at(longitude, house_cusps)`
- `chart_intensity_profile(points, house_cusps)`

## House-Frame Doctrine

Huber analysis is not independent of house truth.

REST transport must not accept an unqualified set of house cusps without
recording:

- requested house system
- effective house system
- fallback state
- fallback reason when present
- whether the effective house system is Koch
- source of the cusps: chart-backed server derivation or direct cusp input

If direct cusp input is ever admitted, it must be marked as caller-supplied
geometry and must not imply Moira derived the house frame.

## Required Transport Invariants

Any REST transport for Huber must preserve:

- `age_years`
- age-cycle number
- years per house
- house number
- fraction through the house
- Age Point longitude
- zone classification
- intensity value
- all house-zone boundary longitudes
- balance-point and low-point fractions
- house-size truth
- point names and source longitudes for chart profiles
- high/low intensity thresholds
- curve reconstruction note
- Koch-house doctrinal preference

Transport must reject:

- non-finite ages
- negative ages
- malformed house frames
- non-finite house cusps
- house frames without exactly 12 cusps
- non-finite point longitudes
- empty point names
- non-finite or negative contact orbs
- non-finite or non-positive contact scan step sizes
- reversed contact scan ranges

Transport must not:

- silently label non-Koch houses as doctrinally Huber-complete
- hide house fallback truth
- claim primary-text formula verification for the Dynamic Intensity Curve
- convert intensity scores into psychological diagnoses
- expose unbounded contact scans

## Validation Requirements

The minimum backend validation corpus is:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_huber.py -q
```

The validation corpus must continue to cover:

- golden-ratio constants
- 72-year cycle and 6-year house timing
- house-zone count and ordering
- balance-point and low-point fractions
- Age Point positions at ages 0, 18, 36, 54, and 72
- negative-age rejection
- dynamic-intensity curve bounds
- monotonic descent to the Low Point
- monotonic ascent from the Low Point
- zone classification
- chart-profile score invariants
- public `__all__` surface

Route admission must add transport tests for malformed house frames, non-Koch
provenance reporting, polar/fallback house behavior, non-finite numbers, and
bounded contact-scan policy.

## REST Admission Guidance

The first admissible route should be a direct or chart-backed Age Point route
with explicit house-frame provenance.

Recommended sequence:

1. `dynamic_intensity` primitive.
2. `house_zones` over an admitted house frame.
3. `age_point` over an admitted house frame.
4. `chart_intensity_profile` over admitted points and house frame.
5. bounded `age_point_contacts`.

Chart-backed routes must use the same house derivation and fallback truth as
the admitted houses REST surface. Huber must not introduce a second house
derivation path.

## Non-Goals

This standard does not admit:

- psychological interpretation text
- counseling claims
- health or clinical claims
- unbounded Age Point searches
- hidden house-system substitution
- independent house calculation inside Huber transport
- chart rendering
- `/v1/special/*` exposure
