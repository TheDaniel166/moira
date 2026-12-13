# Huber Backend Standard

Version: 0.1
Date: 2026-06-13
Status: backend standard for Phase 12 evaluation

## Scope

This standard governs the Huber Astrological Psychology engine surface:

- `moira.huber`
- `moira.huber_clicks`
- `moira.huber_family`
- `moira.huber_integration`
- `moira.huber_dynamics`
- `moira.huber_local`
- `moira.huber_rays`

It covers:

- golden-section house zones
- Age Point position
- Age Point contact scanning
- Dynamic Intensity Curve evaluation
- intensity at a longitude inside a house frame
- chart-wide intensity profile
- House Chart and Moon Node Chart construction
- individual and partner Click Horoscopes
- the Family Model's role placements and natal aspect paths
- exact LifeClock timing and Age Point comparisons
- Dynamic Counting and Dynamic Quadrants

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
functions accept caller-supplied house frames. House Chart construction,
LifeClock, the Temperament Age Point, Dynamic Counting, Dynamic Quadrants, and
Click Horoscopes require a Koch frame without fallback.
The first and tenth cusps must match the Ascendant and Midheaven, respectively,
and each of the six opposite cusp pairs must be 180° apart.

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

### Click Horoscopes

`huber_click_horoscope(first_house_cusps, first_planet_longitudes, ...)`
overlays two chart layers by house number and equalized house degree. A
House layer maps each tropical planet's fraction through its own Koch house
to 30 house degrees. A Moon Node layer uses the existing retrograde
30-degree projection from that subject's natal True North Node. The
Ascendant supplies the named North Node point in the Moon Node layer.

| Mode | First layer | Second layer |
| --- | --- | --- |
| `house_house` | First subject's House | Second subject's House |
| `moon_node_moon_node` | First subject's Moon Node | Second subject's Moon Node |
| `house_moon_node` | First subject's House | Second subject's Moon Node |
| `moon_node_house` | First subject's Moon Node | Second subject's House |
| `individual` | One subject's House | The same subject's Moon Node |

The click ledger contains cross-layer conjunctions and oppositions. Each
planet uses its published Huber allowance independently. A contact is full
when both admit it and one-way when just one does. A Node receives the other
endpoint's planetary allowance. The result preserves both component charts,
each contact's measured orb and endpoint limits, and the admitting side of
one-way contacts. Inclusive orb limits are applied to the unrounded
house-degree projections. The engine classifies each contact before
converting its orb to a floating-point value for the result.

The DE441 replay uses the printed civil times for Louise Huber in Bamberg
and Bruno Huber in Zurich. It reproduces the documented double Moon–Saturn
opposition in the House comparison, multiple Moon Node contacts, contacts
in both Bridge directions, and the Saturn–Mercury opposition in Bruno's
individual plate. The seminar also describes a Bridge Saturn–Saturn
conjunction. The replay places that pair 6.37 house degrees apart, beyond
the published 6° endpoint limit. The comparisons use the supplied geometry
and the published orb table.
[Louise and Michael Huber, 2005 API seminar, pp. 152–157 and 211–217](https://es.scribd.com/document/444758374/Huber-Astrologia) ·
[The Hubers’ individual chart, *Transformaciones*, pp. 285–287](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=291) ·
[Wenk, primary aspects and usual orbs](https://astrologicalpsychology.org/wp-content/uploads/2023/12/62cc1-click_horoscopes.pdf#page=7)

The methods are available on the `Moira` facade and through
`POST /v1/huber/click-horoscope`. The request uses `mode`, `first`, and
`second` for partner comparisons. Individual mode uses `first` only. Each
subject supplies `house_frame` and `points`. A Moon Node layer requires that
subject's `True Node`. Point longitudes reject JSON booleans.

### Integration Chart

`huber_integration_chart(house_cusps, planet_longitudes)` returns a frozen
`HuberIntegrationChart` with its House and Moon Node layers and a cross-layer
aspect ledger. Supply one tropical Koch chart without fallback and its natal
True North Node. The two charts align on equal house degrees and retain their
own zodiac rings. The Moon Node chart places the natal True North Node on
its first cusp and uses the Ascendant for its displayed North Node point.
The exact reverse offset determines house membership. The rounded degree
stays within that house, even immediately before a cusp.

The Integration Chart keeps the individual Click's conjunctions and
oppositions. It also checks the semisextile, sextile, square, trine and
quincunx between the Sun, Moon, Saturn and nodal points of the two layers.
The ledger gives the House point first, the Moon Node point second, and the
measured separation, orb, endpoint allowances and direction of each one-way
aspect. The limits are inclusive and use the unrounded projections. The
returned `separation_deg` and `orb_deg` are rounded to floats, so an orb just
beyond a limit can appear equal to it. Use `state` and `one_way_from` to draw
the aspect. A node borrows the other endpoint's planetary limit. Two nodal
points alone supply no allowance. The function is available directly and on
the `Moira` facade.
[The Hubers’ Integration Chart rules, *Transformaciones*, pp. 285–287](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=291) ·
[The Hubers’ planet-specific orb table](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/Astrologia_de_la_figura_de_aspectos-Huber.pdf#page=57)

The Zürich plate uses Bruno Huber's birth on 29 November 1930 at 12:55 CET.
The DE441 replay for 47.3769° N, 8.5417° E recovers six drawn aspects besides
the conjunctions, including the Sun–Sun trine and the full and one-way
Moon–Saturn squares. Both printings draw the disputed True Node–nodal Saturn
sextile solid from the True Node and dashed toward Saturn. The Node has no
allowance of its own, and the replay puts the pair 4.2043° from exact, past
Saturn's 3° limit.

The prose also names a House Saturn–nodal Sun opposition. The replay at
12:55 CET puts it 9.1805° from exact, past the Sun's 9° limit. At 12:54:30 CET
the orb is 8.9989° and the Sun admits it one-way. The prose's Moon–Saturn
sextile is drawn as a square, consistent with the computed geometry.
[The Zürich plate, p. 287](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=292) ·
[Discussion of the aspects, pp. 297–298](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=302)

### Family Model

`huber_family_model(house_cusps, planet_longitudes)` returns a frozen
`HuberFamilyModel` from a tropical Koch frame without fallback and all ten
natal planets. Both the direct Python function and the `Moira` facade expose
the same result. The Sun represents the father role, Saturn the mother role,
and the Moon the child role. These are symbolic roles in the chart. Each
placement includes its sign, house, fraction through the house, and signed
distance in ecliptic degrees from the golden-section Low Point.

The six house-height tiers rise from the IC to the MC in this order
`(3, 4)`, `(2, 5)`, `(1, 6)`, `(7, 12)`, `(8, 11)`, `(9, 10)`.
`higher_parent` gives the higher role planet in that ordering. Equal tiers
yield `None`.

The result describes the father–child, mother–child, and father–mother pairs.
A direct pair has an admitted natal aspect. An indirect pair is linked
through one or more intervening planets. An unconnected pair has no path
through the ten planets. A shortest path is returned as ordered
`HuberAspectLink` records, with equally short alternatives resolved by the
standard planet order. All ten longitudes are required to establish whether a
path is absent. The seven Huber angles and inclusive planet-specific limits
apply to the exact natal ecliptic separations. A one-way aspect is a link in
the path and retains its admitting endpoint.
[Bruno Huber’s Family Model talk](https://astrologicalpsychology.org/wp-content/uploads/2023/12/195a8-family_model.pdf#page=4) ·
[Bruno Huber’s *Astroglossarium* entry](https://escuelahuber.wordpress.com/2012/01/28/el-modelo-de-familia/) ·
[Bruno and Louise Huber’s Family Model diagrams](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/Los_planetas-Huber.pdf#page=419)

The DE441 replay of Bruno Huber's Zürich chart recovers the Sun in House 9,
Saturn in House 11, and Moon in House 1. Both child–parent pairs link through
Mercury, Mars and Uranus. The talk describes the Sun as exactly on the Low
Point. The replay puts it 64.0% through House 9, compared with 61.8% at the
Low Point. [Zürich plate and discussion](https://astrologicalpsychology.org/wp-content/uploads/2023/12/195a8-family_model.pdf#page=4)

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
span of 144 years. Cusp ties belong to the opening house. Repeated contacts
round down to the nearest representable age so they stay within their
original half-open windows. `phase_deg`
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

### Dynamic Counting

`huber_dynamic_counting(house_cusps, planet_longitudes)` calculates the sign
and house scores of the supplied tropical planets and optional True North
Node. It returns both tally rows, the house-minus-sign row, and a ledger of
each contribution. Mode and element totals each partition the same complete
tally. The strongest positive and negative cross and element combinations
identify the corresponding houses, retaining ties and requiring at least
five points in both categories.

The English Huber School calculation worksheet gives the base weights, sign
regions and rounding, Ascendant sign bonuses, and scoring for six house
zones. The adjacent-sign amount uses the cusp-adjusted base score before the
Ascendant bonus. The house zone boundaries use exact golden-section thirds,
with the fourth zone opening two house degrees after the Low Point. The
final house degree before a cusp belongs only to the next scoring house.
Its inclusive cutoff uses the original house arc, including across 0° Aries.
Zones 4–6 add their score to both the current and next house. A strong zone
next to an angular cusp adds five points for any admitted point. The
worksheet's Neptune example gives 11 points from a base of six, following
the prose rule where the summary table prints 13 for that category.
[Huber and Huber, *Transformaciones*, pp. 209–211](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=212) ·
[Jerram, calculation rules and completed Subject C worksheet](https://astrologicalpsychology.org/wp-content/uploads/2023/12/c02f6-beth-jerram-chart-dynamics.pdf)

### Dynamic Quadrants

`huber_dynamic_quadrants(house_cusps, planet_longitudes)` reports the four
ecliptic ranges starting at the Low Points of houses 11, 2, 5, and 8.
Each range opens at the Low Point and excludes the next range's Low Point.
For the overlaid sequence, each natal Koch house scales to 30 house degrees.
The four ranges share a 90-house-degree axis starting at the opening Low
Point. Each point retains its actual row, phase, and left-to-right coordinate.
The nine phases are delimited by cusps, Balance Points, and Low Points.
`closed_circuit` marks a point less than one house degree on either side of
a fixed-house Low Point. The strict distance test uses the unrounded
golden-section geometry. The point participates at both ends of the
sequence and can be drawn once at the shared boundary.

DE441 replays using the printed civil times and city-center coordinates
reproduce the sequences in examples 2 and 3. In example 1, the same procedure
puts Jupiter 1.127 house degrees after the Low Point and orders Neptune before
Mercury. The printed example calls Jupiter a closed-circuit point and places
Mercury first in that pair. Moira uses the supplied geometry and the published
one-degree criterion.

[Huber and Huber, *Transformaciones*, pp. 36–50](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=37) ·
[Worked examples, pp. 57–67](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=58)

Both methods are also available on the `Moira` facade and through
`POST /v1/huber/dynamic-counting` and `POST /v1/huber/dynamic-quadrants`.
Each route accepts `house_frame` with a caller-supplied Koch frame and
`points` with tropical ecliptic longitudes in degrees. Point longitudes
reject JSON booleans.

### Local Horoscope and Local Age Point

`huber_local_horoscope(natal_chart, latitude, longitude)` takes a geocentric
`ChartContext` with natal tropical Koch houses and returns a
`HuberLocalHoroscope`. It overlays the same planets, zodiac and Huber
planetary aspects on the destination's Greenwich-anchored Koch houses. East
longitude fixes the destination's tropical Midheaven, and the natal TT epoch
supplies obliquity. The result carries the natal snapshot, the destination
frame, and each point's house in both. Both house frames require Koch
without fallback. [Huber and Huber, *Transformaciones*, pp. 168–172](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=171)

`huber_local_age_point(horoscope, age_years=None, *, start_age=0, end_age=72,
birth_date=None)` runs the ordinary LifeClock on the two house frames from
their respective Ascendants. Both use age from birth and the same half-open
window. The `HuberLocalAgePoint` result carries optional same-age positions
and the two ordinary Age Point event sequences. Use equal window bounds for
a position-only query. Set `start_age` to the age at arrival to restrict the
comparison to the period of residence. [*Transformaciones*, pp. 173–174](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=176)

The DE441 replay uses Bamberg civil time (CET) and city-centre coordinates.
It reproduces the printed Sun, Moon and Saturn house changes and reaches
within one degree of the stated local Age Point position for September 1952.
The exact natal conjunction to Neptune falls in March 1953 as described in
the book. The local conjunction to Mars falls on 22 October 1962, after the
book's September return to Zürich.

### Partner Dynamic Quadrants

`huber_partner_dynamic_quadrants(first_house_cusps, first_planet_longitudes,
second_house_cusps, second_planet_longitudes)` returns both Dynamic Quadrants
results and a comparison of the nine phases. Each phase exposes each
subject's placements, including the original row and sequence coordinate.
`occupancy` reports `both`, `first_only`, `second_only`, or `empty` across
the four rows. A closed-circuit point counts in its geometric phase and
retains its closed-circuit flag for display at the join. Verification uses
representative positions transcribed from the printed pair's two worksheets.
[Huber and Huber, *Transformaciones*, pp. 69–71](https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=71)

All three workflows are available as package functions and `Moira` methods.

### Seven Rays

`huber_seven_rays(natal_ascendant_deg, natal_midheaven_deg, planet_longitudes)`
takes tropical ecliptic longitudes for the two angles, Sun, Moon, Saturn,
Uranus, Neptune, Pluto and the True North Node. It is available as a package
function and a `Moira` method. The frozen `HuberSevenRays` result carries the
eight assignments, with the signs and factors that determine each ray.
`notation` formats the result in the order of the published chart examples.

- The Personality Ray uses the modalities of the ASC–DSC and MC–IC axes.
  The shared modalities cardinal, mutable and fixed give rays 1, 2 and 3.
  Cardinal–fixed, fixed–mutable and mutable–cardinal give rays 4, 5 and 6.
  Either angle less than one degree from a sign boundary gives ray 7.
  Exactly 29°00′ or 1°00′ within a sign uses the modality rule, as in
  Astro-Nex 1.2.3.
- The six planets each use their sign's modality if that sign holds any
  of the four angles. Otherwise their sign's element gives water 4, air 5,
  fire 6 or earth 7. The North Node always uses its sign modality.

The rule table and worked examples govern where the Spanish prose swaps the
fixed and mutable ray numbers. The source describes the Soul Ray separately
as an interpretation of the whole aspect drawing.
[Huber and Huber, *La astrología y los siete rayos*, pp. 74–80, 88–89 and 94–97](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/La_astrologia_y_los_siete_rayos-Huber.pdf#page=75) ·
[Soul Ray and software scope, pp. 101–110](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/La_astrologia_y_los_siete_rayos-Huber.pdf#page=103) ·
[Astro-Nex 1.2.3](https://www.astro-nex.net/releases/Astro-Nex-1.2.3.tar.gz)

DE441 replays reproduce Bruno Huber `7 227 (624) 1`, Albert Einstein
`6 266 (277) 3`, and Carl Gustav Jung `7 333 (333) 1`. Einstein uses the Ulm
birth register's 11:30 local mean time, which reproduces the printed angles.
The plate's 14:30 caption gives different angles. Jung's 19:32 is interpreted
as Kesswil local mean time for the plate.
[Bruno, p. 78](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/La_astrologia_y_los_siete_rayos-Huber.pdf#page=79) ·
[Einstein, p. 90](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/La_astrologia_y_los_siete_rayos-Huber.pdf#page=91) ·
[Ulm birth register](https://commons.wikimedia.org/wiki/File:Albert_Einstein_02_1879_S0564_2015_Geburtshauptregister.jpg) ·
[Jung, p. 112](https://www.astrologiaespecial.com/wp-content/uploads/2016/10/La_astrologia_y_los_siete_rayos-Huber.pdf#page=113)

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
