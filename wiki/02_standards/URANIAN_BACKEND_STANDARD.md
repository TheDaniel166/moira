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
clock for the progressed and directed tracks. It resolves motion on the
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
