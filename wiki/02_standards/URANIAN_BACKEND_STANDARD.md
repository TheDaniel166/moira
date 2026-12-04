# Uranian Backend Standard

**Subsystem:** `moira/uranian.py`
**Computational Domain:** Uranian / Hamburg School hypothetical-body positions
**Status:** Source-orbit and apparent-place standard

## 1. Scope

This standard governs `UranianBody`, `UranianPosition`, `uranian_at()`,
`all_uranian_at()`, and `list_uranian()`.

The subsystem computes conventional positions for the Hamburg eight plus
Transpluto. These are hypothetical orbits used by an astrological school, not
physical-body states, discovered trans-Neptunian objects, or JPL targets.

## 2. Source Families

The Hamburg eight use James Neely's revised orbital elements published as
"Orbital Elements for the Transneptunians" in *Matrix Journal* VII (1980).
Transpluto is separate and uses the Sevin/Strubell element lineage published
in *Die Sterne* 3/1952. They must not be merged into one provenance claim.

Source receipts:

- [Alexandria iBase archive record for Matrix Magazine VII](https://alexandriaibase.org/matrix-magazine-issue-vii-1980/)
- [Swiss Ephemeris programming guide element-file specification](https://www.astro.com/ftp/swisseph/doc/swephprg.2.10.htm)
- [Swiss Ephemeris discussion of hypothetical bodies and Transpluto](https://www.astro.com/ftp/swisseph/doc/swisseph.pdf)

The current conventional element values and operational naming are
cross-checked against Astrodienst's official Swiss Ephemeris documentation and
`swetest` service. Swiss Ephemeris is validation-only: it is neither Moira's
runtime substrate nor the primary proof of Keplerian dynamics.

The Kronos semimajor axis is `64.81690 AU`, matching the established
`seorbel`/live-`swetest` output convention. The current Swiss programming-guide
table prints `64.81960 AU`; Moira does not silently mix those variants. The
selected operational convention is pinned by the frozen position matrix, and
any switch is a reviewed model change rather than a rounding substitution.

## 3. Governing Computation

For each source element set Moira:

1. converts the requested finite `jd_ut` (UT1) to the TT coordinate consumed
   by the bound planetary kernel;
2. advances mean anomaly with Gaussian two-body mean motion;
3. solves Kepler's equation and materializes the heliocentric orbital vector
   in the source mean ecliptic/equinox;
4. rotates that vector into ICRF;
5. adds the kernel-derived Sun barycentric state;
6. reduces the result to apparent geocentric true-ecliptic-of-date longitude,
   latitude, and distance using the engine's light-time, deflection,
   aberration, precession, and nutation pipeline; and
7. differentiates the complete returned longitude product symmetrically to
   obtain signed degrees per day and the retrograde state.

The DE kernel supplies only real Earth/Sun observer geometry. It does not
contain, discover, or physically validate the hypothetical body.

## 4. Admitted Names and Result

`UranianBody.HAMBURG` contains exactly:

`Cupido`, `Hades`, `Zeus`, `Kronos`, `Apollon`, `Admetos`, `Vulkanus`, and
`Poseidon`.

`UranianBody.ALL` appends `Transpluto`, for nine public names in total.

`UranianPosition` is immutable and preserves:

- `name`
- `longitude` and `latitude` in degrees
- geocentric `distance_au`
- signed longitude `speed` in degrees per day
- `retrograde`
- derived `sign`, `sign_symbol`, and `sign_degree`
- `body_group` and `source_family`
- `model = "fixed_keplerian_orbit_apparent_geocentric"`
- `frame = "apparent_geocentric_true_ecliptic_of_date"`

## 5. Public Behavior

`uranian_at(name, jd_ut, reader=None)` returns one position.
`all_uranian_at(jd_ut, reader=None)` returns all nine in canonical order.
`list_uranian()` is kernel-free and returns only the canonical names.

Names are case-sensitive. Unknown names raise `KeyError`; non-finite dates
raise `ValueError`. Position calls require an explicit or active planetary
reader. Missing resources fail with the standard `MissingKernelError` rather
than falling back to a linear approximation.

## 6. REST Contract

The `/v1/uranian/position` and `/v1/uranian/bulk` routes must use the
startup-bound engine reader. Responses expose the complete position vessel and
truthful provenance. `spk_kernel_used` is `true` for computed positions and
`false` for the kernel-free catalog call.

Transport must retain these identifiers:

- `body_kind = "hypothetical_body"`
- `school = "Hamburg_Uranian_plus_Transpluto"`
- `model = "fixed_keplerian_orbit_apparent_geocentric"`
- `frame = "apparent_geocentric_true_ecliptic_of_date"`
- `epoch = "per_body_source_epoch"`
- `physical_ephemeris = "DE_kernel_for_Earth_and_Sun_observer_geometry_only"`

It must never imply that the DE kernel provides hypothetical-body states.

## 7. Validation

`tests/unit/test_uranian.py` owns element-family, period-scale, Kepler-equation,
immutability, motion-sign, and public-path invariants.

`tests/artifacts/oracle/uranian_reference_matrix.json` freezes five official
Astrodienst `swetest` snapshots from 1900 through 2026. The corresponding
oracle test covers all nine bodies and longitude, latitude, distance, speed,
and retrograde state. This is explicitly cross-engine corroboration.

The matrix tolerances are product-owned and declared in the artifact:

- longitude: `1e-5°`
- latitude: `1e-6°`
- distance: `2e-7 AU`
- longitude speed: `1e-6°/day`

## 8. Non-Goals and Change Policy

This surface does not provide topocentric positions, sidereal reduction,
midpoint trees, dial interpretation, cosmobiology networks, or physical TNO
ephemerides.

Changes to names, elements, source epochs/equinoxes, orbit propagation,
apparent-place stages, derivative convention, or provenance are
doctrine-sensitive. They require source review and renewal of both invariant
and external-comparator evidence.

## 9. Planetary Picture Profile

`uranian_picture_profile(axis, factors, *, dial_deg=90, orb_deg=1.5,
sensitive_points=())` accepts a zodiac longitude or named `UranianFactor`
as the axis. Each factor carries its name, supplied ecliptic longitude,
and `natal`, `progressed`, `directed`, or `transiting` layer. Callers supply the positions
in a common ecliptic frame. This includes calendar-derived chart positions,
local angles, the Aries Point, or the eight conventional Hamburg bodies.
Names are unique within a layer and can recur in other layers. The function
is also available as `Moira.uranian_picture_profile`.

The result contains the single factors and two-factor midpoint axes that
meet the reference axis within the inclusive orb. Two disjoint terms form
a picture when they also meet each other within the orb. This covers
two-factor contacts, `C = A/B`, and `A/B = C/D`, including four-factor
pictures with no factor at the center. Midpoints are calculated in 360°
before folding to 90°, 45°, or 22.5°. On the 360° wheel, the profile matches
the closer end of the midpoint axis to the reference and retains the
original shorter-arc midpoint. Signed full-circle offsets refer to the
original positions. Signed dial offsets refer to the matched positions.
Admission uses the exact represented inputs before conversion to float for
display. The default 1.5° orb is a Moira setting.

`groups` reports the higher-order constructions from Witte, p. 16. Two
disjoint natal midpoint terms can be joined by a moving factor (five
operands) or a third midpoint (six operands). All three term pairs must
meet the same orb, and each operand is identified by its name and layer.
The result includes the three terms, the widest pairwise orb, and which
terms contain a moving factor.

`uranian_sensitive_point(a, b, c)` constructs `(A + B − C) mod 360` and
keeps its three operands. Pass formulas with `sensitive_points` to see which
ones the reference axis reaches. The calculator uses the supplied layers as
evidence for each picture and formula.
[Witte, *Das Planetenbild*, pp. 15–16](https://www.astrax.de/pdf/31_Das%20Planetenbild_1924%20AstrBlaetter%2015-19.pdf#page=2) ·
[Rudolph, *17 Gesetze für Planetenbilder*, rules 13–16](https://witte-verlag.com/hamburger-hefte/datenbank/823-17-gesetze-fuer-planetenbilder.html)

```python
from moira import UranianFactor, uranian_picture_profile, uranian_sensitive_point

sun = UranianFactor("Sun", 10)
moon = UranianFactor("Moon", 50)
mercury = UranianFactor("Mercury", 30)
directed_mc = UranianFactor("MC", 120.25, "directed")
transiting_cupido = UranianFactor("Cupido", 300.25, "transiting")

profile = uranian_picture_profile(
    directed_mc, [sun, moon, mercury, transiting_cupido],
    dial_deg=90, orb_deg=0.25,
    sensitive_points=[uranian_sensitive_point(sun, moon, mercury)],
)
```

The legacy midpoint, picture, and weighting functions admit `MC` in the
`extended` set and keep its canonical spelling for case-insensitive input.

### Sum and difference pictures

`uranian_sum_difference_profile(axis, factors)` finds sums and ordered
differences around a fixed axis. The axis can be a longitude, a layer-qualified
`UranianFactor`, or a `UranianSumDifferencePoint` that supplies the first side
of an equation. Each hit retains the two factors and their layers, the
reference longitude, and the signed full-circle and dial offsets. The profile
is available through `Moira.uranian_sum_difference_profile`.

For reference longitude `R`, the sum is `A + B − R` and the difference is
`R + A − B`. Both wrap to 360° before matching. The Aries reference uses
`R = 0°` and gives the familiar `A + B` and `A − B`. `reference="witte_earth"`
uses the column convention in Witte’s 1922 Earth-year tables. The second
factor is placed on 0° Capricorn, 0° Cancer for Moon, or 0° Libra for the
lunar node identified by `node_name` (default `"Mean Node"`). For example,
his printed Venus and Jupiter give `Capricorn + Venus − Jupiter` at
2°09′ Pisces. The historical Moon and Node columns can produce different
full-circle sums when the operands are swapped. Both are returned when
their references differ. Distinct-factor differences retain both orders
even when they coincide on a folded dial. Self-pairs retain both operand
occurrences. [Witte, *Das Jahreshoroskop der Erde*, pp. 50–52](https://www.astrax.de/pdf/13_Das%20Jahreshoroskop%20der%20Erde%201922.pdf#page=5) ·
[Kröncke, *Summen, Differenzen, Halbsummen*, pp. 14–15](https://www.astrax.de/pdf/KEN2011_07_02.07%2CSum%2CDiff%2CHalbs.pdf#page=14)

The dial and inclusive orb apply to the full expressions. The defaults
are Moira’s 22°30′ dial and 1° orb. Witte’s Oppau worked equation gives
`Mars + MC = Uranus + ASC`, also written as `Mars − Uranus = ASC − MC`.
Using his printed positions, the residual is 49′ on the 90°, 45°, and
22°30′ dials. [Witte, *Das Verhältnis der sensitiven Punkte zu einander*, pp. 149–151](https://www.astrax.de/pdf/16_Das%20Verhaeltnis%20der%20sensitiven%20Punkte%20zueinander.pdf#page=5)

```python
from fractions import Fraction
from moira import UranianFactor, UranianSumDifferencePoint, uranian_sum_difference_profile

mars = UranianFactor("Mars", 151 + Fraction(9, 60))
mc = UranianFactor("MC", 118 + Fraction(55, 60))
uranus = UranianFactor("Uranus", 336 + Fraction(51, 60))
asc = UranianFactor("ASC", 202 + Fraction(24, 60))
axis = UranianSumDifferencePoint(mars, mc, "sum")
profile = uranian_sum_difference_profile(axis, [uranus, asc], dial_deg=90, orb_deg=Fraction(49, 60))
```

### Automatic axis discovery

`uranian_discover_axes(factors, *, pairs=None, dial_deg=90, orb_deg=1.5,
min_terms=2)` returns every maximal group of terms within a common dial arc.
It generates unordered half-sums including A/A. The optional `pairs`
argument limits the search to selected operand pairs. A factor may
participate in several terms, and A/A keeps both operand occurrences.

The discovered axis is the midpoint of the extreme terms on the enclosing
arc. Witte gives this construction for two half-sums. Moira extends it to
more terms using an inclusive radius of `orb_deg` per term, so the total
spread can be up to twice the orb. The radius is smaller than one quarter
of the dial to keep the arc within an open semicircle. Discovery works
across the zero seam and returns maximal arcs independently, so a chain of
nearby terms can't combine endpoints that exceed the allowed spread.
Each result retains its dial center, spread, original and matched
longitudes, distinct factor count, and total operand count. On the full
wheel the two ends of a distinct-factor midpoint can support different
axes. A/A contributes the direct factor.

The 1925 worked example is replayed from the printed radix positions and
solar arc. The directed Sun and Saturn and the natal Jupiter and Saturn
give an inferred center of 10°22′45″ Cancer/Capricorn, which rounds to
the printed 10°23′. [Witte, *Direktionen und Planetenbilder*, p. 53](https://www.astrax.de/pdf/44_Direktionen%20und%20Planetenbilder.pdf#page=3) ·
[Witte’s input positions and solar arc, pp. 35–36](https://www.astrax.de/pdf/26_Der%20progressive%20Meridian%20waehrend%20eines%20Jahres.pdf#page=2)

## 10. Hamburg House Profile

`uranian_house_profile(longitudes, obliquity_deg=..., node_name="Mean Node")`
uses supplied tropical longitudes for the Sun, Moon, MC, Ascendant, and
selected ascending lunar node. The six frames come back in Lefeldt's
order. Earth, MC, and Moon anchor house 10. Sun anchors house 4, and
Ascendant and Node anchor house 1. The overlay rotates each tenth cusp
onto 0° Cancer. Each cusp starts its house. Membership compares the original
coordinates before rounding the cusps and placements for display.
`MC + 180°` defines the equatorial Meridian's fourth cusp. Aligned
longitudes are normalized to the half-open range [0°, 360°).
`placements_in_house(n)` gathers the placements across the frames.
`picture_profile(n, axis_deg)` uses the gathered unique factors at their
original zodiacal longitudes for the midpoint calculation.

`discover_pictures(n)` finds complete equations from those same occupants
without requiring an axis. Orb comparisons use the original normalized
factor longitudes, with equality included at the cutoff. Each
`UranianHousePicture` returns the discovered axis and all contributing
placements across the six frames. An optional `pairs` argument takes
two-element sequences of nonempty factor names to restrict discovery or
replay a published selection. For example, the first-house equation in the WSL
worked example consists of Sun/Apollon, Mars/Cupido, Neptune/Neptune,
and Apollon/Poseidon. The four half-sums have six distinct factors, eight
operand occurrences, and a 1°06′ spread on the 22°30′ dial. The complete
replay preserves Poseidon's placements in both the Meridian and Ascendant
first houses. Automatic discovery can also return larger groups containing
the published terms. [Kröncke’s worked equation, p. 4](https://www.astrax.de/pdf/WSL_Anleitg_Haeuser-Ordnung.pdf#page=4)

The default Meridian chart follows Witte's 30° divisions in right ascension
and projects their intersections onto the ecliptic. His published natal
Meridian cusps are reproduced within one arcminute. Kröncke's WSL example
gives a different MC column. The explicit `meridian_method="equal_ecliptic"`
reproduces all 132 placements across the six columns. The equatorial method
differs for four entries in that MC column (Node, Hades, Zeus, Apollon).
The five other frames divide the ecliptic into 30° houses in both modes.
[Witte, *Die Häuser des Geburtsmeridians*, p. 56](https://www.astrax.de/pdf/38_Die%20Haeuser%20des%20Geburtsmeridians_1924_AstrBlaetter_55-60.pdf#page=3) ·
[Witte’s natal cusp table, pp. 35–36](https://www.astrax.de/pdf/26_Der%20progressive%20Meridian%20waehrend%20eines%20Jahres.pdf#page=2) ·
[Lefeldt, *Methodik I*, pp. 30–31, and Kröncke’s worked table](https://www.astrax.de/pdf/WSL_Anleitg_Haeuser-Ordnung.pdf)

### Lefeldt’s house reflections

Call `profile.house_reflections()` for all six wheels or
`profile.house_reflections("ascendant")` for one wheel. Each
`UranianHouseReflection` gives the active and receiving house numbers,
both houses’ original placements, the Meridian method, and the source.
The rows follow the profile’s wheel order, then ascending active house.
Empty houses retain their rows. A self-reflection returns the same
placements on both sides.

The arrows give the active-to-receiving direction in Lefeldt’s scheme.
Kröncke illustrates the pairings on a 30° wheel by placing cusp four
(the 0° Capricorn mark) on the comparison factor and reading the base
anchor’s house on that wheel. `house_reflections()` uses the fixed house
numbers of the published plate and attaches the occupants from the
profile’s cusp calculation. [Kröncke, *Grundstrukturen der Astrologie*, pp. 73–76, after Lefeldt, *Methodik I*, pp. 132–133](https://www.astrax.de/pdf/AstrologieGrundstrukturen.pdf#page=75)

The Meridian method can change the occupants of a pair. With MC at 0°,
Jupiter at 119°, and obliquity 23.45°, Jupiter is in house 1 on the
equal-ecliptic Meridian wheel and in house 2 on the equatorial Meridian
wheel. The plate pairs those houses with 12 and 11 respectively. MC is
in house 12 on Jupiter’s separate planet-centered wheel. A reciprocal
calculation can also differ from the plate at an exact cusp of an equal
wheel, where each cusp starts its house.

| Wheel | Active → receiving |
| --- | --- |
| Earth (Aries Point) | 1→9, 2→8, 3→7, 4→6, 5→5, 11→11, 12→10 |
| Meridian (MC) | 1→12, 2→11, 3→10, 4→9, 5→8, 6→7 |
| Sun | 1→6, 2→5, 3→4, 10→9, 11→8, 12→7 |
| Ascendant | 2→2, 3→1, 4→12, 5→11, 6→10, 7→9, 8→8 |
| Moon | 1→12, 2→11, 3→10, 4→9, 5→8, 6→7 |
| Node | 2→2, 3→1, 4→12, 5→11, 6→10, 7→9, 8→8 |

The regression tests also replay Kröncke’s Jupiter constructions on
30° wheels, placing Jupiter in each house of the illustrated pair in
turn and checking the reciprocal placement. [Earth](https://astrologiewslforum.astrax.de/viewtopic.php?t=23) ·
[Meridian](https://astrologiewslforum.astrax.de/viewtopic.php?t=26) ·
[Sun](https://astrologiewslforum.astrax.de/viewtopic.php?t=27) ·
[Ascendant](https://astrologiewslforum.astrax.de/viewtopic.php?f=50&t=28) ·
[Moon](https://astrologiewslforum.astrax.de/viewtopic.php?t=29) ·
[Node](https://astrologiewslforum.astrax.de/viewtopic.php?t=32)

Kröncke’s Carter examples illustrate these arrows with Saturn (Meridian
and Ascendant), the Sun (Earth), Pluto (Sun), Mars (Moon), and Kronos
(Node). The Earth, Sun, and Node labels also reproduce from the printed
coordinates. The ordered house numbers below give the comparison factor’s
house in the base wheel, followed by the base anchor’s house in the
comparison wheel. [Carter’s coordinates, p. 37](https://www.astrax.de/pdf/AstrologieGrundstrukturen.pdf#page=37) ·
[Worked examples, pp. 76–94](https://www.astrax.de/pdf/AstrologieGrundstrukturen.pdf#page=76)

| Wheel and comparison factor | Worked labels | Calculated from p. 37 |
| --- | --- | --- |
| Meridian / Saturn | 1, 12 | 2, 11 |
| Ascendant / Saturn | 1, 3 | 2, 2 |
| Moon / Mars | 1, 12 | 12, 1 |

The lower caption in the Earth diagram on p. 83 gives house 3 for Aries
Point in the Sun wheel. The callout in the same diagram, the worked
procedure on p. 82, and the coordinates give house 9. [Earth worked example, pp. 82–83](https://www.astrax.de/pdf/AstrologieGrundstrukturen.pdf#page=82)

One sentence in the Node example on p. 92 gives house 12. Its preceding
calculation, the arrow direction, and pp. 93–94 give house 3, consistent
with the Node plate’s 3→1 arrow. [Node worked example, pp. 92–94](https://www.astrax.de/pdf/AstrologieGrundstrukturen.pdf#page=92)

### Planet-centered houses and cross-house axes

`profile.planet_house_frame("Uranus")` uses Uranus as the start of the
fourth house and divides the ecliptic into 30° houses. Aries Point, MC,
Sun, Ascendant, Moon, and the selected lunar node use their existing
Earth, Meridian, Sun, Ascendant, Moon, and Node wheels. This preserves
the chosen Meridian policy. Cusps start their houses and membership uses
the original coordinates before display rounding.
For older saved profiles, the node wheel identifies the selected node
when exactly one eligible factor occupies its anchor. If two eligible
factors share that position, rebuild the profile with the original
`node_name` for searches that rely on their node-wheel role or WSL order.
[Witte, *Die Häuser der Planeten*, pp. 119–121](https://www.astrax.de/pdf/41_Die%20Haeuser%20der%20Planeten_1924%20AstrBlaetter%20119-121.pdf#page=3)

`profile.search_cross_house_axes(n)` uses the occupants of house `n`
across the six wheels to form seed half-sums. It searches all chart
half-sums around each fixed seed. The seed result retains every placement
of its operands in house `n`. Each match returns its term, the operands'
six-wheel placements, and the second operand's placement in the first
operand's wheel. For example, `MO/MA04` puts Mars in the Moon's fourth
house. The seed itself can also appear as a labeled match with its own
relative placement.

Automatic pairs follow the WSL factor order, including self-pairs. Extra
factors follow the WSL factors in name order. Optional `seed_pairs`
and `pairs` restrict the two stages independently. They preserve the
supplied pair orientation, so explicitly reversing the operands can
change the house label while keeping the same midpoint. Admission uses
the inclusive distance from the seed on the selected dial. On the
360° wheel, a distinct pair supplies both ends of its midpoint axis as
a seed or as a candidate. A self-pair supplies one longitude. Each match
records its seed end as `seed_longitude_deg` on the full zodiac circle
and measures its residual from that end. Each ordered candidate appears
once per seed. When distances tie, the shorter-arc seed end is used.

```python
from fractions import Fraction

# profile is built from Kröncke's printed longitudes with equal-ecliptic MC houses.
axis, = profile.search_cross_house_axes(
    8, seed_pairs=(("Uranus", "Admetos"),), orb_deg=Fraction(71, 60),
)
for match in axis.matches:
    first, second = match.term.factors
    print(first.name, second.name, match.relative_placement.house)
```

Kröncke's eighth-house example uses Uranus in Node house 8 and Admetos
in Meridian house 8 to seed the search. The six printed matches include
`NE/PO05`, which lies 1°09′30″ from the seed on the 22°30′ dial using
his printed longitudes. The default 1° orb excludes that term. The replay
uses the WSL manual's documented 1°11′ setting. The worked example does
not state which setting was used. The unrestricted search can return
additional matches beyond the six selected for publication.
[Kröncke’s worked equation, p. 4](https://www.astrax.de/pdf/WSL_Anleitg_Haeuser-Ordnung.pdf#page=4) ·
[WSL’s documented orb setting, p. 18](https://www.astrax.de/pdf/WSL_3WinProgramme.pdf#page=18) ·
[Kröncke’s 1° orb rule, p. 8](https://www.astrax.de/pdf/KEN2011_03_Mathe.Astro.pdf#page=8)

## 11. Four-Layer Forecast and Activation Search

`uranian_forecast_profile(natal_jd_ut1, target_jd_ut1, latitude_deg, longitude_deg)`
returns separate natal, progressed, directed and transiting factor tuples.
The progression uses Kröncke's index clock. The Greenwich mean sidereal
time difference between the birth and event midnights supplies the
fractional ephemeris day, and the elapsed tropical years unwrap the
completed revolutions. A uniform ecliptic arc from natal Sun to progressed
Sun directs every radix factor. Transits use the actual event instant.
The zodiacal positions are tropical apparent longitudes of each layer's
date. `event_location=(latitude, longitude)` can place the progressed and
transiting angles at the event site. By default the picture search uses the
progressed MC, the 22°30′ dial, and Moira's configurable 1° orb.
[Kröncke, *Prognose Ablauf*, pp. 5–6, 9–10](https://astrax.de/pdf/KEN2010_03_Prognose_Ablauf.pdf) ·
[Kröncke’s index-clock derivation](https://astrologiewslforum.astrax.de/viewtopic.php?t=50)

`uranian_activation_search` scans one moving factor or a two-factor midpoint
against a fixed longitude, picture-profile axis, axis term, or sensitive
formula. It returns exact passes with motion, plus connected orb windows
whose entry and exit can be clipped by the requested bounds. The search
interpolates the index epoch between successive days at the natal UT1
clock for the progressed and directed tracks. Only the selected movers
contribute to the phase, including when one of the local angles is used.
It resolves motion on the
full circle before checking equivalent dial targets. For moving midpoints
it uses twice the midpoint longitude as the continuous angular phase.
Orb windows require a sampled point within the requested orb. The finite
adaptive scan reports coverage, evaluation count, and any unresolved
crossing or budget exhaustion. For example, a rapid high-latitude Ascendant
sweep can exceed the angular precision supported by representable UT1
times. `complete` means completion of the finite scan. The source supplies
the chart construction and dial geometry. Window boundaries and scan policy
are Moira conventions.

## 12. Personal Daily Horoscope

`uranian_personal_daily_horoscope(natal_jd_ut1, target_jd_ut1, latitude_deg, longitude_deg)`
implements Witte's 1921 personal-meridian calculation. The natal meridian
in right ascension receives two mean sidereal arcs. The first transfers
the actual civil-day offset from the birthday in the event year into the
reference ephemeris. For a February 29 birth in a common event year,
March 1 supplies that year's anniversary. The second arc compares the
symbolic progressed day with the birth date. The default reference year
is Witte's 1919 in common event years and 1920 in leap event years or for
February 29 births. An explicit reference year still uses the actual
civil-day offset. The result also gives the
ecliptic MC, the Ascendant at the birthplace, and Witte's separate solar
shortcut for the MC. The transit factors are calculated at the natal UT1
clock on the target day.
[Witte, *Das Tageshoroskop mit dem persönlichen Meridian*, pp. 108–110](https://www.astrax.de/pdf/07_Das%20Tageshoroskop%20mit%20dem%20pers%20Meridian.pdf#page=2)

The timing functions accept an explicit or active planetary reader. The
`Moira` methods bind the engine's reader. The house and supplied-picture
workflows require no planetary kernel.

```python
from moira import Moira
from moira.julian import jd_from_datetime, utc_to_ut1

# birth and event are timezone-aware datetime values.
birth_jd = utc_to_ut1(jd_from_datetime(birth))
event_jd = utc_to_ut1(jd_from_datetime(event))
moira = Moira()
forecast = moira.uranian_forecast_profile(birth_jd, event_jd, 52.5, 13.5)
daily = moira.uranian_personal_daily_horoscope(birth_jd, event_jd, 52.5, 13.5)
contacts = moira.uranian_activation_search(
    forecast.picture_profile, ("Mars",), event_jd, event_jd + 30,
    natal_jd_ut1=birth_jd, latitude_deg=52.5, longitude_deg=13.5,
)
```

## 13. Earth Year Chart

`uranian_earth_year_chart(year, longitude_deg=0)` casts Witte’s Earth Year
at the tropical Sun’s direct entry into Capricorn. The year is named for
the Gregorian year following the opening ingress, so the 1922 chart
opens in December 1921. The returned interval is `[start_jd_ut1,
end_jd_ut1)`, ending at the next Capricorn ingress. Each boundary is
the first representable UT1 sample at or beyond 0° Capricorn. The fixed Earth
wheel has 30° houses beginning at 0° Libra for house 1, 0° Capricorn for
house 4, 0° Aries for house 7, and 0° Cancer for house 10. The Sun is
placed exactly on the fourth cusp. The result also keeps the numerical
Sun sample at the ingress. [Witte, *Das Jahreshoroskop der Erde 1922*, pp. 48–52](https://www.astrax.de/pdf/13_Das%20Jahreshoroskop%20der%20Erde%201922.pdf#page=2)

For the local Meridian, add east-positive geographic longitude to
Greenwich apparent sidereal time, then project that right ascension
onto the ecliptic using true obliquity. The local MC supplies Witte’s
monthly Moon target and the opposite IC supplies his local solar target.
`chart.at_longitude()` recalculates these local angles with the same
ingress and Earth wheel. [Witte’s Berlin example, p. 50](https://www.astrax.de/pdf/13_Das%20Jahreshoroskop%20der%20Erde%201922.pdf#page=4)

The default factors are the Aries Point, the Sun through Pluto, and the
mean lunar node and its antipode. An explicit `factors` list can select
the true node or Moira’s Hamburg bodies. The Sun is always included and
each selected north node contributes its corresponding south node.
Call `Moira.uranian_earth_year_chart()` to use the engine’s reader.

Witte prints Greenwich right ascension at **230°02′** and Berlin longitude
at **13°24′ E**. Their sum projects to his printed **5°21′ Sagittarius**
within one arcminute. The adjacent sidereal clock value of **15h22m09s**
converts to **230°32′15″**. With DE441, Moira finds the ingress on
December 22, 1921 at about **09:07:23 UT1**, with Berlin’s MC at about
**2°41′ Sagittarius**. The house placements in Witte’s printed chart
reproduce. The Moon’s modern longitude at ingress is about 7.3′ earlier
than the printed position. At the historical time of about 09:20:36,
the Moon reproduces to within one arcminute. [Printed clock, Berlin calculation, and chart, p. 50](https://www.astrax.de/pdf/13_Das%20Jahreshoroskop%20der%20Erde%201922.pdf#page=4)

```python
from moira import Moira

moira = Moira()
berlin = moira.uranian_earth_year_chart(1922, longitude_deg=13.4)
greenwich = berlin.at_longitude(0)
```

## 14. Witte’s Lunar Timing

### Synodic lunation

`uranian_synodic_lunation(natal_jd_ut1, ordinal=0)` uses the directed
natal Moon–Sun elongation. Each return to that elongation begins a
symbolic life year. Ordinal 0 starts at birth, so Witte’s 63rd lunation
has ordinal 62. Each result includes both boundaries, the Sun and Moon
at those boundaries, and the interior 30° phase contacts. A natal
elongation exactly on a twelfth aspect owns that contact at the cycle
boundaries. [Witte, *Die Synodische Lunation*, pp. 52–55](https://www.astrax.de/pdf/14_Die%20Synodische%20Lunation.pdf#page=3)

The recurring life-year fraction for each aspect comes from the Moon’s
travel to that aspect in the first lunation divided by its travel over
the complete first lunation. Both distances include any full-circle
passage. Later cycles provide their own ephemeris positions at those
aspects and keep the original fractions. This applies Witte’s lunar
travel formula with computed arcs and extends the first aspect’s
calculation to all twelfth aspects. His published calendar distributes
the later contacts using approximate 30- and 31-day steps. [Witte, *Die Profektion und die Lunation*, pp. 85–89](https://www.astrax.de/pdf/15_Die%20Profektion%20und%20die%20Lunation.pdf#page=3)

### Lunation-based profection

`uranian_lunation_profection(natal_jd_ut1, target_jd_ut1, latitude_deg,
longitude_deg)` selects the life year at the UT1 birthday clock and uses
March 1 for a February 29 birthday in a common year. The target’s
fraction within that year locates the neighboring phase dates. The
calculator interpolates lunar travel between their corresponding
ephemeris contacts and solves for that Moon longitude. This yields
the symbolic epoch and Moon, which Witte treats as the symbolic
Meridian. The symbolic Sun minus natal Sun is the profection arc
applied to the selected radix factors. [Witte’s interpolation and arc, pp. 86–88](https://www.astrax.de/pdf/15_Die%20Profektion%20und%20die%20Lunation.pdf#page=4)

For Witte’s Wilhelm II example, DE441 reproduces the first cycle’s
approximately 390° of lunar travel and the conjunction on February 7,
1864 in the 63rd cycle. Its first-cycle lunar-travel fraction maps to
April 11, 1921 UT1. Witte’s rounded calendar gives April 10. At the
birth clock on April 11 the computed profection arc is about **11°19′**.
Witte prints **11°26′** in his worked calculation. [Witte’s worked example, pp. 53–55](https://www.astrax.de/pdf/14_Die%20Synodische%20Lunation.pdf#page=3) ·
[Kröncke’s transcription of the radix, p. 2](https://www.astrax.de/pdf/KEN2010_01_Diff-werd-Halbs.pdf#page=2)

### Daily lunar chart

`uranian_daily_lunar_chart(jd_ut1, latitude_deg, longitude_deg)` returns
Witte’s five house wheels at the event. Read the Sun in Earth houses,
the Moon in Sun houses, the place in Moon houses, the planets and MC in
place (Ascendant) houses, and the planets and place in Meridian houses.
The Meridian uses projected equatorial divisions. The ecliptic place
factor is `ASC − 90°`. The aligned placements put Sun on Capricorn,
Ascendant on Libra, MC on Cancer, and Moon on Cancer in their respective
wheels. [Witte, *Das Lunarhoroskop eines Tages*, pp. 187–188](https://www.astrax.de/pdf/43_Das%20Lunarhoroskop%20eines%20Tages%201924%20AstrBlaetter%20187-188.pdf#page=2)

The two Earth projections apply the rotations from Moon to Cancer and
from Cancer to Moon. Their mirrors use the Cancer–Capricorn axis. The
two solar projections put Moon opposite Sun and Sun opposite Moon.
Their mirrors use the solar meridian, applying Witte’s fixed reference
axis construction to the solar comparison. Each point retains its
original, projected, and mirror longitudes. The 1924 tables in
*Vergleichende Astrologie* provide checks for the three printed wheel
rotations and the example mirror point. [Witte’s reciprocal rotation tables](https://www.astrax.de/pdf/33_Das%20Tageshoroskop_AstrBlaetter_1924_26-28.pdf#page=3) ·
[Witte’s comparison tables, pp. 138–139](https://astrax.de/pdf/42_Vergleichende%20Astrologie%201924%20AstrRundschau%20137-140.pdf#page=3)

All three workflows accept UT1 Julian dates and are available as methods
on `Moira`, which supplies the engine’s planetary reader.

## 15. Witte’s Birth-Time Rectification

### Search a birth window with event equations

`uranian_birth_time_rectification` compares trial births at one location
across a window of up to one UT1 day. Witte first used selected contacts
to estimate the natal Moon, then compared directed contacts to estimate
the Ascendant and check the angles. The caller supplies the recorded
events and the hypotheses to test. Each hypothesis specifies a date, the
factors on both sides, their chart layers, a target angle, a dial, and
an orb. Factors may repeat, as when Witte compared a sum with twice the
natal Ascendant. [Witte’s Altona example, pp. 9–13](https://www.astrax.de/pdf/11_Die%20Bestimmung%20der%20unbekannten%20Geburtszeit.pdf#page=2) ·
[Witte’s July 25, 1929 study-night transcript](https://astrologiewslforum.astrax.de/viewtopic.php?t=464#p982)

The search tests `sum(left) − sum(right) = angle` modulo the selected
dial. The orb applies to the full sums. Use the 180° dial for doubled
positions being compared on a 90° dial. Natal and progressed angles use
the birthplace. Event transits use an explicitly supplied event location
or the birthplace by default. For the symbolic epoch, Moira uses one
ephemeris day per UT1 birthday year, interpolated by the fraction of the
actual year. Solar-arc directions advance the natal factor by the
progressed Sun’s travel from the natal Sun. The Aries Point stays fixed.

Each equation returns its exact times, inclusive orb windows, and
finite scan status. Trial births include the search endpoints, exact
contacts, and each orb window’s edges and midpoint. Each trial includes
the natal Moon, Ascendant, and Midheaven, with a residual for every
equation so callers can assess agreement across events. A constant
equation can cover the whole search window. The initial step is at most
five minutes. The scan subdivides further when the component motions
would obscure turns in the summed angle. Orb windows and candidate
flags use the same inclusive comparison on the computed positions.
Root and edge times have numerical tolerance. With zero orb, a
numerically refined contact yields a point window only if its sampled
positions satisfy the equation exactly. A scan that exhausts its budget
or cannot resolve an edge reports incomplete coverage.

```python
from moira import Moira, UranianRectificationEquation, UranianRectificationOperand
from moira.julian import julian_day

asc = UranianRectificationOperand("ASC")
separation = UranianRectificationEquation(
    "Separation of the parents",
    julian_day(1911, 11, 11, 12),
    left=(UranianRectificationOperand("Moon", "directed"),
          UranianRectificationOperand("Uranus", "transiting")),
    right=(asc, asc),
    dial_deg=180,
    orb_deg=0.25,
)
result = Moira().uranian_birth_time_rectification(
    julian_day(1902, 4, 23, 14), julian_day(1902, 4, 23, 15),
    53.55, 10.0, (separation,),
)
birth = result.contacts[0].exact_jd_ut1[0]
```

For Altona on October 11, 1873, DE441 places the two Ascendant contacts
at **09:32:24** and **09:32:35 UT1**. Witte’s printed **21:33 Greenwich**
uses the astronomical day beginning at noon and corresponds to 09:33
on the civil clock. The example uses noon UT1 for the two date-only
events. Their separate lunar contacts occur around 07:22 and 09:10 UT1.
For Emma Adel in Hamburg on April 23, 1902, the doubled Ascendant equation
gives **14:39 UT1**, matching Witte’s **15:39 Central European Time**
to within one second. [Printed Altona calculations, pp. 10–12](https://www.astrax.de/pdf/11_Die%20Bestimmung%20der%20unbekannten%20Geburtszeit.pdf#page=3) ·
[Printed Hamburg calculation](https://astrologiewslforum.astrax.de/viewtopic.php?t=464#p982)

### Infer the natal Sun from recurrences of progressed aspects

`uranian_rectification_solar_estimate` takes selected groups of
progressed Sun longitudes and associated event solar arcs as
`UranianRectificationSolarWitness` objects. It subtracts each group’s
mean event arc from its mean progressed Sun, then averages the implied
natal Suns with equal group weight. Groups may cross Aries. A group’s
longitudes or arcs must admit an unambiguous span shorter than 180°.
To turn the estimate into a trial birth, use it as the target angle of a
360° equation with the natal Sun alone on the left. Witte’s five Altona
groups give **18°06′ Libra** at the printed precision when using the
stated 18°02′ Scorpio mean for the wedding group. Moira keeps fractional
arcminutes through the intermediate means. Group membership and any
transit confirmations are supplied by the caller. [Witte’s recurrence method and worked arithmetic, pp. 14–17](https://www.astrax.de/pdf/11_Die%20Bestimmung%20der%20unbekannten%20Geburtszeit.pdf#page=7)

## 16. Witte’s Progressive Year Horoscope

`uranian_progressive_year_horoscope(natal_jd_ut1, year, latitude_deg,
longitude_deg)` opens a personal progressive year at the real Sun’s
Capricorn ingress in December of `year - 1`. The closing ingress belongs
to the following year. Both boundaries use the first representable UT1
epoch at which the computed Sun reaches or exceeds 270° in the crossing
bracket. The opening must be on or after birth. An opening at birth
uses the exact radix and a zero solar arc. An optional `target_jd_ut1`
selects an event within that interval. The dates and clocks are UT1.
[Witte, *Das progressive Jahreshoroskop*, pp. 37–40](https://astrax.de/pdf/37_Das%20progressive%20Jahreshoroskop_1924_AstrBlaetter_37-40.pdf#page=2)

For births in the Greenwich morning, Witte’s constant takes the civil
date’s Greenwich noon reading and subtracts the sidereal arc from the
preceding noon to birth. Moira carries those two tabular readings
continuously through the afternoon by interpolating to the next civil
date’s pair. For the event’s month and day, subtract the constant from
Greenwich noon sidereal time on the natal-year calendar and take the
result modulo one revolution. Witte reads that fraction as the progressed
clock after Greenwich noon. Moira counts one ephemeris day per birthday
year to select the date. For a historical table that names a different
birth day, `birth_table_noon_jd_ut1` supplies its Greenwich noon and
sets the date origin independently of the recorded birth instant.
February 29 uses an interpolation between the surrounding noon readings
when absent from the natal-year calendar. The event’s actual clock
controls its transits. [Witte, *Berechnung einer Konstante für Tage des progressiven Horoskops*, pp. 183–184](https://astrax.de/pdf/24_Berechnung%20e%20Konstanten%20f%20Tage%20d%20progr%20Horoskops.pdf#page=3)

In Witte’s 1870 example, astronomical January 13 at 14h34m after
Greenwich noon is January 14 at 02:34 UT1. Supply January 13
at 12:00 UT1 as `birth_table_noon_jd_ut1`. For the December 18,
1895 event the chart gives **February 8, 1870 at 00:48:59 UT1**.
Witte’s February 7 at 12h49m01s after noon converts to **February 8
at 00:49:01 UT1**. The printed sidereal terms add to 34h40m44s,
or **10h40m44s** after reduction, about one hour below his printed
total. [Witte’s ephemeris date and clock arithmetic, p. 184](https://astrax.de/pdf/24_Berechnung%20e%20Konstanten%20f%20Tage%20d%20progr%20Horoskops.pdf#page=4)

The result includes the opening, a Greenwich-noon reference when that
noon lies within the year, and the optional event. The reference uses
the first Greenwich noon at or after the daily index wraps, paired
with the exact ephemeris noon used for the table. Each
moment places the transits in equatorially projected Meridian houses
anchored to the progressed local MC. It also returns the progressed
positions in the fixed Earth houses and in Sun houses, with the
progressed Sun on the fourth cusp. Following Witte’s daily-chart
tables, the reciprocal rotations take the progressed Sun to
0° Capricorn and 0° Capricorn to the progressed Sun. Both sets are
reflected about the Cancer–Capricorn axis. The solar shortcut advances
the natal MC by the solar arc and the transiting Sun’s displacement
from the natal Sun. The two Meridian values are available separately.
[Witte, *Das Tageshoroskop*, pp. 26–28](https://astrax.de/pdf/33_Das%20Tageshoroskop_AstrBlaetter_1924_26-28.pdf#page=2) ·
[Witte’s shortcut and Strindberg calculations, pp. 39–40](https://astrax.de/pdf/37_Das%20progressive%20Jahreshoroskop_1924_AstrBlaetter_37-40.pdf#page=4)

For August Strindberg, Witte separately gives 08:00 in Stockholm on
January 22, 1849. The replay uses local mean time with longitude
18°04′ E and latitude 59°20′ N. The 1912 year opens on December 22,
1911, the date used in the check on p. 40. DE441 gives the progressed
Sun at opening as **5°26′ Aries** and the solar arc as **63°13′**.
The indexed reference is April 11, 1912, paired with March 26, 1849
at Greenwich noon. Its progressed Sun and Moon are **5°44′ Aries**
and **1°22′ Taurus**. With the May 14 death date sampled at noon UT1,
the clock maps to **14:12 UT1** on March 26, 1849. Witte gives
**14:08**. The local progressed MC is **27°21′ Taurus** against his
**27°22′**. [Witte’s birth data and event, *Das Erdhoroskop*, p. 205](https://astrax.de/pdf/28_Das%20Erdhoroskop.pdf#page=5) ·
[Printed year and event calculation, pp. 38–40](https://astrax.de/pdf/37_Das%20progressive%20Jahreshoroskop_1924_AstrBlaetter_37-40.pdf#page=3)

Witte’s printed natal MC of 2°50′ Sagittarius gives his opening
shortcut of **3°50′ Capricorn** using the printed solar arc. The
08:00 Stockholm replay gives a natal MC of **3°32′ Sagittarius**,
an opening solar shortcut of **4°32′ Capricorn**, and a sidereally
calculated opening MC of **3°13′ Capricorn**. At the April 11 noon
reference, the computed MC is **23°39′ Aries**. Witte’s approximation
using 79 calendar days gives **25°21′ Aries**.
[Witte’s approximate Meridian checks, pp. 39–40](https://astrax.de/pdf/37_Das%20progressive%20Jahreshoroskop_1924_AstrBlaetter_37-40.pdf#page=4)

```python
from moira import Moira
from moira.julian import julian_day

longitude = 18 + 4 / 60
birth = julian_day(1849, 1, 22, 8 - longitude / 15)
chart = Moira().uranian_progressive_year_horoscope(
    birth, 1912, 59 + 20 / 60, longitude,
    target_jd_ut1=julian_day(1912, 5, 14, 12),
)
```

## 17. Witte’s Solar-Arc Declination Parallels

`uranian_solar_arc_declination_parallels(natal_jd_ut1, target_jd_ut1)`
advances each natal ecliptic longitude by the progressed Sun’s travel
from the natal Sun. Each factor keeps its signed natal ecliptic latitude.
Its directed declination is then calculated with natal true obliquity.
The dates use UT1. The day-for-year key uses one ephemeris day per
birthday year with interpolation across the actual year. Supply
`natal_location=(latitude, longitude)` to include MC and ASC in the
default selection. [Witte, *Leichte Berechnung der Deklinationen von vorgeschobenen Planeten*, pp. 57–58](https://astrax.de/pdf/03_Leichte%20Berechnung%20der%20Deklination.pdf#page=3)

Each directed position is compared with the natal declinations, including
its own radix. A parallel compares equal signed declinations within the
same hemisphere. A contra-parallel compares opposite signed declinations
of equal magnitude. Two equatorial points can form a parallel. The
matching orb is inclusive and defaults to Moira’s 1°. The caller may set
a tighter orb. The solstice longitudes use the exact signed sums or
differences of latitude and obliquity, folded at the celestial poles.
`uranian_declination_parallels_from_geometry` takes
`UranianDeclinationFactor` objects, an explicit solar arc, and an explicit
obliquity. A supplied natal declination, such as a value from a printed
table, supplies that factor’s contact target. Pass a `Fraction` for a
tabulated declination or an orb expressed in exact arcminutes. Contact
admission uses these values before rounding the reported angles and orbs
to floats. Directed declination comes from rotating the directed ecliptic
coordinates.

`uranian_solve_declination_arcs` inverts Witte’s spherical relation for
one factor and one signed target declination. It returns the distinct
forward arcs over one revolution, including both longitude branches when
both reach the target. A tangent returns one arc. Zero obliquity or an
ecliptic-pole latitude gives constant declination. When it matches the
target, `all_arcs` is true. [Witte’s inverse relation and tables, pp. 58–60](https://astrax.de/pdf/03_Leichte%20Berechnung%20der%20Deklination.pdf#page=4) ·
[Witte’s 1923 declination tables](https://astrax.de/pdf/23_Berechnung%20der%20Deklinationen%20mit%20Hilfe%20zweier%20Tab.pdf)

Witte’s example uses a May 14, 1879 Hamburg chart at 23:00 local
mean time, or 22:20 UT1. His printed solar arc of **31°51′** puts
Neptune at **11°52′ Gemini**. With the printed latitude of **−1°43′**
and table obliquity of **23°27′**, exact rotation gives declination
**+20°31′11″** against his printed **+20°32′**. Its contra-parallel
to the printed natal Node at **−20°31′** is within one arcminute.
With DE441 and noon UT1 on August 3, 1912, Neptune reaches
**+20°31′13″** and the natal mean Node is **−20°31′53″**. The
reverse example uses latitude **−1°42′** and target declination
**+20°31′**. The two calculated arcs are **31°42′05″** and **68°15′55″**.
Witte’s table gives **31°37′** for the earlier arc. [Witte’s Hamburg worked example, p. 58](https://astrax.de/pdf/03_Leichte%20Berechnung%20der%20Deklination.pdf#page=4)

Witte’s 1920 paper prints the natal north Node at **25°35′ Capricorn**
and the directed south Node at **0°06′ Virgo**. The opposite point
of that printed north Node is **25°35′ Cancer**. Adding **31°51′**
puts it at **27°26′ Leo**, a discrepancy of **2°40′**. Witte’s 1919
account of the same radix gives the north Node as **28°15′ Capricorn**.
Its opposite at **28°15′ Cancer** advances to the printed **0°06′
Virgo**. The historical Neptune replay uses the 1920 paper’s printed
nodal declination of **−20°31′** directly. The DE441 replay computes
the modern mean Node from the birth date. [Witte, 1920, p. 58](https://astrax.de/pdf/03_Leichte%20Berechnung%20der%20Deklination.pdf#page=4) ·
[Witte, 1919, p. 26](https://astrax.de/pdf/02_Sensitive_Punkte%201919%20AstrRundschau%2023-29.pdf#page=5)

```python
from moira import Moira
from moira.julian import julian_day

birth = julian_day(1879, 5, 14, 22 + 20 / 60)
event = julian_day(1912, 8, 3, 12)
profile = Moira().uranian_solar_arc_declination_parallels(
    birth, event, factors=("Neptune", "Mean Node"), orb_deg=1 / 60,
)
```

## 18. Witte’s Differentiated Chart

`uranian_differentiation_from_geometry(natal, progressed_sun_deg=...,
progressed_ic_deg=..., progressed_moon_deg=...)` returns three named
rotations with the original factors in the same order. Let (P_r) be a
natal factor, (S_r) the natal Sun, (S_p) the progressed Sun, (IC_p)
the progressed IC, and (A=S_p-S_r). The three positions are (P_r+A),
(P_r-A), and (P_r+S_p-IC_p), reduced on the full circle. A supplied
progressed Moon adds the reflection (2S_p-M_p). [Witte’s solar and lower-Meridian tables, pp. 14–15](https://www.astrax.de/pdf/34_35_Die%20Differenzierung%20der%20Radixsonne%20und%20die%20des%20unteren%20Geburtsme.pdf#page=3) ·
[Witte’s progressed Moon reflection, p. 17](https://www.astrax.de/pdf/35_Die%20Differenzierung%20der%20Planeten.pdf#page=3)

Applying any of the three rotations to a `Fraction` longitude preserves
its rational value for subsequent equation evaluation.

`uranian_differentiated_chart_profile(natal_jd_ut1, target_jd_ut1,
latitude_deg, longitude_deg)` binds the positions to dates and a birth
site. The default key is one day per birthday year, interpolated through
the current birthday year. A supplied `progressed_jd_ut1` replays an
explicit ephemeris epoch. The default `meridian_method="solar_shortcut"`
uses (IC_r+A+S_t-S_r), where (S_t) is the event Sun. The `sidereal`
method calculates the local MC at the progressed instant and takes its
opposite. The result records the IC method, clock, source operands, and
epoch. [Witte’s solar shortcut, p. 15](https://www.astrax.de/pdf/34_35_Die%20Differenzierung%20der%20Radixsonne%20und%20die%20des%20unteren%20Geburtsme.pdf#page=4)

Wilhelm II’s printed positions give a **62°23′** solar arc, a reverse Sun
at **4°35′ Sagittarius**, an IC-referenced Sun at **22°49′ Gemini**, and
the Moon reflection at **23°30′ Taurus**. In the DE441 replay, the birth
uses January 27, 1859 at 10:07 Berlin local mean time, with longitude
13°24′ east. The event uses noon UT1 on April 11, 1921. The calculated
progressed Sun is **9°20′58″ Aries** and the solar-shortcut IC is
**23°42′ Scorpio**, about 12′ beyond the printed IC. The printed
geometry and dated replay are both retained in the tests.

## 19. Reciprocal Two-Person Comparison

`uranian_comparison_from_geometry(first, second)` accepts two
`UranianComparisonRadix` values, each with a unique subject name and
natal Sun. The first view rotates the first person’s positions by
270° minus the second person’s Sun. The reciprocal view exchanges
those roles. The result retains the two subjects, original positions,
signed-reference rotations reduced on the circle, the solar sum, and
both ends of the solar midpoint axis. A `Fraction` factor longitude
stays exact under the reciprocal rotation.

Optional transits are compared independently with both rotated radices.
Specify the aspect angles and inclusive orb to reproduce a particular
aspect list. Moira defaults to the conjunction, sextile, square, trine,
and opposition with a 1° orb. The dated
`uranian_comparison_profile(first_birth, second_birth)` accepts two
`UranianBirthChart` values. An event time optionally supplies the shared
transit positions. An explicit event site allows transit ASC and MC.

Witte’s two printed Sun positions give **12°55′ Aries** for Wilhelm II
in Friedrich III’s reference and **17°05′ Virgo** for Friedrich III
in Wilhelm II’s reference. The two ends of the solar midpoint lie at
**15°30′30″ Gemini** and **15°30′30″ Sagittarius**. [Witte’s worked comparison, pp. 181–182](https://www.astrax.de/pdf/10_Die%20Ereignisse%20mit%20anderen%20Menschen%20aus%20dem%20eigenen%20Radixhoroskop.pdf#page=3)

## 20. Local Earth Year Returns and Activation

`uranian_earth_year_local_returns(chart)` solves the local Sun return
to the ingress IC and every Moon return to the ingress MC. These
targets stay fixed throughout `[start_jd_ut1, end_jd_ut1)`. Each
event retains a UT1 bracket from actual ephemeris samples, the residual
at the returned epoch, actual transit factors, and the shifted annual
chart. The epoch is normally the first representable instant at or after
the crossing. When a solar return precedes the closing ingress within
the same representable bracket, its chart uses the last in-year epoch.
At the Sun return, the Sun-anchored wheel puts
the target exactly on house four. The actual sampled Sun is retained
with the transits. [Witte’s local solar and lunar targets, p. 50](https://www.astrax.de/pdf/13_Das%20Jahreshoroskop%20der%20Erde%201922.pdf#page=4)

`uranian_earth_year_activation(chart, target_jd_ut1)` applies the
same shift at any instant inside the year. Each fixed longitude
receives 270° minus the event Sun. The opening ingress has zero
displacement by definition. Call
`uranian_earth_year_activation_from_geometry` with the printed event
Sun to replay a tabulated result. Witte’s example shifts the annual
Neptune at **15°40′ Leo** to **13°20′ Pisces** when the Sun reaches
**2°20′ Gemini**. [Witte’s moving Earth Year reference, p. 52](https://www.astrax.de/pdf/13_Das%20Jahreshoroskop%20der%20Erde%201922.pdf#page=6)

The 1922 Berlin replay keeps the printed **5°21′ Sagittarius** target
separate from the DE441 target near **2°41′ Sagittarius**. With the
modern ingress and 13°24′ east longitude, the local solar return
occurs once and the Moon reaches the fixed MC **14 times** inside that
Earth Year.

```python
from moira import Moira

engine = Moira()
berlin = engine.uranian_earth_year_chart(1922, 13.4)
returns = engine.uranian_earth_year_local_returns(berlin)
first_lunar_jd = returns.lunar[0].jd_ut1
```

## 21. Planetary Pictures in Signed Declination

`uranian_declination_picture_profile(values, equations, latitude_deg=...,
orb_deg=...)` evaluates typed additions, subtractions, and two-factor
midpoints on a signed line. The reference layer supplies Equator,
North Pole, and South Pole. Supplying signed geographic latitude
adds Zenith at (+phi) and Nadir at (-phi) under Witte’s convention.
A solar-arc declination profile supplies natal and directed position
witnesses and its birth latitude when available. The witnesses retain
the signed values used for the solar-arc contacts, including exact
quadrature values before conversion to display floats. Those values
are available as `exact_natal_declination_deg` and
`exact_directed_declination_deg` on each solar-arc position. The same
factor name can appear in different layers.

Physical input declinations are in `[-90°, 90°]`. Derived totals remain
signed linear values, even outside that range. Each equation returns
both totals, their signed residual, and the inclusive orb decision.
Supply `Fraction` values for exact tabulated operands or orbs. Witte’s
printed Mars minus Sun minus South Pole gives **+51°35′**, a **+15′**
residual from the stated Leipzig latitude of **+51°20′**.
[Witte’s signed declination equation, pp. 90–92](https://www.astrax.de/pdf/46_Ein%20Beitrag%20zur%20kriminalistischen%20Studie%2C%20Deklinationen.%201%2B2.pdf#page=4)

## 22. Mixed-Layer Longitude Equation Timing

`uranian_evaluate_longitude_equation(equation, factors)` evaluates a
single snapshot for a typed `UranianLongitudeEquation`. A
`UranianLongitudeExpression` has positive and negative operands or two
midpoint addends. Each `UranianRectificationOperand` identifies the
body and its natal, progressed, directed, or transiting layer. Operands
can repeat. An empty right side denotes zero longitude before the
equation’s angular offset. Witte’s natal Jupiter minus natal Venus
compared with transiting Uranus minus transiting Node has a **−29′**
residual on the 90° dial with his printed operands. [Witte’s mixed-layer equation, p. 54](https://www.astrax.de/pdf/44_Direktionen%20und%20Planetenbilder.pdf#page=4)

`uranian_equation_search(equation, start_jd_ut1, end_jd_ut1, ...)` holds
the radix fixed and scans event UT1. It accepts `witte_birthday` for
birthday interpolation and `kroncke_index` for the existing activation
index interpolated at the natal UT1 clock. Witte’s progressed angles
use the birth location. Kröncke’s progressed angles and the transits
use the selected event location. Directions apply the corresponding
solar arc to radix longitudes.

The search resolves each moving operand on the full circle before
combining its signed motion. Midpoint axes use doubled phase and
reduce the effective contact period to at most 180°. Both ends are
present in the result. Signed comparisons apply the inclusive orb to
the effective period. A constant equation provides a constant result
and, if within the orb, a continuous window. A variable equation
returns isolated passes, connected orb windows, coverage, and the
reason for an incomplete scan. An exact pass requires a zero-residual
sample or an in-range sign-changing bracket. A nonzero stationary
residual can still fall inside a positive orb. Step size, root tolerances,
and the evaluation budget are Moira search conventions.
