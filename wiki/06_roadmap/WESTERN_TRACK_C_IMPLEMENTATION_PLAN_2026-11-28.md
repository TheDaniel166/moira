# Western Track C implementation plan

28 November 2026. Engine work packages and implementation checkpoint.

[Track C in the Western frontier audit](../07_audit/ASTROLOGY_COVERAGE_FRONTIER_AUDIT_2026-08.md#track-c--predictive-research-instruments)
identifies two gaps. Rectification compares candidate birth times using dated
life-event evidence. Annual revolutions combines a solar return and natal
chart under a named medieval policy. Each package closes independently when
its calculation, Python and REST contracts, and source evidence are verified.

The rectification comparison and modern return cycle checks were implemented
first. The historical profile has its own mean-Sun timing requirement.

## Implementation checkpoint

| Work package | Status |
|---|---|
| Birth-time rectification | Implemented for the single Lilly MC sinister-trine policy in Python and at `POST /v1/rectification/evidence`. |
| Annual revolution timing | Civil-year ownership repaired. `solar_return_at_ordinal()` resolves a birth-relative tropical cycle independently of the return's civil year. |
| Abū Maʿshar annual revolutions | Implemented in Python and at `POST /v1/western/annual-revolution`. Both charts use the verified Almagest longitude model. Birthplace and Alcabitius are documented reconstruction choices. |

### Lilly replay and implemented scope

In the English merchant's example, Mars at 0°54′ Leo sends its forward
trine to 0°54′ Sagittarius. Lilly interpolates 54/60 of the 63′ between
237°48′ and 238°51′, adding 57′ to obtain 238°45′. Subtracting the
printed MC right ascension of 222°10′ yields 16°35′. The degree-per-year
key gives 16 years and 7 months, the reported age when the merchant went
to his master. [Lilly's calculation](https://zodiac.stream/library/lilly/104-the-rectification-of-a-nativity-by-accidents-and-framing-of-an/)
· [Printed merchant figure](https://zodiac.stream/library/lilly/178-the-nativity-of-an-english-merchant-astrologically-handled/)

The birth figure prints Thursday 19 September 1616 at 14:24:30 local
apparent time, latitude 53°. That date is 29 September proleptic Gregorian.
The historical fixture projects the printed arc into the reported month of
age, approximately 29 April through 29 May 1633 Gregorian. The event's
exact day and the birth longitude are unspecified. An illustrative DE441
probe treating the printed clock reading as UT1 and holding the printed
MC right ascension gives Mars at about 120.7453° and an arc of about
16.4186°. The approximation changes the result by about 0.165°, so the
printed speculum is the reference for the historical replay. The DE441
candidate fixture uses a separate, explicitly timed modern chart.

The current policy projects a caller-supplied classical planet's +120°
tropical ray at zero latitude and measures forward right ascension from the
MC. That geometry uses the existing local-angle and coordinate reducers,
then the existing Ptolemy arc-to-time key with a 120-year horizon. It does
not need full chart, house-cusp or distributor calculation. Every sample has
one row per observation. The limits are 24 hours, 241 birth samples, and 16
observations, with both birth endpoints included. The REST clock input
requires an explicit offset. Python can preserve named-zone clock input and
checks skipped times by round trip. Comparisons and residuals use UTC, with
exact points and half-open intervals. Observation state changes and ties
describe the sampled evidence.

### Return cycle evidence and annual-revolution research

For the Sun of 10 January 1990, the 2024 return now falls on 10 January
2024. The Python and REST paths share the solved epoch and the REST receipt
uses its actual tolerance. Civil-year returns select the earliest crossing
in the half-open Gregorian UT1 year, and a year without a crossing is
reported explicitly. Varshaphal applies the same year ownership to
sidereal longitude under the selected ayanamsa.

A DE441 birth at 23:45 UT1 on 31 December 2016 returns for the first time
on 1 January 2018. The twelfth return falls on 31 December 2028. The tests
compare the ordinals against a continuous bounded-return scan and check
that relocation keeps the return epoch and geocentric positions.

#### Profection and cross-chart evidence

In the 1559 Latin witness, Book I.5 describes a return figure with twelve
cusps and the positions of both charts. Book I.6 asks where the return
Ascendant falls in the natal figure and whether the natal place is angular,
succedent or cadent. Book II.3 counts one sign per year from the natal
Ascendant and gives the year lordship to the ruler of the sign reached.
Book II.2 lists the return Ascendant's ruler separately.
[Book I, p. 213](https://api.digitale-sammlungen.de/iiif/image/v3/bsb10139826_00237/full/1600,/0/default.jpg)
· [Book I, p. 214](https://api.digitale-sammlungen.de/iiif/image/v3/bsb10139826_00238/full/1600,/0/default.jpg)
· [Book II, p. 219](https://api.digitale-sammlungen.de/iiif/image/v3/bsb10139826_00243/full/1600,/0/default.jpg)
· [Witness identification](https://ptolemaeus.badw.de/print/11)

Henry Bate's `Nativitas`, §§5.1–5.2, gives consecutive return figures for
the 35th and 36th years of life. These are return ordinals 34 and 35
because the first year starts at birth. From his printed natal Ascendant
of Sagittarius 12°20′, count forward 34 or 35 signs modulo 12. For the
overlay, compare the return Ascendant to the printed natal cusps in
zodiacal order. Both checks were reproduced from the printed quantities.

| Year of life | Profected sign and year lord | Return Ascendant and its domicile ruler | Return Ascendant in natal chart |
|---|---|---|---|
| 35th | Libra, Venus | Pisces 18°, Jupiter | House 3, cadent. Between Aquarius 29° and Aries 12°. |
| 36th | Scorpio, Mars | Cancer 20°, Moon | House 8, succedent. Between Cancer 19° and Leo 29°. |

Bate identifies the same year lords and natal overlay houses in his
readings. His 35th-year figure also puts the year lord Venus at Taurus
16°32′ in the nativity and Pisces 21°30′ in the return, giving domicile
then exaltation. The third-house overlay is a discriminating fixture.
Whole-sign houses from Sagittarius would instead place Pisces in house 4.
The historic test should take Bate's printed cusps as inputs.
[Bate, natal figure pp. 140–142 and annual figures pp. 238–252](https://biblio.ugent.be/publication/8672619)

#### Rules in the Arabic-based translation

The checked text is Abū Maʿshar's *On the Revolutions of the Years of
Nativities*, in Benjamin Dykes's *Persian Nativities IV*. The translator
identifies Bodleian Digby Or. 5 as his primary manuscript and names
three other Arabic witnesses on p. 143. Sections below refer to the
translated text and page numbers are the printed numbers.
[Edition](https://bendykes.com/product/pn4-on-the-revolutions-of-the-years-of-nativities/)

- **Return clock.** I.2.1–5 (pp. 148–149) places the first revolution after
  one completed solar circuit, at the start of the second year of life.
  I.4.23–30 (pp. 156–157) discusses differences between astronomical tables
  (zījes) and calls for the mean Sun's circuit from the same zīj used for the
  nativity. I.4.31 (pp. 157–158) prefers the period stated in the
  *Almagest*, 365 plus 1/4 less 1/300 days. With 86,400 seconds per day
  this is exactly 365 days, 5h 55m 12s. IX.7.10 (p. 632) repeats the year
  length when dividing it into planetary sevenths.
  [Ptolemy, Almagest III.1](https://classicalliberalarts.com/resources/PTOLEMY_ALMAGEST_ENGLISH.pdf)
- **Houses and profection.** I.6.1–4 (pp. 159–160) calls for the Ascendant
  and twelve cusps in degrees and minutes, using portions of hours and
  right ascensions. I.7.2 (p. 162) assesses the return Ascendant by the
  natal house it occupies. II.3.1 (pp. 185–186) uses the domicile lord of
  the profected sign as lord of the year and examines it in both charts.
  VI.2 (pp. 433–435) distinguishes counted signs from computed cusps.
  Dykes's note to I.6.2 identifies the cusps as quadrant-based. The
  passage leaves the exact intermediate-cusp construction unspecified.
  Dykes's figure 51 on p. 160 is his simplified whole-sign illustration.
- **Location.** Dykes adopts the birthplace in his introduction
  (pp. 10–12), drawing an inference from the traditional calculation's
  fixed locality. The chart and overlay instructions in I.6–7 leave
  the selection of the site unstated.

Johannes Thomann transcribes the opening chart instruction from BnF
Arabe 2588, f. 35r and Escorial Arabe 917, f. 5v. Abū Maʿshar permits either
a circular or square chart divided into twelve parts. The additional
rules above were checked in Dykes's translation. Gallica denied access
to the BnF images during the witness check.
[Arabic transcription and translation, p. 110](https://www.academia.edu/24379875/The_Journey_of_Maps_and_Images_on_the_Silk_Road)
· [BnF Arabe 2588](https://gallica.bnf.fr/ark:/12148/btv1b108856741)

#### Independent clock replay

The 1559 Latin witness, I.3, also calls for mean motions and the same
tables. It prints 365 plus 1/4 less 1/100 days (365 days, 5h 45m 36s).
The two printed periods differ by 9m 36s per year, or 5h 26m 24s at
ordinal 34. Moira's DE441 solar-return solver finds a crossing of the
apparent tropical longitude and uses a different clock definition.
[1559 witness, p. 213](https://api.digitale-sammlungen.de/iiif/image/v3/bsb10139826_00237/full/1600,/0/default.jpg)

Bate's critical edition gives the 35th-year return as 17h 1m after
Friday noon and the 36th as 1h 11m 30s before Sunday noon. Applying the
Julian weekday calculation to the March anniversaries of his birth
places the returns on Saturday 23 March 1280 at 05:01 and Sunday 23
March 1281 at 10:48:30, as local clock readings. The interval is 365
days, 5h 47m 30s. Nothaft independently reconstructs a year of roughly
`365 + 1/4 − 1/112` days (365 days, 5h 47m 08.57s) from Bate's
Tables of Mechelen. The interval differs from that reconstruction by
about 21 seconds. It exceeds the Latin printed value by 1m 54s and
falls short of the preferred year in the Arabic-based translation by 7m 42s.
[Bate, §§5.1–5.2](https://biblio.ugent.be/publication/8672619)
· [Nothaft's reconstruction](https://pubmed.ncbi.nlm.nih.gov/30407118/)

Using the printed natal reading of 24 March 1246 at 00:06 as the origin
gives the following diagnostic residuals. Each is the printed return
clock minus the origin advanced by the stated number of constant years.
This reconstruction treats the printed local readings as a common clock
and leaves clock corrections and manuscript variants unmodeled. For the
preferred year, add 34 or 35 times 31,557,312 seconds using Julian
calendar day counts. The projected readings are 23 March 1280 at
09:22:48 and 23 March 1281 at 15:18:00.

| Clock interval | Ordinal 34 residual | Ordinal 35 residual |
|---|---:|---:|
| 1559 Latin printed year | +1h 04m 36s | +1h 06m 30s |
| Preferred year in I.4.31 | −4h 21m 48s | −4h 29m 30s |
| Mean year reconstructed from Bate's tables | +12m 09s | +12m 30s |

The close consecutive timing match supports Bate's table tradition.
The preferred-year arithmetic is a separate reconstruction of I.4.31.
A worked revolution from Abū Maʿshar with a reproducible epoch and table
identity remains unverified.

#### Bate's location and house reconstruction

Bate gives Mechelen for his natal figure. Use a common latitude of 51° N,
obliquity of 23.55° and printed solar longitude of Aries 10°18′ for all
three figures. As a diagnostic, treat each printed noon offset as local
apparent time. Convert the solar longitude to right ascension, then add
15° for each hour from local apparent noon to estimate the right
ascension of the Midheaven (ARMC). Independently derive the Ascendant
from the eastern horizon intersection. The Alcabitius reconstruction
trisects the Ascendant's upper and lower semi-arcs on the equator,
projects the dividing meridians to the ecliptic and uses opposite
cusps for the other quadrants.
[Bate, natal and return figures](https://biblio.ugent.be/publication/8672619)
· [Casulleras and Hogendijk, medieval house constructions, pp. 84–87](https://diposit.ub.edu/server/api/core/bitstreams/2135774b-76f4-4530-b9a7-ce47ea715798/content)

| Figure | Reconstructed ARMC | Ascendant error | MC error | Nonangular cusp RMS error |
|---|---:|---:|---:|---:|
| Natal | 190.9583° | −0.341° | +0.427° | 0.70° |
| Year 35 | 264.7083° | −0.402° | −1.853° | 1.38° |
| Year 36 | 351.5833° | −0.042° | −0.169° | 0.62° |

Errors are reconstructed minus printed, wrapped at 180°. Alcabitius gives
the smallest RMS across the eight nonangular cusps in each of the three
figures, compared with Porphyry, Placidus, Regiomontanus and Campanus.
The independent horizon and cusp calculation agrees with Moira's
Alcabitius cusps within 1e-10 degrees. It reproduces overlay houses 3
and 8 using the reconstructed figures. The printed year-35 MC residual
is about 1.85°. The diagnostic supports a shared latitude. Local clock
labels alone leave longitude undetermined.

The profile adopts birthplace and Alcabitius as documented reconstruction
choices. The historical evidence supporting those choices is the shared
latitude and cusp fit above, together with Dykes's reading of locality.

#### Almagest table model and verification

The profile uses the model in Ptolemy's *Almagest* because I.4.31 names it as
the authority for the preferred circuit. The same model supplies both
epochs and the geocentric tropical longitudes of the seven classical
bodies. The continuous equations reconstruct the geometry underlying
the tables. They skip the tabulated grid, interpolation and rounding
at intermediate steps. The figures are modeled in longitude, with the
planar planetary treatment specified in IX.6.
[Almagest, Toomer edition](https://www.mathship.hlevkin.com/900/Astronomy/PtolemyAlmagest.pdf)

- III.1–2, III.4 and III.7–8 supply the exact mean-Sun period, epoch
  longitude of 330°45′, fixed solar apogee of 65°30′ and eccentric
  radius ratio of 2.5 to 60. The return epoch is the birth epoch plus
  the ordinal times 31,557,312 seconds on the historical uniform day
  basis. Both charts evaluate the same longitude equations.
- IV.3–4 and IV.7–8 give lunar mean motions and their epoch elements.
  V.2–6 introduces the moving deferent centered behind the mean Moon
  by twice its elongation and the epicyclic anomaly referenced to the
  point opposite the deferent center. The epicycle, deferent and
  eccentricity are 5;15, 49;41 and 10;19 in Ptolemy's units.
- IX.3–4 gives the planetary mean motions, anomalies and epoch
  longitudes. IX.5–6, IX.9, X.1–2, X.7–8 and XI.1–7 give the geometry.
  The equant ray intersects a radius-60 deferent. For Mercury the
  deferent center rotates against that ray about a fixed point
  beyond the equant. For the other four planets the center lies
  midway between Earth and the equant. Epicyclic phases follow IX.6.
  The model advances the five apogees by 1° per 100 Almagest years.
- III.7 places the table epoch at noon at Alexandria on 1 Thoth, 1
  Nabonassar (26 February 747 BCE, Julian). This reconstruction follows
  van Gent's conventional civil anchor of 09:42:26 UT1
  (JD 1448637.9044675925) and uses nominal longitude 30° E for
  Alexandria. It identifies elapsed UT1 days with the uniform mean days
  of the tables. For local ARMC, start at the epoch Sun's true right
  ascension, add 360° per mean day, add the change in mean solar longitude
  as in III.9, and apply the site's longitude relative to Alexandria.
  The house calculation uses the Almagest I.12 obliquity 23°51′20″.
  [van Gent's epoch and calendar description](https://webspace.science.uu.nl/~gent0113/astro/almagestephemeris_main.htm)

The worked examples below use mean-time inputs from Toomer's Appendix A
and evaluate the corresponding Almagest geometry. Near historical date
conventions, select the clock basis before reproducing the coordinates.

| Body | Appendix A | Published table result | Continuous model | Absolute difference |
|---|---|---:|---:|---:|
| Sun | Example 7, p. 651 | 356°15′49″ | 356.27217° | 0.51′ |
| Moon | Example 9, p. 652 | 171°39′ | 171.63573° | 0.86′ |
| Mars | Example 14, p. 658 | 241°35′ | 241.58156° | 0.11′ |

For corroboration, all seven longitudes were compared with Robert van
Gent's independent reconstruction using mean time at seven epochs. The
largest absolute difference was about 0.43′ for the Moon. Tests retain
three of those epochs and a 0.5′ bound, and separately check the primary
worked replays with a 1′ bound. Bate's two printed figures independently
exercise the component joins and year-lord signs. Their epochs belong to
his own table tradition. The profile returns the Almagest reconstruction
and makes its mean-time and location conventions visible.

## 1. Birth-time rectification evidence

### Source and worked examples

Start with William Lilly's 1647 *Christian Astrology*, Book III, rectification
by dated events. The text discusses the precision of event dates and using
directions involving the Ascendant or Midheaven. Select one reproducible
direction and time key from that chapter. Transcribe the natal angle,
promittor, aspect, motion, geometry, arc, key and event date from the
worked material. Check the arc and its date independently. Record the
historical calendar and clock convention, and any difference between the
printed speculum and a chart recomputed with Moira's modern ephemeris.
Verify any event-category-to-contact mapping before using it to select
contacts automatically. [Lilly's rectification chapter](https://zodiac.stream/library/lilly/104-the-rectification-of-a-nativity-by-accidents-and-framing-of-an/)
· [1647 edition catalogue](https://wellcomecollection.org/works/mgg37ncu)

### Candidate comparison

- Accept the birth location, a bounded interval of possible birth times and
  a sampling resolution. Accept dated observations as named instants or
  intervals and preserve their precision and origin. Use offset-aware
  inputs and preserve the zone and explicit offset when converting a local
  clock reading. Require disambiguation for a repeated clock time and
  return a clear validation error for a skipped one.
- Start with one versioned primary-direction policy. Reuse existing chart
  construction, the primary-direction timeline and its arc-to-time
  conversion. Bind the effective direction method, target, frame and key
  explicitly. Compare the actual key receipt against the selected policy
  so a fallback cannot change the result. Use supplied contacts for any
  observation whose automatic mapping has yet to pass the source gate.
  [Direction timeline](../../moira/primary_directions/timeline.py)
  · [Time keys](../../moira/primary_directions/keys.py)
- For each sampled birth time, return each observation's window, the
  contact tested, the arc, the event epoch, and the signed difference
  from the observation window when outside it. Distinguish an in-window
  contact, a completed search without a match, and unavailable geometry
  or resources. Preserve evidence for other candidates when a candidate
  is unavailable. Show ties and changes between adjacent samples.
- Include both endpoints of the birth-time range and record the actual
  sampled instants and evaluation budget. Use half-open observation
  intervals and a distinct representation for an exact observation instant.
  Allow bounded resampling where the evidence changes. Describe
  sensitivity only over the evaluated samples and report incomplete
  comparisons explicitly. Give every observation a separate row, with
  the evidence that distinguishes candidates visible to the caller.

### Closure

Reproduce Lilly's selected arithmetic and verify a synthetic or independently
computed case where a known time shift moves a direction across an observation
boundary. Exercise equally supported candidates, conflicting observations,
variable event precision, unavailable candidates, and budget limits.
Verify that the same candidate and observation inputs produce the same
evidence in Python and REST. The deliverable is a reproducible comparison
matrix with the assumptions and timing differences visible.

## 2. Western annual revolutions

### Source and worked examples

Propose one Abū Maʿshar profile using Benjamin Dykes's translation from the
Arabic in *Persian Nativities IV*. Verify how the chosen passages identify
the annual cycle, profected place and lord of the year, natal-to-revolution
relationships, and testimony in the revolution chart. Resolve the chart
location, zodiac, house frame, dignity and aspect conventions at this gate.
Keep distinct offices such as Lord of the Orb and Lord of the Turn under
their own definitions. Use the existing Lord of the Turn notes if a source
lead needs comparison. [Arabic-based translation](https://bendykes.com/product/pn4-on-the-revolutions-of-the-years-of-nativities/)
· [Lord of the Turn research](../01_doctrines/lord_of_the_turn/lord_of_the_turn_doctrine.md)

Freeze one worked natal/revolution pair with known inputs and expected
component results and one case that changes a consequential input. Where
a passage gives a rule without a complete chart, independently work the
rule against a fixed set of chart inputs and identify the result as a
reconstruction. Record the edition, sections, calendar, location and
expected components before implementation.

### Implemented profile

`abu_mashar_annual_revolution()` takes the birth UT1 Julian day, the
return ordinal, and birthplace coordinates. Ordinal 1 starts year 2.
The receipt gives the table model, mean clock, birthplace, frame and
Alcabitius policy, the profected sign and lord, the lord's placements in
both charts and the return Ascendant's separate ruler and natal overlay.
It reuses the canonical profection and house-assignment logic. If one
figure has no unique Alcabitius solution, its longitudes and mean-Sun
epoch remain available with a reason for the absent house geometry.
[Engine profile](../../moira/western_revolutions.py)
· [Table reconstruction](../../moira/_almagest.py)
· [REST reference](../02_services/REST_API_REFERENCE.md#abu-mashar-annual-revolution)

## 3. Engine and public contracts

Use `moira/rectification.py` and `moira/western_revolutions.py` as provisional
composition owners. Route them through the curated Python surface and
reader-bound `Moira` methods. The proposed REST entry points are
`POST /v1/rectification/evidence` and `POST /v1/western/annual-revolution`.
Follow the established primary-directions and Western profile model,
service and serializer structure.

For each package, write focused unit tests for validation, interval and
doctrine boundaries, replay the worked cases, and exercise the admitted
model's chart composition and Python/REST evidence parity. Verify OpenAPI, policy
identity, partial results and input bounds. Use the project `.venv` with
kernel downloads disabled and strict known-issue checking. Run the adjacent
direction or return tests for shared changes, including relocated returns
and the Varshaphal seed if their shared search changes. Run lint and engine
docstring checks on touched files. Update the REST reference and Track C
status with the verified scope and cite the source packet and fixtures
before marking each package closed.
