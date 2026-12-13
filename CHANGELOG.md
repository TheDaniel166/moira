# Changelog

All notable changes to the Moira project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

#### Local observations

- Choose a WGS 84 observer, an explicit horizon and an optional station
  atmosphere with `Moira.find_local_crossings` or
  `POST /v1/rise-set/local-crossings`. Inspect a single direction with
  `Moira.local_clearance_at` or `POST /v1/rise-set/local-clearance`.
  Search results include repeated crossings, touches, clear and unresolved
  intervals, and the assumptions used in the search.
- Convert a geodetic mark into a station, register an apparent skyline and
  inspect airless directions and optical refraction through Python or REST.
  Use `GET /v1/meta/routes?tag=observer` to discover the new routes.
- Use the `Moira` façade and REST API to check local rise and set times
  and compare terrain clearance with Local Space, eclipse and occultation
  contacts, heliacal events, phasis and crescent windows. Observed parans
  and planetary hours retain their own day and event rules. Existing
  rise/set, chart and calendar defaults are unchanged.
  [Local observations and worked example](docs/local-horizon.md)

#### Huber charts and timing

- Python and REST pattern searches can now identify all 46 figures in the
  Hubers’ illustrated index. Set `huber_catalogue=True` in Python or
  `"huber_catalogue": true` in JSON to see each planet’s orb, one-way links
  and which parts of a figure are complete.
  [Huber aspect figures](wiki/02_standards/PATTERNS_BACKEND_STANDARD.md#huber-aspect-figures)
- Huber House and Moon Node Charts in Python and REST, with projected
  placements, sign boundaries, and planet-specific aspect evidence.
  [Rules and worked examples](wiki/02_standards/HUBER_BACKEND_STANDARD.md#derived-charts)
- Huber LifeClock timelines in Python and REST, including exact Age Point
  contacts, Nodal Age Point crossings and oppositions, and the Temperament
  Age Point spiral.
  [Rules and worked examples](wiki/02_standards/HUBER_BACKEND_STANDARD.md#lifeclock)
- Dynamic Counting compares sign and house scores. The Dynamic Quadrants
  method maps placements onto nine phases. Partner Dynamic Quadrants
  compares two people on that scale. Click Horoscopes compare two chart
  layers. The Integration Chart shows aspects between the House Chart
  and the Moon Node Chart.
  [Chart comparisons](wiki/02_standards/HUBER_BACKEND_STANDARD.md#click-horoscopes)
- The Local Horoscope and Local Age Point use the destination’s Koch houses.
  The Family Model traces aspects between the Sun, Saturn and Moon in
  their symbolic family roles. Seven Rays identifies the signs and chart
  factors behind each assignment.
  [Huber methods](wiki/02_standards/HUBER_BACKEND_STANDARD.md)
- 14 new POST routes under `/v1/huber` expose these chart and timing methods,
  including separate Nodal and Temperament Age Point queries.
  [Huber REST routes](wiki/02_services/REST_API_REFERENCE.md#huber-derived-charts)

#### Uranian astrology and the Hamburg School

- Python can calculate sensitive points, find planetary pictures on a
  chosen axis and discover axes from planetary pairs. Searches include
  sums and differences. Pictures can also use signed declinations.
  [Planetary pictures](wiki/02_standards/URANIAN_BACKEND_STANDARD.md#9-planetary-picture-profile)
- Calculate placements on six Hamburg house wheels or in planet-centered
  houses, apply Lefeldt’s house reflections and find planetary pictures
  and shared axes across the six wheels.
  [Hamburg houses](wiki/02_standards/URANIAN_BACKEND_STANDARD.md#10-hamburg-house-profile)
- Forecasts combine natal, progressed, directed and transiting positions.
  Search for activations of a fixed axis or solve longitude equations across
  those layers. Differentiated charts and reciprocal comparisons are also
  available.
  [Forecasts and searches](wiki/02_standards/URANIAN_BACKEND_STANDARD.md#11-four-layer-forecast-and-activation-search)
- Witte’s Personal Daily Horoscope, Earth Year chart with local returns and
  activations, Progressive Year Horoscope, synodic lunations, lunation
  profections and daily lunar charts.
  [Timing methods](wiki/02_standards/URANIAN_BACKEND_STANDARD.md#12-personal-daily-horoscope)
- Birth-time rectification compares candidate times against event equations
  or estimates the natal Sun from recurring progressed aspects. Solar-arc
  declination searches return parallels, contraparallels and the possible
  arcs for a target declination.
  [Rectification and directions](wiki/02_standards/URANIAN_BACKEND_STANDARD.md#15-wittes-birth-time-rectification)
- 30 new POST routes under `/v1/uranian` expose these workflows. Fields
  that accept exact angles also accept fraction strings such as `"1/60"`.
  [Uranian REST routes](wiki/02_services/REST_API_REFERENCE.md#uranian-rest-admission-boundary)

#### Ebertin cosmobiology

- Python now builds natal cosmograms, compares charts on concentric 90°
  rings and lists each factor’s aspects and midpoint contacts in a
  Structural Picture. Contact Cosmograms can include a transit or
  direction overlay.
  [Natal cosmogram](docs/ebertin-cosmogram.md) ·
  [Contact Cosmogram](docs/ebertin-contact-cosmogram.md) ·
  [Structural Picture](docs/ebertin-structural-picture.md)
- Python returns plot data and solved crossings for 45° graphic ephemerides
  with moving planets and midpoints, and for declination ephemerides with
  parallels and contraparallels. Life diagrams follow secondary progressions,
  solar arcs or progressed declinations by age.
  [Graphic ephemeris](docs/ebertin-graphic-ephemeris.md) ·
  [Declination ephemeris](docs/ebertin-declination-ephemeris.md) ·
  [Life diagrams](docs/ebertin-life-diagrams.md)

#### Rudhyar lunations

- Python identifies the eight natal lunation types and casts the New Moon
  Before Birth chart. Forward and converse progressed timelines report the
  ephemeris date and the corresponding symbolic life date separately.
  [Lunation methods and examples](docs/rudhyar-lunations.md)
- Progressed New Moon charts support directions at 1° per symbolic month.
  Supply an elapsed month count or a life date within the cycle.
  [Monthly directions](docs/rudhyar-lunations.md#directions-from-a-progressed-new-moon-chart)

### Changed

- REST planet and sky responses distinguish `jd_tt` for the requested civil
  instant from `ephemeris_jd_tt` used by the reader. Chart responses report
  `major_body_ephemeris_jd_tt` when major planets are present.
  [Position and time-scale checks](wiki/03_validation/LIGHT_BOX_CONFORMANCE_PROGRAM.md#relative-planets-and-dated-position-routes)
- Chart-wheel collision groups report their `center_method`. When a group
  has no unique circular mean, the first member by name anchors the labels.
  Wheel configuration and scaled aspect orbs must be finite.
  [Chart-wheel layout](wiki/02_services/REST_API_REFERENCE.md#chart-wheel-packet-truth)
- PyPI publication reuses the successful acceptance and hardening checks
  for the exact tagged commit on the release-candidate branch. Maintainers
  can resume publication from `main` with an existing release tag.

### Fixed

- Nominal lunar occultations of planets and stars now verify both contacts
  independently. Fine scan steps no longer shorten the event, and a short
  window can recover a complete event inside one step. Python and REST omit
  events cut off by the requested interval. The nominal lunar radius and
  totality rules are unchanged. [Contact reports](docs/local-horizon.md)
- Single-angle lunar limb corrections now keep finite-distance perspective
  through the outline calculation. Missing angular coverage raises
  `LunarLimbProfileCoverageError` instead of reporting zero relief. Moira
  processes USGS LOLA terrain in bounded batches, retaining one point per
  angular bin. The historical NumPy reference remains unchanged.
- Mean Lilith now projects the IERS mean lunar apogee onto the ecliptic
  using Simon et al. (1994) mean inclination. Its speed is the derivative
  of the projected longitude, excluding the nutation derivative in both
  equinox modes. Recalculate saved Mean Lilith positions and speeds when
  you need results from the corrected model.
  [Issue #31](https://github.com/TheDaniel166/moira/issues/31) ·
  [Original report #18](https://github.com/TheDaniel166/moira/issues/18)
- Sky positions now use the Hohenkerk–Sinclair two-layer optical model for
  refraction. Below the model’s horizon or outside its supported weather
  and elevation range, Moira returns the airless altitude. REST
  `refraction_truth` reports the geometric altitude, correction and status.
  [Model limits and checks](wiki/03_validation/LIGHT_BOX_CONFORMANCE_PROGRAM.md#relative-planets-and-dated-position-routes)
- Single-planet REST calculations now use the ephemeris epoch and selected
  nutation mode for the observer’s sidereal time. The `center` field
  identifies whether the result is geocentric or topocentric. Planet and
  sky responses report the corresponding obliquity and, for a supplied
  observer, local sidereal time.
- Station events now convert UT1 to UTC for display. REST rise, set,
  transit, anti-transit and twilight times use the same conversion. The
  underlying Julian days remain in UT1.
  [Event timing checks](wiki/03_validation/LIGHT_BOX_CONFORMANCE_PROGRAM.md#stations-and-retrograde-state)
- `jd_from_datetime` rejects datetimes without a defined UTC offset.
  `datetime_from_jd` rejects non-finite and out-of-range Julian days.
- Horizontal coordinates retain precision near the zenith and nadir.
  `ecliptic_to_equatorial` returns 0° for undefined right ascension at a
  celestial pole. Use `transform_ecliptic_equatorial_with_truth` for a
  nullable angle.
- Sidereal longitudes just below 0° now wrap to just below 360°, keeping
  them in Revati. An exact nakshatra quarter boundary starts the next pada.
  `Moira.ayanamsa` and the REST ayanamsa and single-position nakshatra
  routes respect the configured ephemeris reader.
  [Sidereal checks](wiki/03_validation/LIGHT_BOX_CONFORMANCE_PROGRAM.md#dated-ayanamsa-and-single-longitude-nakshatra-placement)
- Jones chart shapes order tied longitudes by body name and report a 0°
  occupied arc when all ten bodies coincide. Extended midpoint and
  planetary-picture calculations retain `MC` regardless of input case.
- Fixed-target aspect searches use exact passes to find narrow orb windows
  between samples. Uranian equation and rectification searches and Ebertin
  ephemerides require a zero residual to count a stationary touch or a
  contact at a search boundary.

### Validation

- On the eight dates from [#18](https://github.com/TheDaniel166/moira/issues/18),
  the maximum Mean Lilith longitude difference from `pyswisseph` 2.10.3.2
  fell from 413.57″ in 7.0.0 to 1.83″ at matched TT. Both nutation modes
  gave these values to the nearest 0.01″. Independent checks of longitude
  and speed sampled 313,743 TT epochs from 4000 BCE through 8000 CE.
  [Verification and sampling intervals](https://github.com/TheDaniel166/moira/issues/31#issuecomment-7637043912)
- Expanded Light Box checks cover calendar and time conversions, coordinate
  transforms, planetary positions, true lunar apogee, houses, aspect
  strength, chart assembly and wheel geometry. Event checks include
  conjunctions, stations, rise, set and twilight.
  [Methods, reference data and limits](wiki/03_validation/LIGHT_BOX_CONFORMANCE_PROGRAM.md)

## [7.0.0] - 2026-12-01

### Added

- Support for the official short- and long-span IMCCE INPOP19a TDB planetary
  kernels as optional ephemerides.
  [Planetary ephemeris configuration](docs/builtin_ephemeris.md)
- Birth-moment paran contacts from fixed apparent directions, with a
  finite-distance Moon option for observer-dependent lunar horizon contacts.
  Results identify isolated contacts, non-isolated configurations, and
  unresolved coverage.
  [Birth-moment paran contacts](wiki/02_standards/API_REFERENCE.md#birth-moment-paran-contacts)
- Local Space destination alignment with along-track and cross-track angles,
  nearest points on fixed-direction angular lines, and exact crossings of
  those lines with Local Space great circles. Results report limiting points,
  overlaps, and polar compass conventions where applicable.
  [Local Space routes](wiki/02_services/REST_API_REFERENCE.md#local-space-routes)
- Fixed-direction zenith and nadir points, prime-vertical vertex and
  antivertex loci, and transit arrivals to frozen relocated angles in mundo
  and in zodiaco.
  [Fixed-direction locational geometry](wiki/02_standards/API_REFERENCE.md#fixed-direction-locational-geometry)
- Zodiacal and Placidian in mundo sextile, square, and trine lines to the
  MC, IC, ASC, and DSC, with point evaluation and bounded curve sampling.
  Zodiacal midpoint lines cover both rays of the axis and report unoriented
  endpoints at exact opposition.
  [Aspect-to-angle loci](wiki/02_standards/API_REFERENCE.md#aspect-to-angle-loci)
  · [Zodiacal midpoint loci](wiki/02_standards/API_REFERENCE.md#zodiacal-midpoint-to-angle-loci)
- Fixed-epoch Geodetic aspect and midpoint loci on the Sepharial grid, plus
  birth-time bounds and site membership for body, aspect, and midpoint loci.
  Results retain attained arcs, outer enclosures, gaps, and exact rational
  witnesses for derived membership calculations.
  [Geodetic routes](wiki/02_services/REST_API_REFERENCE.md#geodetic-routes)
- Relationship astrocartography for two independently framed synastry layers,
  the resolved Davison chart, and symbolic composite maps in an explicit
  tropical frame. Calculated composite maps report each selected body's natal
  coordinate origin for both inputs.
  [Relationship astrocartography](wiki/02_standards/API_REFERENCE.md#relationship-astrocartography)
- 31 new `Moira` facade methods and 15 typed REST endpoints expose the new
  locational calculations, including kernel-free requests for supplied geometry.
  [Astrocartography routes](wiki/02_services/REST_API_REFERENCE.md#astrocartography-routes)
- Vimshottari birth balance by elapsed time in the birth nakshatra, based
  on BPHS 46.16. The opt-in Python and REST methods return the lunar
  ingress and egress in JD UT1 alongside the period tree.
  [Rule and worked example](wiki/02_standards/DASHA_BACKEND_STANDARD.md#11-vimshottari-dasha)
- Sunrise-derived chart Hora for Shadbala when requested, with an optional
  IANA time zone and evidence of the applied Hora lord and sunrise.
  [Chart Hora](wiki/02_standards/SHADBALA_BACKEND_STANDARD.md#chart-hora)
- Raman's named Shadbala and Bhava Bala profile in Python and REST, with
  a dated ephemeris projection and a kernel-free route for replaying
  supplied operands.
  [Raman full-strength profile](wiki/02_standards/SHADBALA_BACKEND_STANDARD.md#raman-full-strength-profile)
- Deha periods at the sixth level of Vimshottari Dasha. Pass `levels=6`
  for Python sequences and current-period queries. REST supports level
  six on the current-period route and up to five levels for full sequences.
  [Vimshottari levels and defaults](wiki/02_standards/DASHA_BACKEND_STANDARD.md#11-vimshottari-dasha)
- The Python facade now offers `Moira.vimshopaka_bala` and
  `Moira.vimshopaka_all` for divisional strength scores, plus
  `Moira.kuta_profiles` and `Moira.kp_profiles` for the available matching
  and Krishnamurti profiles.
  [Python API reference](wiki/02_standards/API_REFERENCE.md)
- Krishnamurti Reader VI's 249-number horary cusp lookup in Python and
  REST, with exact sidereal bounds and the sign, star, and sub lords.
  [Source collation and worked example](wiki/06_roadmap/VEDIC_WAVE_4_PRIMARY_SOURCE_CHECKPOINT.md#kp-249-horary-number-to-cusp-lookup)
- Rao's sixty-hour Tājika charts in Python and REST. Each period opens at
  a 2°30′ sidereal solar step from its monthly anchor and includes the
  solved time, chart, and parent bounds.
  [Source and worked example](wiki/06_roadmap/VEDIC_REMAINING_WORK_REGISTER.md#tājika-below-the-month)
- Prāṇa, Deha, and Mṛtyu sphutas from Raman's *Prasna Marga* V.19 in the
  existing direct and dated Prashna calculations in Python and REST.
  [Source and worked example](wiki/02_standards/VEDIC_DIVISIONS_PRASHNA_CHOGHADIYA_STANDARD.md#prashna-marga-sphutas)
- Santhanam BPHS placement selection for Vimshopaka in all four groups,
  with per-division rule references, D1 relationships to the divisional
  lords, and Santhanam's chapter 7 raw-score grades in Python and REST.
  [Source rules and worked cases](wiki/02_standards/VARGA_BACKEND_STANDARD.md#15-santhanam-bphs-vimshopaka)
- Santhanam BPHS sign placement and the classical sixteen-division
  Shodashavarga bundle in Python and REST. The profile includes D1 and D3,
  gives the planetary lord for unequal D30 bands, and cites the applied rule
  for each placement.
  [Source rules and worked cases](wiki/02_standards/VARGA_BACKEND_STANDARD.md#14-santhanam-bphs-sign-placement)
- Sarasvati Mahal schedule-to-Sookshma selection in Python and REST. It
  derives the subject bird's main activity in a named samam and selects
  the subordinate bird and activity at an exact relative offset.
  [Edition rules and worked cases](wiki/02_standards/PANCHA_PAKSHI_RESEARCH_STANDARD.md#ved-020-sarasvati-mahal-schedule-to-sookshma-composition)
- Sarasvati Mahal nominal Pancha Pakshi schedules in Python and REST.
  Each schedule gives five concurrent bird activities per samam across
  the four lunar-half and day/night regimes.
  [Edition rules and worked cases](wiki/02_standards/PANCHA_PAKSHI_RESEARCH_STANDARD.md#ved-020-sarasvati-mahal-nominal-schedule)
- Sarasvati Mahal Sookshma bird selection in Python and REST. The
  selector pairs the edition's bird order with the exact activity intervals
  of a supplied samam under any of the four named timing policies.
  [Edition rule and worked cases](wiki/02_standards/PANCHA_PAKSHI_RESEARCH_STANDARD.md#ved-020-sarasvati-mahal-sookshma-bird-assignment)
- Sarasvati Mahal Adhikāra Pakshi lookup in Python and REST, with 28
  collated lunar-half, weekday, and day/night assignments and source locators.
  [Edition rules and worked cases](wiki/02_standards/PANCHA_PAKSHI_RESEARCH_STANDARD.md#ved-020-sarasvati-mahal-adhikāra-bird)
- Sarasvati Mahal Pancha Pakshi Sookshma timing in Python and REST, with
  explicit waxing and waning day and night policies.
  [Edition rules and worked clocks](wiki/02_standards/PANCHA_PAKSHI_RESEARCH_STANDARD.md#ved-020-sarasvati-mahal-sookshma-timing)
- Abū Maʿshar annual revolution profiles in Python and REST. Both charts
  use the Almagest mean-Sun clock and planetary model, with birthplace
  and Alcabitius as documented reconstruction choices.
  [Source and worked checks](wiki/06_roadmap/WESTERN_TRACK_C_IMPLEMENTATION_PLAN_2026-11-28.md#almagest-table-model-and-verification)
- Birth-time evidence comparison for Lilly’s direct Midheaven trine in
  Python and REST. Added birth-relative tropical solar returns by ordinal.
  [Western Track C](wiki/06_roadmap/WESTERN_TRACK_C_IMPLEMENTATION_PLAN_2026-11-28.md)
- REST coverage for planetary moon snapshots and bounded searches for
  transits, occultations, and eclipses of those moons. Added chart
  relocation, house and placement comparisons, sidereal charts with
  Galactic ayanamsa presets, planet time series, coordinate rotations,
  time conversion, and sidereal time.
  [REST API reference](wiki/02_services/REST_API_REFERENCE.md)
- REST operations for strict orbit variants, published asteroid identities
  and orbit classes, eight-phase synodic cycles, nominal orbital-period
  ratios, and bounded heliocentric events.
  [Orbit variants and classifications](wiki/02_services/REST_API_REFERENCE.md#strict-orbit-variants)
- Bounded geocentric and Jupiter–Saturn conjunction searches, eclipse
  snapshots and natal eclipse contacts, multi-body void-of-course searches,
  rise/set availability, and stellar and lunar visibility operations.
  [Phenomena routes](wiki/02_services/REST_API_REFERENCE.md#phenomena-routes)
- REST coverage for bounded return series, progression aggregates,
  midpoint trees and activations, aspect strength and graphs, dispositorship
  policy comparisons and networks, fixed-star conditions, and Ptolemaic
  planetary ages. Muhurta search can return clock and sample evidence.
  [REST API reference](wiki/02_services/REST_API_REFERENCE.md)
- Bhava, Hora, and Ghati Lagna using the elapsed time since local sunrise,
  plus Pushkara Navamsa and Pushkara Bhaga.
  [Special Lagnas and Pushkara](wiki/02_standards/SPECIAL_LAGNAS_PUSHKARA_STANDARD.md)
- Khara 64th Navamsa and 22nd Drekkana, Prashna Marga sphutas, and day and
  night Choghadiya intervals with local solar boundaries.
  [Divisions, Prashna, and Choghadiya](wiki/02_standards/VEDIC_DIVISIONS_PRASHNA_CHOGHADIYA_STANDARD.md)
- Annual Tithi Pravesha, monthly Tajika charts, and Rath Narayana Dasha.
  Annual and monthly return results retain the timing and policy evidence
  used to derive each chart.
  [Source and verification record](wiki/06_roadmap/VEDIC_WAVE_3_PRIMARY_SOURCE_CHECKPOINT.md)
- Charak Ashtakoota and Iyer Porutham matching profiles, with separate
  factor results for each tradition.
  [Kuta and KP source record](wiki/06_roadmap/VEDIC_WAVE_4_PRIMARY_SOURCE_CHECKPOINT.md)
- Krishnamurti sign, star, sub, and sub-sub chains for planets and Placidus
  cusps, four direct house significator ranks, and five ruling-planet
  roles. Natal Vimshottari period interpretation reports the direct
  house evidence for education, marriage, and service through Sookshma.
  [KP implementation record](wiki/06_roadmap/VEDIC_REMAINING_WORK_REGISTER.md#68-kuta-matching-and-kp-planetary-and-cusp-chains---27-november-2026)
- Four named lunar-month profiles for exceptional Purnimanta and regional
  Kshaya naming. The observance catalogue and evaluator include one
  Mahashivaratri profile with ordinary Magha date selection, vow timing,
  and conditional next-morning parana. The recurring paired-Magha date is
  admitted when both half-tithi calculations put the sole fully covered
  Nisitha in Magha. Unresolved ritual cases return an explicit availability
  status.
  [Lunar months and festival policy](wiki/02_standards/LUNAR_MONTH_AND_FESTIVAL_POLICY.md)

### Changed

- `Moira()` now defaults to an offline C++ VSOP87 ephemeris corrected against
  JPL DE441, with planetary state coverage from about 1550 to 2650. Select a
  DE441 or INPOP19a SPK with `kernel_path` or `MOIRA_KERNEL_PATH`. Direct-kernel
  products such as strict bounded eclipse evidence still require their admitted
  SPK.
  [Built-in planetary ephemeris](docs/builtin_ephemeris.md)
- The bundled asteroid SPK now serves Ceres, Pallas, Juno, Vesta, Chiron, and
  Pholus from 1600 to 2500. Additional asteroid positions are available through
  external catalogs.
- Transit astrocartography can hold the natal equator, equinox, and Greenwich
  sidereal orientation fixed while mapping apparent geocentric transit
  directions. The existing REST transit route accepts `natal_jd_ut1` and
  reports the event and natal UT1 and TT epochs.
  [Dynamic astrocartography](wiki/02_standards/API_REFERENCE.md#fixed-star-and-explicit-epoch-dynamic-astrocartography)
- Vimshottari REST period results now include a chart-ready ISO 8601
  `start_utc` derived from the UT1 start, including any clipping at
  birth. The field is null when the chart input cannot represent the instant.
  [REST API reference](wiki/02_services/REST_API_REFERENCE.md)
- Paran search can filter by body pair or axis family while preserving
  the underlying crossing inventory.
  [Phenomena routes](wiki/02_services/REST_API_REFERENCE.md#phenomena-routes)

### Fixed

- Śrīpati planetary Dig Bala now uses the angular house centers. Bhava Bala
  uses the center sign for the house lord and directional class, and the
  center longitude for aspects. Previously calculated strengths and
  rankings can change.
  [Dig Bala](wiki/02_standards/SHADBALA_BACKEND_STANDARD.md#dig-bala) ·
  [Bhava Bala](wiki/02_standards/SHADBALA_BACKEND_STANDARD.md#bhava-bala-raman-part-ii)
- `solar_return` and `POST /v1/returns/solar` select the first tropical
  return within the requested Gregorian UT1 year. If there is no crossing,
  Python raises `ValueError` and REST returns HTTP 422.
  [Solar return dates](wiki/02_services/REST_API_REFERENCE.md#transits-returns-batch-and-visibility)
- Monthly and sixty-hour Tājika charts close the annual cycle at the next
  sidereal solar return, even when it falls in the same Gregorian year
  or skips the next year.
  [Tājika timing](wiki/02_services/REST_API_REFERENCE.md#raos-sixty-hour-tājika)
- Locational geometry preserves small separations across Greenwich, the date
  line, and the poles. Paran and angular-line queries report unresolved
  branches where rounding obscures a contact, crossing, or tangency. Frozen
  arrival searches retain the anchor endpoint and report time-scale gaps.
- Synastry REST maps admit supported small bodies with loaded ephemerides and
  reject duplicate identities. Geodetic midpoint requests resolve source
  names and canonical IDs before checking pairs. Relationship map routes
  return HTTP 422 for birth times outside the representable UTC range and
  for settings the selected construction cannot use.

### Validation

- The Windows audit compared 2,115,482 states across 13 routes with
  DE441. The largest sampled differences were 5.114 mm in position and
  0.000112 mm/s in velocity, rounded upward. An offline chart test
  exercised all six bundled asteroids with network access and external
  kernels blocked.
  [7.0.0 validation](wiki/03_release/RELEASE_NOTES_7.0.0.md#validation)

## [6.15.0] - 2026-11-24

### Added

- Opt-in solar and lunar eclipse diagnostics for central-path hybrid
  evidence, lunar shadow candidates, solar visibility at a site and near a
  supplied seed, instantaneous central-cap geometry, and swept-footprint
  interior witnesses. The results identify the model, evaluation limits,
  and unresolved geometry. [Eclipse diagnostic API](docs/eclipse-diagnostic-api.md)
- `EclipseCalculator.solar_evidence()` and `lunar_evidence()`, with equivalent
  `POST /v1/eclipses/solar/bounded-evidence` and
  `POST /v1/eclipses/lunar/bounded-evidence` routes. Solar products cover
  occurrence, central-path transitions, instantaneous topology, the swept
  central footprint, and WGS84 geographic cross-track width. Lunar products
  cover occurrence, contacts, and extrema for the geometric-Moon Danjon
  angular and static finite-cone models. Each product reports its own bounds,
  status, source, and evaluation budget. [Bounded eclipse evidence](docs/eclipse-bounded-evidence.md)
- Opt-in solar path and global-circumstances `/availability` routes report
  why a legacy support width is unavailable, including incomplete generator
  intersections and central-axis boundaries. The bounded WGS84 geographic
  width is a separate product. [Solar path and width validation](docs/architecture/ECLIPSE_STAGE7_READINESS.md)
- Eight `GalacticAyanamsa` presets for the Python sidereal APIs. Five use
  Sagittarius A* and three use the ecliptic intersections of the AllWISE
  2024 or Liu–Zhu–Zhang 2011 Galactic planes. The computation-truth result
  records the source, projection, and sidereal target in mean and true
  modes. The doctrine also records the Mardyks/Skydram and Fiorenza epoch
  settings for `UserDefinedAyanamsa`.
  [Ayanamsa doctrine](wiki/02_standards/AYANAMSA_DOCTRINE_STANDARD.md#25-galactic-anchors)
- `moira.planetary_moons.PlanetaryMoons` returns chart-time snapshots for
  four Jupiter moons and eight Saturn moons. A snapshot includes geometric
  planet-relative states, Earth-view sky offsets, illuminated fractions,
  and active planet–moon transits, occultations, and solar eclipses at the
  moons. It uses an explicitly supplied DE441 and manifest-verified JUP365
  and SAT441 extracts, with joint state coverage of approximately 1750–2200.
  [Planetary moons and kernel preparation](docs/PLANETARY_MOONS.md)

### Changed

- The separately installed asteroid catalog `2026.11.24.1` qualifies
  11,250 bodies in 450 shards against the 1 m position and 0.01 mm/s
  velocity limits at sampled JPL epochs. It includes the 27 trans-Neptunian
  objects introduced in the preceding catalog, with their explicit JPL SPK
  IDs and orbit classifications. Asteroid family-resonance responses can
  return `null` for `mpc_number` on unnumbered targets.
  [Catalog provenance](PROVENANCE.md)
- Eclipse computations can retain split TT/TDB epochs through supported
  ephemeris routing and interpolation. Bounded products disclose their
  source and clock policies and retain uncertainty where a source, seam,
  or evaluation budget prevents a complete result.
  [Bounded eclipse evidence](docs/eclipse-bounded-evidence.md)

### Fixed

- Solar returns now resolve within the requested Gregorian UT1 year.
  The REST search receipt comes from the same calculation as the return.
  Varshaphal selects its year by the sidereal solar crossing.
- The Python and native Type 13 paths follow NAIF's window encoding,
  centering, and TDB epoch conventions. The writer emits standard Type 13
  records, and known historical Moira identifiers retain their original
  interpretation. For unmarked historical files, callers can select the
  legacy convention explicitly.
  [Compatibility notes](wiki/03_release/COMPATIBILITY_NOTES_6.15.0.md)
- Solar and lunar eclipse searches now order next and previous results by
  the represented eclipse maximum, including the local maximum for the
  location-specific solar search. Neighboring phase windows are checked
  when their maxima can straddle the request time. Native bulk searches
  refine candidate phases using the same phase observable before applying
  inclusive range boundaries. [Eclipse search ordering](docs/ECLIPSE_EVENT_ORDERING.md)
- Unavailable sample times in geocentric planetary longitude-rate queries
  now carry an explicit coverage flag on `OutOfRangeError`.
- Pullen Sinusoidal Delta preserves its expanded-quadrant width law when the
  narrow quadrant drops below 30° and its middle house collapses. Cusps
  remain continuous at the threshold, including both crossings in the
  high-latitude regression. [Pullen admission doctrine](wiki/01_doctrines/houses/pullen_sinusoidal_admission_doctrine.md)

### Validation

- Regenerated the native solar, native lunar, and NASA-compatible lunar
  eclipse catalogs over the frozen five-millennium source interval. The
  acceptance record covers all 26 selected lunar neighborhoods and 20 solar
  central-path requests, three full-Earth solar occurrence exclusions, and
  event-wide boundary enclosures for 92 solar paths. All 92 selected
  geographic-width requests met the default 1 km numerical interval span
  at the 4,096-evaluation budget. A separate audit checked 424 NASA and 17
  EclipseWise published widths against their printed Besselian inputs and
  width convention.
  [Eclipse catalog acceptance](docs/architecture/ECLIPSE_STAGE7_READINESS.md)
- Added independent ERFA frame checks for all eight Galactic presets in
  mean and true modes over ten epochs, and CSPICE checks for planetary moon
  states, phases, disk contacts, and retention of the original SPK segments.
  The moon tests include Hubble's observed 2009 Saturn quadruple transit.
  [Galactic validation](wiki/02_standards/AYANAMSA_DOCTRINE_STANDARD.md#4-validation) ·
  [Planetary moons validation](docs/PLANETARY_MOONS.md#focused-verification)

### Documentation

- Recorded the duplicate hardening and acceptance runs on the same commit
  during release preparation and PyPI publication. The proposed CI change
  remains an unscheduled follow-up. [Release gate follow-up](docs/architecture/CI_RELEASE_GATE_DUPLICATION.md)

## [6.14.1] - 2026-11-15

First published release of the 6.14 line. It carries every 6.14.0 change
below. 6.14.0 was tagged but its publication workflow failed before any
distribution was built, so upgrades from 6.13.1 receive the whole 6.14.0
feature set here.

### Fixed
- macOS arm64 wheels failed to import. The AVX2 interpolation kernel is
  compiled only on x86, but its four dispatch call sites were guarded by a
  runtime CPU check alone, so a non-x86 build still emitted references to
  symbols it never compiled and `dlopen` failed on the finished wheel. They
  are now guarded by `MOIRA_NATIVE_AVX2_COMPILED`, the same condition CMake
  uses to compile the implementations. x86 behaviour is unchanged.
- `sothic_drift_rate` documented a drift of "~0.242 days/year", the
  tropical-year excess. Sirius's heliacal rising recurs near the Julian year,
  so the rate is about 0.25, which is what this module's own
  `533265 / 1460 = 365.25` cycle identity already assumed. Measured 0.2491 to
  0.2509 d/yr against DE441.

### Changed
- `sothic_epochs` documented its result as "one per epoch found". It is one
  per *year* within tolerance, and consecutive years are a single realignment
  window whose width is `2 * tolerance / 0.25` by construction.
- `predict_sothic_epoch` now states how far its fixed 1460-year projection
  sits from the realignment the engine computes: 2 years at one cycle back
  from AD 139 and 5 at two, widening by about 3 years per cycle.
- `SothicHeliacalPolicy` carries the Egyptological source for its 10 degree
  arcus visionis, Gautschy (2011), together with the plausible 9 to 11 band
  and the day-per-degree sensitivity.
- `moira.facade` re-exports `SothicDriftSample` and `SothicDriftFit`, so a
  facade caller can name the type `SothicRisingSeries.fit_drift()` returns.

### Validation
- The AVX2 fix is verified by compiling a translation unit that calls all four
  dispatch wrappers and dumping its undefined symbols: 4 before the fix with
  the macro undefined, 0 after, and 4 still resolved by linking on x86.
- The Sothic drift rate is now anchored against real risings at two epochs
  three thousand years apart, replacing a synthetic test that took its
  expected value from the docstring it was meant to check.

## [6.14.0] - 2026-11-14

Tagged but never published. Its changes ship in 6.14.1.

### Added
- Out-of-bounds declination solver (`moira.out_of_bounds`), with
  `Moira.out_of_bounds()` and `POST /v1/out-of-bounds/search`. A body is out of
  bounds when the magnitude of its geocentric apparent declination exceeds the
  true obliquity of date. Both terms move, so entries and returns are solved as
  roots of `|declination(t)| - obliquity(t)`, and the extremal declination
  inside each excursion is solved as a root of the declination rate rather than
  read off a scan grid.
- Every returned crossing carries a conditioning receipt: the declination rate,
  the obliquity rate, the rate of the bound function itself, the solver's
  achieved tolerance, and the time cost of one arcsecond of declination error.
  Measured on this engine that cost runs from about 6 seconds per arcsecond at
  a steep lunar crossing to over an hour at a Plutonian one, so an instant
  cannot be judged without it.
- Window-edge semantics are explicit. A body already out of bounds at the range
  start reports a clipped entry, one still out at the range end a clipped
  departure, and either marks the duration as a lower bound.
- The scan cadence is derived from the body's own measured bound-function rate,
  never from a per-body name table, and intervals that are not provably clear of
  a root are refined recursively. Planets, points, asteroids and comets are all
  admitted, including family-qualified `asteroid:Name` and `comet:Name` forms.

- A declared evaluation budget, `OutOfBoundsPolicy.max_declination_evaluations`.
  Search cost is linear in the requested span, so the REST route always imposes
  a ceiling of 100,000 declination evaluations. An exhausted budget raises
  `OutOfBoundsBudgetError` rather than returning a truncated excursion list,
  which could not be told apart from a genuinely quiet interval.
- Sothic drift fitting: `SothicRisingSeries.fit_drift()` and
  `POST /v1/sothic/drift-rate`, returning a `SothicDriftFit` whose
  `rate_days_per_year` is calendar days per astronomical year, positive for a
  later rising date. Fewer than five found years reports
  `insufficient_found_years` with a null rate rather than a guess. The response
  names its own policy rather than implying it: ordinary least squares, found
  years excluded without imputation, shortest signed step between found years
  for calendar unwrapping, and an exact half-year step keeping its sign.

### Fixed
- macOS arm64 wheels failed to import. The AVX2 interpolation kernel is
  compiled only on x86, but its four dispatch call sites were guarded by a
  runtime CPU check alone, so a non-x86 build still emitted references to
  symbols it never compiled. They are now guarded by
  `MOIRA_NATIVE_AVX2_COMPILED`, the same condition CMake uses to compile the
  implementations, so a build can no longer reference a kernel it did not
  build. Behaviour on x86 is unchanged.
- Comet topocentric apparent places. `sky_position_at()` built a geocentric
  apparent vector for a comet and then shifted it, so the observer's own
  position was ignored: no parallax, and diurnal aberration applied about the
  wrong origin. Comets now take an observer-centred light-time solve.
  Topocentric comet right ascension and declination therefore change value;
  geocentric comet positions from `comet_at()` and `planet_at()` do not.
- `moira.facade` re-exports `SothicDriftSample` and `SothicDriftFit`. Twenty-three
  other Sothic names already reached the facade, so a facade caller could invoke
  `SothicRisingSeries.fit_drift()` and receive a type it could not import from
  the same surface.
- Astrocartography comet lines now project right ascension from the selected
  observer rather than from the geocentre, and require a loaded comet kernel
  instead of assuming one. Comets are excluded from chart assembly in line
  context, which wants an ecliptic position they do not supply there.
- `transits_equatorial._declination` routed small bodies through `asteroid_at`
  only, so comet names fell through to the star resolver and raised. Small
  bodies now route through `planets.planet_at`, the engine's unified front door,
  which admits asteroids and comets alike. Declination parallels and
  contra-parallels for comets work as a result. Asteroid results are unchanged
  and bit-identical.

### Validation
- A measured lunar counterexample is now an acceptance test: on 2020-03-05 the
  Moon is out of bounds for 4.32 hours, clearing the obliquity by only 20.6
  arcseconds. A 1-day scan step misses it in 8 of 10 grid phasings, and the
  0.25-day step `transits._auto_step` assigns the Moon misses it in 2 of 10.
- Thirteen independent brute-force comparisons against a fine grid built from a
  separate declination path agree on every excursion count and edge.
- Comet topocentric places are checked against an independent ERFA reduction,
  agreeing to better than 2e-5 arcsecond of separation for 1P/Halley at a
  topocentric site, alongside an analytic linear-comet light-time check.
- The Sothic drift rate is checked against the DE441 annual rising series and
  the engine slope.
- Because `_sky_position_at_impl` is a shared service, its dependent suites
  were run as well: astrocartography, physical horizon, local space, rise/set,
  frame positions and the rendering adapter.

### Known limitations
- The asteroid arm of `sky_position_at()` still uses the geocentric-apparent
  vector with a topocentric shift, rather than the observer-centred solve
  comets now receive. The difference is negligible for a main-belt body and is
  not for a near-Earth one; the asteroid path is now the weaker of the two.

## [6.13.1] - 2026-11-09

First published release of the 6.13 line. It carries every 6.13.0 change below.

### Fixed
- Record the Pydantic 2.14.3 REST schema renderer in the Light Box inventory,
  which stopped the 6.13.0 release workflow.

## [6.13.0] - 2026-11-09

Tagged but never published. Its changes ship in 6.13.1.

### Added
- Five house systems: Alova-Topocentric, Makransky Sunshine, Sripati, Savard-A
  and Porphyry with a 5-degree prespan.
- Pattern detection accepts `pattern_orbs`, one exact limit per pattern, and
  `orbs`, exact limits by aspect name or angle, beside `orb_factor`. The most
  specific setting wins. Defaults are unchanged, and each result records the
  limits it used.
- `pattern_default_orbs()` and `GET /v1/patterns/default-orbs` publish every
  pattern's default limits, and pattern geometry reports its `aliases` on REST.
- The pattern coherence surface is exported through `moira` and `moira.facade`.

### Changed
- Pattern coherence policy `v2-draft` grades thirty more aspect patterns,
  including the ten mathematical layouts, and every generated harmonic layout,
  with catalog reference orbs for the aspects they add. Existing grades do not
  change.
- Generated harmonic layouts are named by family, such as `Novile Triangle
  1-2-3`. Layouts matching a registered pattern take its name and apex. The
  numbered forms remain in `GeometricPatternTemplate.aliases`, but
  `pattern.name` changes for callers that compare it.

### Fixed
- Reject planetary queries that would reuse a warmed cache after their reader
  or kernel pool has closed.
- Route planetary longitude-rate samples through the canonical reader when
  native planning detects an SPK segment change across the stencil.
- Apply the reader's SPK coverage and overlap priority at planetary emission
  epochs, including when every observation sample selects the same segment.
- Start Zariel houses at RAMC + 90° in right ascension, as its 1935 source
  describes, instead of at the Ascendant's right ascension. Zariel cusps change.

## [6.12.1] - 2026-11-03

### Changed

- Website documentation exports now run independently of engine releases.
  The wheel checks exercise the installed native transit evaluator with
  a synthetic SPK on each platform.
  [6.12.1 release notes](wiki/03_release/RELEASE_NOTES_6.12.1.md)

### Fixed
- Restore native apparent longitude evaluation in transit searches. The shared
  fixed-target scanner introduced for Geodetic timing retains its connected
  orb windows, stationary/contact checks, bounded coverage and incomplete-search
  failures, while reusing canonical samples and omitting unused planetary and
  True Node speed evaluation. Existing native default-mode admission and scalar
  fallback remain explicit; no numerical solver tolerance changes.
- Return frozen-longitude aspect grids in reverse chronological order when
  `search_motion="backward"`.

## [6.12.0] - 2026-11-02

### Added
- **Python 3.15 Wheels**: `cp315` wheels are built for every platform. A 3.15
  wheel builds with pybind11 3.1.0 and with 2.13.6 (the oldest the `>=2.12`
  floor allows in practice), loads, and passes the native parity tests. The
  release workflow moves to cibuildwheel 4.3.5 (4.1.0 predates default 3.15
  support) and now imports every built wheel with its compiled extension before
  upload; before this, no built wheel was ever imported. A `Python 3.15
  Compatibility Gate` in `release-hardening.yml` runs the kernel-free native,
  time and frame checks, and `scripts/check_ci.py` accepts jobs that depend on
  jobs for another Python. On 3.15, 709 of 734 unit, server and native test
  files pass; 20 of the other 25 fail the same way on 3.14, and none of the
  remaining five is a Python 3.15 defect. `pyyaml` and `lazrs` have no 3.15
  wheel yet (the first installs from source as pure Python; `lazrs` means the
  `lunar-graze` extra cannot be fully installed on 3.15).
- **Fixed-Star Position Products**:
  - `star_at`, `all_stars_at`, `stars_near`, `stars_by_magnitude`,
    `Moira.fixed_star` and the constellation, Behenian, royal-star and
    star-group helpers take `product="apparent"` (default), `"astrometric"`
    or `"geometric"`. `FixedStarTruth.position_product` names the product.
  - `POST /v1/stars/position` and `/v1/stars/bulk` take the same `product`
    (default `apparent`). An apparent request without the server's planetary
    kernel returns `503`; an unknown product returns `422`. Bulk `skip_missing`
    now skips only unresolvable names, and the response echoes `product`.
  - Provenance `stage_sequence` names the pipeline stages for each product.
  - The apparent product adds annual parallax, light deflection by the Sun,
    Jupiter and Saturn, and annual aberration from the DE441 Earth state. It
    needs a planetary reader and fails closed without one.
  - All catalog stars now go through one pipeline: a shared space-motion core
    (`moira/_stellar_space_motion.py`) from each row's own reference epoch,
    then one shared Earth stage, then the frame of date.
  - REST star provenance carries `position_product` and `motion_model`.
  - Standard: `wiki/02_standards/FIXED_STARS_BACKEND_STANDARD.md`.
- **Lilly Reception And Moon Exposure (P2, P3)**: `Moira.lilly_reception_at`,
  `Moira.lilly_moon_trace_at` and `Moira.lilly_void_of_course_at` (definition
  required), every P2/P3 name exported from `moira` and `moira.facade`, and
  `POST /v1/horary/lilly-reception` and `POST /v1/horary/lilly-moon`. The P3
  lunar trace now reads longitudes through the speed-free `planet_at` route
  (about five times faster, identical results) and accepts a `KernelPool`.
- **Lilly Perfection Routes (P4)**: `moira.horary_perfection_routes` computes
  Lilly's 1647 perfection routes and blocking events for one principal pair:
  aspect-specific direct perfection, translation (p.111 and p.126 readings),
  collection, mutual reception and the dwelling exception, with prohibition,
  refranation and frustration, over a bounded seven-planet trace of contacts,
  stations and ingresses. Every textual reading is required; no verdict is
  produced. Exposed as `Moira.lilly_perfection_routes_at`, from `moira` and
  `moira.facade`, and as `POST /v1/horary/perfection-routes`. The v1
  `lilly_perfection_at` classifier is unchanged.
  A call takes about 5 s (was about 50 s): the trace reads longitudes through
  a speed-free form of `planet_at`'s default route with shared per-epoch
  contexts, bit-identical to `planet_at(...).longitude`.
  Book II readings (from the Book II collation): `book_ii_practice`
  translation (a translator still applying to the first principal, C13;
  translator not retrograde, combust or cadent; an impeded infortune receiving
  the light must be received), refranation by either principal's station,
  frustration of aspects, a Book II collection (an infortune collector must
  receive both principals; collector unimpeded and staying in its sign), the
  dwelling placement as a route of its own, malevolent aspect as a square or
  opposition from a malefic or evil-house lord without reception, and
  beholding not required. Reception now qualifies a direct square or
  opposition without removing blockers. The four new reading fields are
  required; `LILLY_BOOK_II_PRACTICE` names the attested selection, and REST
  accepts `readings_preset: "lilly_book_ii_practice"` in place of `readings`.
- **Ayanamsa Doctrine**: every ayanamsa now says what kind of claim it makes,
  and the textual families the sources support are computable
  (`moira/ayanamsa_doctrine.py`; wiki/02_standards/AYANAMSA_DOCTRINE_STANDARD.md).
  No existing system's value changes.
  - Provenance: `ayanamsa_doctrine(system)` returns family, layer, anchor,
    the textual values for the anchor star (e.g. Citrā 180° in the Sūrya
    Siddhānta only, 183° elsewhere), identification certainty (Pingree &
    Morrissey 1989), sources and caveats. `AyanamsaComputationTruth` gains
    `doctrine_family`, `doctrine_layer` and `doctrine_terms`.
  - `GrahalaghavaAyanamsa`: Grahalāghava 2.7, (Śaka − 444)/60°, with the
    year convention and stepping stated; checked against the published
    worked values.
  - `PolarStarAyanamsa`: a junction star held at its Sūrya Siddhānta or
    Grahalāghava polar longitude of date; matches an ERFA composition within
    0.00001″. `siddhantic_polar_to_ecliptic` reduces catalogue entries.
  - `SuryaSiddhantaLibrationAyanamsa` (reproduces Burgess's 20°24′38.67″ for
    1860 to 0.001″) and `SuryadevaTrepidationAyanamsa`, both labelled
    reconstructions.
  - REST: the sidereal and Nakshatra requests accept `ayanamsa_doctrine`; the
    systems list and ayanamsa responses carry the `doctrine` record.
- **Star Product Policy Choices For Star Techniques**: three techniques keep
  their astrometric default and offer the apparent star explicitly.
  - Ayanamsa: new systems `True Chitrapaksha (apparent)`, `True Revati
    (apparent)`, `Aldebaran (15 Tau, apparent)`, `True Pushya (apparent)` and
    `True Mula (apparent)` place the anchor on the apparent star; supported by
    the sidereal API, Gochara (certified interval search), Muhurta and
    Kalachakra. `AyanamsaComputationTruth.anchor_product` names the product.
  - Fixed-star heliacal search: `HeliacalSearchPolicy.star_product`. The native
    search gains `ApparentStarEvaluator`; native apparent-place corrections now
    live once in `src/native/include/apparent_place.hpp`.
  - Star rise/set, transit and parans: `RiseSetPolicy.star_product` and
    `star_product=` on `get_transit`, `horizon_crossing_availability`, the
    paran search, site, field and natal functions, and the REST rise/set,
    transit, paran and paran-packet requests (apparent without a kernel: `503`).
- **Catalog Radial Velocities**: the star registry gains `ref_epoch_jd`,
  `frame`, `radial_velocity_km_s` and `radial_velocity_status`. SIMBAD
  velocities of grade A-D are admitted for 1,619 of 1,809 stars; the rest are
  `unknown` and propagate as zero. Per-star sources are in
  `star_provenance.json`.
- **Binary Stars On Their Orbits**:
  - Sirius A and α Centauri A and B (Rigil Kentaurus, Toliman) are placed at
    their share of the relative orbit about the system's centre of mass, which
    moves in a straight line in space.
  - Results report `motion_model: "binary_orbit"`; every other star reports
    `"straight_line"` and is unchanged.
  - Orbits: Bond et al. 2017 (Sirius) and Akeson et al. 2021 (α Centauri).
  - Centres of mass: the Hipparcos 1997 orbital solution for Sirius, and a
    straight-line refit of Akeson's ALMA and Hipparcos positions for
    α Centauri. Akeson's published motion follows constant RA/Dec rates.
  - `moira.multiple_stars` gains `SystemBarycentre`, `component_offset_arcsec`
    and per-component `registry_name`. Native heliacal searches receive each
    component's path linearised over the search window. Gochara windows refuse
    a binary component as a live sidereal anchor.
- **Geodetic Analysis On The Facade**:
  - New `Moira` methods: `geodetic_houses`, `geodetic_overlay`,
    `geodetic_compare`, `geodetic_loci`, `geodetic_transits` and
    `geodetic_uncertainty`.
  - Each composes the Geodetic analysis modules with the engine's own reader
    on one epoch: the natal snapshot is built first, and a place's figure
    reuses its UT1/TT and offset.
  - Each equals the hand-built composition exactly.
  - No `moira.facade` module export or REST route is added.
- **Kernel-Free Geodetic Analysis REST**:
  - New routes `POST /v1/geodetic/houses`, `/geometry`, `/sensitivity` and
    `/uncertainty`. Every input is supplied by the caller, and none touches
    the engine.
  - Each route calls one owning function, and its output equals that call
    exactly.
  - `/houses` defaults to the Geodetic strict house policy.
  - `/geometry` admits latitudes up to ±90 so `polar_refusal` is reportable.
  - `/uncertainty` caps sampling at 4096 evaluations.
- **Geodetic Timing REST (P10-03c)**:
  - New route `POST /v1/geodetic/chart/transits`. It finds when one mover
    aspects a place's Geodetic angles, which are frozen at `reference_dt`.
  - Bounds: a span of at most 366 days, `step_days` from 0.25 to 5 (default
    0.5), 1 to 8 aspects with orbs at most 10°, and the owner's budgets as
    ceilings.
  - Cached by validated request.
  - Events and window boundaries are JD UT1, each with a UTC rendering.
  - Coverage resources, gaps, the bound ephemeris clock and the semantics
    strings are all serialized.
  - An exhausted budget returns 200 with `complete: false`.
  - Design record: `docs/architecture/P10-03C_GEODETIC_TIMING_TRANSPORT_DESIGN.md`.
- **Geodetic Analysis REST (P10-03b)**:
  - New routes under `/v1/geodetic`: `chart/houses`, plus chart-backed and
    direct forms of `overlay`, `compare` and `loci`.
  - Chart-backed routes read natal positions through the server engine. Direct
    routes take supplied tropical longitudes in a declared frame and never touch
    the engine.
  - Bounds: at most 12 bodies, 1 to 24 uniquely identified places, and loci
    steps of 0.5° to 10° with at most 20,000 evaluations.
  - Compare isolates each failing place by default. Body failures are collected
    only on request, and are then serialized.
  - Every response carries snapshot provenance, including the ayanamsa system
    and offset.
  - Loci are analytic polylines with residual witnesses and exclusions, not
    rendered maps.
  - Design record: `docs/architecture/P10-03B_GEODETIC_ANALYSIS_TRANSPORT_DESIGN.md`.
  - `Moira.geodetic_compare` gains `place_error_policy`, which defaults to
    `error_policy`.
- **Geodetic Analysis Expansion**: added explicit immutable body snapshots,
  full house figures, static overlays, segmented inverse angle loci, supplied-
  place comparisons, and fixed-reference transit timing in their owning
  Python modules. Canonical/qualified minor-body and comet identities retain
  aliases, frames and known epochs; no catalog sweep, REST route, download
  behavior, facade export, or package version change is introduced.
- **Nonlinear Geodetic Uncertainty Diagnostics**: analytic whole-box branch
  checks precede bounded deterministic sampling, circular sample arcs and
  linearization residuals. These sampled diagnostics are not error bounds.
- **Coverage-Aware Fixed Geodetic Timing**: explicit frozen tropical anchors,
  directed aspect branches, stationary touches, connected orb windows with
  repeated passes, disjoint SPK coverage and reduction padding, finite budgets,
  and visible partial/incomplete states. Times are JD UT1, not civil UTC.
- **Typed Geodetic Location Metadata**: added immutable `GeodeticLocation`
  input and `geodetic_chart_at_location`. Latitude kind, datum/reference
  frame, decimal-year coordinate epoch, ellipsoidal height, and source are
  retained as metadata; supported latitude kinds remain numerically
  pass-through. Geocentric latitude is refused until an explicit conversion is
  selected.
- **Detailed Geodetic Equivalents Receipt**: added an immutable chart-backed
  result that records each body's source tropical longitude, selected-zodiac
  longitude, geographic equivalent, chart UT/TT, and ayanamsa provenance. The
  existing dictionary-returning wrapper remains compatible.
- **Caller-Controlled Geodetic Sensitivity**: added analytic local MC/ASC
  derivatives and first-order L1 response estimates from caller-supplied input
  uncertainties. Results are explicitly not guaranteed error bounds, and
  uncertainty ranges crossing calculation-domain boundaries are refused.
- **Physical-Horizon Research Specification**: separated a possible
  frame-aware geometric/apparent horizon capability into
  `wiki/05_research/geodetic/GEODETIC_PHYSICAL_HORIZON_SPEC.md`; no physical
  horizon calculation or transport route is introduced.
- **Extended Aspect Catalog**: Tao (165°), Hexadecile, Seminovile, Untion and
  twenty further exact-fraction minor aspects, canonical alias resolution
  across Python and REST, and the eight missing primitive harmonic presets.
  Optional H13/H32/H36/H40 sets add 28 rational-turn targets with fraction
  metadata, aliases, presets, discovery and receipts; they are opt-in, and the
  46 standard definitions, existing defaults and Quindecile at 24° are
  unchanged.
- **Aspect Pattern Constructions**: five Huber configurations, exact
  rational-turn templates, harmonic presets and ten mathematical constructions
  across the facade and REST. Huber Trapeze is distinguished from the
  preserved legacy Sextile Chain.
- **Derived and Hypothetical Points**: source-qualified APIs for Baker Vulcan,
  mean/osculating Priapus, second focal points, Arta sets, anchored Selena,
  Abramov approximations and prescribed historical models, with explicit
  source, frame, clock, branch and reconstruction policies in Python, the
  facade, REST and catalogs. Existing charts and body catalogs are unchanged.
- **Primary-Direction Typed Targets**: immutable, source-bound Fortune,
  catalogue-lot and predominator targets across all eight registered methods
  and 28 presets, through the opt-in `derived_point_targets` policy/preset
  argument (empty by default). Existing arguments, result shapes and REST
  contracts are unchanged.
- **Rao 2000 Kalachakra Profile**: a source-owned profile alongside Santhanam
  with continuous family traversal, source-specific antardasha denominators,
  Deha/Jeeva and gati across the engine, facade and REST. Santhanam transport
  output is unchanged.
- **Lilly Horary Condition and Reception Evidence**: `moira.horary_reception`
  records Lilly condition and reception evidence for horary judgments.
- **Hellenistic Receipts and Policy Gates**:
  - `ZRStartShiftTruth` records how the zodiacal-releasing Level 1 start sign
    was resolved; every `ReleasingPeriod` and REST period response carries it.
  - `LotsHouseFrame` records the requested and effective house system on lots,
    and `POST /v1/hellenistic/lots` returns it.
  - `HellenisticRayOppositionPolicy` selects whether the opposition counts as
    an aktinobolia ray strike: `EXCLUDED` (default, unchanged behaviour) or
    `MUTUAL_STRIKE` (Antiochus/Rhetorius). Every `HellenisticRayTruth` records
    the gate; `/v1/hellenistic/condition` and the profile overlays accept and
    echo it.
- **Noncentral Solar Eclipse Paths**: shadow sweeps and global circumstances
  for noncentral eclipses, with absent central-line width and paired optional
  U2/U3 contacts, including REST serialization.

### Breaking Changes
- **Fixed Stars Default To The Apparent Place**: a star position without a
  named product is now `apparent`, matching Moira's apparent planets: it moves
  by up to about 20 arcsec of annual aberration, plus parallax and light
  deflection, and needs a planetary kernel. Astrocartography (REST: `503`
  without the engine's kernel), primary directions (`find_primary_arcs`
  gains `reader`), fixed-star transits and the REST dignities route now use
  it. Ayanamsa anchors, heliacal elongation (native parity), star rise/set
  and parans (kernel-free contract), and deep-sky host stars stay astrometric
  explicitly. Pass `product="astrometric"` for the previous kernel-free
  result. The server maps `MissingKernelError` to `503 kernel_not_ready`.
- **Fixed-Star Positions**:
  - Sirius moves by up to 3.9 arcsec (1.5 arcsec at 2000) and α Centauri A
    and B by tens of arcseconds over past centuries: 50 and 28 arcsec at
    1800, 234 and 114 arcsec at 1000 CE.
  - Catalog radial velocities add perspective acceleration, largest for
    nearby fast stars.
  - `FixedStarTruth.true_position` is now `True` only for the geometric
    product; it was previously set on the astrometric default.
  - `FixedStarClassification.observer_mode` is `"barycentric"` except for the
    apparent product.
  - Consumers that compare star longitudes with stored values will see these
    changes.
- **Direct Sidereal Geodetic Charts Require An Explicit Offset**:
  `geodetic_chart(..., zodiac="sidereal")` no longer silently assumes a zero
  ayanamsa when `ayanamsa_deg` is omitted. Pass the selected offset explicitly;
  `0.0` remains valid when the caller intends coincident lanes.
- **Geodetic Tropical Lane Refuses An Ayanamsa**: `moira.geodetic` entry points
  and all four `/v1/geodetic/*` routes now reject a `tropical` request that
  carries an ayanamsa, instead of resolving the same contradiction two ways —
  the direct route previously honoured a nonzero `ayanamsa_deg`, while the
  chart-backed route silently discarded `ayanamsa_system`. Transport reads
  presence as the declaration, so `zodiac: "tropical"` with
  `ayanamsa_deg: 0.0` is now HTTP `422`. No shipped client sends either field
  on a tropical request.
- **Geodetic Poles Are Refused, Not Extrapolated**: `geodetic_asc`,
  `geodetic_chart` and REST admission reject latitudes within
  `_POLAR_REFUSAL_MARGIN_DEG` (`1e-6`) of |90|. At a geographic pole the two
  tangent roots of the Ascendant are exactly equidistant, so the horizon no
  longer singles out a rising ecliptic degree; the module previously answered
  with a mathematical extrapolation.
- **Sourced Longevity**: `Moira.longevity` uses Lilly 1647
  (`find_alcocoden_lilly_1647`) and returns `AlcocodenDetermination`; it fails
  closed on missing planets or non-quadrant cusps instead of applying the
  unsourced legacy rule.
- **Hellenistic Input Guards**: `Moira.hellenistic_chart_profile` rejects a
  chart not computed for `natal_dt` and, with an observer location, houses
  whose Asc/MC do not match it. `Moira.zodiacal_releasing` from Spirit requires
  `fortune_longitude`. `HellenisticProfilePolicy` rejects a dignity term table
  that differs from its bounds doctrine. REST `/lots` rejects unknown house
  systems instead of falling back to Placidus.
- **Schema Consumers**: strict clients of the Enhanced ZR responses must accept
  the new `start_shift_truth` field.
- **Sidereal Time And Native Signatures**: Python
  `greenwich_mean_sidereal_time`, `apparent_sidereal_time` and
  `local_sidereal_time` take an optional `jd_tt`; without it TT is derived with
  `ut_to_tt`, so results move by 0.1 mas in 2026 and up to 67 mas at -2000.
  Native `moira_native.greenwich_mean_sidereal_time` is now
  `(jd_ut, jd_tt)` and `apparent_sidereal_time` is `(jd_ut, jd_tt,
  nutation_longitude)`; `TopocentricEvaluator` requires `delta_t`; and the five
  native visibility functions listed under Fixed require `delta_t`. Callers of
  the compiled module directly must pass the new arguments.

### Fixed
- **Equation of the equinoxes uses the IAU 2006 mean obliquity.**
  `apparent_sidereal_time` (Python and native) now follows SOFA `iauEe00`, so
  GAST/LAST lose a bias of up to 0.26 mas against ERFA `gst06a` (the UT1-
  argument residual it left is removed by the next entry). The `obliquity`
  argument is retained for compatibility and ignored. Houses, angles and
  topocentric directions shift by at most ~7e-8 deg. Pinned values in the
  experimental polar-house tests, the vertex golden/snapshot and
  `EXPERIMENTAL_POLAR_HOUSE_PROOF.md` were re-derived with unchanged
  tolerances. The certified muhurta sidereal enclosure mirrors the new
  convention.
- **Sidereal time keeps UT1 and TT apart.** GMST precession polynomial, the
  complementary terms and the mean obliquity are TT quantities, but
  `greenwich_mean_sidereal_time`, `apparent_sidereal_time` and
  `local_sidereal_time` evaluated them at the UT1 argument (0.1 mas in 2026,
  24 mas at -500, 67 mas at -2000). Each now takes an optional `jd_tt`; when it
  is omitted TT is derived with `ut_to_tt` rather than reusing UT1. Every
  in-repo caller that holds a bound TT (houses, ARMC, astrocartography, local
  space, rise/set, occultations, eclipses, lunar apparent place, topocentric
  correction, server services) now passes it, so Delta-T and the reader
  retarget are applied once. Native `greenwich_mean_sidereal_time` and
  `apparent_sidereal_time` take `(jd_ut, jd_tt[, dpsi])`, native
  `reduce_local_angles` and the target visibility altitude use them, and
  `TopocentricEvaluator` takes the TT-UT1 offset it needs for Earth rotation.
  `earth_rotation_angle` follows the SOFA `iauEra00` evaluation order and no
  longer loses 0.3 mas at -2000. GMST now agrees with ERFA `gmst06` to
  0.0003 mas and GAST with `gmst06 + ee00` to 2.6 uas over -2000..2500. The
  Besselian ephemeris hour angle passes its TT explicitly. The certified
  muhurta sidereal enclosure takes the TT jet for the TT terms.
- **Star heliacal search shares the engine's Earth clock.** `stars.py`
  converted UT1 to TT with the bare default Delta-T policy, while the Sun, rise
  and set geometry and `heliacal.py` use the planetary reader's clock, so one
  event ran on two clocks before about 1955 (47 s at -500, 7 s at 1000; about 2
  arcsec of Sun longitude at -500). `_heliacal_signed_elongation` and the
  Delta-T policy passed to the native heliacal search now use the reader-bound
  TT. Results from 1955 on are unchanged.
- **Lunar-limb profile adjustment uses the DE441 reader path.**
  `official_lunar_limb_profile_adjustment` ran a separate SPICE route: it timed
  the Moon from UT1 through the UTC leap-second kernel (before 1972 that applies
  a fixed offset instead of Delta-T: up to 148 s in 1550, 43 s in 1900; and no
  label exists inside a leap second), placed the observer through SPICE's
  `IAU_EARTH` frame, which turns with dynamical time (0.29 deg, about 32 km, in
  2026), and downloaded a second planetary kernel. It now takes the observer-to-
  Moon light cone from the content-identified DE441/LE441 reader on the engine's
  Earth clock, the same path the event profile uses, and accepts `reader=`
  (default: the active or default reader; there is no kernel-free fallback).
  Moon-frame observer direction moves by 1-11 arcsec before 1972 (20-90 m on the
  lunar surface) and 0.7 arcsec now; the result is a geometric ray, so the
  10-16 arcsec stellar-aberration term the SPICE route carried is gone. Removed:
  the SPICE-only observer, UT1-to-ET and limb-context helpers.
- **Leap-second instants no longer run the UTC label backwards.** A UTC-coded
  Julian Day has no label for 23:59:60, and `_ut1_to_utc` alternated between the
  two sides of the leap step there: the label moved backwards in time and the
  round trip through TT was one second out for the one second after each leap
  boundary (reached lunar-limb ET and printed UTC times). The gap now takes a
  monotone nearest-boundary label, so the TT round trip is within 0.5 s inside
  the gap and unchanged outside it. Timing takes TT directly: ET from
  `tt_to_tdb(ut_to_tt(...))` agrees with SPICE `str2et("... 23:59:60.x UTC")`
  to 0.04 ms, where a route through the UTC label was up to 450 ms off. Checked
  at five leap seconds.
- **UTC display shows a leap second as `23:59:60`.** A UT1 instant inside an
  inserted leap second has no UTC-coded Julian Day or Python `datetime`, so
  printed times there were up to 0.5 s off. New `julian.utc_calendar_from_ut1`
  returns the true civil time: second 60 on the leap day with the real elapsed
  fraction (`CalendarDateTime.is_leap_second`; ISO 8601 and RFC 3339 allow it).
  `utc_datetime_from_ut1` and `safe_utc_datetime_from_ut1` keep the
  nearest-boundary `datetime` label (0.5 s at most). The 33 display call sites
  (`calendar_utc`, `datetime_utc`, eclipse, phenomena, parans, planetary hours,
  progressions, primary-direction timelines, panchanga and the matching REST
  serializers) now use them instead of `datetime_from_jd(_ut1_to_utc(...))`, so
  there is one policy. Outside a leap second nothing changes. REST
  `datetime_utc` strings still carry the `datetime` label.
- **Hermetic decan Ascendant uses the engine's sidereal time.** `decan_at`
  computed RAMC from a private IAU 1982 mean-sidereal-time polynomial at one UT
  argument: no equation of the equinoxes (up to 17 arcsec) and a different
  quantity from `HouseCusps.armc`. `_lst_to_ramc` now returns the apparent local
  sidereal time through `local_sidereal_time` with nutation at TT, identical to
  the house engine's ARMC. It matches Meeus Example 12.a's apparent value to
  0.06 arcsec; the oracle test now compares that value (the mean value is 3.5
  arcsec away).
- **Native visibility functions require `delta_t`.**
  `target_topocentric_altitude`, `find_sun_at_alt`, `heliacal_signed_elongation`,
  `search_heliacal_rising` and `search_heliacal_setting` defaulted `delta_t` to
  64.184 s, a constant that is TT-UT1 at no epoch (63.8 s at J2000, 69.2 s in
  2026), so a caller that omitted it was about 5 s of Earth rotation off. The
  default is removed in C++ and in the bindings, so an omitted value is a
  `TypeError` instead of a silent error. Every in-repo caller already passed it.
- **EOP data and sync.** Bundled EOP, polar motion and leap seconds re-synced
  to IERS Bulletin A 44. `iers_sync` gained mirror failover (USNO, IANA),
  payload validation, recorded checksums and all-or-nothing writes. The packaged
  loader admits |UT1-UTC| up to 3600 s for continuous UTC.
- **Fixed-Star Light-Time Split**: `star_light_time_split` moved the
  "observed" position backward by the light-travel time, reversing the
  correction. It now returns the astrometric position and the geometric
  position one light time ahead.
- **Occultation Star Rays Lost Solar Light Deflection**: the star rays passed
  a unit vector to the deflection step, which treated the star as 1 km away
  and removed the Sun's deflection. They now share the fixed-star Earth stage.
  Measured on 80 rays, the repair moves them by a median of 0.003 arcsec and
  at most 0.22 arcsec (Spica near the Sun, October 2024). The coarse search
  also now compares the apparent star with the apparent Moon, instead of an
  astrometric star.
- **Mislabelled Sirius And α Centauri Orbits**: the Sirius elements in
  `moira.multiple_stars` were labelled Bond et al. 2017 but were older values
  (P = 50.090 yr, T = 1994.3). Both systems now carry their published
  elements (Bond 2017, Akeson 2021), which also changes their separations and
  position angles.
- **Solar Eclipse Greatest-Point Search On Narrow Ridges**:
  - **The problem:** since the exact WGS84 cone classification (`fff4416`),
    `next_solar_eclipse`, `previous_solar_eclipse` and `calculate_jd` raised
    `_SearchLimitReached` on the 1986-10-03 hybrid eclipse. Penumbral
    clearance there forms a ridge about 100 km long and a few km wide, and the
    compass search ran out of moves crawling along it. Any range search that
    took the Python route (for example, one crossing DE441's 1969 segment
    boundary) also raised.
  - **The fix:** the greatest-point refinement is now a Hooke-Jeeves pattern
    search. It keeps the same objective, step schedule and stopping rule, and
    repeats each successful displacement so it can travel along a ridge.
  - **Verification:** all 440 tests in the 38 eclipse test files pass.
    Chained `next_solar_eclipse` over 1900-2100 completes with no failures.
    Range searches over 1000-2000 CE pair all 2383 NASA Five Millennium solar
    eclipses. On the 1986 case, no point within 30 km beats the returned site
    by more than 1.4 mm of clearance.
  - **Scope:** the event is classified annular at magnitude 0.99995; NASA
    lists it as hybrid with magnitude 1.0000 and a 1 km path. That is a
    model difference at the limit, not part of this fix.
- **Orb Windows Narrower Than The Scan Step**:
  - **The problem:** the shared fixed-target solver found orb boundaries only
    where `|residual| - orb` changed sign between scan knots. A window narrower
    than one step (the Moon with a 1° orb lasts about 0.17 day) contained no
    knot, so its exact contact came back with no window while the result still
    reported complete. Geodetic timing at a 0.5-day step lost 14 of 34 Moon
    windows over 60 days.
  - **The fix:** each exact root is a certified in-orb point, so the roots are
    now knots for the boundary search.
  - **Verification:** windows are now identical for steps from 0.125 to 2 days
    (boundaries within 6 ms). Every boundary's recomputed separation equals the
    orb to 1e-5°.
  - **Scope:** a legacy natal-aspect probe found its windows both before and
    after the fix.
- **REST Routes Without A Global Kernel**: 31 phase, progressions and
  Varshaphal routes called engine functions that resolve the reader from
  context, so they returned HTTP 500 unless `MOIRA_SERVER_KERNEL_PATH` was
  set. Each now runs with the server engine's reader (`with_engine_reader`);
  kernel-free routes still never touch the engine.
- **REST Error Responses**:
  - `/v1/stars/list?q=` returns names instead of HTTP 500.
  - The two lunar path-topology routes answer an unsolvable path with 422
    `path_not_solvable` (category `search_resolution`) instead of 500.
  - A bare `KeyError` now reads "The request is missing a required value".
  - Small-body targets with no loaded kernel name the body rather than NAIF
    segment numbers.
  - These were stranded on `fix/stars-search-rest` since the 2026-09-30
    route audit.
- **Geodetic Undefined Geometry And Angle Ranges**: refuse coincident planes
  and zero-rising-rate branch ties, including non-quadrant meridional ties;
  sensitivity checks the entire uncertainty region before linearizing.
  Normalize half-open angle results even at floating-point wrap/overflow edges.
- **Fixed-Target Transit Orb Windows**: search connected boundaries over the
  bounded study span rather than assuming two days is sufficient. Bulk fixed-
  target scans share canonical samples and preserve the existing public/REST
  mover admission; exact roots at study boundaries and stationary touches are
  explicit numerical corrections.
- **Vertex / Anti-Vertex Branch Selection (#23)**: Python and native house
  helpers now select the western prime-vertical/ecliptic intersection by its
  actual local hour angle. Comparing ecliptic longitude with `ARMC - 90°`
  could swap the two points at low southern latitudes, including the reported
  Lima chart. Meridional ties retain the principal root; the existing
  near-equator sentinel and conventional geographic-pole frame remain explicit.
- **Native Ascendant Branch Parity**: native `asc_from_armc` now follows the
  Python rising-intersection doctrine, including bounded sine/cosine evaluation,
  exact-pole and floating-point ties, and half-open longitude normalization.
  This also corrects native local-angle reductions that could choose the
  setting intersection at polar latitudes.
- **One Ascendant Branch Doctrine**: `moira.houses` and `moira.geodetic`
  carried two divergent copies of `_asc_from_armc`. Both now delegate to
  `moira._angles`, which now selects the rising ecliptic/horizon intersection
  by the sign of its local-hour-angle vertical rate. This replaces a
  coordinate-frame mismatch that compared ecliptic longitude with
  `ARMC + 90°` (a right ascension) and could select the setting root at high
  latitudes. Exact-pole ties remain deterministic for low-level house callers;
  public geodetic calculations refuse the undefined polar margin. The shared
  result is normalized to `[0°, 360°)`.
- **Sidereal Geodetic Ascendant Frame**: geodetic ARMC was derived from the
  sidereal MC and then treated as a tropical equatorial frame. The engine now
  derives ARMC from the zodiac-independent tropical meridian and expresses the
  sidereal Ascendant as `(tropical ASC - ayanamsa) mod 360`.
- **Geodetic Ayanamsa Epoch**: `geodetic_chart_from_chart` and
  `geodetic_equivalents_from_chart` passed the vessel's TT into
  `moira.sidereal.ayanamsa`, which is contracted for UT and performs its own
  UT→TT step, so the epoch shifted twice. Measured error is `2.98e-08°` at
  J2000 and `3.90e-06°` at 100 CE — 3.9× the `1e-6°` longitude covenant.
  Obliquity correctly remains a TT computation. `moira.vedic` already used the
  UT scale; geodetic was the only outlier.
- **Geodetic Equivalents Double Ayanamsa**: `geodetic_equivalents_from_chart`
  fed the vessel's tropical positions into an inversion helper that reads a
  nonzero ayanamsa as "these inputs are sidereal", so its sidereal lane
  returned a meridian displaced by the full ayanamsa — `23.853°` at J2000.
  Both lanes now return the one zodiac-independent geographic anchor, matching
  the REST service path, which converted positions first and was never wrong.
- **IAU 2006 Frame Bias Gamma**: Python, native and interval frames use the
  adopted bias-inclusive `gamma_bar` coefficient.
- **SPK Record Time**: native and Python evaluators compensate the `ET - INIT`
  subtraction before Chebyshev record normalization. Against a matched kernel
  this removes the 5.57 cm raw SPK residual.
- **Observer Polar Motion and Stellar Aberration**: ITRS-to-TIRS station
  transport applies the inverse polar rotation, and nominal apparent stellar
  coordinates include diurnal aberration, pairing the stellar and lunar
  observer settings.
- **Solar Eclipse Overlap**: classified from exact physical cones on the WGS84
  ellipsoid, recovering limiting polar partial events and distinguishing cone
  coverage from shadow-axis centrality.
- **Horary Perfection**: directional events are matched in the requested
  principal frame; the search covers closed interval endpoints and
  relative-motion extrema and rejects incomplete scans explicitly.
- **Primary-Direction Timelines**: complete source dependencies are preserved;
  chronology and distributor context stay bounded under event filters;
  horizons derive from the selected key; natal UT1/TT is kept distinct from
  UTC display timestamps.
- **Aspect Consumers**: optional-set validation survives the synastry facade;
  REST aspect policy types are strict; forecast aliases normalize; unavailable
  forecast selections fail before chart construction; and automatic Septile
  Triangle detection works. Unsigned circular-distance reduction keeps
  inclusive orb boundaries for repeating-fraction targets.
- **Aspect Pattern Geometry**: Eye, Irritation Triangle, Dominant Triangle and
  Grand Quintile corrected.
- **Kalachakra Markati**: ordinary Cancer/Leo progression is distinguished from
  Rao's temporary reversals using neighbouring source occurrences, including
  outside clipped windows. Santhanam classifications are unchanged.
- **Hellenistic Bound Coherence**: profile dignity terms follow the profile's
  bounds doctrine (Egyptian by default), so the essential-dignity bound and
  `bound_truth` name the same lord.
- **Hellenistic Polar Sect**: `DignityHorizonFrame` takes
  `geographic_latitude` and `obliquity` and uses the Midheaven's meridian
  altitude to find the upper ecliptic semicircle, fixing day/night inversion
  above the polar circles. The same fix reaches `Moira.dignities`
  (`observer_latitude`), REST dignities (`observer_lat`) and the Lilly
  whole-figure almuten.
- **Zodiacal-Releasing Level Pairs**: `/zodiacal-releasing/level-pair`
  releases to the requested lower level, so L3/L4 pairs no longer return 422.
- **Hellenistic Sect Verification**: Decennials and Firdaria REST requests
  accept an optional location; a contradicting `is_day_chart` is rejected.
- **Hellenistic Condition Rays**: `/v1/hellenistic/condition` serializes the
  ray strikes it had been dropping.
- **Hellenistic Doctrine Labels**: aligned with code and sources:
  - Lilly solar bands;
  - Lilly-style besieging, not Hellenistic enclosure;
  - aktinobolia as a qualified dexter-ray policy;
  - the circumambulation minor-years key as non-traditional;
  - twelfth-parts sourced to Manilius and al-Biruni (citation only, values
    unchanged);
  - Mars as masculine for hayz;
  - source notes on the Death and Exaltation lots.

### Performance
- **Record-Level SPK Evaluation**: native type 2/3 segments are evaluated one
  record at a time from a shared file handle with a bounded per-record LRU,
  instead of preloading whole segments.
  - Output is bit-identical to whole-segment evaluation on DE441, DE440 and
    DE440s.
  - On DE441, charts on both sides of the 1969-07-30 segment split drop from
    ~1.8 s to ~1 ms.
  - Peak memory drops from ~2.7 GB to ~120 MB per process.
  - Settings: `MOIRA_NATIVE_SPK_EVALUATION` (`record` default, or `segment`)
    and `MOIRA_NATIVE_SPK_RECORD_CACHE_MAX` (default 64).

### Changed
- `wiki/02_standards/GEODETIC_BACKEND_STANDARD.md` is amended to `0.5`: lane
  exclusivity, rising-branch policy, the UT/TT epoch split, polar refusal,
  caller-supplied latitude semantics, obliquity limits, and result provenance.
- **Explicit Geodetic Input and Result Contracts**: geodetic latitude is
  documented as caller-supplied and passed through without conversion or an
  inferred datum; Earth obliquity is guarded to `[22°, 25°]`; direct
  `GeodeticChart` construction now enforces the result invariants. Chart-backed
  chart results retain Julian Days, obliquity model identities, and the
  sidereal ayanamsa system/time-scale provenance.
- **Geodetic and Astrocartography Latitude Boundary**: documented that
  `moira.geodetic` records but does not convert caller latitude, while
  `moira.astrocartography` explicitly owns its WGS-84 geodetic/geocentric
  conversion for horizon sampling and fixed-star zenith geometry.
- **Stable Shared Ascendant Evaluation**: `_asc_from_armc` now evaluates the
  equivalent horizon equation with sine and cosine terms instead of explicitly
  evaluating `tan(latitude)`, while preserving the rising-root selection and
  deterministic exact-pole tie.
- **Light Box Governance**: structural identity is separated from discovery
  metadata; the reviewed CI response schemas and renderer provenance are
  bound; generated-artifact maintenance is enforced before merging; and
  routine validation and release checks are simplified, with CI checks
  mirrored locally (`scripts/check_ci.py`).

### Validation
- **Horizons System Release Provenance**: a Horizons response names its API
  (`API VERSION: 1.2`) but not the system release that produced it, which is
  published only in the manual (`Version 4.98e (August 25, 2026)`).
  `moira.tools.horizons_provenance` reads it and refuses to guess. The orbital
  elements and apsidal fixture builders now record it as a
  `horizons_system_release` block, and the comet and asteroid catalog builders
  record `horizons_system_release_at_manifest`, scoped to when the manifest was
  written because a refresh keeps older shards. Hash-bound artifacts are not
  edited: `tests/fixtures/horizons_system_provenance.json` classifies all 19
  existing Horizons-derived fixtures and manifests as `inferred` 4.98e (14,
  retrieved on or after its 2026-08-25 release) or `unrecorded` (5), and a test
  fails when a new Horizons fixture is not classified.
- **δ Indi And σ² UMa Astrometry**: both rows now carry long-term proper
  motions from the Hipparcos and Gaia DR3 positions, 24.75 years apart: δ Indi
  (47.68, −4.71) mas/yr, replacing Hipparcos (41.94, −3.93); σ² UMa (13.29,
  −89.06), replacing (13.13, −90.93). Each is a binary whose catalog proper
  motions are snapshots of its orbit. σ² UMa takes Gaia's parallax; δ Indi
  keeps Hipparcos's, because Gaia's fit of it is poor (RUWE 11.6). New
  `fetch-hg`/`apply-hg` ingestion steps; the inputs are frozen in
  `tests/fixtures/star_hipparcos_gaia_refresh_2026_10_30.json`.
- **Fixed Stars** (`VALIDATION_ASTRONOMY.md` revision 2.2, Section 8):
  - space motion vs ERFA `pmsafe` for all 1,809 stars at 1800 and 2200,
    worst 0.0048 arcsec;
  - apparent place vs ERFA `apcg`/`atciq` for 72 cases, worst 0.00014 arcsec;
  - binary components vs ORB6, Bond et al. HST measures, the Akeson
    ephemeris, ALMA (RMS 7.1 mas) and Hipparcos;
  - every other star and all deep-sky objects bit-identical with and without
    the orbit model.
  - The `all_stars_j2000` snapshot and two Sirius primary-direction fixture
    points were updated for the three binary components, with owner approval.
- Added `tests/unit/test_house_angle_branches.py`: the Lima public-API
  regression, independent Cartesian prime-vertical/west and horizon/east
  assertions, near-coincident planes, Python/native grids across both
  hemispheres and three obliquities, meridional/polar ties, near-equator
  compatibility, and native-reduction/Python-fallback branch consistency.
- Added `tests/unit/test_angles_branch_doctrine.py` (shared doctrine identity,
  horizon and eastern-intersection witnesses, half-open normalization, polar
  tie) and extended `tests/unit/test_geodetic.py` plus
  `tests/server/test_server_geodetic_routes.py` with lane-policy, polar, epoch
  and lane-parity covenants, including service-layer refusals that hold when
  transport validation is bypassed.
- Added a separate altitude-equation root-search oracle across hemispheres,
  date-line wrapping, and near-polar inputs, plus direct-vessel and
  chart-provenance validation tests.
- Expanded the independent root oracle across the admitted obliquity range,
  seven longitudes, and both hemispheres; added longitude-turn metamorphic
  checks, typed-location/provenance tests, detailed-equivalents lane receipts,
  and finite-difference verification of analytic sensitivity derivatives.

## [6.11.1] - 2026-10-27

### Fixed
- Astrocartography uses the geodetic surface normal in the horizon equation,
  correctly excluding samples beyond the physical circumpolar boundary.
- Lunar ASC/DSC curves solve finite-distance parallax at each actual candidate
  longitude instead of reusing the Moon's topocentric position at the MC.
  Both false inclusions and false omissions near the lunar cutoff are repaired.

### Validation
- Independent ERFA horizon/ellipsoid tests cover both hemispheres, geometric
  and refracted horizons, limiting tangencies, and finite-distance lunar roots.
- DE441-backed forward sky checks cover every returned lunar sample for
  June 16, 21 and 29, 2026, including the reproduced production failures.

## [6.11.0] - 2026-10-25

### Fixed
- Primary-direction distributor boundaries use the explicit natal Sun speed
  with the Solar key, consistently with their participating events.

### Added
- Bounded exact primary-direction arc-to-time conversion over REST, returning
  engine ages and matching Julian/calendar dates for all six admitted keys.
  Dynamic keys retain actual ephemeris bisection and fail closed.

## [6.10.1] - 2026-10-17

### Added
- **Light Box Conformance Program (`GAP-007`) & 100% `P0` Runtime Calculation Exposure**:
  Additive `ComputationTruth` and `*_with_truth` calculation receipts across all
  `171 / 171` `P0` production-user surfaces (`planets`, `sidereal`, `stations`,
  `void_of_course`, `julian`, `coordinates`, `nodes`, `obliquity`, `phenomena`,
  `planetary_hours`, `transits`, `chart_shape`, `chart_wheel`, `relationship`,
  and specialist/Vedic/traditional-western families), plus machine-generated
  inventory, manifest, family register, assurance matrix, and public status
  (`209` admitted canonical surfaces bound to `63` replay contracts across `150`
  reviewed families).
- **Natal Discovery REST Packets**:
  Added `POST /v1/natal-discovery/dispositor-chains`,
  `POST /v1/natal-discovery/jones-shape`, and
  `POST /v1/natal-discovery/lunar-context` for bounded traditional dispositor
  graph analysis, Marc Edmund Jones 10-planet chart-shape evidence, and
  source-verified natal lunar context.

### Changed
- **Single-Pass `KernelPool` Startup Indexing**:
  `KernelPool._from_initial_readers` now shares already-opened SPK segment
  indexes across initial pool slots during startup warmup instead of re-parsing
  DAF headers per worker slot.
- **Streamlined Light Box Release Gate**:
  Removed the two-commit parent-SHA ceremony from
  `scripts/check_lightbox_release_gate.py` so clean single-commit releases pass
  `--exact-release` directly.
- **README & Documentation Overhaul**:
  Reorganized `README.md` for `6.10.1` capabilities, GitHub Mermaid compatibility,
  and Light Box Conformance reporting.

## [6.10.0] - 2026-10-12

### Added
- **Bounded Chara cycles (VED-001)**: strict one/two-cycle engine and REST
  selection with canonical cycle, lord-mode, fixed-year and epoch receipts.
  Default arithmetic is retained; published repetition evidence is partial.
- **D60 source sign method (VED-003)**: `D60Method`, `D60SignResult`, `d60_sign`,
  `Moira.d60_sign` and `/v1/varga/d60/sign`; explicit Santhanam sign selection
  also feeds Vimshopaka. Source-only selection rejects full-position products.
  Harmonic defaults remain.
- **Bounded D60 full profile (VED-003)**: `pvr_textbook_linear` composes Rao's
  identified textbook sign rule and divisional-degree prescription, with two
  canonical positional source locators through facade, scalar/batch/chart REST
  and Vimshopaka. Strict opt-in numeric preflight and exhaustive half-degree
  boundary checks; the source's D9 arithmetic discrepancy is recorded.
  The completed bounded review adds independent Sharma sign witnesses and
  one conditional rounded arudha D1/full-D60 pair. Direct classical continuous-degree
  attribution and a qualified published planetary oracle remain unestablished
  in the reviewed sources. Broader computational validation adds 24,432
  comparisons with pinned PyJHora full points and compiled Maitreya
  signs/instrumented longitudes, with reproducible offline fixtures and direct
  engine/facade/REST/strength checks. No current PVR JHora equivalence is claimed.
- **Classical-derived full D60 policy (VED-003)**: `classical_derived_linear`
  combines BPHS Santhanam signs with Moira's explicit proportional-degree
  extension, supported by reviewed Saravali, Jataka Parijata and Raman's
  Prasna Marga notes. Full results include `d60_degree_attribution` alongside
  source/derivation locators through facade and REST. All 720 subdivisions,
  frozen external witnesses and real-reader chart routes are covered.
  Source-profile composition preserves tiny negative circular left limits
  across Shodashvarga and strength. Modern provenance and harmonic defaults
  are retained; no direct classical D60 degree verse is claimed.
- **Personalized Muhurta repair (VED-004/006)**: seven validated policy weights
  and complete policy receipts; reader-bound sampled search through
  `find_muhurta_windows`, matching Moira methods and `/v1/muhurta/search`.
  Results preserve peak inputs, threshold brackets, ranking and truncation
  evidence under explicit cadence/span/sample caps. Existing generic and
  Tara/Chandra rules remain; exact transitions and sunrise-owned search are
  outside this bounded JD-weekday admission.
- **Date-derived Gochar (VED-017)**: complete reader-bound natal/transit
  snapshots through `gochara_at`, `gochara_for_datetimes` and matching Moira
  methods. Results preserve separate UT1/TT/TDB clocks, serving integration,
  true ayanamsas and all tropical/sidereal inputs. Optional raw natal BAV
  derives from the seven natal signs and birth Lagna using the existing Raman
  table encoding. New `/v1/gochara/from-epochs` and `/from-datetimes` routes
  enforce strict inputs and distinguish coverage from unavailable resources.
  Live star anchors fail explicitly when unavailable. Bounded modern whole-sign
  windows now include retrograde re-entry, Vedha and optional natal BAV.

### Fixed
- **D60 transport and source names**: all eight placement routes preserve
  nullable canonical deity and applied-method fields; generic D60 stays null.
  Selected Santhanam ordinal corrections: Kindar to Kinnara, Suddh to Sudha,
  Dhannayudh to Dandayudha, Brahman to Bhramana. Chara rejects invalid cycles,
  incomplete body/node maps and nonfinite numbers; article/book attribution
  and complete-source claims are narrowed to the inspected evidence.
- **Muhurta composition and transport**: personalized overlays now follow the
  effective Panchanga ayanamsa, including nested policy precedence. Repaired
  legacy adapters use actual natal Moon input and explicit chart clocks,
  replacing ignored natal parameters, missing-input sentinels and default
  dates/longitudes. Panchanga/Muhurta REST rejects numeric strings, booleans
  and numeric datetime timestamps; unsupported classical-rule flag values
  now fail explicitly instead of being ignored. OpenAPI family ordering and
  the previously unreconciled dated-Gochar export guard are aligned.
- **Sidereal general precession**: polynomial ayanamsas now use IAU 2006
  general precession in longitude `p_A`, replacing the distinct
  Fukushima-Williams rotation angle previously used by the scalar helper.
  Stored J2000 references and named mean/true policies are preserved. This
  corrects a roughly 64-second June 2026 solar-ingress delay; all 13 PAC
  Rashtriya Panchang 1948 SE solar ingresses pass the original one-minute
  comparison. Polynomial ayanamsas and their derived engine/REST results
  receive the correction, including larger changes at historical epochs.

### Further delivered Vedic scope
- Sunrise-owned daily Panchanga and bounded lunar-month context; seven named
  Muhurta window families, Panchanga Shuddhi, selected dosha/Parihara and
  Lagna/Navamsa components across engine, facade and REST.
- Source-selected marriage, housing/Vastu, travel and business elections,
  additional named marriage traditions and two exact-computation reuse passes.
- Strict Sayanadi admission and birth composition; 21 selected yoga extensions;
  three Rangacharya Chara recipes and three source-separated Argala assessments.
- Named Santhanam/BPHS Kalachakra with exact source arithmetic, nine MDs,
  optional full-parent ADs, explicit clocks, date composition, bounded active
  lookup and five REST operations. Competing traditions remain explicit.
- Source, reader, timescale, strict-input and generated-result repairs across
  the delivered Vedic API. Internal Kalachakra indexing defects now retain
  internal-error classification rather than becoming missing-resource errors.
- Packaged small-body provenance follows external catalog `2026.10.10.1`;
  the historical apsidal audit remains bound to its archived original manifest.
- Release documentation separates exact-tag publication from dirty candidates.
  Vedic feature development pauses at the selected VED-014 checkpoint;
  unfinished natal-discovery and light-box work is excluded.

## [6.9.9] - 2026-09-29

### Added
- **Standard heliacal phases**: `HeliacalEventKind` now carries the standard
  Ptolemy/Schoch set. New kinds `EVENING_FIRST`, `MORNING_LAST` and
  `COSMICAL_SETTING`; new `planet_evening_first`, `planet_morning_last`,
  `planet_cosmical_setting`, `heliacal_event_kind_applies`,
  `STANDARD_HELIACAL_EVENT_KINDS` and `phasis_events_near`, exported from
  `moira`, `moira.facade` and `moira.sky.visibility`. `POST /v1/heliacal/phasis`
  returns the nearest event of each standard kind within `window_days`
  (default 7; Paulus Alexandrinus ch. 26). `/v1/heliacal/planet` accepts every
  standard kind.
- **Moon morning last visibility** (the old crescent) under the Yallop
  criterion, using the morning form of Yallop's best time (Yallop 1997, NAO
  TN 69, Table 4 morning observations; Odeh 2006). `LunarCrescentDetails`
  gains `observation_window`.
- **Previous eclipses**: `POST /v1/eclipses/solar/previous` and
  `POST /v1/eclipses/lunar/previous`. `/v1/lunar-phases` events include
  `moon_longitude` and `sun_longitude`.
- **Almuten and hyleg routes**: `POST /v1/almuten/degree`,
  `POST /v1/almuten/figuris`, `POST /v1/hyleg/lilly-1647` and
  `POST /v1/hyleg/lilly-1647/alcocoden`, each naming its doctrine.
  - The Lilly almuten figuris defaults to Lilly's own rule: the most essential
    and accidental dignities over the whole figure (Christian Astrology III
    ch. CV, pp. 531-532; fortitudes table p. 115). The five-place count he
    reports from others is available as `william_lilly_1647_others_five_places`.
  - The Lilly hyleg follows III ch. CIV, including the dominion step and the
    Ascendant / Part of Fortune final resort.
  - The alcocoden must behold the hyleg within the planet's own orb
    (III ch. CIV pp. 530-531).
- **Ptolemy's predominator**: `/v1/hellenistic/offices` selects the
  predominator by Tetrabiblos III.10 (aphetic places, sect, the five forms of
  domination), failing closed only on a tie in the ruler step or a missing
  syzygy.
- **Lilly's terms**: bounds doctrine `william_lilly_1647` (Christian Astrology
  I ch. XVIII, p. 104).
- **Stars**: `last_morning_visibility_event` / `last_morning_visibility` keep
  the pre-6.9.9 star "heliacal setting" (the last dawn sighting before
  opposition) under an honest name.
- **Harmonics**: `/v1/harmonics/cross-chart-conjunctions` names what
  `/v1/harmonics/composite` computes; `/composite` remains as a deprecated
  alias.
- **Draconic houses**: the draconic route accepts `latitude`, `longitude` and
  `house_system` and returns the natal cusps and angles rotated by the node.

### Changed
- **Standard defaults**: every named doctrine now follows its own source.
  - `william_lilly_1647` dignity scoring uses Lilly's own triplicity table
    (Mars rules the water triplicity by day and night) and his own terms
    (p. 104). Other modes keep their tables. Every essential-dignity result
    records the tables used.
  - Lilly's perfection reception uses Lilly's triplicity and terms.
  - Planetary years follow Lilly's printed table: Saturn 30 / 43.5 / 57,
    Jupiter 45, Mars 40, Sun 69, Moon 66 (mean years).
  - Nine parts computes the seven Hermetic lots of Paulus Alexandrinus ch. 23
    by default; the unsourced Sword and Node lots are opt-in.
  - Necessity (Paulus) and Eros (Paulus) follow Paulus ch. 23, reversed by
    night.
  - Synastry, composite and Davison aspects default to the five major
    (Ptolemaic) aspects (tier 0).
  - The harmonic conjunction orb defaults to 12 deg on the harmonic wheel
    (12/H on the natal circle), per Hamblin; it was 1 deg.
  - Lunar mansions use 28 equal divisions in every tradition, al-Biruni
    included (Book of Instruction §164). Al-Biruni's marker stars are
    descriptive data. Latin names follow each tradition's own list (Agrippa II.33,
    Picatrix I.4), and Agrippa's significations are faithful to II.33.
- **Heliacal names**: `HELIACAL_SETTING` means evening last visibility and
  `ACRONYCHAL_RISING` the evening rising near opposition, for planets and for
  fixed stars (`stars.heliacal_setting_event`). `ACRONYCHAL_SETTING` remains a
  deprecated synonym of `HELIACAL_SETTING`. The paran packet accepts every
  standard kind that applies to stars.
- **Gauquelin**: plus zones are classified only for the Moon, Venus, Mars,
  Jupiter and Saturn; other bodies report `effect_status:
  "no_published_effect"`.
- **Huber**: the Dynamic Intensity Curve value on the Age Point is opt-in
  (`include_intensity=True`) and labelled unverified editorial.
- **Unsourced text removed**: harmonic keyword glosses, one-word lot meanings
  and lord-of-the-orb house glosses are no longer emitted.
- **Corrected Davison** uses the shorter-arc longitude midpoint, as the
  default Davison does.
- **Relationship transits** scan each moving body once (same results, faster)
  and accept up to 10 moving bodies.

### Fixed
- **Pattern routes**: `/v1/patterns/coherence`, `/v1/patterns/chart-profile`
  and `/v1/patterns/network` raised `NameError` (HTTP 500) on every call in
  6.9.8 because their serializer imports were removed with the retired
  synastry routes. The imports are restored, five retired service names are
  removed from `moira_server.services.relationship.__all__`, and the Release
  Hardening gate now also rejects undefined names (ruff F821/F822/F823).
- **Composite reference latitude**: a `reference_place` composite request
  without `reference_latitude` (the default since 6.9.8) returned HTTP 422.
  It now casts the houses at the mean latitude of the two birthplaces and
  reports that latitude in `computation_truth.reference_latitude`.
- **Morning last visibility of superior planets**: the search (the event
  6.9.8 called heliacal setting) carried a morning apparition across
  opposition and returned the opposition date (Saturn 1878-09-22, elongation
  -179.8 deg). A morning apparition that ends at opposition now has no morning
  last visibility.
- **Visibility in daylight**: under the default limiting-magnitude criterion,
  which describes a dark sky, a body is no longer reported observable while
  the Sun is above the horizon (`criterion_applicable = false`,
  `criterion_reason = "daylight_sun_above_horizon"`).
- **Solar condition**: `solar_condition_at` now takes its band from
  `moira.dignities.solar_proximity_truth`, so it agrees with the dignity
  scoring: combust within 8 deg 30 min (Lilly), not 8 deg, also for
  `solar_condition_events_in_range`; the Moon is evaluated like every other
  body (only the Sun is excluded); the Sun no longer needs an ephemeris.
- **Draconic origin and houses**: a draconic chart computed with an observer
  was labelled `geocentric`; `origin` now comes from the positions
  themselves. The draconic route accepts `latitude`, `longitude` and
  `house_system` and returns the natal cusps and angles rotated by the node,
  with the house system used.
- **Unknown birth time on relationship routes**: synastry aspects and contacts
  and a one-way overlay into a known chart now work with `time_unknown`;
  routes that need the unknown person's houses (mutual overlays, composite,
  Davison) refuse with a message naming that person.
- **Lunar mansion routes**: the default tradition is `agrippa` again, so a
  request with only a longitude works; `computation_longitude` is the
  longitude actually used for the star-based tradition; provenance names each
  tradition's own basis and authority; the catalog applies the requested
  tradition's natures and significations; the star-based catalog reports no
  single span.
- **Galactic chart positions**: the default is geocentric; the former
  observer default of 0 N 0 E made the Moon topocentric for a point in the
  Gulf of Guinea.
- **Composite and Davison aspects**: one node and one Lilith take part, as in
  synastry, instead of pairing the node and Lilith variants with each other.
- **Davison per-person settings**: a house system named identically for both
  people is used; conflicting systems and per-person `bodies`, previously
  ignored silently, are rejected.
- **Lord of the turn**: a candidate without a solar-return house reports
  `is_well_placed: null` instead of `true` (placement not judged).
- **Decanate single-body routes** reject a `bodies` list they never used.
- **Midpoint planet sets**: an unknown `planet_set` is an error in the
  engine and a 422 on REST, instead of silently becoming `classic`.
- **Yallop first crescent**: the evening-first search returned a waning
  gibbous Moon, and a search started while a crescent was already visible
  returned that day; it now returns the first evening a young crescent becomes
  visible.
- **Almuten**: the facade `almuten_figuris` no longer skips unresolved day and
  hour rulers silently; it raises unless `geo_latitude`/`geo_longitude` or
  explicit rulers are given, and a supplied day ruler is no longer
  overwritten when the hour ruler is missing.
- **Transit searches** validate their policy before loading an ephemeris.
- **Spica heliacal fixture** (SHR-002) corrected; it had been generated by
  the engine itself.
- **Citations**: al-Biruni, Agrippa, Gauquelin and Addey references now carry
  locators checked against the sources, or are marked unverified.
- **Documentation**: the 6.9.8 compatibility notes wrongly said the retired
  `midpoint` composite method could still be requested; the `synastry_aspects`
  docstring now gives the real tier mapping.

## [6.9.8] - 2026-09-29

### Added
- **Bounded REST batches and expensive-response caching**: Capped every
  `/v1/batch/*` request plus Varga and orbit-class batch inputs at 128 items,
  with the limits published through OpenAPI validation schemas. Added a
  process-local 64-entry LRU for solar-eclipse footprint/cartography,
  occultation, and Sade Sati window responses. Cache keys include the route,
  canonical validated input, engine version, and path-free active-kernel
  identity; concurrent identical misses share one calculation, while failures
  are never retained.
- **Uranian source-orbit and apparent-place repair**: Replaced the erroneous
  J2000 linear-rate table with separately receipted Neely Hamburg and
  Sevin/Strubell Transpluto Keplerian elements. Positions now use the bound DE
  kernel for Earth/Sun observer geometry and return apparent geocentric
  true-ecliptic-of-date longitude, latitude, distance, signed speed, and
  retrograde state. Updated the facade and REST routes to bind the engine
  reader explicitly, and added a five-epoch all-nine-body frozen Astrodienst
  cross-engine matrix alongside model-owned invariants.
- **Sothic truth contract and bounded REST surface**: Promoted the existing
  Sothic component with `SothicRisingSeries`, one explicit `found` or
  `not_found_within_window` outcome per astronomical year, preserved typed
  fixed-star heliacal truth, a source-labelled Censorinus AD 139 calendar
  anchor, and typed schematic cycle projections. Added bounded
  `POST /v1/sothic/egyptian-date`, `/predict-epoch`, and `/rising` routes; the
  annual route is capped at 200 years and retains missing-kernel failures as
  HTTP 503. A protected oracle matrix validates five AD 139 site/arcus civil
  days against the published IMCCE/Observatoire de Paris Sirius calculator and
  keeps the independent modern timed Sirius oracle under the heliacal engine.
- **Lunar orientation REST surface**: Added
  `POST /v1/phase/lunar-orientation`, a typed transport for the existing
  `Moira.lunar_orientation()` product. The route accepts a timezone-aware
  instant plus an optional WGS-84 observer and returns renderer-ready total
  apparent libration, subsolar coordinates, lunar-axis and bright-limb
  position angles, solar colongitude, explicit angular conventions, and exact
  engine resource provenance. Missing, identity-invalid, and out-of-coverage
  lunar-orientation resources retain distinct path-redacted HTTP failures.
- **Draconic chart angles, houses and motion**: `DraconicChart` now records
  its `origin` (geocentric or topocentric), carries the source chart's house
  cusps and angles (Ascendant, Midheaven, Vertex, anti-Vertex, East Point)
  rotated into the draconic frame when the chart has houses, and gives every
  position its source body's speed and retrograde state. The REST draconic
  response exposes `speed`, `is_retrograde`, `origin`, `houses` and `angles`;
  positions supplied directly by the caller report `origin: caller_supplied`.
- **al-Biruni star-based lunar mansions**: Added
  `MansionTradition.AL_BIRUNI`, with unequal mansion boundaries at the
  longitudes of each mansion's marker star for the requested date (a Julian
  day is required). Electional natures and significations are not offered for
  this tradition and raise `ValueError`.
- **Hellenistic rays (aktinobolia)**: `HellenisticRayTruth` now evaluates the
  dexter rays striking a subject instead of returning `not_evaluable`, with
  `HellenisticRayStrike`, `HellenisticRayOrbMode` and
  `HELLENISTIC_RAY_ASPECTS`.
- **Jaimini Chara Dasha second cycle**: Chara Dasha accepts `cycles` and can
  continue past the first twelve mahadashas. The second cycle repeats the
  first cycle's sign sequence and spans, as in K. N. Rao's worked example
  (the Chandrasekhar chart, pp. 13-14), where Mesha and Vrisha return in the
  second cycle with their first-cycle periods of 2 and 12 years.
- **Named Shashtiamsha (D60) deities**: D60 positions carry the `deity` of
  their half-degree division from the sixty names of BPHS chapter 6, in
  reverse order for even signs.
- **Sayanadi avasthas**: Added `sayanadi_avastha()` for the twelve Sayanadi
  states and their three sub-states (BPHS 45.30-155), and a dictionary of the
  classical effects in `moira.sayanadi_effects`.
- **Sabian Symbols lookup**: Added `moira.degree_symbols` with
  `get_sabian_symbol()` and `get_degree_index()` over the 360 degree symbols
  in `moira.sabian_symbols`.
- **Antiscia motion state**: Antiscion and contra-antiscion contacts can
  report `motion_state` and `applying` when daily speeds are supplied.
- **Unknown birth time on chart requests**: `time_unknown` on chart, houses
  and relationship requests leaves out the Moon and refuses houses and
  observer-dependent angles instead of computing them from a guessed time.
- **Returns for small bodies**: Longitude-return search accepts admitted
  asteroid and comet identities as well as planets.

### Changed
- **Current small-body orbital validation closure**: Rebound active full-catalog
  gates and missing-catalog guidance to `moira-asteroids@2026.09.18.1`.
  Refreshed the exact-JDTDB JPL Horizons catalog holdout after Encke advanced
  from solution `K273/14` to `K273/17`, and added a release-bound authority
  admission using Moira's pre-existing live osculating-element tolerances.
  All six asteroid/comet authority cases now run for both elements and
  geometric nodes with no admission skips; the isolated live Horizons drift
  gate passes 17/17. Exhaustive release-host sweeps pass all 11,223 asteroids
  and 497 periodic comets (11,720 bodies) with coverage, finiteness, mapping,
  and manifest/shard receipt checks. Small-body apsidal-passage accuracy
  remains a separately named validation frontier.
- **Midpoint dial projection repair**: Corrected 90°, 45°, and 22.5°
  midpoint-dial coordinates to fold longitude by the dial modulus instead of
  multiplying by the harmonic and folding a second time. Planetary pictures,
  weighting, activation, trees, clusters, and dial ordering now preserve
  dial-labelled orb degrees. Midpoint REST requests reject an explicitly
  nested `chart.include_nodes` policy in favor of the top-level field, and the
  extended midpoint set now recognizes the chart's canonical `Mean Node`.
- **Runtime-truth documentation cleanup**: Removed the unused bulk-star
  placeholder serializer; reconciled the active Houses standard with the
  integrated polar systems and implemented dynamics surface; qualified the
  house-dynamics evidence as internal analytical/invariant validation; retired
  obsolete `moira.sky` stub prose; and marked dated roadmap and heliacal audit
  claims with their current superseding contracts.
- **Ashtottari Dasha start per BPHS**: The starting lord and balance follow
  BPHS 46.17-22: allocation begins at Ardra in alternating four- and
  three-nakshatra groups, with Abhijit counted as a place; its span is named
  explicitly as the later traditional boundary (6°40′-10°53′20″ sidereal
  Capricorn), since the verses do not state it.
- **Composite chart default method**: The composite route's default `method`
  is now `reference_place` instead of `midpoint`.
- **Synastry REST surface**: Removed the internal bookkeeping routes
  `/v1/synastry/contact-relations`, `/condition-profiles`,
  `/overlay-relations`, `/chart-condition` and `/network`. Cross-chart aspects
  no longer compare two unrelated natal speeds as applying or separating, and
  with nodes included only the True Node takes part (Mean Node and both
  Liliths are left out).

### Fixed
- **Hellenistic ray transport**: The chart-profile REST response now carries
  evaluated rays: `HellenisticRayTruthResponse` gains `strikes` and its
  `reason` is optional. Previously any request with the assemble-condition
  overlay failed with HTTP 422 once rays became evaluable.
- **Light deflection (IAU Ld)**: Gravitational light deflection now follows
  the IAU SOFA Ld / ERFA `eraLd` formulation for finite-distance sources, in
  both the Python reduction and the native planetary evaluator.
- **Solar-eclipse penumbral limits**: The north and south penumbral limit
  points of the solar-eclipse footprint are now found by an envelope root
  search over the moving shadow cone, using a native solver where available.
- **Heliacal-rising apparition and local-day selection**: Corrected the legacy
  planetary `heliacal_rising` and `acronychal_rising` searches, plus the Python
  and native fixed-star rising paths, to require an actual
  non-visible-to-visible transition. A search begun while a target is already
  visible now skips that open apparition instead of relabeling the first
  sampled morning or evening as a new rising. Daily scans are now anchored to
  local mean solar midnight at the observer's longitude rather than UTC
  midnight. Added a source-owned oracle matrix that covers every admitted
  planet (Mercury, Venus, Mars, Jupiter, Saturn, Uranus, and Neptune) against
  JPL Horizons apparition geometry, checks next-apparition recurrence, and
  bounds Jupiter and Sirius against independently evaluated physical-visibility
  events under Schaefer's first-visibility definition.
- **Sothic failure and chronology semantics**: Removed the blanket exception
  handler that converted catalog, ephemeris, and internal failures into omitted
  years. Distinguished the Censorinus civil-calendar relation from an observed
  event timestamp, named Julian versus proleptic-Gregorian dates explicitly,
  normalized projected BCE values to astronomical year numbering, and stopped
  describing fixed 1460-year projections as confirmed historical epochs.

## [6.9.0] - 2026-09-26

### Added
- **Lunar orientation and libration engine**: Added a sovereign
  `lunar_orientation_at()` product and `Moira.lunar_orientation()` facade method
  for geocentric or WGS-84 topocentric total apparent libration, subsolar
  coordinates, lunar-axis and bright-limb position angles, and solar
  colongitude. The implementation uses DE441/LE441 translation, a native
  binary-PCK type-2 reader for the pinned DE440 principal-axis model, and the
  admitted `MOON_ME_DE440_ME421` frame transform. Exact resource identities,
  descriptor coverage, time/light-cone semantics, and convention-explicit
  provenance are returned or fail closed. Frozen JPL Horizons and NASA SVS
  comparisons and native-versus-SPICE matrix checks cover geocentric,
  topocentric, holdout, and segment-boundary cases.
- Native C++ cusp calculations for Placidus, Koch, Regiomontanus,
  Campanus, Porphyry, Equal and Whole Sign houses, plus native local angle
  calculations. The parity tests compare these results with the Python
  calculations across epochs and latitudes.
  [Native house tests](tests/unit/test_native_houses_parity.py)
- Repeated nutation calculations at the same epoch reuse cached values
  in Python and a per-thread cache in C++. The original benchmarks
  measured `calculate_houses` at 18.8 µs, local angle reduction at
  0.78 µs and a repeated nutation calculation at 0.19 µs.
  [Original benchmark record](https://github.com/TheDaniel166/moira/commit/ea1d356537f0b6d4a53e11c1c3202d11d0c97fc5)
- **House Dynamics & Instantaneous Cusp Speeds — Frontier 8**:
  - **Analytical Ground Truth Derivations (Part 1)**: Derived exact closed forms from first principles for fundamental angle velocities under Earth's diurnal rotation:
    - Midheaven: $\dot{\lambda}_{\text{MC}} = \omega_{\text{sidereal}} \frac{\cos \varepsilon}{1 - \sin^2 \varepsilon \sin^2 \lambda_{\text{MC}}}$ via `analytical_mc_speed()`.
    - Ascendant: $\dot{\lambda}_{\text{ASC}} = \omega_{\text{sidereal}} \frac{\cos \varepsilon + \tan \phi \sin \varepsilon \sin \theta}{\cos^2 \theta + (\sin \theta \cos \varepsilon + \tan \phi \sin \varepsilon)^2}$ via `analytical_asc_speed()`.
    - Vertex: $\dot{\lambda}_{\text{VTX}} = \omega_{\text{sidereal}} \frac{\cos \varepsilon - \cot \phi \sin \varepsilon \sin \theta}{\cos^2 \theta + (\sin \theta \cos \varepsilon - \cot \phi \sin \varepsilon)^2}$ via `analytical_vertex_speed()`.
  - **Engine Core & Facade Integration (Part 2)**: Re-exported analytical functions and `house_dynamics_from_armc` at package root; integrated `Moira.house_dynamics(dt, latitude, longitude, system=...)` into `CoreFacadeMixin` for seamless high-level execution.
  - **Server Transport Layer (Part 3)**: Added Pydantic v2 schemas (`CuspSpeedResponse`, `HouseDynamicsRequest`, `HouseDynamicsResponse`) and registered endpoint `POST /v1/houses/dynamics` with timezone validation and custom step/policy forwarding.
  - **Analytical and Invariant Validation (Part 4)**: Validated across 9 house systems (Placidus, Koch, Regiomontanus, Campanus, Topocentric, Alcabitius, Porphyry, Equal, Whole Sign), 4 latitude regimes (London $+51.5^\circ$, Equator $0.0^\circ$, Sydney $-33.86^\circ$, Reykjavik $+64.1^\circ$), and 3 epochs (J2000, J1900, Modern 2026). Proved sub-millidegree/day internal analytical agreement ($< 0.0001^\circ/\text{day}$), equatorial horizon symmetry ($\dot{\lambda}_{\text{ASC}}(\theta) = \dot{\lambda}_{\text{MC}}(\theta + 90^\circ)$), and $O(h^4)$ Richardson convergence. This evidence is internal mathematical validation, not an external house-speed authority comparison.
  - **Verification**: Validated across 90 automated tests in [`tests/unit/test_house_dynamics_oracle.py`](tests/unit/test_house_dynamics_oracle.py), 28 tests in [`tests/unit/test_house_dynamics.py`](tests/unit/test_house_dynamics.py), and 4 server contract tests in [`tests/server/test_server_house_dynamics_routes.py`](tests/server/test_server_house_dynamics_routes.py).
- **Primary Directions Frontier Triad: Placidian Mundane Parallels, Ptolemaic Mundane Aspects & Zodiacal Midpoints — Frontier 7**:
  - **Placidian Mundane Parallels & Contra-Parallels *In Mundo* (Part 1)**: Implemented true mundane parallel reflections across the Meridian ($f_{\text{par}} = -f_S$) and contra-parallel reflections across the Horizon ($f_{\text{contra}} = \text{copysign}(2.0 - |f_S|, f_S)$) via `compute_placidian_mundane_parallel_arc`. Direct and converse arcs evaluated with native equatorial acceleration. Added `PrimaryDirectionsPreset.PLACIDIAN_MUNDANE_PARALLEL`, `PrimaryDirectionRelationalKind.MUNDANE_PARALLEL`, `PrimaryDirectionRelationalKind.MUNDANE_CONTRA_PARALLEL`, `PrimaryDirectionMundaneParallelTarget`, and generator `resolve_primary_direction_mundane_parallel_targets`.
  - **Ptolemaic Mundane Aspects *In Mundo* (Part 2)**: Added proportional semi-arc trisections under Ptolemy's mundane projection model (`PrimaryDirectionMethod.PTOLEMY_SEMI_ARC`), expanding the existing Placidian semi-arc trisection to Ptolemaic semi-arcs with exact quadrant temporal hour fractions. Added `PrimaryDirectionsPreset.PTOLEMY_MUNDANE_ASPECT`.
  - **Zodiacal Midpoint Targets in Primary Directions (Part 3)**: Implemented shortest-arc circular midpoint targets ($A/B$) with rigorous $0^\circ$ Aries boundary wrapping ($\Delta \lambda = (\lambda_B - \lambda_A + 540^\circ) \pmod{360^\circ} - 180^\circ$). Full multi-method direction across all 8 projection systems, direct/converse/neo-converse motion doctrines, dynamic true solar arc time keys, and life timeline integration. Added `PrimaryDirectionRelationalKind.MIDPOINT`, `PrimaryDirectionMidpointTarget`, and generator `resolve_primary_direction_midpoint_targets`.
  - **Server Transport & Verification (Part 4)**: Added Pydantic v2 schemas (`PrimaryDirectionMundaneParallelTargetRequest`, `PrimaryDirectionMidpointTargetRequest`), registered in advanced search policy vessels. Cleanly resolved preset relation policy propagation and keyword collisions across all directional presets.
  - **Verification**: Validated across dedicated unit test suites (`tests/unit/test_primary_directions_mundane_parallels.py`, `tests/unit/test_primary_directions_ptolemy_mundane_aspects.py`, `tests/unit/test_primary_directions_midpoints.py`) with all 412 primary directions tests passing (100% green).
- **Primary Directions Neo-Converse Motion Doctrine, Placidian Mundane Aspects & Native Placidian Mundane Solver — Frontier 6**:
  - **Neo-Converse Motion Doctrine (Part 1)**: Formally admitted `PrimaryDirectionConverseDoctrine.NEO_CONVERSE` (`neo_converse`) holding the Significator stationary as the recipient of influence while directing promissors against the diurnal rotation (West-to-East) via circle complement $\Delta_{\text{neo}} = (360^\circ - \Delta_{\text{dir}}) \pmod{360^\circ}$. Rigorously distinguished from Traditional Converse role-exchange ($\text{converse}(S \to P) = \text{direct}(P \to S)$) across asymmetric semi-arc methods (Placidus, Campanus, Topocentric) while proving mathematical identity on symmetric Meridian right ascensional directions. Added `converse_doctrine` parameter to `primary_directions_policy_preset` and updated relational validators.
  - **Placidian Mundane Aspects *In Mundo* (Part 2)**: Generalized Placidian proportional semi-arc directions from conjunctions/oppositions to all classical mundane aspects: semi-sextile ($\pm 1/3$), sextile ($\pm 2/3$), square ($\pm 1.0$), trine ($\pm 4/3$), quincunx ($\pm 5/3$), and opposition ($2.0$). Defined cyclic temporal fraction trisection $f \in [-2.0, 2.0]$ with `wrap_mundane_fraction()`, allowing promissor mundane aspect points to inherit the parent promissor's diurnal/nocturnal semi-arc and be directed directly, converse, or neo-converse to significators across all quadrants. Added `PrimaryDirectionsPreset.PLACIDUS_MUNDANE_ASPECT` and `resolve_primary_direction_mundane_aspect_targets()`.
  - **Native Placidian Mundane Solver `_moira_native` (Part 3)**: Implemented C++ functions `placidian_required_ha`, `placidian_mundane_arc`, `compute_placidian_pair_arcs` (supporting traditional converse `'T'` and neo-converse `'N'`), and batched OpenMP matrix generator `compute_placidian_arcs_matrix` in `src/native/include/primary_directions.hpp` and registered pybind11 bindings in `src/native/bindings/moira_native.cpp`. Dispatched transparently in `moira/primary_directions/geometry.py` with zero-drift numerical parity ($|\Delta| < 10^{-12 \circ}$) against Python reference math.
  - **Verification**: Validated across dedicated unit test suites (`tests/unit/test_primary_directions_neo_converse.py`, `tests/unit/test_primary_directions_mundane_aspects.py`, `tests/unit/test_native_primary_directions_parity.py`) and updated transport route contracts (`tests/server/test_primary_directions_transport_contract.py`), passing all 395 primary directions tests.
- **Primary Directions Bound Distributions, Dynamic Ephemeris Inversion & Chronological Life Timeline — Frontier 5**:
  - **Terms/Bounds Boundaries & Distributor Engine (Part 1)**: Integrated traditional distribution through the terms/bounds (*distributor* / *particeps* and *participator* / *socius*). Implemented `resolve_primary_direction_bound_targets`, `DistributorPeriod`, and `resolve_distributor_chronology` in [`moira/primary_directions/distributor.py`](moira/primary_directions/distributor.py), partitioning 360° zodiacal boundary crossings under Egyptian and Ptolemaic bounds for direct and converse motions.
  - **Dynamic Ephemeris Inversion (Part 2)**: Added keys `PrimaryDirectionKey.SOLAR_RA_DYNAMIC` and `PrimaryDirectionKey.SOLAR_LON_DYNAMIC` under `PrimaryDirectionKeyFamily.DYNAMIC`. Implemented rigorous bisection solvers `invert_solar_arc_ra` and `invert_solar_arc_lon` in [`moira/primary_directions/keys.py`](moira/primary_directions/keys.py), solving $\text{RA}_{\odot}(t_0 + Y) - \text{RA}_{\odot}(t_0) = \Delta$ and $\lambda_{\odot}(t_0 + Y) - \lambda_{\odot}(t_0) = \Delta$ down to $<10^{-6}$ days error (<0.1s calendar time) across perihelion/aphelion velocities within $<30$ ephemeris inquiries. Updated `convert_arc_to_time` and `PrimaryArc.years()` to seamlessly evaluate dynamic solar keys.
  - **Chronological Life Timeline Engine & REST API Surface (Part 3)**: Implemented `compute_primary_directions_timeline` in [`moira/primary_directions/timeline.py`](moira/primary_directions/timeline.py) and `Moira.primary_directions_timeline` in [`moira/facade.py`](moira/facade.py), compiling all directional events into an ordered lifetime sequence enriched with distributor periods, bound names, and participator identities. Added REST route `POST /v1/primary-directions/timeline` with strict Pydantic v2 schemas (`PrimaryDirectionsTimelineRequest` and `PrimaryDirectionsTimelineResponse`).
  - **Comprehensive Verification**: Validated across dedicated unit test suites (`tests/unit/test_primary_directions_bounds.py`, `tests/unit/test_primary_directions_dynamic_keys.py`, `tests/unit/test_primary_directions_timeline.py`) and server contract suite (`tests/server/test_server_primary_directions_timeline_routes.py`), achieving 100% pass across all 280+ primary directions tests.
- **High-Latitude House Solvers Integration & Promotion — Frontier 4**:
  - Re-founded pole projection onto the exact unitary cleared-denominator plane normal $\mathbf{n} = (-\sin \text{RA} \cos \phi_h, \cos \text{RA} \cos \phi_h, -\sin \phi_h)$ in [`moira/houses.py`](moira/houses.py) and native C++ [`src/native/include/houses.hpp`](src/native/include/houses.hpp), proving $\|\mathbf{n}\| = 1$ unconditionally for all pole heights $\phi_h \in [0^\circ, 90^\circ]$ and eliminating $\tan(\phi_h)$ division-by-zero singularities.
  - Promoted Campanus, Regiomontanus, and Topocentric from quarantined experimental isolation into the primary **Integrated Branch Doctrine** alongside Placidus and Alcabitius.
  - Re-classified `HouseSystem.CAMPANUS`, `HouseSystem.REGIOMONTANUS`, and `HouseSystem.TOPOCENTRIC` as `polar_capable=True`. `_POLAR_SYSTEMS` reduced to `{HouseSystem.KOCH}` due to intrinsic diurnal semi-arc circumpolar collapse ($|\tan \phi \tan \delta_{\text{MC}}| > 1$).
  - Under `HousePolicy.default()`, charts at polar latitudes ($|\phi| \ge 90^\circ - \varepsilon$) with admissible ARMC now automatically deliver real Campanus, Regiomontanus, or Topocentric cusps (`effective_system=system`, `fallback=False`), falling back cleanly to Porphyry with full provenance only when geometry degenerates or cusps fold.
  - Added REST endpoint `POST /v1/houses/polar-admissibility` returning contiguous valid ARMC windows, valid fractions, sample counts, practical windows, and stability metrics.
  - Added contract test suite in [`tests/server/test_server_polar_admissibility_routes.py`](tests/server/test_server_polar_admissibility_routes.py) (5/5 passing) and verified across all 141 house and parity tests.
- **Primary Directions Native Under-Pole Arcs (`_moira_native`) — Frontier 3**:
  - Implemented compiled native under-pole (*sub polo*) arc engine in [`src/native/include/primary_directions.hpp`](src/native/include/primary_directions.hpp) and registered pybind11 bindings in [`src/native/bindings/moira_native.cpp`](src/native/bindings/moira_native.cpp).
  - Derived and implemented the branch-independent continuous vector/plane invariant $\sin ZD = |\text{transverse}| / \text{norm}$ where $\text{transverse} = \cos \delta \sin HA$ and $\text{meridional} = \cos \phi \cos \delta \cos HA + \sin \phi \sin \delta$, eliminating the classical meridian-distance $MD = 90^\circ$ singularity without piecewise inverse-tangent branching.
  - Implemented Regiomontanus/Campanus pole height solver (`regiomontanus_pole_height`), Topocentric pole height solver (`topocentric_pole_height`), oblique coordinate projector (`under_pole_w`), directed arc calculators (`regiomontanus_under_pole_arc`, `topocentric_under_pole_arc`), and role-exchanged pair solver (`compute_under_pole_pair_arcs`).
  - Formalized Jean-Baptiste Morin's True Converse Role-Exchange Law (*Astrologia Gallica* Book 22, Section I, Chapter 7 & Appendix 5): $\text{converse}(A \to B) = \text{direct}(B \to A)$ with rigorous asymmetric proof against circular negation ($\Delta_{\text{converse}} \neq 360^\circ - \Delta_{\text{direct}}$).
  - Built batched $N \times N$ matrix generator (`compute_under_pole_arcs_matrix`) with OpenMP multithreading and GIL-scoped release, achieving a **9.3x speedup** (reducing a 12-body 144-pair chart direction matrix from 0.503 ms to **0.054 ms**).
  - Integrated native fast-paths into [`moira/primary_directions/geometry.py`](moira/primary_directions/geometry.py) with 100% pure-Python fallback preservation, verified to bit-level / sub-microarcsecond numerical parity ($|\Delta| < 10^{-12 \circ}$) across 284 passing tests in [`tests/unit/test_native_primary_directions_parity.py`](tests/unit/test_native_primary_directions_parity.py).
- **Single-Pass Native Planetary Reduction Pipeline (`all_planets_at` Acceleration)**:
  - Accelerated 10-planet apparent geocentric reduction (`all_planets_at`) from 0.400 ms down to **0.319 ms** (3,131 charts/sec), reaching **0.227 ms** (>4,400 charts/sec) at the raw C++ evaluator substrate.
  - Implemented `evaluate_all_planets_apparent_with_speed` in `src/native/include/planetary_evaluator.hpp`, consolidating primary apparent coordinates and finite-difference rate evaluations ($t \pm 0.002$ days) into a single GIL-released native execution pass (`src/native/bindings/moira_native.cpp`).
  - Implemented thread-safe caching of resolved SPK Chebyshev segment evaluators (`resolved_segments_`) in `NativePlanetaryEvaluator`, eliminating heap allocations and mutex contention across consecutive chart evaluations.
  - Reduced Python orchestration function call overhead by 54% (from 783,001 down to 361,001 calls per 500 charts) while preserving sub-microarcsecond numerical parity ($\Delta \lambda < 10^{-12 \circ}$) with the pure-Python reference across DE441.
- **Aspect-Pattern Qualitative Scoring (`v1-draft`) — Frontier 2**:
  - Implemented qualitative geometric coherence and instantaneous motion scoring under the named policy `moira.pattern_coherence.qualitative.v1-draft` in [`moira/pattern_coherence.py`](moira/pattern_coherence.py), re-exported through [`moira/patterns.py`](moira/patterns.py) and available directly on `AspectPattern.evaluate_coherence()`.
  - Replaced arbitrary composite percentage scoring with an auditable two-part result: **Coherence Band** (`Very strong`, `Strong`, `Moderate`, `Loose`, `Marginal`) and **Motion Qualifier** (`Motion unavailable`, `Partial motion`, `Station-sensitive`, `Exact`, `Applying`, `Separating`, `Mixed motion`).
  - Built conservative weakest-link ratio aggregation $R = \max(\text{actual\_orb} / \text{reference\_orb})$ over frozen reference orbs (Opposition $8^\circ$, Square $7^\circ$, Trine $7^\circ$, Sextile $5^\circ$, Quincunx $3^\circ$), preserving full-precision unrounded IEEE-754 angular deviations.
  - Added strict topological template validators for the six canonical configurations (*T-Square*, *Grand Trine*, *Grand Cross*, *Yod*, *Mystic Rectangle*, *Kite*), mapping required vs. supplemental links and cleanly returning `NOT_ASSESSED` for unsupported templates or non-zodiacal domains.
  - Evaluated motion qualifiers in strict precedence order using signed motion witnesses from `moira/aspects.py` and existing vessel motion states, ensuring speed reversals preserve geometric bands without predicting future perfection.
  - Implemented comprehensive test suite in [`tests/unit/test_pattern_coherence_qualitative.py`](tests/unit/test_pattern_coherence_qualitative.py) (52/52 passing).
  - Added dedicated REST endpoint `POST /v1/patterns/coherence` returning `PatternCoherenceSearchResponse` with qualitative bands, motion qualifiers, limiting aspect ledgers, and plain-language summaries for chart patterns.
  - Enriched `POST /v1/patterns/find` to embed `coherence: PatternCoherenceResponse | None` on each `AspectPatternResponse` utilizing chart positions and instantaneous daily speeds.
  - Added Pydantic v2 strict models (`PatternCoherenceResponse`, `PatternCoherenceSearchResponse`, `PatternRequiredAspectLedgerResponse`), serializers, and service functions in `moira_server`.
  - Added contract test suite in [`tests/server/test_server_pattern_coherence_routes.py`](tests/server/test_server_pattern_coherence_routes.py) (6/6 passing).

### Fixed
- **Conventional eclipse Saros identity**: Replaced the misleading
  mean-month phase exposed as `saros_index` with the conventional van den
  Bergh/NASA Saros-series number for actual solar and lunar eclipses. Added
  explicit `saros_series`, `saros_lunation_number`, and
  `saros_cycle_position` fields so catalog identity and the retained legacy
  cycle phase remain distinct in Python and REST results.
- **Jones chart-shape doctrine**: Reworked the seven-shape classifier against
  Marc Edmund Jones's *Essentials of Astrological Analysis*. Classification
  now requires the canonical Sun-through-Pluto set, treats Bucket as a strict
  one-nine form, admits functioning trines by Jones's body-dependent aspect
  orbs for Locomotive, uses his sextile-or-greater-than-70-degree group
  boundary for Seesaw, permits a singleton reins group in Splay, and documents
  Splash as Moira's deterministic resolution for source-acknowledged
  borderline cases. The REST route now rejects nodes and custom planet sets
  with HTTP 422 instead of passing non-Jones inputs into the classifier.
- **Public Route Vector Cache Prefill (`_prefill_npe_public_vector_cache`)**:
  - Restored canonical iteration over all `_NPE_ADMITTED_BODIES` using `NAIF_ROUTES` in `moira/planets.py`, ensuring all admitted planets (including Mercury and Venus multi-segment routes) correctly populate `bary_pos`, `bary_state`, `geo_pos`, and `geo_state` in the fallback vector cache.

### Removed
- **Export Governance Tooling Subsystem (`moira/_export_governance`)**:
  - Excised the unused legacy export-governance package (`moira/_export_governance`, 11 modules), its standalone test suite (`tests/export_governance`, 8 files / 162 tests), one-shot audit reports (`reports/governance/`), and archived execution scripts (`moira-audit-exports.py`, `moira-validate-exports.py`), eliminating obsolete configuration TODOs and reducing dead weight across the engine.

## [6.8.2] - 2026-09-20

The `v6.8.1` source tag already contains the pooled-kernel and catalog changes
below. The [revision from v6.8.1 to v6.8.2](https://github.com/TheDaniel166/moira/compare/v6.8.1...v6.8.2)
updated the version identifiers and release documents.

### Fixed
- **KernelPool C++ Native Evaluator Admission & Indexing**:
  - Admitted `KernelPool` to `NativePlanetaryEvaluator` across all planetary reduction surfaces (`planets.py`), resolving the primary SPK reader (`de441.bsp`) to restore sub-millisecond compiled planetary reductions (0.53 ms) when hundreds of asteroid shards are loaded.
  - Added $O(1)$ pair/target indexing (`_pair_readers`, `_target_readers`), hub filtering, and candidate-pruned BFS routing to `KernelPool._find_route_tdb` (`spk_reader.py`), resolving a 2.8M-call unindexed linear search bottleneck.
  - Implemented bounded LRU route caching (`_route_cache`) with epoch validity intervals, accelerating repeated small-body lookups to 0.07 ms.
  - Restricted clock route identification (`_ephemeris_kernel_identity_at_tdb`) to planetary clock spines, eliminating 2,350 redundant segment queries per epoch conversion.
  - Added thread-safe memoization for verified small-body catalog releases (`small_body_catalog_release.py`).

### Added
- **Sovereign Small-Body Ephemeris Catalog Expansion (`moira-asteroids-2026.09.18.1`)**:
  - Expanded catalog from 10,025 to **11,223 admitted numbered minor planets** across **449 Type-13 SPK shards** (shards 000 through 448), adding 1,198 missing numbered Trans-Neptunian Objects (TNOs) and Centaurs from JPL Horizons.
  - Achieved **100% complete outer solar system coverage** for all numbered TNOs and Centaurs recognized by the Minor Planet Center and JPL SBDB.
  - Added 16 newly numbered and named outer solar system worlds: *(15810) Arawn*, *(37117) Narcissus*, *(38083) Rhadamanthus*, *(38628) Huya*, *(53311) Deucalion*, *(78888) Xewioso*, *(121725) Aphidas*, *(136120) Rumina*, *(229762) Mbabamwanawaresa*, *(341520) Mors-Somnus*, *(385571) Otrera*, *(385695) Clete*, *(523622) Robichon*, *(523794) 2015 RR245*, *(696315) Petraios*, and others.
  - Remediated 443 `AsteroidNNNN` placeholders: restored official IAU names for *(10946) Guyidong* and *(14380) Bussey*, and indexed official MPC provisional designations for the 441 unnamed bodies.
  - The reported Chebyshev interpolation round-trip errors at the sample
    nodes were below 1.5 × 10⁻⁸ km (15 µm) across all 449 shards.
  - Bound sealed catalog release receipt `1956b613f072a0dbd78c45d74552dbadb169fafc64fe4d28f02261752e3b667e` into engine manifest and NAIF identity registry.

## [6.8.0] - 2026-09-17

### Added
- Official JPL SBDB-style osculating asteroid orbit classification: `moira.orbits.orbit_class(body, jd_ut, *, reader=None)` and batch helper `orbit_classes_at(bodies, jd_ut, *, reader=None)`.
  - Classifies all 14 dynamic small-body groups: `IEO` (Atira), `ATE` (Aten), `APO` (Apollo), `AMO` (Amor), `MCA` (Mars-crossing Asteroid), `IMB` (Inner Main-belt Asteroid), `MBA` (Main-belt Asteroid), `OMB` (Outer Main-belt Asteroid), `TJN` (Jupiter Trojan), `CEN` (Centaur), `TNO` (TransNeptunian Object), `PAA` (Parabolic Asteroid), `HYA` (Hyperbolic Asteroid), and fallback `AST` (Asteroid).
  - Diagnostic predicate boundary margins (`OrbitClassBoundaryMargin`, `OrbitClassPredicate`) reporting exact signed parameter distance to critical classification thresholds ($a, q, Q, T_J$) with zero fall-through on exact boundaries.
  - Re-exported all 9 classification symbols (`OrbitClassCode`, `OrbitClassBoundaryMargin`, `OrbitClassPredicate`, `OrbitClassResult`, `OrbitalErrorReceipt`, `OrbitClassBatchItem`, `OrbitClassBatchResult`, `orbit_class`, `orbit_classes_at`) in `moira`, `moira.predictive`, and `moira.facade`.
- REST endpoints for asteroid classification under `/v1/orbits/*`:
  - `POST /v1/orbits/class` (`orbit_class_route`): single asteroid query returning classification code, display title, description, and diagnostic boundary margins with full SPK provenance.
  - `POST /v1/orbits/class/batch` (`orbit_class_batch_route`): batch evaluation for up to 128 targets at a single epoch with per-item error isolation, failure receipts, and strict local path redaction.
- Small bodies (asteroids and comets) admission to `/v1/orbits/elements` and `/v1/orbits/distance-extremes`.
- Open-conic nullable fields in `OrbitalElementsResponse`: for parabolic and hyperbolic small bodies ($e \ge 1.0$), non-applicable elliptic fields (`semi_major_axis_au`, `aphelion_distance_au`, `orbital_period_days`, `mean_anomaly_deg`, `mean_motion_deg_per_day`) serialize as `null`, while preserving the exact 12-field schema for closed orbits.
- Clean mapping of unavailable apsidal passages (e.g. hyperbolic open conics lacking an apocenter) to HTTP 422 (`orbital_event_availability`).

### Changed
- Broadened `_OrbitBaseRequest` to validate arbitrary non-empty target names, admitting catalog small bodies across the orbits family while rejecting booleans and non-finite numbers.

## [6.7.0] - 2026-09-17

### Added
- Versioned `apsidal_passages(body, jd_ut, *, center, direction,
  max_days=None, reader=None)` results for every admitted body/center pair.
  Searches locate inclusive next or previous TDB radial-velocity roots on one
  immutable source route, confirm two-sided local distance extrema, and return
  explicit `FOUND`, `BEYOND_COVERAGE`, or `NOT_IN_WINDOW` outcomes with route,
  seam, evaluation-budget, gravity, and clock provenance.
- `OrbitalSearchError` for numerical/budget exhaustion and
  `OrbitalPassageUnavailableError` for legacy adapters that require a complete
  event pair. Both retain their documented built-in compatibility, structured
  attributes, pickling, exports, and REST translations.
- A disjoint calibration/holdout passage corpus derived solely from official
  JPL Horizons geometric ICRF VECTORS at exact JDTDB, including planet-system,
  Earth-versus-EMB, asteroid, comet, Sedna, and Eris cases. The networked
  builder writes review candidates outside the accepted fixture tree.
- Strict `osculating_elements(body, jd_ut, *, center, frame, reader=None)` and
  shape-safe `OsculatingElements` results for planets, Sun-centered EMB,
  Earth-centered Moon, and installed sovereign asteroid/comet catalogs. Results
  include explicit undefined-field reasons plus path-free state-source,
  gravity, frame, time, exact-coverage, and singularity receipts.
- Pinned primary-source orbital policies: NAIF `naif0012` TT/TDB conversion,
  JPL Horizons `gm_Horizons.pck` gravitational parameters, and SOFA-derived
  fixed-J2000, mean-of-date, and true-of-date frame construction. Disjoint
  exact-JDTDB Horizons calibration and holdout fixtures validate both VECTORS
  and ELEMENTS without a runtime network dependency.

### Changed
- `planetary_nodes.geometric_node` now delegates to the strict Sun-centered
  `TRUE_ECLIPTIC_OF_DATE` orbital core for planets, Pluto, and loaded sovereign
  asteroid/comet catalogs. Its established `OrbitalNode` result shape is
  unchanged; perihelion now truthfully maps the projected pericenter-vector
  longitude, and the true-date model fails explicitly outside 1900.0--2100.0.
- `POST /v1/nodes/geometric` now returns the same computation's allowlisted
  UT1/TT/TDB, Horizons gravity, frame-construction, source-route/hash/coverage,
  singularity, and undefined-element receipts without exposing local paths.
- `distance_extremes_at` is now the planet-only compatibility adapter over
  `apsidal_passages`; its `perihelion_jd` and `aphelion_jd` values are
  truthfully TT. `phenomena.perihelion` and `phenomena.aphelion` use the same
  core for all admitted bodies, select Earth for the Moon and Sun otherwise,
  and preserve verified UT1 in `PhenomenonEvent.jd_ut`.
- `POST /v1/orbits/distance-extremes` remains planet-only but now returns the
  bound UT1/TT/TDB clock receipt and allowlisted passage outcomes, frozen route
  schedule, source usage, seam witnesses, search bounds, and algorithm policy.
- Built-in SPK position, velocity, and evaluator routes now preserve their
  public TT contract while passing TDB exactly once to raw segment evaluation.
  `KernelPool` state routing is snapshot-stable, supports direct/reverse/chained
  velocity paths, and returns exact segment/source receipts.
- `POST /v1/orbits/elements` now delegates to the strict Sun/J2000 engine route
  and returns truthful UT1, TT, and TDB values plus allowlisted gravity, frame,
  state, coverage, and singularity provenance. It remains planet-only.
- `moira.shadbala.chesta_bala` and `POST /v1/vedic/shadbala` Chesta Bala now
  compute Chesta Kendra strictly according to B.V. Raman (*Graha and Bhava
  Balas*, Ch. VI, §§84–97). Chesta Bala equals `(chesta_kendra / 3)` for
  `chesta_kendra <= 180°` and `(360° - chesta_kendra) / 3` for `> 180°`,
  guaranteeing a maximum of 60 Virupas.

### Fixed
- Frame bias is now owned exactly once by bias-inclusive precession on both the
  Python and native modern/long-term branches. Duplicate explicit bias was
  removed from affected planet, comet, eclipse, occultation, lunar-limb, node,
  sky, and native visibility/all-planets paths.
- The legacy `KeplerianElements.epoch_jd` value returned by
  `orbital_elements_at` is now correctly TT rather than the caller's UT1 value.
- Sun and Moon Chesta Bala are now derived directly from Ayana Bala according
  to B.V. Raman Ch. X (§§136–137), completely removing unverified planetary
  mandoccha offsets `_sun_mandoccha_lon` and `_moon_mandoccha_lon`.

### Compatibility
- `geometric_node(body, jd_ut, reader=None)` retains its positional signature
  and `OrbitalNode` vessel. Planet values intentionally move under the already
  admitted TDB clock, Horizons gravity, and SOFA-derived true-date frame; loaded
  asteroid/comet names and NAIF IDs are now supported by the engine.
- `orbital_elements_at(body, jd_ut, reader)` remains the planet-only positional
  adapter. Third-party legacy readers retain their historical TT-facing
  protocol without receiving strict source-provenance claims.
- `distance_extremes_at(body, jd_ut, reader)` retains its positional,
  planet-only result shape; the intentional correction is that both legacy JD
  fields now carry TT rather than ambiguous internal labels. The REST request
  and top-level result field names remain compatible while its formerly
  provisional time/provenance envelope is upgraded.
- The packaged 25-asteroid wheel and the verified full
  `moira-asteroids@2026.08.12.1` / `moira-comets@2026.07.28.1` releases pass
  their inventory-wide orbital-element gates. Release readiness remains
  blocked until the live Horizons drift gate runs on the release host. Current
  small-body manifests also lack a
  reviewed Stage 2 passage-accuracy admission, so their frozen Horizons
  passage comparisons remain explicitly `NOT RUN` rather than receiving
  widened tolerances.
- The verified 10,025-body asteroid and 497-body comet releases pass the Stage 3
  inventory-wide node and receipt sweep for all 10,522 sovereign bodies. Frozen
  catalog-Horizons node comparisons remain `NOT RUN` until catalog manifests
  carry reviewed Stage 3 fixture/gate admission; runtime coverage is not
  substituted for numerical authority admission.

## [6.6.0] - 2026-09-09

### Added
- `moira.stelliums.analyze_stelliums`, its typed public evidence vessels and
  `Moira.analyze_stelliums`: planet-first Strict (four) and Broad (three)
  concentration policies over the canonical ten planets, with independent
  sign, actual-house and maximum-total-arc criteria. The default tight span
  is eight degrees. Associated factors annotate without counting, expanding
  the core geometry or receiving an automatic strength score.
- Snapshot-only `POST /v1/stelliums/analyze` with explicit selection, frame,
  coverage, policy, fallback and criterion-level availability receipts.
  Invalid snapshots fail visibly; the endpoint performs no new ephemeris work.

### Fixed
- `calculate_houses` / `houses_from_armc` with `ayanamsa_offset` now construct
  Whole Sign and Solar Sign sectors in the selected zodiac, including an
  effective Whole Sign fallback. Previously they rotated an already selected
  tropical sign. Tropical/zero-offset output and physical quadrant geometry
  are unchanged; ARMC is not rotated.

### Compatibility
- Existing centroid/clique stellium detectors, generic pattern APIs and their
  condition semantics are unchanged. Migrated applications use the new
  versioned result separately; old saved reports are not rewritten.

## [6.5.0] - 2026-09-09

### Added
- A versioned 12-entry cosmic-reference registry that separates physical
  sources, coordinate-frame landmarks, and explicitly declared observational
  or astrological proxies. It includes the formal galactic and supergalactic
  axes, Sagittarius A*, M87, the qualified Virgo/M87 astrological SGC, and
  sourced Norma/ACO 3627 and Shapley/ACO 3558 proxies. No Local Group
  barycenter is invented without a declared mass model.
- REST `POST /v1/galactic/cosmic-reference-points` with optional semantic-kind
  filtering and per-reference source, meaning, frame, epoch, and catalog
  receipts. The historical five-entry `/v1/galactic/reference-points` contract
  remains unchanged.
- A release-bound catalog of 60 non-Solar-System coordinate anchors: 15
  galaxies, 15 nebulae, 15 star clusters, 5 compact objects, 5 stellar
  remnants, and 5 confirmed exoplanet host stars. The Python and REST surfaces
  preserve SIMBAD identity/coordinate receipts, treat extended objects as
  catalog centers, and delegate host-star motion to Moira's sovereign star
  registry. Planetary satellites and additional moving small bodies remain
  excluded until supported by time-dependent JPL ephemerides.
- REST `GET /v1/deep-sky/list`, `POST /v1/deep-sky/position`, and
  `POST /v1/deep-sky/bulk`.

## [6.4.1] - 2026-09-02

### Changed
- `find_aspect_transits_to_longitudes()` now scans one longitude series per
  mover for every admitted mover, not only planets: native planetary route,
  native Type 13 small-body route for named asteroids, and resolver sampling
  for the lunar nodes and Liliths. The scan step follows `_auto_step`
  (True Node and True Lilith now 0.25 day) with a quarter-turn guard that
  halves the step when consecutive samples jump. Exact event times are
  unchanged; a one-year True Node grid drops from about 13 s to under 1 s.
- `POST /v1/transits/natal-aspects` admits the same movers as the
  `natal_aspect_transits` batch kind (planets, True/Mean Node, Lilith,
  True Lilith, named asteroids) through the shared `NATAL_ASPECT_MOVERS`.

### Fixed
- Transit searches with an asteroid mover raised `TypeError`: the transit
  and declination resolvers still called `asteroid_at(..., de441_reader=)`
  after the 2026-05-21 signature change.

## [6.4.0] - 2026-09-02

### Added
- Public technical note `wiki/01_doctrines/WHY_MOIRA_DOES_NOT_COMPRESS_DEXX.md`
  on reading published JPL DExx kernels instead of a second Chebyshev pack.
- `find_aspect_transits_to_longitudes()` and `Moira.natal_aspect_transits()`:
  aspect hits of one moving planet against many frozen ecliptic longitudes
  (a natal grid) from one native longitude series per mover, refined per
  `(longitude, angle)` pair by the existing bisection. Results carry the
  same `AspectTransitEvent` shape as `find_aspect_transits()`.
- REST `POST /v1/transits/natal-aspects` and the `natal_aspect_transits`
  kind of `POST /v1/batch/events` (`natal_longitudes`, `aspect_angles`,
  `aspect_orbs`) transporting that search.
- Native `ecliptic_longitude_batch` (true ecliptic longitude of date for a
  body/observer evaluator pair over a JD series) and
  `find_aspects_to_longitude` bindings.

### Changed
- `find_aspect_transits()` with a numeric (frozen-longitude) target now
  pre-filters candidate windows from a native geocentric longitude scan of
  the moving planet, the same hybrid path planet-to-planet searches already
  used. When the native scan is unavailable the pure-Python search runs
  unchanged; event times are still refined by the same bisection.
- Recalibrated the default post-observation Delta-T scenario to
  `D0 + 29.09·((year − Y0)/100)²` using Morrison et al. 2021 tidal
  `43.7 s/cy²` and Shahvandi et al. 2024 GIA `−0.80 ms/cy`
  (`−14.61 s/cy²`). The linear handoff slope is no longer consumed
  (C0 kept, C1 not claimed). No climate ice-melt term is included.
  `ΔT(2100)` moves from 83.29 s to about 85.00 s. Source-era totals,
  quarantined component fields, EOP, and `DeltaTPolicy` names are
  unchanged.
- Expanded that note into a file-reading comparison: JPL Type-2 SPK
  (NAIF chains, Clenshaw, ICRF km) versus Swiss `.se1` (packed
  integers, geocentric Moon, `dseg`/`ncoe` grid), with a locked-TT
  milliarcsecond check against DE441.

## [6.3.0] - 2026-08-18

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_6.3.0.md` and
`wiki/03_release/COMPATIBILITY_NOTES_6.3.0.md`.

### Added
- Natal twelfth-parts (`twelfth_part_of`) and
  `POST /v1/hellenistic/twelfth-parts`.
- Score-free assemble-condition (testimony, overcoming, enclosure,
  adherence) and `POST /v1/hellenistic/condition`. Aktinobolia stays
  `not_evaluable`.
- Sect-selected Exaltation and Basis helpers outside the four-lot
  profile partition.
- Optional v2 profile overlays (`revival`, `overlays`), default off.
- Circumambulations through Egyptian bounds,
  `POST /v1/hellenistic/circumambulations`.
- From→to transmission graph, `POST /v1/hellenistic/transmissions`.
- Fail-closed office candidate hunt, `POST /v1/hellenistic/offices`.

### Changed
- Omitted Zodiacal Releasing `levels` default is 2 (L1/L2). Explicit 3
  or 4 remains legal.

## [6.2.2] - 2026-08-15

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_6.2.2.md` and
`wiki/03_release/COMPATIBILITY_NOTES_6.2.2.md`.

### Changed
- `mean_lilith()` / `Body.LILITH` now uses the IERS 2003 mean apogee
  `F + Ω − l + 180°` from the same fundamental arguments as
  `mean_node()`. The 5.2.2 `nutation=` frame is unchanged. Modern
  longitudes move by less than 0.2″ versus the previous Meeus
  polynomial. This version still omitted the ecliptic projection. That
  omission explains most of the discrepancy with Swiss `SE_MEAN_APOG`
  reported in [#18](https://github.com/TheDaniel166/moira/issues/18).
  [Subsequent correction and verification](https://github.com/TheDaniel166/moira/issues/31#issuecomment-7637043912)
- `true_node()` and `true_lilith()` `NodeData.speed` is now the circular
  finite-difference of the DE osculating true-of-date longitude (0.002-day
  TT step, same span as planetary longitude rates). The previous mean-rate
  proxies are removed. Speeds may be large or retrograde; that is the
  geometry. Mean Node / Mean Lilith rates are unchanged.

## [6.2.1] - 2026-08-14

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_6.2.1.md` and
`wiki/03_release/COMPATIBILITY_NOTES_6.2.1.md`.

### Added
- Wheel catalog `moira-asteroids-wheel` `2026.08.14.1`: 25 named small bodies
  (classicals, six centaurs including Chiron, named TNOs, Eris/Sedna/Haumea/Makemake)
  as one Type-13 shard shipped in the `moira-astro` wheel.

### Fixed
- Clean `pip install` can compute Chiron without `centaurs.bsp`.
- `moira-download-kernels` no longer lists `centaurs.bsp` and `minor_bodies.bsp`
  as bundled wheel files.

### Changed
- Missing-segment errors for known asteroid identities name catalog
  `2026.08.12.1` and https://moira-astro.com/ephemerides.

## [6.2.0] - 2026-08-13

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_6.2.0.md` and
`wiki/03_release/COMPATIBILITY_NOTES_6.2.0.md`.

### Added

- Inherited the published 6.1.1 asteroid identity catalog `2026.08.12.1`
  (10,025 names, 401 shards) as the admitted small-body registry.
- Added exact canonical transits to provenance-bound composite and Davison
  targets, including deterministic derived-chart identity receipts.
- Added fixed-star astrocartography with source-resolved identity, true-of-date
  equatorial geometry, complete MC/IC/ASC/DSC lines, and zenith/nadir points.
- Added relocated solar, lunar, and planetary returns plus explicit-epoch,
  geometry-only transiting astrocartography line-displacement receipts.
- Added the opt-in `clear_sky_naked_eye_point_source_v1` single-epoch
  assessment and four-phase first/last event contract across curated Python,
  `Moira`, facade, REST, and OpenAPI surfaces.
- Added immutable release identity and a packaged resource notice for the
  separately distributed CC BY-SA 4.0 physical-visibility data pack `1.2.0`.
- Added generated physical-visibility capability and API inventories with
  named evidence classes and byte-level drift fingerprints.
- Added a Lilly 1647 Horary evidence profile and a neutral Mundane event-chart
  profile as calculation-only public surfaces. Neither emits answers, scores,
  or advice.

### Changed

- Hardened the internal planetary reduction boundary with exact reader, TT
  epoch, apparent-mode, and nutation-policy provenance; per-reader/per-thread
  cache ownership; narrowed capability fallbacks; and one asteroid-owned
  apparent-vector adapter. Existing REST routes and response schemas are
  unchanged. The five legacy underscored Python workspace hooks remain
  available for this compatibility cycle and now emit deprecation warnings.
- Added reader-bound `Moira`, root/facade, packaged REST, and OpenAPI parity for
  the bounded Track A relationship and locational forecasting contracts.
- Bound the explicit ephemeris reader and refraction choice through the
  chart-based astrocartography wrapper and lunar curve-refinement path.
- Kept progressed/directed relationship charts, progressed/directed
  cyclocartography, interpretations, rankings, and travel recommendations out
  of the admitted forecasting contract.
- Admitted two private, doctrine-free native kernels for spectral response
  weights and direct-extinction interpolation while retaining Python ownership
  of policy, domain admission, typed failures, event semantics, and results.
- Kept the physical model explicit and opt-in. Legacy visibility and heliacal
  defaults, requests, responses, and event meanings remain unchanged.
- Quarantined the Jones/Paranal moonlight experiment outside the runtime,
  public API, compatibility resources, release gate, and active roadmap.

### Validation

- Corrected the major-planet JPL Horizons comparators to use the exact targets
  exposed by Moira's DE441 routes and explicit matching ephemeris epochs. The
  120-case apparent suite now records maxima of `0.277781"` and `0.066846 km`
  under its declared cross-reduction-model contract; the 80-case geometric
  ICRF suite records `0.000021829"` and `0.002937 km`. The retired kilometer-
  scale figures were comparator identity/time errors, not DE441 accuracy.
- Added source-owned invariants for relationship target identity, symmetric
  aspect branches, fixed-star alias collision handling, return relocation
  snapshot equality, dynamic line shifts, public-surface parity, and bounded
  server expansion.
- Bound primary-source equations, independent libRadtran holdouts,
  Tousey-Koomen observational comparisons, property/invariant tests, legacy
  regressions, OpenAPI parity, exact event goldens, separated numerical
  tolerances, and Python/native differentials to a Phase 7 evidence registry.
- Expanded end-to-end physical-event validation from two initial cases to a
  predeclared 16-cell target/phase matrix: 12 independently reconstructed
  event times from checksum-bound external sources and 4 explicit typed
  no-event/domain regressions. The worst timed engine/oracle residual is under
  5.879 seconds against the fixed 60-second external-grid limit.
- Added deterministic external-pack archiving plus source-wheel, sdist rebuild,
  clean-install, native-import, exact-pack-load, and active offline socket-guard
  release gates. The external numerical payload remains absent from both Python
  distributions.

## [6.1.1] - 2026-08-13

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_6.1.1.md` and
`wiki/03_release/COMPATIBILITY_NOTES_6.1.1.md`.

Identity-only patch. Binds the packaged asteroid registry to catalog
`2026.08.12.1` (10,025 names / 401 shards). No planetary, visibility, or
Western-track work.

## [6.1.0] - 2026-07-28

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_6.1.0.md` and
`wiki/03_release/COMPATIBILITY_NOTES_6.1.0.md`.

### Added
- **Dated monthly-profection chronology**: added typed, query-specific monthly
  intervals between exact consecutive civil anniversaries, preserving UTC and
  Julian Day boundaries, the active month, policy, source, and provenance.
- **Civil-time truth**: added explicit IANA timezone selection, February 29
  policy, and earlier/later occurrence policy for repeated local anniversary
  times.
- **Aspect motion truth**: added typed applying, exact, separating, stationary,
  and indeterminate motion state to the engine and REST response contract.
- **Small-body release receipts**: added immutable asteroid and comet release
  preparation, verification, archive verification, provenance notices,
  per-file checksums, and fail-closed loader admission.
- **Cross-family small-body identity**: added qualified asteroid/comet
  resolution and a deterministic collision inventory for shared names.

### Changed
- **Unified Hellenistic profile**: composes the dated profection chronology and
  enforces cross-component, policy, provenance, ordering, and completeness
  invariants.
- **Decennial contract**: fixes the admitted surface at L1/L2. The deprecated
  request selector accepts only omission or explicit `null`; named methods
  remain rejected, and response receipts remain fixed to `null`.
- **Closed-exclusion governance**: Hermetic star attribution/geometry,
  Decennial L3/L4, Triacontaeteris, and Valens distribution interpretation are
  classified as completed exclusions rather than release backlog.
- **Catalog provenance**: derives canonical comet designations and scoped
  aliases from a verified release and pins generated catalog identity bytes to
  LF across platforms.
- **Publication integrity**: website documentation synchronization reads
  tracked Git sources rather than ignored or uncommitted research files.
- **Python compatibility**: optional-server enums use Moira's Python
  3.10-compatible `StrEnum` boundary.

### Fixed
- Civil anniversaries that fall in daylight-saving gaps now fail closed.
- Repeated civil anniversary times require an explicit earlier/later policy
  instead of silently selecting a fold.
- Normalized zodiacal and whole-sign boundary behavior at the `0`/`360` seam,
  including IEEE-754-scale boundary cases.
- Made duplicate aspect-edge selection deterministic, repaired complete Grand
  Sextile geometry, and exposed immutable `AspectGraphNode.aspect_counts`
  without removing legacy `family_counts`.
- Unified position, chart, progression, void-of-course, and astrocartography
  paths now reject ambiguous bare `Halley` and `Encke` rather than silently
  selecting an asteroid or comet.
- Replaced stale metadata-only asteroid and comet manifests retained in the
  wheel with the exact immutable release manifests named by their identity
  receipts. Automatic discovery still requires an installed BSP shard.
- Progression policy, datetime, body, and house-frame validation now runs
  before implicit planetary-reader resolution, so malformed requests return
  their declared contract errors even on kernel-free hosts.
- Removed stale roadmap, validation, test, and error-language classifications
  that could incorrectly reintroduce closed Hellenistic exclusions as work.

### Validation
- Expanded release hardening across source goldens, generated inventories,
  engine/facade/REST parity, OpenAPI depth rejection, unified-profile
  invariants, dated chronology boundaries, and active documentation status.
- Added focused aspect/pattern, catalog identity/release, loader, collision,
  serializer, and REST coverage.
- Added an optional-server import, request-model, and OpenAPI smoke gate on
  Python 3.10, the declared minimum supported interpreter.
- Preserved the empty base dependency set; named IANA resolution uses the
  standard-library `zoneinfo` interface and fails closed when the host lacks
  the requested entry.

## [6.0.1] - 2026-07-28

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_6.0.1.md` and
`wiki/03_release/COMPATIBILITY_NOTES_6.0.1.md`.

### Added
- Added a reproducible, release-bound canonical asteroid identity artifact and
  provenance receipt generated from the finalized `2026.07.27.1` small-body
  release.

### Changed
- Expanded the bundled canonical asteroid name-to-NAIF registry from 1,382 to
  9,974 unique identities so Python lookup, REST search, and downstream catalog
  consumers can address every body in the matching external ephemeris release.
- Corrected the former numeric placeholder `Asteroid20395` to the released
  canonical identity `Jacquet` while preserving NAIF ID `2020395`.

### Validation
- Verified exact agreement among the admitted target ledger, unified build
  ledger, release shards, canonical registry, and reverse lookup.
- Added focused catalog provenance, uniqueness, canonicalization, REST search,
  and high-number identity tests.

## [6.0.0] - 2026-07-26

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_6.0.0.md` and
`wiki/03_release/COMPATIBILITY_NOTES_6.0.0.md`.

### Added
- **Unified Hellenistic chart profile**: added the score-free
  `HellenisticChartProfile`, its typed policy/provenance/component vessels,
  `hellenistic_chart_profile(...)`, `Moira.hellenistic_chart_profile(...)`,
  and `POST /v1/hellenistic/chart-profile`.
- **Typed Hellenistic truth receipts**: added explicit component truth for
  dignity, solar phase and proximity, besieging completeness, lot dependency
  and condition status, profection activation, Decennial sequence assembly,
  Zodiacal Releasing Fortune angularity, and whole-sign superiority.
- **Contract-complete transport**: added identity-preserving root,
  `moira.classical`, facade, serializer, REST-model, and OpenAPI exposure for
  the admitted Hellenistic policy and receipt surface.
- **Source-owned validation**: added independent triplicity, joys, bounds,
  face, lot, Decennial, and Valens IV.4 goldens plus generated Hellenistic
  capability and API inventories.
- **Version-pinned documentation publication**: added generated website
  publication manifests and drift checks for release-facing API and validation
  material.

### Changed
- **Civil profection semantics**: annual schedules use completed civil
  anniversaries in the natal timezone with an explicit February 29 policy.
- **Decennial truth**: L1/L2 results preserve both the 360-day distribution
  coordinate and elapsed-Julian-day projection; sequence assembly is typed and
  ambiguous non-sect-light ties fail closed.
- **Hellenistic condition composition**: compatibility labels, booleans, and
  lists are projections of typed component truth rather than the governing
  result.
- **Lots**: computation preserves projector, directed-versus-shortest arc
  policy, dependency completeness, astrological-condition status, and typed
  `not_evaluable` results instead of silently omitting unresolved entries.
- **Zodiacal Releasing**: current-period ownership is half-open, same-sign
  Fortune/Spirit start shift and the exact 211-month circuit boundary follow
  the admitted Valens IV.4 fixtures, and missing Fortune no longer fabricates a
  negative peak result.
- **Whole-sign aspects**: direction and overcoming share a typed,
  score-free Hellenistic superiority receipt.

### Fixed
- Corrected Dorothean water-triplicity ordering and fail-closed handling when
  required luminaries are absent.
- Corrected the two verified lot reversals and retained conflicted source
  formulas as separately named policies rather than merging them.
- Corrected Halb/Hayz sect-relative hemisphere and sign-gender composition.
- Corrected solar-phase conjunction/opposition boundaries, exclusive solar
  proximity bands, and besieging dependency/ambiguity handling.
- Corrected Zodiacal Releasing angularity and exact-cap behavior.

### Removed
- **Unsupported Hermetic public surface**: removed `DecanHour`,
  `DecanHoursNight`, `DECAN_NAMES`, `DECAN_RULING_STARS`, `list_decans`,
  `available_decans`, `decan_for_longitude`, `decan_at`, and `decan_hours`
  from curated root, classical, and facade exports.
- **Unsupported Hermetic night hours**: removed the executable
  sunset-Midheaven plus twelve-equal-hour experiment because the identified
  Gundel/Harley witness does not establish that algorithm.
- **Dormant Hermetic transport**: removed the unregistered catalog, longitude,
  rising, and night-hour models, services, serializers, and router definitions.
  The direct Hermetic catalog/geometry module remains research-quarantined and
  excluded from the public product contract.
- **Unadmitted depth**: Decennial L3/L4 and named deep-subdivision selectors
  remain unavailable rather than emitting speculative output.

### Validation
- Added strict release-CI gates for source goldens, generated inventory drift,
  contract parity, unified-profile behavior, Hermetic transport absence, and
  OpenAPI truth.
- Constrained the server extra to the admitted pre-lazy-router FastAPI route
  table and Starlette test-client contract, and declared the test transport
  dependency so clean server environments match the validated contract.
- Regenerated the REST reference, website documentation publication bundle,
  capability matrix, API inventory, and mirrored wiki from runtime truth.
- Archived superseded Hellenistic roadmaps and narrowed remaining research
  boundaries to Valens interpretation, Hermetic geometry/star attribution,
  Decennial L3/L4, and Triacontaeteris.

## [5.2.3] - 2026-07-25

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_5.2.3.md` and
`wiki/03_release/COMPATIBILITY_NOTES_5.2.3.md`.

### Fixed
- **Installed small-body manifest discovery**: automatic kernel discovery now
  distinguishes catalog/provenance manifests retained in the wheel from
  installed asteroid and comet ephemerides. A metadata-only manifest no longer
  produces a false missing-shard warning in engine readiness.
- **Strict operator and partial-installation visibility**: explicitly
  configured manifests remain fail-visible, while any automatically discovered
  manifest with at least one installed shard is still admitted so the loader
  can reject an incomplete shard set.

### Validation
- Exercised metadata-only, complete, partial, and explicitly configured
  manifest discovery policies.
- Verified focused facade readiness and server startup behavior, plus a
  wheel-shaped installation with manifests present and BSP shards absent.

## [5.2.2] - 2026-07-25

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_5.2.2.md` and
`wiki/03_release/COMPATIBILITY_NOTES_5.2.2.md`.

### Added
- **Explicit mean-point equinox policy**: `mean_node(...)` and
  `mean_lilith(...)` now accept `nutation=True|False`. The default expresses
  the analytical mean orbital point in the true ecliptic and equinox of date;
  `nutation=False` preserves the raw mean-equinox product.
- **Proper25 asteroid-family corpus**: refreshed the bundled family catalog
  from the 2026 Proper25 machine-readable distribution, retaining NASA PDS
  Hilda and Jupiter Trojan families excluded from Proper25. The admitted
  corpus contains 342 families, 200,726 unique numbered asteroids, and 221,095
  many-to-many membership rows with source hashes and normalization metadata.
- **Reproducible family-catalog tooling**: added source-normalizing build,
  annotation-refresh, and resumable watcher scripts with metadata validation.

### Fixed
- **True lunar-node frame construction**: `true_node(...)` now forms the
  instantaneous osculating plane from the DE state-vector cross product and
  transforms its normal through ICRF frame bias, precession, and nutation
  before intersecting it with the true ecliptic of date.
- **Mean-node model and chart consistency**: the mean node now reuses Moira's
  IERS 2003 lunar fundamental argument instead of carrying an older duplicate
  polynomial, and both analytical mean points now share the chart's default
  true-equinox frame.
- **Asteroid-family overlap visibility**: family lookup, grouping, and REST
  transport preserve complete nested and overlapping memberships while
  retaining one deterministic display-primary family for compatibility.

### Validation
- Bound the raw mean node to ERFA's IERS 2003 `faom03` authority and verified
  the true-frame conversion as exactly the mean longitude plus IAU 2000A
  nutation in longitude.
- Verified the true node through the northbound zero-latitude crossing
  invariant and corroborated mean/true node results against the shipped Swiss
  Ephemeris 2.10.02a fixture under explicit secondary-comparator tolerances.
- Exercised family-catalog counts, aliases, overlapping memberships, metadata
  hashes, bounded REST transport, and annotation-refresh behavior.

## [5.2.1] - 2026-07-23

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_5.2.1.md` and
`wiki/03_release/COMPATIBILITY_NOTES_5.2.1.md`.

### Added
- **Frame-explicit house boundaries**: added an opt-in immutable geometry
  vessel for admitted great-circle planes and Placidus semi-arc event curves,
  with exact cusp incidences, effective-system fallback truth, sidereal label
  separation, explicit cusp-only unavailability, facade exports, and typed
  `/v1/houses` transport.

### Validation
- Exercised spatial house-boundary invariants across plane-defined families,
  Placidus event curves, southern and high-latitude cases, sidereal labels,
  effective fallback, public exports, and REST serialization.

## [5.2.0] - 2026-07-23

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_5.2.0.md` and
`wiki/03_release/COMPATIBILITY_NOTES_5.2.0.md`.

### Added
- **First-class solar global circumstances**: added scale-explicit U1-U4
  contacts, central-line limits, greatest eclipse, independently solved
  greatest duration, equatorial and ecliptic conjunctions, geocentric body
  states, signed gamma, Besselian elements, and the existing WGS-84 footprint
  in one immutable result.
- **First-class lunar global circumstances**: added mode-pure native and
  NASA-compatibility results carrying greatest eclipse, Sun and Moon
  astrometry, shadow radii and magnitudes, signed gamma, contacts, phase
  durations, Delta T, and ephemeris identity.
- **Adaptive spherical eclipse cartography**: added NumPy-free,
  projection-independent maximum-visible magnitude and obscuration fields on
  a conforming adaptive icosphere, with antimeridian-safe flat-map segments
  and retained spherical globe topology.
- **Typed eclipse transport**: added REST endpoints for solar global
  circumstances, solar cartography, and lunar global circumstances.

### Fixed
- **Near-singular hybrid horizon topology**: retained the authoritative exact
  sunrise/sunset junction while pruning only bounded numerical micro-branches,
  repairing the 2049 hybrid incidence failure without weakening component
  invariants.
- **Polar and seam rendering topology**: contour extraction now uses shared
  spherical edge identity and explicit antimeridian splitting instead of
  projection-space chord assumptions.

### Validation
- Exercised 330 tests across 33 eclipse-related files after the initial
  implementation, including total, annular, hybrid, polar, topology,
  cartography, public API, native boundary, and REST coverage.
- Bound the new solar global vessel to NASA/GSFC Besselian rows spanning
  partial, total, hybrid, and annular events.
- Bound the new lunar global vessel to hashed NASA figure records spanning
  penumbral, partial, total, and limiting penumbral events.
- Corroborated the detailed 2027-08-02 solar and 2026-08-28 lunar products
  against separately declared EclipseWise DE405/DE430 rows. Cross-model
  agreement remains corroboration rather than an assertion of identical
  ephemeris, limb, or Delta-T models.

## [5.1.2] - 2026-07-22

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_5.1.2.md` and
`wiki/03_release/COMPATIBILITY_NOTES_5.1.2.md`.

### Added
- **NumPy-free native solar-footprint substrate**: added bounded C++17 helpers
  for dense penumbral-clearance scanning, lawful azimuth-interval evaluation,
  and penumbral envelope-candidate discovery. Python continues to own eclipse
  doctrine, topology, ambiguity handling, fallback, and public result vessels;
  no NumPy runtime dependency was introduced.
- **Century lunar-eclipse authority corpus**: added all 229 entries from the
  official NASA/GSFC 1901-2000 lunar-eclipse catalog as validation-only facts,
  with explicit TD/TT, Danjon-shadow, source, and type-code semantics.

### Fixed
- **Solar footprint horizon topology**: repaired close horizon-root discovery
  and exact sunrise/sunset junction assembly for the affected 2027-2031 solar
  footprints. Connected penumbral components now close with their lawful two
  horizon incidences instead of raising an incidence-count error.
- **Physical lunar event geometry**: unified greatest-eclipse search,
  classification, and contacts on the Moon's physical geocentric state at the
  event TT epoch while retaining the reception-light-time solar direction for
  Earth's shadow axis. The retarded Moon remains an explicitly apparent
  diagnostic/observer product rather than the global event classifier.
- **Lunar discovery superset**: widened candidate admission to the declared
  two-degree opposition neighborhood and retained exact cone/disk geometry as
  the classifier. This restores the missed 1922-03-13 and 1940-03-23
  penumbral eclipses and corrects 1988-03-03 from partial to penumbral.

### Validation
- Classified all 229 NASA/GSFC lunar eclipses from 1901 through 2000 with the
  published type family at the catalog TD/TT maxima.
- Recovered the complete 229-event sequence, in order and with matching type
  families, through forward, backward, and bulk range-search paths; the
  greatest-eclipse TT residual stayed below 55 seconds in that corpus.
- Exercised native/Python footprint parity, topology regressions, and the
  kernel-free native parity baseline. Performance measurements remain
  benchmark evidence, not scientific validation.

## [5.1.1] - 2026-07-22

### Fixed
- **DE440 historical Delta-T clock binding**: admitted the content-identified
  `DE440`/`LE440` lunar tidal acceleration basis at
  `-25.936 arcsec/cy²`. Reader-backed charts before the 1972 atomic-clock
  boundary now translate the historical Delta-T source product onto DE440
  instead of raising `_EphemerisTimeBasisError`. Unknown and unadmitted DE/LE
  identities continue to fail closed; modern direct-EOP epochs remain
  numerically unchanged.

## [5.1.0] - 2026-07-21

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_5.1.0.md` and
`wiki/03_release/COMPATIBILITY_NOTES_5.1.0.md`.

### Added
- **Explicit Halb and Oriental/Occidental Dignity Policies**: Added independent
  `include_halb` and `include_oriental_occidental` controls to the engine and
  all six dignity REST routes. Defaults preserve the existing condition labels,
  structured truth, and score contributions; disabling a condition removes
  only that condition without changing the underlying sect or phase geometry.
- **Native-Strengthened Bulk Eclipse Ranges**: Routed
  `EclipseCalculator.solar_eclipses_in_range()` and
  `lunar_eclipses_in_range()` through conservative native TT syzygy-candidate
  discovery when the content-identified planetary reader can cover the padded
  interval. Python retains time policy, physical refinement, classification,
  strict inclusive range semantics, deduplication, fallback, and full
  `EclipseEvent` assembly. The legacy native generic-event scanners remain
  experimental. Added DE441 native/Python parity, adversarial, GIL, public-route,
  and benchmark evidence across 1-, 10-, 100-, and 1,000-year ranges.
- **First-Class Source-Scoped Pancha Pakshi**: Added immutable public vessels,
  package-root and `moira.vedic` exports, ten kernel-free `Moira` methods, one
  kernel-backed astronomical-paksha inference method, one
  kernel-backed local-solar context method, one kernel-backed fixed-clock
  materialization method, one kernel-backed fixed-clock current-cell method,
  one kernel-backed solar-proportional materialization method, one kernel-backed
  solar-proportional current-cell method, one kernel-backed natal-Moon identity
  method, one kernel-backed civil-time Sookshma routing method, and seventeen strict
  `/v1/pancha-pakshi` routes for profile discovery, aksara identity, exact
  nominal schedules, directed relationships, source-mapped astronomical
  paksha, natal-Moon identity, source-scoped Padu and first-samam EAT-seed
  lookups, explicit Sookshma temporal selection and schedule composition,
  local-solar context,
  and fixed-clock and solar-proportional materialization plus their separately
  governed current-cell selectors and explicit civil-time Sookshma composition.
  Manifest schema 2 owns finite admission
  status, exact product capabilities, admission
  decision identity, and a permanently false default-selection flag. The
  profile schema 3 separately owns the normalized lunar-half/source-label
  mapping. The admitted `agastya_madras_1879_akshara_fixed_clock` profile is
  limited to the Agastya-attributed Madras 1879 query/name-initial fixed-clock
  product; no ambient or universal Pancha Pakshi canon is selected. Exact-rational
  nazhigai values remain `Fraction` objects in the engine and serialize as
  numerator/denominator pairs. Every public computation carries source,
  locator, assembly-policy, admission, capability, astronomical-routing, and
  omission provenance.
- **Pancha Pakshi Local-Solar Context**: Added the explicitly modern
  `local_solar_day_explicit_paksha_v1` composition policy. Given a
  timezone-aware instant normalized to UTC, location, explicit profile, and
  caller-supplied `purva` or `amara`
  source label, it derives the governing reader-backed topocentric sunrise,
  sunset, next sunrise, day/night half, and local-mean-solar weekday, then
  selects the unchanged nominal 1879 schedule. The result exposes the policy
  including its fixed `0 m` observer elevation and unrefracted-signal/
  threshold-refraction convention, and exposes UT1 boundaries without
  inferring lunar paksha, converting nominal
  nazhigai offsets into instants, or claiming a current activity. The profile
  data and profile hash are unchanged; an additive admission decision chains
  this capability to the Phase 1 source-scoped decision without asserting
  `corroborated_public` status.
- **Pancha Pakshi Fixed-Clock Materialization**: Added the explicitly modern
  `fixed_24_minute_nazhigai_from_local_solar_half_start_v1` policy. It anchors
  the selected source-owned day schedule at topocentric sunrise or night
  schedule at topocentric sunset, converts each exact rational nazhigai offset
  to fixed SI seconds, adds those offsets on reader-bound TT, and projects the
  half-open endpoints to UT1. One nazhigai is exactly `1,440 s`, so the
  thirty-nazhigai fixed span is always `43,200 s`. The materialized span is
  neither clipped nor stretched to the astronomical half; its signed
  fixed-end-minus-solar-end TT residual and `before`/`coalescent`/`after`
  topology remain visible under an explicit `0.0001 s` numerical coalescence
  policy. The result does not claim a current cell and does not admit
  solar-proportional scaling. The new decision fixture chains the unchanged
  profile and Stage 2A decision while binding the University of Madras Tamil
  Lexicon nazhigai unit, IERS TT/SI-second convention, and the existing
  JPL-Horizons-validated solar anchor within their separate authority roles.
- **Pancha Pakshi Fixed-Clock Current Cell**: Added the explicitly modern
  `fixed_clock_current_cell_half_open_solar_precedence_v1` policy. It resolves
  the governing half-open local-solar half before comparing the requested
  reader-bound TT instant with that half's admitted Stage 2B cells. Shared cell
  endpoints belong to the following cell with exactly `0.0 s` membership
  tolerance; the Stage 2B `0.0001 s` topology coalescence never changes
  ownership. At sunrise or sunset the new governing half takes precedence, so
  cells from a prior short half cannot remain current. When a long solar half
  outlasts the fixed span, the result returns
  `unmaterialized_solar_half_tail` and an explicit null current cell rather
  than clipping, wrapping, repeating, stretching, or retaining a cell. Paksha
  remains caller supplied, and lunar inference and solar-proportional scaling
  remain unperformed. Admission is chained through a new fixture without
  changing the profile data, source-scoped status, product kind, or no-default
  rule.
- **Pancha Pakshi Solar-Proportional Materialization**: Added the explicitly
  modern `solar_proportional_nominal_offsets_over_governing_half_tt_v1`
  policy. It preserves every exact nominal source offset as a reduced fraction
  of the thirty-nazhigai schedule, maps each endpoint independently across the
  complete governing solar half on reader-bound TT, projects interior
  endpoints to UT1, and returns 25 contiguous half-open cells with exact
  anchor and solar-end closure. The fixed `1,440 s` nazhigai conversion is not
  used on this route. Paksha remains caller supplied, and current-cell
  selection and astronomical paksha inference remain unperformed. The hashed
  1879 profile remains unchanged and is not credited with this proportional
  policy; route-specific provenance replaces its source-layer
  `seasonal_scaling` omission with an explicit omission of source attestation
  for the separately performed modern composition.
- **Pancha Pakshi Solar-Proportional Current Cell**: Added the separately named
  `solar_proportional_current_cell_half_open_solar_precedence_v1` selection
  policy. Stage 2A first resolves the governing sunrise or sunset half, Stage
  2D materializes its complete proportional schedule, and the requested instant
  is converted to reader-bound TT once before exact `[start, end)` membership.
  The anchor belongs to cell zero, shared endpoints belong to the following
  cell, and exact sunrise or sunset belongs to the newly governing half. Because
  the proportional schedule covers that half completely, a lawful result is
  always `selected` with one non-null cell; zero or multiple matches fail closed
  instead of introducing a fixed-clock tail, tolerance, clipping, wrapping,
  borrowing, or fallback. Paksha remains caller supplied, and lunar paksha
  inference, natal identity, and fixed-clock mixing remain unperformed.
- **Pancha Pakshi Astronomical Paksha Inference**: Added the immutable
  `PanchaPakshiAstronomicalPakshaInferencePolicy` and
  `PanchaPakshiAstronomicalPakshaInference` vessels, the low-level
  `pancha_pakshi_astronomical_paksha_at(...)` engine function,
  `Moira.pancha_pakshi_astronomical_paksha(...)`, and strict
  `POST /v1/pancha-pakshi/context/astronomical-paksha`. The fixed
  `apparent_geocentric_moon_sun_longitude_paksha_half_open_v1` policy evaluates
  apparent geocentric Sun and Moon longitudes in the true ecliptic of date on
  one reader-bound TT coordinate. Normalized Moon-minus-Sun elongation assigns
  `[0, 180)` to Shukla and `[180, 360)` to Krishna with zero tolerance or
  snapping; exact conjunction therefore belongs to Shukla and exact opposition
  to Krishna. The named 1879 profile maps waxing/Shukla to Purva from IA leaf
  `n16` and waning/Krishna to Amara from leaf `n26`. This mapping is
  source-scoped machine-assisted visual reading with explicit uncertainty and
  no human-review dependency, not a universal-canon claim. The inference accepts no location or
  caller-supplied paksha and performs no schedule selection, materialization,
  current-cell selection, automatic routing into another operation, or natal
  identity. Only normalized facts, source locators, and Moira-authored policy
  are distributed; the archival scan, PDF, OCR, page images, source expression,
  and third-party translations remain unbundled.
- **Pancha Pakshi Natal-Moon Identity**: Added the separate source-scoped
  `bogamuni_chennai_2024_nakshatra_natal_identity` profile, immutable
  `PanchaPakshiNakshatraBirdMapping`, `PanchaPakshiNatalMoonIdentityPolicy`, and
  `PanchaPakshiNatalMoonIdentity` vessels, pure
  `pancha_pakshi_nakshatra_bird_mapping(...)`, low-level
  `pancha_pakshi_natal_moon_identity_at(...)`, both `Moira` facade methods, and
  strict `POST /v1/pancha-pakshi/identity/natal-moon`. Rendered original-page
  inspection binds the complete Purva table to Bogamuni 2024 IA leaf `n52`, the
  governing Amara verse to `n64`, and the phase/Paksha binding to `n167`. The
  malformed adjacent Amara commentary duplicates Shravana and omits Revati; it
  is retained as rejected conflict evidence under the declared
  `verse_precedence_for_nakshatra_partition` policy, never silently repaired.
  The Uromarisi 1934 witness corroborates the Purva grouping and confirms a
  malformed Amara-commentary boundary, but is not imported into runtime truth.
  Because neither source explicitly specifies a birth-Moon calculation or
  ayanamsa, applying the table to apparent geocentric Moon/Sun geometry,
  reader-bound TT, Lahiri true ayanamsa, and 27 equal half-open nakshatras is
  labelled `modern_moira_policy_not_source_claim`. The request accepts only an
  explicit profile, aware instant, and exact policy ID; it rejects location,
  supplied paksha/nakshatra/bird/ayanamsa, schedule, current-cell, scoring, and
  forecast controls. The response exposes all astronomical, sidereal, mapping,
  source-locator, composition, and omission witnesses. The result vessel
  re-derives its nakshatra from the stored sidereal Moon before accepting its
  bird mapping, and the policy publishes the canonical `Lahiri` token used by
  Moira's sidereal APIs. No default canon or automatic schedule routing is
  introduced, and the 1879 aksara profile is unchanged.
- **Pancha Pakshi Padu-Bird Mapping**: Added the third source-scoped profile
  `bogamuni_chennai_2024_padu_bird_mapping`, immutable
  `PanchaPakshiPaduBirdMapping`, pure
  `pancha_pakshi_padu_bird_mapping(...)`, matching `Moira` facade method, and
  strict `POST /v1/pancha-pakshi/roles/padu`. Rendered-page inspection of the
  Bogamuni 2024 original PDF (locally verified SHA-256
  `035eab41f62cf078180c03e99ec9eacf8edf2d2dc6d3dc31b37e6a6dfdb09990`)
  binds the governing Purva and Amara weekday stanzas to IA leaves `n52` and
  `n60`, and the repeated combined table and commentary to `n157` and `n158`.
  The declared stanza-precedence policy preserves exactly fourteen
  Paksha-by-weekday cells with no day/night axis. Padu remains the source's
  death-or-inoperative bird and is never converted into schedule `RULE`,
  `first_eat_bird`, an authority-bird abstraction, or an Adhikara/Bharana
  alias. The primary witnesses distinguish an eating-bird table and authority
  days rather than presenting an `Adhikara Pakshi` table; Bharana remains
  secondary-only terminology. Uromarisi 1934 and Bogar material remain
  separately observed, unbound research context, not runtime cells or Stage 2H
  admission proof. The strict API accepts only
  explicit profile, source Paksha, and weekday and performs no astronomical or
  civil-day routing, natal identity, schedule/materialization/current-cell
  operation, condition, score, or forecast. The canonical profile, manifest,
  and admission-decision hashes are respectively
  `5de0d1e28d47fad8be6a2a1ab648f2ed71eaf742be2775d166ea44981e96ff10`,
  `eae9fc471da08eccf24515ef12cdaf59330aa1b7ad7f9d43432c7a1482704a03`, and
  `9ea7c871643bb8fc68d420223d0090ca91699154c761c67ccaf9201f401906cd`.
- **Pancha Pakshi First-Samam EAT-Seed Mapping**: Added the granular
  `first_eat_bird_mapping` capability to the unchanged 1879 profile, immutable
  `PanchaPakshiFirstEatBirdMapping`, pure
  `pancha_pakshi_first_eat_bird_mapping(...)`, matching `Moira` method, and
  strict `POST /v1/pancha-pakshi/schedule/first-eat-bird`. Explicit profile
  Paksha, day/night half, and weekday select exactly one of the 28 normalized
  generator seeds bound to 1879 IA leaves `n16`, `n21`, `n26`, and `n31`; the
  result exposes the generator ID, `first_eat_bird`, complete canonical
  generator locators, and provenance without materializing a schedule. The
  seed is not a whole-day eating bird, Padu, authority/Adhikara/Bharana role,
  current activity, condition, score, electional judgment, or forecast.
  Uromarisi 1934 corroborates all 28 cells as a separate publication, while
  textual-lineage independence remains unestablished and no corroborating
  witness supplies runtime data. The profile hash remains
  `4fe769b6f13c4a719c9d31446dd3fef413eca5d3ce1f56340aada9f99b0dce64`;
  the Stage 2I manifest and admission-decision hashes are
  `d1aba3757910ded019cb6a2a5d6fb92c2e1ebbea755c26953dff1347834bf0e8`
  and `83c9bc0a423c09ccc113007625fee4a7d6b9ee1e890827f71595c96c3f826807`.
- **Pancha Pakshi Vinadi Stage 2J Research Gate**: Recovered a source-attested
  five-position vinadi ordinal axis beneath each named activity from rendered
  review of Uromarisi-attributed 1922, 1932, and 1934 publications. Rendered
  review of a separately scoped Bogamuni-attributed 2024 editorial witness also
  recovered two incompatible selectors: weighted Sūkṣma durations `(3/2,
  5/4, 2, 3/4, 1/2)` closing exactly to six nazhigai, and separately named Eka
  Sūkṣma equal fifths. The hash-bound research decision preserves exact witness
  and page locators, selects no default, and forbids automatic binding to the
  Uromarisi outcome tables. Human-language review is not a dependency.
  Translation-backed outcomes, condition, scoring, electional judgment, and
  forecasting remain unadmitted. No runtime profile, manifest capability,
  public vessel, facade method, or REST route was added. The Stage 2J decision
  SHA-256 is
  `d04ed0f3716fe605dc5d8172114dc759b30c4e87be968eebc36e35a23d789243`.
- **Pancha Pakshi Sookshma Temporal Selection Stage 2K**: Added the separate
  source-scoped `bogamuni_chennai_2024_sookshma_temporal_selector` profile,
  immutable selector-policy, interval, and selection vessels, the pure
  `pancha_pakshi_sookshma_temporal_selection(...)` engine function, matching
  `Moira` facade method, and strict
  `POST /v1/pancha-pakshi/sookshma/select`. Every call must explicitly choose
  either `bogamuni_2024_weighted_sookshma_samam_v1` or
  `bogamuni_2024_eka_sookshma_equal_fifths_v1`; there is no default or
  automatic policy selection. The weighted policy rotates the exact
  `(3/2, 5/4, 2, 3/4, 1/2)`-nazhigai activity vector from the named parent
  activity, while the equal-fifths policy returns five exact `6/5`-nazhigai
  ordinal cells and invents no subactivity assignment. Both use exact reduced
  rational input and half-open `[start, end)` ownership within one
  six-nazhigai samam. The surface performs no datetime, civil-clock,
  astronomical, schedule, Uromarisi-outcome, condition, score, electional, or
  forecasting composition. Human-language review is not a runtime or
  admission dependency. The profile, current manifest, and Stage 2K decision
  hashes are respectively
  `596c003c62ebbda913ca28aef318d77cb7b1cf42d92d3b1b7a20a44a01dd6526`,
  `584d2b28bd2c7537f8ebb029633ed7bce682ed02ee38bf32402901940887c955`, and
  `10bcfbd70dda28fd399e5c95b8bfa237b8e48f3b2cb20901fc21e0261a73cf70`.
- **Pancha Pakshi Schedule-Sookshma Composition Stage 2N**: Added the explicit
  modern `explicit_schedule_samam_subject_bird_sookshma_v1` composition,
  immutable policy and result vessels, the pure
  `pancha_pakshi_schedule_sookshma_temporal_selection(...)` engine function,
  matching `Moira` method, and strict
  `POST /v1/pancha-pakshi/sookshma/schedule-select`. Every call names both the
  1879 schedule profile and 2024 selector profile, source Paksha, half,
  weekday, samam `1..5`, subject bird, one of the two Stage 2K selector
  policies, and an exact elapsed `Fraction`. The operation generates the
  named schedule, locates the subject bird's unique cell in the named samam,
  and uses only that cell's activity as the selector parent. This cross-profile
  join is labelled a modern Moira policy rather than attributed to either
  witness. It performs no clock or civil-time routing, astronomy, Uromarisi
  outcome binding, interpretation, condition, score, electional judgment, or
  forecast. The four source profiles, capabilities, and manifest remain
  unchanged; A5 acquisition is optional future corroboration rather than a
  blocker. The Stage 2N decision SHA-256 is
  `084190606dc358abce7cc1879aa898a0071bce421b1eda8845b113520a7c36a9`.
- **Pancha Pakshi Civil-Time Sookshma Routing Stage 2O**: Added the immutable
  `PanchaPakshiCivilTimeSookshmaSelection` and routing-policy vessels,
  `pancha_pakshi_civil_time_sookshma_selection_at(...)`, matching `Moira`
  facade method, and strict
  `POST /v1/pancha-pakshi/sookshma/civil-time-select`. Every call names both
  source profiles, an aware instant and location, source Paksha, subject bird,
  one of the existing fixed-clock or solar-proportional materialization policy
  IDs, and one of the two Stage 2K selector policy IDs. The current
  materialized cell supplies the samam; the stored binary64 requested/start/end
  TT values are lifted exactly to rational numbers and normalized over that
  samam to six nazhigai before the unchanged Stage 2N composition runs. There
  is no timing default or fallback: a fixed-clock long-half tail remains an
  explicit null-composition tail even though the proportional policy could
  cover the same instant. Astronomical paksha inference, Uromarisi outcomes,
  condition, score, electional judgment, and forecasting remain unperformed.
  All four profiles and the manifest are unchanged. The Stage 2O decision
  SHA-256 is
  `2ea686e774ba4468c0515f621771b8a142c79f04d89b69839f482e05c37b40df`.
- **Pancha Pakshi Constitutional Phase 8 Aggregate Intelligence / Eight-Phase
  Closure**: Added a private immutable structural aggregate over the `24`
  Phase 7 profiles. It preserves activity coverage `5/5/5/4/5`, all `24`
  profiles as not evaluable, relation subsets of `17` detected, `7` not
  recorded, `10` unresolved, `7` named-surface, `0` admitted, and `0` scored,
  plus blocked verse `250`. Counts are never ranks, weights, judgments, scores,
  or forecasts. The agreed eight-phase private sequence is closed with no
  automatic Phase 9 or public admission. No runtime profile, manifest, export,
  facade, REST, or native surface was added. The Phase 8 decision SHA-256 is
  `b193b3ba62d1c5eb57d526777310fa16f29c81fa999e69b813670c680ba2fd13`.
- **Pancha Pakshi Constitutional Phase 12 Public API Curation**: Added the
  immutable, kernel-free `PanchaPakshiUromarisiConstitutionStatus` and
  `pancha_pakshi_uromarisi_constitution_status()` package/facade surface. It
  exposes governance status only: SCP Phases 1-12 are complete, Uromarisi data
  remains private `research_only`, relation semantics and graph metrics remain
  unadmitted, and medical use remains forbidden. No historical record,
  network, manifest profile, REST route, score, or prognosis was admitted. The
  Phase 12 decision SHA-256 is
  `581c137bbbd0fdfe11f61dbb43bfb6cc6e1dafd420f52dd80c2413a4a59ada03`.
- **Pancha Pakshi Constitutional Phase 11 Architecture Freeze**: Added the
  formal Uromarisi backend standard and validation codex after executable
  hardening. It freezes terminology, identity, ordering, failure doctrine,
  private/public boundaries, evidence classes, and nonclaims. The Phase 11
  decision SHA-256 is
  `697eecaf22cf4e8d42ca9b7044633e6407ca8d5577dd4407180029cfc00055c0`.
- **Pancha Pakshi Constitutional Phase 10 Full-Subsystem Hardening**: Added a
  private deterministic receipt across source atoms, classification, policy,
  relations, conditions, aggregate, and network. The exact structural
  fingerprint is
  `2133ad1c72ea5209facbb83ff8f40cfd09c1efea5340df7943fe08ff599cface`;
  adversarial identity, binding, order, conflict, and edge invention fail
  closed. The Phase 10 decision SHA-256 is
  `9ef977585ad1dc9dc517316eb864a8de26f462fb852977bfef936d8756ef64a0`.
- **Pancha Pakshi Constitutional Phase 9 Network Intelligence**: Added a
  private deterministic projection of 24 local-condition nodes and 17 detected
  clause candidates. Because source endpoints and direction remain
  unestablished, admitted and scored edges are empty and topology metrics are
  explicitly not evaluable. The Phase 9 decision SHA-256 is
  `49935df6e96595b5cd365dbea12acabcf862eb81a120c3d9122d29ad4962872b`.
- **Pancha Pakshi Constitutional Phase 7 Integrated Local Condition**: Added a
  private policy-bound local-condition vessel and a complete `24`-profile
  corpus. Each profile pairs one exact Phase 2 classification with its exact
  Phase 5 relation record and source binding. Because no condition doctrine or
  relation meaning is admitted, all profiles are explicitly
  `not_evaluable_no_admitted_condition_doctrine`; favorability is unassigned,
  score is `None`, and prognosis is not performed. Cross-layer identity,
  source, ordering, policy, admission, and scoring drift fail closed. No
  runtime profile, manifest, export, facade, REST, or native surface was added.
  The Phase 7 decision SHA-256 is
  `401c90b7d7c15663427e034a527f983054800f948019cf12b404a0086b3203be`.
- **Pancha Pakshi Constitutional Phase 6 Relation Hardening/Inspectability**:
  Added derived-only identity, source-binding, presence-count, subset, activity,
  ordinal, and verse views over the private Phase 5 relation corpus. Detected
  (`17`), admitted (`0`), and scored (`0`) relations are now explicitly
  distinct; not-recorded (`7`), unresolved (`10`), and named-surface (`7`)
  subsets remain separate. Malformed record members fail closed, SLEEP ordinal
  `5` and verse `250` return no relation without fallback, and no relation
  meaning, condition, score, runtime profile, export, facade, REST, or native
  surface was added. The Phase 6 decision SHA-256 is
  `b175bcd1e537fb551cd26b18d6e6caa37f7a574b7e0a96b336d6fbb97eff9b12`.
- **Pancha Pakshi Constitutional Phase 5 Relational Formalization**: Added a
  private typed relation layer over all `24` unconflicted Uromarisi
  classifications. It preserves `17` present clauses and `7` explicitly
  not-recorded clauses; `10` EAT/WALK clauses remain unresolved, while `7`
  later clauses retain only their exact bounded surface categories. Relation
  endpoints, direction, meaning, favorability, condition, score, prognosis,
  temporal selection, and runtime behavior are not inferred. Verse `250`
  remains outside the relation corpus as an identity conflict. No profile,
  manifest, public export, facade, REST, or native surface was added. The
  Phase 5 decision SHA-256 is
  `e8e189f75418cc96bc6930e2e93d2cfcebc849cb4080001ee4b4b07b158908d1`.
- **Pancha Pakshi Constitutional Phase 4 Doctrine/Policy Closure**: Added one
  private typed policy,
  `moira_explicit_uromarisi_activity_ordinal_lookup_research_v1`, and one
  policy-required classification operation. Callers must explicitly supply the
  private corpus, policy vessel, typed activity, and ordinal `1..5`; there is no
  default or fallback. The policy is explicitly modern Moira research policy
  over source-owned activity/ordinal identities, performs no temporal
  selection, and delegates unchanged to the Phase 3 lookup. Thus SLEEP ordinal
  5 remains absent. Both Bogamuni Stage 2K selector IDs remain separately named
  but unbound cross-witness candidates: neither is source-attested or admitted
  for Uromarisi and no automatic composition exists. No condition, score,
  prognosis, advice, relation binding, runtime profile, export, facade, or REST
  surface was added. The Phase 4 decision SHA-256 is
  `4a444c91bab9a4949664e6bca4e64ad0ee341b439019db831429e4548bd2c4f9`.
- **Pancha Pakshi Constitutional Phase 3 Inspectability Closure**: Added
  derived-only convenience properties and lookups to the private Uromarisi
  classification vessels. Cell views expose stored identity, source binding,
  deterministic marker names, mortality-language presence, and stated,
  conditional, or unreconciled time-shape flags. Conflict views expose all
  three text-layer assignments without precedence. Corpus views expose exact
  verses, counts, source bindings, mortality/time subsets, activity lookup,
  classification lookup, and conflict lookup; absence returns `None` without
  fallback, so SLEEP ordinal 5 and verse `250` remain unclassified while the
  verse `250` conflict remains separately visible. Hardening now rejects mutable
  containers, wrong verse/ordinal matrices, activity/time incompatibility,
  split per-activity source bindings, and a conflict detached from the SLEEP
  source decision. Phase 3 closes privately with no new semantics, doctrine,
  selector, condition, score, prognosis, profile, export, facade, or REST
  surface. The Phase 3 decision SHA-256 is
  `2fd93585f8d2d439882ee77cdeb28e5509e916cd752357d60caaa003cc9fb2ca`.
- **Pancha Pakshi Constitutional Phase 2 Classification Closure**: Added the
  private, data-free `moira._pancha_pakshi_classification` vocabulary and a
  hash-bound closure corpus that classifies all `24` unconflicted Uromarisi
  illness-context cells across EAT/WALK/RULE/SLEEP/DIE as exact projections of
  the Stage 2Q–2U semantic atoms. The model preserves typed source-statement
  dispositions, time-expression shapes, semantic-reference presence, source
  decision identity, and per-cell uncertainty. Verse `250` remains a separate
  unclassifiable text-layer conflict with no classification payload. Invariants
  reject activity/disposition mismatch, mortality-marker inconsistency, missing
  uncertainty, incomplete or unordered coverage, duplicate identity, and
  conflict normalization. Phase 2 closes only at the private research boundary;
  Phase 3 may add derived inspectability and vessel hardening but no doctrine,
  prognosis, score, selector binding, profile, export, facade method, or REST
  route. The closure SHA-256 is
  `a5cd64696d4c040554f2c235056dfd28477fd0796fc82306f44ae43473d434e2`.
- **Pancha Pakshi Uromarisi DIE Semantics Stage 2U Research Extension**:
  Reviewed the five unconflicted DIE-period illness verses `251–255` on
  rendered PDF pages `124–126`, while carrying verse `250` only as the blocked
  Stage 2T precursor. The first cell preserves a conditional two-month upper
  bound and a separate six-month source branch; the second preserves both an
  instantaneous marker and a one-year marker without harmonizing them; the
  remaining cells state no numeric duration. Mortality, body-destruction,
  nonresolution, space/void, fate, deity, relation, and source-branch language
  remains historical and non-runtime—not prediction, diagnosis, prognosis,
  cause, symptom, score, advice, or deterministic fate. Verse `256` begins a
  separate illness-duration section and is excluded. No selector, manifest,
  engine, facade, or REST surface changed, and no human Tamil reviewer is
  required. The Stage 2U decision SHA-256 is
  `4954c13c33aa755bc0e8c6f47b7825d6ddb8346a2b6df39edf804872e81cbf70`.
- **Pancha Pakshi Uromarisi SLEEP Semantics Stage 2T Research Extension**:
  Reviewed SLEEP-period illness verses `246–250` on rendered PDF pages
  `122–124`. Verses `246–249` yield four unconflicted semantic records with
  upper-bound `8` days, upper-bound `15` days, exact `20` days, and a
  conditional three-month mortality-or-resolution branch. Verse `250` is
  blocked: its heading and verse assign DIE ordinal 5 while its commentary
  assigns SLEEP ordinal 5. Stage 2T therefore refines the earlier Stage 2P
  locator claim without mutating that hash-bound fixture. Mortality,
  recurrence, distress, harm, wind-dosha, treatment, ritual, and relation
  language remains historical and non-runtime—not prediction, diagnosis,
  advice, symptom, score, or medical truth. No selector, manifest, engine,
  facade, or REST surface changed, and no human Tamil reviewer is required.
  The Stage 2T decision SHA-256 is
  `09f7651325cdac058d9816b85b031ef528f514ae91fb8cd9636452b8d7fb302a`.
- **Pancha Pakshi Uromarisi RULE Semantics Stage 2S Research Extension**:
  Extended the machine-assisted semantic-atom method to RULE-period illness
  verses `241–245` on rendered PDF pages `120–122`. All five cells state
  resolution, with time expressions of `3` days, `5` days, within `8` days,
  `10` days, and `12` days; the upper bound remains distinct from exact days.
  Source deity titles, prescribed actions, fire-clause roles, Saturn-dosha
  references, historical effect language, and one surface no-enmity statement
  remain cell-local and uncertainty-bearing. None is accepted as a diagnosis,
  medical cause, symptom, score, or runtime relation. No selector binding,
  runtime data, or public surface was added, and no human Tamil reviewer is
  required. The Stage 2S decision SHA-256 is
  `85142480188a00ddec3de6f192a36025f282ca0eefa4643a6f1d74da4cec811d`.
- **Pancha Pakshi Uromarisi WALK Semantics Stage 2R Research Extension**:
  Extended the Stage 2Q semantic-atom method to WALK-period illness verses
  `235–239` on rendered PDF pages `118–120`. The source-stated time expressions
  remain distinct: `10` days, `15` days, within `20` days, `25` days, and
  within one month. The cells separately preserve resolution, abatement, and a
  timed progression without explicit resolution; the month is not converted
  to days. Deity titles, prescribed actions, stated mediations, water-clause
  roles, a physician reference, and a Navagraha-dosha reference remain
  cell-local and
  uncertainty-bearing. No medical truth, advice, generic label, score,
  selector binding, runtime data, or public surface was added. No human Tamil
  reviewer is required. The Stage 2R decision SHA-256 is
  `361a0a334a73623cb0b2c1b0e73489db2c20d3c259e04540a303510113f0e0d6`.
- **Pancha Pakshi Uromarisi EAT Semantics Stage 2Q Research Pilot**:
  Transcribed bounded semantic atoms for the five EAT-period illness cells in
  verses `230–234` of the exact Stage 2P witness. Rendered PDF pages `116–118`
  control the reading; Archive.org OCR lines are navigation aids only. The
  source-stated resolution durations are preserved as `4 or 5`, `7`, `9`,
  `13`, and `15` days, while distinct devotional-response categories,
  medicine and `prithivi` term references, and unresolved relation clauses
  remain separate with per-cell uncertainty. These records describe one
  historical witness and do not establish medical truth. No generic good/bad
  label, numeric score, diagnosis, advice, selector binding, runtime data, or
  public surface was added. No human Tamil reviewer is required. The Stage 2Q
  decision SHA-256 is
  `7b4311912ece7f49b30773604c91537ca5fa2a9e02b75baeebfb5bdc2575bcd9`.
- **Pancha Pakshi Uromarisi Illness Grid Stage 2P Research Gate**: Verified
  the exact Archive.org 1934 Uromarisi-attributed PDF at SHA-256
  `e2ab7a64d4d4e540c30bc464c12923e6f14e93fbbe15d73e459e9c62a5815da0`
  and rendered PDF pages `115–126`. Added a research-only decision indexing
  the complete illness-context structure as five parent activities by five
  explicit vinadi ordinals. The 25 cells bind verses `230–239` and `241–255`
  to repeatable PDF/printed-page locators; transition verse `240` and the
  separate illness-duration section beginning at verse `256` remain outside
  the grid. No source outcome statement is copied, translated, normalized,
  scored, or exposed. Neither Stage 2K selector is attributed to Uromarisi,
  and Stage 2O does not route into the research grid. The four profiles,
  manifest, engine, facade, and REST surface are unchanged. The Stage 2P
  decision SHA-256 is
  `449efb11b81741e1ac591d6a93033023f67892ac835cbcb178103606eb729dd2`.
- **Pancha Pakshi Ramadevar Candidate Disambiguation Stage 2M**: Resolved the
  catalogued candidate to the exact Commissionerate of Indian Medicine and
  Homoeopathy record: serial `859`, manuscript `A5`, titled `Ramadevar
  Panchapakshi`. The 63-page catalog supplies no leaves, transcription,
  physical description, incipit, colophon, date, computational rules, or
  copying history, so the candidate remains title-only and cannot clear the
  independent-witness gate. Separately accessible `Ramadevar Patchini` and
  `Patchani 108` records were disambiguated as yoga, philosophy, medicine,
  alchemy, or ritual works rather than the five-bird temporal product. No
  runtime data, manifest, admission status, capability, facade, or REST
  surface changed, and no human-language reviewer is required. The Stage 2M
  decision SHA-256 is
  `921e604bcd81298aa6eb903acc967e68cfcf6e743c7d1379788ff9996212c6db`.
- **Pancha Pakshi Independent-Witness Collation Stage 2L**: Added a hash-bound
  research-only collation of the Sarasvati Mahal Library 2014 sixth edition
  and the two supplied modern guides. The institutional compilation exactly
  agrees with the admitted 1879 profile on all seven Purva-day first-EAT seeds
  and the waxing-day duration vector, while preserving three materially
  different regime-specific vectors and an explicit Agastya/Bogar versus
  Uromarisi ordering conflict. The Narasimhan guide is retained only as a
  secondary comparator because it has no bibliography or primary-text
  lineage; the Canva/AI-marked guide is rejected for unrelated tarot content.
  No inspected comparable witness establishes textual-lineage independence,
  so all four profiles remain `source_scoped_public`; no runtime data,
  manifest, capability, facade, or REST change was made. No human-language
  reviewer is required. The Stage 2L decision SHA-256 is
  `5534ddde1c0b87fa5fc3332112d02fd1c48c38e0a79f45f4a75a3e3c728a4c34`.
- **Pancha Pakshi Human-Review Dependency Removed From Runtime Truth**:
  Replaced the live 1879 profile's legacy
  `pending_competent_tamil_review` derivation token with
  `machine_reconciled_source_assignment_with_declared_uncertainty`. Frozen
  historical research and admission receipts retain their original labels,
  but no human Tamil reviewer is a current runtime, admission, or maintenance
  requirement. The resulting live 1879 profile SHA-256 is
  `d80d205716eb9f24a2a23949c6df241a1aba251749efa94d3b20fa36be0258f4`.
- **Pancha Pakshi Research And Admission Evidence**: Preserved the original
  blind reading, representative-grid reading, page-image adjudication, and
  machine reconciliation as frozen historical records. The adjudication
  established the full `30/5/6` day/night scope and table axes, confirmed the
  Amara-night schedule and all twenty directed nonself relationship cells, and
  corrected the former Pūrva-night generator. A new additive admission fixture
  links the former and schema-v2 profile hashes and binds the unchanged
  computational surface of 10 identity symbols, 28 schedules, 700 cells, and 20
  directed relationships. Independent-witness collation remains a barrier to
  corroborated claims; machine-assisted source reading carries explicit
  uncertainty but no human-review dependency for these source-scoped products.
  The standing non-bundling architecture remains in
  force; archival scans, PDFs, OCR, page images, copied layouts, source prose,
  and third-party translations are not distributed, and no rights-clearance
  phase was introduced.

### Fixed
- **Bounded Meridian-Event Absence**: `find_phenomena()` now omits a
  `Transit` or `AntiTransit` key when no corresponding meridian crossing exists
  inside its documented 24-hour window, while preserving `get_transit()`'s
  explicit no-bracket failure. This is required for lunar windows because the
  interval between successive lunar meridian crossings can exceed 24 hours.
- **Release Validation Contracts**: Updated the physics-layer node reference
  test to use the reader-owned ephemeris clock, removed invalid Python 3.14
  bans on supported annotation syntax, disabled benchmark-like Hypothesis
  deadlines on kernel-backed correctness properties, restored the global
  kernel reader after the sovereign-manifest routing test, and refreshed the
  deterministic DE441 Dorotheus regression value after the admitted clock
  correction.
- **Nakshatra Boundary Ownership**: Centralized equal-27-sector classification
  so exact internal `k × 40/3`-degree boundaries belong to the following
  nakshatra across the public sidereal and Vimshottari consumers. A bounded
  maximum-one-ULP recovery corrects only binary representations of those exact
  mathematical boundaries; it is not an orb or tolerance band. TT-explicit
  internal sidereal helpers also let reader-backed compositions reuse one
  already-derived TT epoch instead of converting it a second time.
- **Panchanga Phase-Boundary Coherence**: Tithi and Karana now derive their
  shared phase coordinate by directly subtracting the tropical Moon and Sun
  longitudes. Their common ayanamsa would cancel mathematically, so avoiding
  two separately rounded sidereal conversions keeps exact conjunction,
  opposition, tithi, and half-tithi boundary ownership stable while preserving
  the published sidereal longitudes elsewhere in the Panchanga result.

### Changed
- **Shared Local Solar Day Boundary**: Extracted the existing topocentric
  sunrise-to-sunrise window selection, UTC/UT1 civil-noon anchoring, geographic
  validation, polar failure, and local-mean-solar weekday policy into the
  private `moira._local_solar_day` boundary. Planetary Hours now consumes that
  shared result while retaining its existing public vessels, method
  signatures, FastAPI schemas, Chaldean sequence, temporal-hour arithmetic,
  numerical output, and error semantics.

### Validation
- The Stage 2A astronomical boundary is checked against the offline JPL
  Horizons `sun-new-york-equinox` observer-table fixture. With the discovered,
  content-identified `DE-0441LE-0441` kernel, sunrise and sunset differed by
  `0.082 s` and `0.123 s`, respectively, within the fixture's `2 s` authority
  gate. This validates the local-solar boundary only, not the historical
  Pancha Pakshi doctrine.
- Stage 2B validation separately checks exact rational-to-SI-second
  materialization, TT-to-UT1 endpoint projection, half-open ownership,
  no-clipping behavior, and the signed fixed-end topology. The `0.0001 s`
  coalescence is numerical policy rather than historical or astronomical
  accuracy, and no external current-cell oracle is claimed because the Stage
  2B materialization deliberately selects no current cell.
- Stage 2C validation checks solar-half-first precedence, all half-open cell
  midpoints and shared endpoints, the inclusive anchor and excluded fixed end,
  explicit long-half-tail behavior, short-half post-boundary ineligibility,
  zero-tolerance membership, immutable status/cell consistency, capability
  gates, facade/REST policy strictness, and the frozen Stage 2B manifest chain.
  This is structural and physical-invariant evidence over already admitted
  intervals; it is not external current-cell parity or a new astronomical or
  historical accuracy claim.
- Stage 2D validation checks exact reduced endpoint fractions, independent
  common-anchor mapping on reader-bound TT, positive contiguous half-open cells
  for long and short day and night halves, exact TT/UT1 outer closure,
  capability gating, immutable vessels that reject fraction/endpoint drift or
  contradictory routing provenance, strict facade/REST policy admission, and
  provenance that distinguishes missing source attestation from performed
  modern composition. The existing Horizons fixture remains authority evidence
  only for the inherited solar boundaries; no external Pancha Pakshi
  proportional-timing oracle or new historical-accuracy claim is asserted.
- Stage 2E validation checks exact zero-tolerance membership at the anchor, all
  24 proportional cell boundaries, preceding representable instants, cell
  midpoints, and the excluded old-half endpoint under solar-half-first
  precedence. It also checks selected-only/non-null result semantics, immutable
  policy and provenance binding, strict facade/REST admission, and fail-closed
  rejection of zero, multiple, or foreign-cell matches. DE441 exercises the
  reader-bound TT/UT1 boundary path; it is not an external Pancha Pakshi oracle.
- Stage 2F validation binds the direct source readings at IA leaves `n16` and
  `n26`, exact `0`/`180`-degree half-open ownership, single-conversion
  UT1-to-reader-bound-TT semantics, shared-TT Sun/Moon evaluation, immutable
  policy/result/provenance consistency, capability gating, and strict
  facade/REST fields. DE441 exercises the astronomical substrate, while
  synthetic boundary cases and Panchanga coherence checks prove the declared
  partition; neither is an external Pancha Pakshi oracle or independent-witness
  corroboration.
- Stage 2G validation binds the Bogamuni source-table locators at IA leaves
  `n52` and `n64`, the phase-label locator at `n167`, all 54 exact
  Paksha/nakshatra cells, declared verse precedence, the preserved malformed
  commentary conflict, strict capability/profile separation, and immutable
  source-versus-modern-composition provenance. Mathematical tests cover every
  exact equal-sector boundary and its adjacent representable values. The
  admission decision binds both the profile and the current manifest digest,
  and Ashtottari, Yogini, Vimshottari, and Muhurta share the same canonical
  nakshatra boundary classifier. A DE441 execution smoke exercises the
  apparent geocentric reader-bound TT path.
  Source-table validation, boundary invariants, and DE441 execution are
  separate evidence classes; none is claimed as an external natal-identity
  oracle.
- Stage 2H validation binds the governing Bogamuni leaves `n52` and `n60`, the
  same-witness repetitions at `n157` and `n158`, all fourteen exact
  Paksha-by-weekday cells, three canonical locators per result, profile/
  manifest/decision hashes, immutable provenance, capability isolation, and
  strict facade/REST/OpenAPI shapes. Adversarial checks reject day/night or
  temporal fields, incomplete/duplicated/forged cells, foreign locators,
  schedule-`RULE` conversion, `first_eat_bird` or Adhikara/Bharana relabelling,
  and scoring or forecast claims. This is source-table and structural evidence,
  not a condition, electional, or forecasting oracle.
- Stage 2I validation binds all 28 first-samam EAT seeds to the four governing
  1879 leaves and complete canonical generator locator tuples. Every lookup is
  checked against the existing nominal schedule's `first_eat_bird` and first
  EAT cell; adversarial tests cover immutable vessel/provenance truth,
  capability and profile isolation, no materializer call, strict facade/REST/
  OpenAPI shapes, and exact reconstruction of the frozen Stage 2F and Stage 2H
  manifests. Uromarisi 1934 is recorded as separate-publication corroboration,
  not independent-textual-lineage proof, runtime data, or a universal canon.

## [5.0.0] - 2026-07-19

Detailed release and migration guidance is available in
`wiki/03_release/RELEASE_NOTES_5.0.0.md` and
`wiki/03_release/COMPATIBILITY_NOTES_5.0.0.md`.

### Breaking Changes
- **Relationship Results Are Immutable**: Synastry truth, classification,
  relation, condition, network, overlay, composite, and Davison vessels are
  now frozen, and their nested maps and cusp sequences are defensive immutable
  copies. Callers that mutated a returned vessel in place must construct a new
  value instead.
- **Readiness Uses HTTP Status Semantics**: `GET /ready` now returns HTTP 503
  whenever its unchanged `ReadyResponse` body reports that the worker is not
  ready. Liveness remains HTTP 200 at `GET /health`; readiness clients must no
  longer assume every readiness response has status 200.
- **Invalid Inputs Fail Explicitly**: Phenomena, planetary observer,
  planetary-hour, house, primary-direction, and related policy boundaries now
  reject unsupported, ambiguous, non-finite, or internally contradictory
  inputs that older releases could coerce or tolerate. Callers relying on those
  implicit fallbacks must validate inputs or handle the documented engine/REST
  errors.
- **Sect-Specific Chaldean Bounds Identity**: Replaced the ambiguous public
  `chaldean` doctrine and `CHALDEAN_BOUNDS` table with explicit
  `chaldean_day`/`CHALDEAN_DAY_BOUNDS` and
  `chaldean_night`/`CHALDEAN_NIGHT_BOUNDS` identities. Bounds callers must
  choose the governing sect rather than inheriting an undeclared table.
- **Ramesey Remedy Contract 1.1.0**: Replaced the public profile's
  instruction-only remedy assessment with non-erasing tri-state fulfillment
  and clause evidence. Callers bound to the `1.0.0` remedy response must admit
  the new typed fields and `profile_version="1.1.0"`.

### Added
- **Source-Scoped Topocentric Signed Primary Motion**: Added the explicit
  `topocentric_zodiacal_aspect_signed_primary_motion` preset for Makransky's
  assigned-zero, projected-perfection Topocentric zodiacal-aspect product. It
  classifies one ordered shortest circular arc: positive is direct, negative
  is converse, numerical zero is no event, and the directionally ambiguous
  `180`-degree boundary fails closed. This is a narrow signed-motion doctrine,
  not the deferred global neo-converse doctrine and not a replacement for
  traditional role-exchanged converse. REST admission is engine-search-only;
  submitted arcs are rejected because they do not preserve the raw signed-arc
  evidence needed to derive their label. Signed searches require explicit,
  non-empty significator and promissor filters so an unbounded candidate set
  cannot encounter an undeclared antipodal ambiguity. Existing facade
  signatures and all eight `/v1/primary-directions/*` paths remain unchanged.
- **Primary-Directions Evaluation Facade**: Added canonical `Moira` delegations
  for policy-preset construction, single-arc relation evaluation,
  per-significator condition, chart-wide aggregate profiles, and directed
  promissor-to-significator networks. Existing `speculum(...)` and
  `primary_directions(...)` positional calls remain intact and gain only
  keyword-only obliquity, body, solar-rate, and policy controls.
- **Advanced Primary-Directions REST Inputs**: Added typed, search-only request
  vessels for Ptolemaic antiscia and parallels, direct/converse Placidian rapt
  parallels, sovereign-catalog fixed stars, and Morinus aspect path contexts.
  The existing `arcs`, `profile`, and `network` compact/reduction routes expose
  them without adding or replacing paths. Preset compatibility, strict identity
  and scalar validation, duplicate rejection, per-list and combined bounds, and
  exact resolved-policy provenance keep transport behavior aligned with the
  existing engine vessels.
- **Provenance-Bearing Harmonic Orb Policy**: Added immutable
  `HarmonicOrbPolicy` and resolved `HarmonicOrbTruth` vessels with the admitted
  Addey inverse-harmonic relation `O_H = O_1 / H`. The configurable H1
  reference remains the limit on the projected harmonic chart, while the
  locally equivalent source-circle allowance is reported separately as `O_1/H`,
  preventing accidental double division. Non-integer use is explicitly marked
  as Moira's continuous extension of the cited rule. Conjunction-bearing REST
  provenance now exposes scaling mode, authority, source locator, formula,
  projected/source limits, request adapter mode, and extension truth.
- **VA-Informed Sampled Harmonic Transit Forecasts**: Added the independent
  `moira.harmonic_transits` module with immutable caller-supplied sample,
  origin-qualified member, complete-triple, observed-window, policy, and
  forecast vessels. It admits one-transit/two-natal and
  two-transits/one-natal configurations at requested integer harmonics using
  one minimum circular covering arc for all three members. Added
  `Moira.harmonic_transit_forecast(...)` and
  `POST /v1/harmonics/transit-forecast` with bounded bodies, samples,
  harmonics, and candidate evaluations. Window boundaries and peaks are
  supplied-sample witnesses; provenance explicitly disclaims interpolation,
  exact ingress/egress, and Sirius parity. The route rejects coercive
  longitude scalars, non-finite timestamp spans, and requests whose worst-case
  materialized pattern count exceeds the declared 25,000-evaluation budget.
- **First-Class Declination Aspects**: Added the governing
  `moira.declination_aspects` module with explicit Parallel/Contra-Parallel
  kinds, admission policy, hemisphere/equator doctrine, immutable analysis
  vessels, and an instantaneous signed-error motion witness. Added
  `Moira.declination_aspect_motion_witness(...)` and
  `POST /v1/aspects/declination-motion-witness` without changing the existing
  declination-analysis route.
- **Opt-In Server Prewarm**: Added `MOIRA_SERVER_PREWARM=1` for one bounded,
  per-worker J2000 all-planet warmup before computational traffic is admitted.
  The warmup excludes lunar nodes, supplemental small-body kernels, and the
  HTTP chart-result cache; it is disabled by default because every worker pays
  its own native memory cost.
- **Runtime-Dispatched AVX2 Interpolation**: Added a separately compiled AVX2
  implementation for three-component Type 2 Chebyshev position and derivative
  evaluation. Capable x86 hosts select it at runtime, while unsupported CPUs
  and builds retain the portable scalar implementation rather than acquiring a
  wheel-wide AVX2 requirement.
- **First-Class Instantaneous Solar Besselian Elements**: Added the frozen
  `SolarBesselianElements` engine vessel and
  `EclipseCalculator.solar_besselian_elements(jd_ut1)`. The method evaluates
  exactly the supplied instant rather than hiding an eclipse search or
  polynomial fit. It projects the DE441 Earth-reception light-time Sun/Moon
  center-of-mass shadow line, without stellar aberration, into the true equator
  and equinox of date: `x` is east-positive, `y` north-positive, `x`, `y`,
  `l1`, and `l2` use Earth equatorial radii, `d` and `mu` use degrees, and the
  cone tangents are dimensionless and come from the exact common-tangent cone
  geometry rather than a small-angle radius ratio. `mu` is the TT/TDT ephemeris
  hour angle, not physical UT1 GAST. Moira's physical mean-limb radii remain governing, while
  `l2` uses the NASA fundamental-plane sign convention (negative umbral,
  positive antumbral); global hybrid classification still belongs to the
  separate Earth-surface geometry. The method fails closed unless its reader
  is content-identified as DE441/LE441.
- **First-Class Solar Partial-Visibility Footprints**: Added immutable solar
  footprint points, penumbral contacts, named limit-track components and
  time-monotone segments, topology, and aggregate visibility-footprint
  vessels, exposed through
  `Moira.solar_eclipse_footprint(...)` and
  `POST /v1/eclipses/solar/footprint`. The governing product sweeps the exact
  common-tangent, physical mean-limb penumbral cone from content-identified
  DE441/LE441 Earth-reception states across zero-elevation WGS 84. It reports
  P1/P4 and optional P2/P3 contacts, north/south penumbral-envelope components,
  geometric sunrise/sunset components, and explicit
  `one_limit_connected` or `two_limit_two_loop` topology in UT1. The default
  sampling count is `181`, bounded to `9..721`; it changes interior density,
  not solved boundary-graph structure. Each admitted penumbral kind is the
  single `component_id=0`; folds are emitted as contiguous, strictly
  time-ordered `segment_id` values sharing refined endpoints, and two-limit
  north/south components require disjoint horizon incidences. Two-limit
  products are restricted to central global eclipses, and their geometric
  horizon tracks remain wholly within P1-P2 or P3-P4 rather than crossing the
  internal P2-P3 interval.
- **First-Class Polar-Safe Occultation Path Topology**: Added immutable center
  points, intrinsic left/right boundary tracks, greatest-limit points, exact
  geographic-pole ingress/egress contacts, and a two-sided-band topology
  vessel for planetary and fixed-star lunar occultations. Four additive
  `Moira` methods and `/v1/occultations/*-path-topology*` routes preserve the
  compatibility geometry under `summary` while exposing the complete shared
  UT1 track lattice. The nominal product admits only a spherical mean lunar
  limb; profile-conditioned graze products remain separate. Planetary target
  disks use JPL equatorial solid-body radii, fixed stars remain point sources,
  the Sun remains on the eclipse surfaces, and Saturn's rings are excluded.
  Topocentric observers are WGS 84 geodetic,
  while half-widths and total width explicitly use spherical great-circle
  distance with radius `6378.137 km`. The observer-height domain has a
  source-derived computational floor at the negative WGS 84 semi-minor axis;
  this protects the parallax envelope and is not an observational-validity
  claim. No arbitrary positive-height ceiling is imposed: if an observer
  radius reaches a body's geocentric distance, the conservative parallax bound
  becomes `180 degrees` rather than incorrectly clamping at `90 degrees`.
- **First-Class Topographic Lunar Contact Chronology**: Added the direct-import
  `moira.lunar_occultation_contacts` engine module with immutable contact,
  visibility, named ICRS astrometric-target, search-policy, profile, and
  sequence vessels for lunar-stellar disappearance, reappearance, and
  tangency events. Sovereign-registry directions are proper-motion propagated
  to an event-owned TT epoch; positive catalog parallax is applied from the
  complete reception-epoch observer SSB position, and gravitational
  deflectors are observer-relative. Event-specific, finite-resolution limb
  profiles are prepared before solving, so contact
  searches perform no profile I/O. Content-identified DE441/LE441 supplies the
  physical Moon-to-observer light cone, NAIF DE440_ME421 resources supply lunar
  orientation, and official USGS LOLA relief supplies the limb topography.
  Finite-distance tangent-circle geometry and perspective-equivalent radii
  replace the former orthographic surface shortcut. Physical contact admission
  uses a contact-private Klioner equation-70 stellar-deflection path with
  DE441 deflector states, closest-passage backtracking, and declared SOFA
  `Ldn` limiters while retaining the Moon as the retarded
  geometric blocker; it is airless and excludes observer-motion aberration and
  atmospheric refraction. The modeled chronology remains distinct from
  nominal mean-limb path limits and from observed IOTA contact records.

### Fixed
- **Primary-Directions Evidence Semantics**: Corrected the Sepharial Saturn
  fixture to preserve its published south declination as a parallel-equivalent
  point instead of manufacturing a positive declination and labeling it an
  externally attested contra-parallel. Added source-scoped Campanus,
  Topocentric, fixed-star, reflected-point, parallel, rapt-parallel, and
  Morinus worked-example corpora with explicit evidence classes, printed-input
  tolerances, rights notes, and non-evaluable boundaries. The Topocentric
  corpus now exposes the source's signed converse label through its separate
  signed-primary-motion preset while preserving the established
  role-exchanged Topocentric preset unchanged.
- **Primary-Directions Geometry, Identity, And Boundary Integrity**: Made
  Placidian mundane position continuous through all four quadrants, restored
  signed Ptolemaic OA/OD behavior, and expressed Regiomontanus, Campanus,
  Topocentric, and Morinus pole/projection work through explicit spherical
  geometry. No-real circumpolar, limiting-tangent, and inverse-trigonometric
  domains now fail closed instead of being broadly clamped or repaired after
  the fact. Primary-direction vessels now reject coercive, non-finite, and
  contradictory state; preserve defensive immutable collections; and enforce
  aggregate and directed-network conservation. Generated arcs carry their
  actual conjunction, opposition, aspect, parallel, rapt, or reflected
  `relational_kind`, distinct from perfection-kind compatibility fields.
  Fixed-star aliases retain caller identity, zodiacal suppression is applied
  before star-speculum construction, Ptolemy is truthfully classified as both
  mundane and zodiacal capable, and target recognition no longer admits
  arbitrary names merely because they end in `Node` or contain `Lilith`.
  Placidian-classic endpoint geometry now receives the actual horizon
  coordinate `OA(ASC) = (ARMC + 90 degrees) mod 360`, rather than the right
  ascension of the ecliptic Ascendant. Method capability is enforced at policy,
  arc, and geometry boundaries, so `PLACIDUS_MUNDANE` and
  `PLACIDIAN_CLASSIC_SEMI_ARC` reject `in_zodiaco`. House-cusp-sourced
  aspectual promissors materialize their named source cusp before projection,
  and supplied Morinus aspect contexts have normalized, unique, exact source
  identities.
  Solar-key conversion now requires an explicit positive natal solar rate and
  is classified as a static-rate conversion rather than silently falling back
  to Naibod. `PrimaryArc.solar_rate_explicit` distinguishes that usable natal
  rate from the numeric compatibility rate retained on older constructed arcs.
  Fixed-star targets require conjunction admission. Rapt-parallel motion is
  admitted for the configured rapt relation only, and composing a rapt preset
  with fixed stars admits only those named stars rather than widening ordinary
  conjunction targets. Relation vessels enforce space/perfection agreement;
  relation and significator profiles preserve the exact owning arc and order.
  Ordered method, perfection, relation, and target transition networks must be
  realizable as one connected directed Euler path (or a lawfully linearized
  circuit), not merely satisfy aggregate counts.
- **Positive-Real Harmonic Identity**: Direct harmonic chart, conjunction,
  pattern-score, and composite calculations now preserve every positive finite
  real H instead of silently coercing `5.5` to `5`. Inputs are normalized to
  the canonical zero-Aries `[0, 360)` branch before multiplication, making the
  non-integer continuous-multiplier semantics explicit. Integer range/sweep
  and forecast products remain integer by doctrine. Urania Workspace can now
  delegate fractional H directly and no longer manufactures a synthetic
  age-harmonic Julian Day to bypass the former truncation. Harmonic REST
  longitude and orb scalars now reject booleans and numeric strings rather
  than silently coercing scientific inputs.
- **Pattern Role And Structural-Containment Doctrine**: Grand Trine now carries
  explicit cycle-member/cycle-link truth; Minor Grand Trine preserves
  base/support structure; and Cradle and Trapeze preserve their opposition
  axes and support bodies. Grand Cross, Mystic Rectangle, and Septile Triangle
  also preserve their detector-proved edge orbits rather than falling through
  to generic member links. Structural condition state is now invariant-checked
  and describes role completeness, not motion or interpretive strength.
  Cradle, Trapeze, Mystic Rectangle, and Septile Triangle searches no longer
  depend on incidental body-name orientation, and Trapeze's admitted
  three-sextile-chain graph is now stated coherently. Added opt-in
  `dominant_only` policy to
  `find_all_patterns(...)`, `Moira.patterns(...)`, and the shared
  `/v1/patterns/*` request, using strict body-and-aspect subgraph containment so
  a Grand Trine inside an admitted Kite can be hidden without erasing
  unrelated smaller patterns or position-based Stelliums; same-body strict edge
  subgraphs are also suppressed. The default remains unfiltered. Restored the
  documented direct `include` and `orb_factor` behavior, which had been silently
  overwritten by an implicit default policy. The facade now applies orb scaling
  during initial aspect admission as well as pattern admission, and engine/REST
  policy rejects non-finite orb factors. REST policy scalars no longer coerce
  booleans, numbers, or strings into a different computation choice.
- **Bounded Occultation Topology Search**: Treats the requested scan step as a
  maximum cell width, admits at most `0.25 d`, 400 days, and 4096 cells, and
  rejects excess work before candidate-envelope evaluation. Boundary cells
  are refined unconditionally, while a constrained maximum at, or numerically
  indistinguishable from, the global request boundary is not mislabeled as an
  event greatest. Candidate maxima
  are coalesced only when their exact-positive temporal supports genuinely
  overlap; zero-clearance tangency alone does not merge events. Each connected
  component is re-solved on a private at-most-30-minute lattice with a
  128-cell fail-closed budget; every resolved local maximum, both edge cells,
  and the original peak witnesses participate before the strongest/earliest
  greatest is selected and checked against the requested interval.
  Greatest-width tangents now refine from one shared center anchor without
  cache-history dependence, and exact-pole contacts use a fixed internal
  lattice independent of output sampling. The compatibility summary now
  reports fixed-site duration at the greatest location rather than global
  footprint lifetime. Detailed fixed-star labels reject surrounding whitespace
  and Solar System body identities before computation.
- **Topographic Lunar Contact And LOLA Robustness**: Event-profile acquisition
  now covers the complete declared `+/-12 km` relief shell, maps every
  intersecting 15-degree USGS STAC cell with exact pole/dateline topology, and
  fails closed on a missing cell, out-of-shell radius, noncanonical reference
  radius, malformed COPC node, or exceeded slice/tile/point/projection budget.
  One tile is streamed through all event slices and released before the next;
  the native reducer enforces half-open PA bins, a bounded bin count, finite
  perspective results, and overflow-safe scaled arithmetic without changing
  ordinary finite-path rounding. Contact search now distinguishes shallow
  unique tangencies from true plateaus through a two-sided variation witness,
  never probes outside its local/search window, rejects hidden sub-scan
  crossing pairs instead of relabeling them as tangencies, and applies its
  residual, bracket, containment, and chronology contracts again when the
  immutable result sequence is constructed.
- **Eclipse Geometry, Visibility, And Clock Integrity**: Defined native solar
  greatest eclipse by the DE441 Earth-reception lunar-shadow axis rather than
  angular conjunction, brought four modern event classes within one published
  second of NASA Solar Eclipse Search UT labels, and made
  spherical separation stable at coincident and antipodal limits. Hardened
  native and NASA-compatibility contact scans against invalid bounds,
  non-advancing steps, duplicate roots, and non-finite objectives; exhausted
  deterministic path solvers now fail explicitly instead of returning partial
  scientific results. Penumbral lunar eclipses are now first-class eclipse
  events, NASA-compatible lunar gamma is north-positive/south-negative, and
  NASA-compatible event data uses its declared catalog time basis coherently.
  Observer-local solar searches now require actual topocentric disk overlap
  with the Sun above the horizon; their event type, magnitude, radii, time, and
  kind filter all describe that same local maximum. Global central
  classification now uses the actual shadow-ray surface intersection, so
  annular events are no longer promoted to hybrid by a fictitious near-side
  observer, and rare-kind searches continue to the kernel coverage boundary
  instead of stopping after an undocumented 180 lunations. Solar path
  magnitude, width, greatest
  location, and local central-contact duration are bound to the solved site and
  validated against named NASA/GSFC total, hybrid, and annular products from
  1999, 2031, and 2032. Eclipse datetime
  inputs now cross UTC to UT1 once, while event and contact serialization
  convert UT1 back to UTC. Existing facade method signatures, the
  `EclipseEvent` field shape, FastAPI endpoint paths, and request/response
  schemas remain unchanged.
- **Eclipse Contact And Geographic Boundary Robustness**: Replaced positional
  lunar-contact assembly with a private signed-clearance pair solver that
  recovers phases shorter than the coarse scan, preserves truncated ingress or
  egress honestly, and represents a mean-limb limiting tangent in both phase
  fields under an explicit one-millimetre numerical coalescence policy. Native
  and NASA-compatibility contact models use the same physical threshold in
  their respective units. Geographic offsets now move on the Earth sphere,
  cross poles without clamping at `89.5` degrees, and canonicalize longitude
  only at an exact pole; solar greatest-location refinement uses that same
  tangent-plane topology. Stellar-graze searches never evaluate outside legal
  latitude, choose the nearest lawful public root, and derive occultation path
  north/south boundaries directionally from the known interior. Added named
  NASA evidence for the 2000 partial solar maximum and four lunar
  contact-duration products, including a separately bounded limiting
  penumbral case. The facade, public result vessels, FastAPI routes, and
  request/response schemas are unchanged.
- **NASA Lunar-Compatibility Apparent Reduction**: Corrected the
  NASA-facing lunar canon after executable intermediate-coordinate evidence
  showed that the omitted apparent reduction, rather than the DE441 versus
  VSOP87/ELP2000-85 ephemeris difference, dominated the former contact-time
  residual. The new default method,
  `nasa_shadow_axis_apparent_sun_moon`, evaluates both the Sun and Moon on one
  Earth-reception state, applies reception light-time and then annual
  aberration to each, and intentionally omits gravitational deflection,
  topocentric parallax, and atmospheric refraction. The historical geometric
  and retarded method identifiers remain explicit experiments. Named modern
  NASA/GSFC catalog maxima are now bounded at `10 s` with gamma bounded at
  `2e-4` Earth radii; ordinary detailed-figure contacts are bounded at `10 s`,
  and the limiting 2027 penumbral contacts retain a separate `30 s`
  robustness gate. Native lunar contacts retain their distinct `120 s` and
  `240 s` gates. Existing facade signatures, FastAPI paths, and
  request/response schemas are unchanged; NASA-compatible `canon_method`,
  `source_model`, and numerical values intentionally report the repaired
  model.
- **Polar Central-Path Geometry And Width**: Replaced the observer-local proxy
  for central-path geography with the forward DE441 reception-time shadow-axis
  intersection on WGS 84, rotated through true-of-date, physical UT1 GAST, and
  admitted polar motion. Central-line endpoints now solve the axis/ellipsoid
  tangencies, and greatest width is the full cross-track support span of the
  closed umbral or antumbral cone footprint rather than a centered spherical
  chord. Spherical-classification/WGS 84 divergence and incomplete one-limit
  footprints fail explicitly instead of emitting contradictory path data or
  publishing an open cone-arc span as physical width. Existing facade methods,
  `SolarEclipsePath` fields, FastAPI routes, and request/response schemas are
  unchanged.
- **Delta-T Source, Domain, And Time-Scale Truth**: Restored source-priority
  total Delta T through the 2026 handoff while preserving the raw HPIERS
  DE430/LE430 source basis; generic clock policy no longer guesses a downstream
  ephemeris and ambiently retargets that total to DE441. Reader-backed SPK
  computations now perform that separate composition only after deriving a
  coherent DE/LE identity from kernel summary content: DE430/LE430 remains on
  its declared basis, DE441/LE441 receives the source-owned historical tidal
  correction, and unmapped or conflicting historical bases fail closed.
  Modern direct-EOP values and explicit fixed, NASA-canon, and physical
  policies remain unchanged. Kernel filenames are not used as identity.
  Added an explicit
  100-year C0 bridge from the earlier polynomial at `-2100` to the first
  HPIERS row at `-2000`, while retaining `-2000` as the physical-policy floor.
  Hybrid/physical JD conversion now uses an exact private fraction-of-year
  coordinate. NASA-canon catalog paths retain their explicit month-midpoint
  rule, while general no-hint NASA transforms use the continuous coordinate
  and fail closed at non-invertible raw-polynomial boundary intervals.
  Planetary, node, eclipse, phase, sidereal, barycentric, and planetocentric
  callers now leave that year-coordinate choice to the named clock policy,
  removing ancient month-boundary reversals from their UT1-to-TT paths.
  EOP edge corrections taper to zero locally over one Julian year instead of
  biasing remote epochs, and admitted rows are no longer all described as
  measured. Computational guards are explicit at ±100,000 years and
  ±40,000,000 JD. These changes preserve facade method names and `/v1`
  response schemas.
- **Delta-T Epoch Integrity**: Restored the HPIERS-declared half-year cadence
  for 1950–2016 instead of collapsing its rounded HTML DATE labels. Modern
  USNO full-year and Jan–Apr aggregate means now sit at the mean epochs of
  their contributing first-of-month samples, rather than masquerading as
  January 1 point values. Unknown conflicting duplicate epochs fail closed;
  the two published conflicts retain explicit compatibility policy. The
  bridge/aggregate uncertainty scale is now `0.06 s`, covering the verified
  `0.052808 s` maximum daily residual against the bundled EOP snapshot.
- **Provisional Delta-T Boundary Semantics**: Recorded that the final `2026`
  aggregate product is a Jan–Apr partial mean. The slope derived from its
  representative epoch and the preceding aggregate epoch is provisional
  scenario policy, not an observed instantaneous derivative. The post-handoff
  mean preserves that admitted boundary value and slope before applying the declared
  `28 s/cy²` scenario curvature. `DeltaTBreakdown.era` remains a compatibility
  category rather than source-row provenance.
- **Delta-T Attribution And Provenance Honesty**: Quarantined the historical
  C04, GRACE, AAM, and OAM proxy artifacts from the admitted causal
  decomposition. Public `core`, `cryo`, `fluid`, and `residual` fields remain
  compatible and inspectable but are zero. Added source-owned HPIERS
  uncertainty handling, an explicitly uncalibrated future policy scale, a machine-readable
  data manifest, and corrected public doctrine and API documentation. Values
  beyond 2150 are explicitly scenario extrapolations, not validated forecasts.
- **Historical Civil-Time Coherence**: Before the admitted atomic UTC era
  begins on 1972-01-01, timezone-normalized civil Julian Days retain Moira's
  established UT1-proxy interpretation and TT is derived from that same
  coordinate. The non-authoritative pre-1972 `TAI-UTC = 10 s` compatibility
  placeholder can no longer displace ancient chart instants by minutes or
  hours. A monotonic smoothstep over the final civil day joins that proxy to
  the atomic rule, and the private inverse solves the same handoff by
  bisection. Private UT1-to-UTC result formatting now inverts the within-day
  UT1-TAI relation without smearing a positive leap second across the prior
  civil day. The low-level atomic helpers now implement the IAU SOFA
  1960-1971 UTC offset-and-drift segments and reject earlier UTC-to-TAI
  conversion rather than inventing atomic history.
  BCE-safe calendar decomposition now also carries a rounded `24:00:00`
  result into the next proleptic-Gregorian civil date instead of returning an
  invalid hour field.
- **Synastry And Davison Invariants**: Corrected relationship-network identity
  so pair and body nodes preserve caller-supplied chart labels instead of
  collapsing into hard-coded `A`/`B` or unqualified body names. Corrected
  Davison MC refinement so the circular `+180`/`-180` discontinuity cannot be
  mistaken for a root, made non-convergence explicit, and rejected antipodal
  or near-antipodal spherical locations where no unique geographic midpoint
  exists.
- **Synastry Truth Consistency**: Added validation tying result kind,
  condition state, relation kind, relation basis, method, correction mode, and
  policy flags together. Custom aspect-orb provenance now records a normalized,
  deterministic orb table rather than only a boolean marker.
- **Phenomena Search Geometry**: Greatest elongation now maximizes true
  great-circle planet-Sun separation, including ecliptic latitude, while east
  and west remain explicit branch policy. Perihelion and aphelion searches use
  bounded physical turning-point refinement, and invalid bodies, directions,
  non-finite epochs, and invalid search windows fail explicitly.
- **Phenomena Range And Threshold Safety**: Conjunction searches no longer
  return polished events outside the requested interval. Proximity searches
  refine the signed `-threshold` and `+threshold` crossings independently,
  reject the opposition wrap as a false bracket, retain slow-body crossings,
  de-duplicate boundary events, and share the exact cazimi, combust, and
  under-sunbeams thresholds with point-in-time solar-condition truth. Bounded
  resonance approximation now uses the closest lawful fraction and rejects
  identical-period bodies.
- **Planetary-Hour Solar Boundaries**: Replaced the declination-only refinement
  with the governing topocentric geometric solar-altitude crossing at
  `-0.833` degrees. Refinement now reaches 0.1-second time tolerance, rejects a
  crossing that escapes its local day, and fails explicitly when polar
  geometry supplies no sunrise or sunset instead of inventing a schedule.
- **Planetary-Hour Calendar And Window Policy**: The planetary weekday now
  follows local mean solar time at sunrise, including longitude and BCE-safe
  floor behavior. Engine inputs and sunrise/sunset/next-sunrise ordering are
  validated, temporal-hour boundaries are assembled contiguously from their
  shared endpoints, facade consumers use the canonical `hour_at(...)` lookup,
  and REST ISO timestamps serialize through Moira's BCE-safe calendar vessel.
- **House Geometry And Policy Enforcement**: House calculations now reject
  non-real, non-finite, and out-of-range location inputs; the REST house schema
  rejects latitude outside `[-90, 90]` and longitude outside `[-180, 180]`.
  Azimuthal geometry must produce exactly one ordered ecliptic cusp cycle, and
  Carter/high-latitude, polar-degeneracy, unordered-cycle, unknown-system, and
  configured fallback paths now preserve explicit policy and failure reasons.
  REST house calculations now pass UT1, rather than raw UTC JD, into the engine.
- **Planetary Frame Coherence**: Geocentric, heliocentric, planetocentric,
  Solar System barycentric, received-light, and admitted asteroid products now
  share the true-of-date ecliptic transformation. Geometric mode omits physical
  light-path corrections without silently changing output-frame meaning, and
  topocentric observer position and velocity are formed in the same declared
  frame as the corrected body vector.
- **Planetary Observer And Time Contracts**: `planet_at(...)`,
  `all_planets_at(...)`, and reduction surfaces now require the topocentric
  observer arguments as an all-or-none vessel and reject invalid centers or
  ambiguous coordinates. Astronomy facade and frame-position REST calls now
  convert aware UTC datetimes to UT1 before evaluation and report consistent
  UT1/TT metadata.
- **Published Planetary Speed Semantics**: `PlanetData.speed` is now the TT-day
  derivative of the same corrected geocentric ecliptic longitude that is
  returned to the caller, rather than a projection of an earlier raw state
  vector. Central differences govern normal coverage; second-order one-sided
  differences preserve lawful evaluation at kernel boundaries. Retrograde
  truth is derived from that published rate in both Python and admitted native
  bulk paths.
- **Native Payload Hardening**: Chebyshev, Type 13, smoothing-spline, and
  planetary evaluator entry points now reject empty, mismatched, non-finite,
  unordered, or otherwise unsafe payload shapes before native evaluation.
  Nutation evaluation releases the GIL around the full native series while
  retaining Python-owned readiness of the immutable coefficient tables.

### Changed
- **Release Artifact Admission**: Tag builds now fail before compilation when
  the tag, project version, public runtime version, dated changelog boundary,
  or release documents disagree. Every cibuildwheel artifact receives an
  installed native-import/version smoke, while the sdist receives Twine,
  forbidden-kernel-content, isolated-build, native-import, and version checks
  before the publish job can run.
- **Primary-Directions Transport Truth**: Kept all eight existing REST paths
  while replacing raw-string, duck-typed, and fallback-prone service behavior
  with canonical typed preset/policy/key resolution and real `PrimaryArc`
  reconstruction. Conflicting policies and ambiguous generic Ptolemy zodiacal
  requests fail closed. Omitted submitted arcs mean engine search; an explicit
  empty list means a lawful empty submitted evaluation; payloads are bounded
  to 4,096 arcs. Natal coordinates now construct the natal chart, observer
  coordinates own directional houses and geographic latitude, and zero
  longitude is preserved. Compact and reduction responses reuse one resolved
  calculation, `include_relations` gates serialization without mutating frozen
  profiles, and reduction provenance records requested/canonical policy, key,
  search mode, observer, and effective-house truth. Arc responses expose
  `solar_rate_explicit`; an empty profile retains `0.0` only as the transport
  compatibility sentinel for both arc extrema, while its zero counts and empty
  profile list remain the governing no-result truth.
- **Immutable Relationship Results**: Synastry truth, classification,
  relation, condition, network, overlay, composite, and Davison result vessels
  are frozen after validation. Composite planet/node maps, overlay placements,
  and custom-orb policy maps are defensive immutable copies; composite cusps
  are exposed as an immutable tuple.
- **Native Planetary Evaluation Lifetime**: The admitted default bulk
  planetary calculation resolves its required SPK segment evaluators once per
  public calculation and reuses them through Earth-state construction and
  light-time iteration, avoiding repeated mutex/LRU lookup while leaving cache
  ownership bounded by the kernel handle.
- **Operational Readiness Semantics**: `/health` remains an HTTP 200 liveness
  signal after a prewarm failure. `/ready` preserves its existing response body
  but now returns HTTP 503 whenever the planetary kernel or enabled prewarm is
  not ready, and HTTP 200 only when the worker can receive computational
  traffic.
- **Runtime Documentation**: Updated the native planetary-path and server
  boundary documentation to match the live Python-governed/native-strengthened
  architecture, and removed the stale README claim that SciPy is a required
  base runtime dependency.

### Performance
- Runtime dispatch selects the optimized AVX2 three-component Chebyshev kernel
  on capable hosts while scalar parity remains the correctness gate. Reusing
  resolved segment evaluators removes repeated native cache synchronization
  inside one bulk planetary calculation.
- In one fresh-process Windows/DE441 in-process `TestClient` smoke, opt-in
  prewarm moved the first full-chart cost into worker startup: startup changed
  from `0.286 s` to `2.626 s`, the first chart from `2.450 s` to `0.0083 s`,
  and an identical HTTP-cached chart remained about `0.0024-0.0028 s`. The
  observed private working set after prewarm was approximately `1.65 GiB` per
  worker. These figures are scoped performance evidence, not astronomical
  validation, and exclude TCP, TLS, reverse-proxy, and public-network latency.

### Compatibility
- Existing `Moira.speculum(...)` and `Moira.primary_directions(...)` positional
  parameters, all eight `/v1/primary-directions/*` paths, and established REST
  response fields are retained. New facade methods and truth fields are
  additive. Advanced search target/context lists and their reduction fields are
  additive; `speculum` and submitted-only `relations` request schemas remain
  scoped to their existing computational products. Recognized historical preset
  names remain explicit aliases;
  unsupported, conflicting, ambiguous, or scientifically invalid inputs that
  were previously coerced may now raise engine errors or return REST validation
  responses.
- The Topocentric signed-primary-motion preset is additive and search-only.
  Existing submitted-arc evaluation remains available under established
  doctrines, while signed-primary-motion requests containing submitted arcs
  fail explicitly because those vessels cannot attest the governing raw-arc
  sign.
- Existing `/v1/harmonics/*` paths and the age-harmonic route remain available.
  Single-H request schemas are widened compatibly from integer to real
  `harmonic`; range, sweep, and transit-forecast harmonic lists remain strict
  integers. The existing `orb` field remains the H1-reference/projected limit
  and is adapted to `HarmonicOrbPolicy`; the explicit `orb_policy` object and
  `/v1/harmonics/transit-forecast` route are additive.
- Historical `moira.aspects` declination imports, package-root exports,
  `Moira.declination_aspects_from_declinations(...)`, and
  `POST /v1/aspects/from-declinations` remain available. The legacy
  `AspectPolicy.declination_orb` input is adapted to the first-class
  `DeclinationAspectPolicy`.
- Existing facade method names, `/v1` computation-route paths, chart request
  models, and chart response payloads are retained. The server-prewarm change
  is operational and opt-in.
- The instantaneous solar Besselian admission is engine-only. It does not add
  a `Moira` facade method or FastAPI route and does not change existing eclipse
  event/path vessels, request/response schemas, or the native C++ substrate.
- Polar central-path repair preserves the existing `SolarEclipsePath` vessel,
  facade method, and REST schema. A central geometry with no closed two-limit
  footprint now fails explicitly instead of publishing an incomplete width.
- The solar visibility-footprint surface is additive. The existing
  `SolarEclipsePath`, `EclipseCalculator.solar_eclipse_path(...)`, and
  `POST /v1/eclipses/solar/path` contracts are unchanged. The new footprint is
  a zero-elevation, geometric mean-limb product; it does not claim atmospheric
  refraction, observer elevation, magnitude contours, or local apparent
  circumstances. Its REST enum domains are explicit, and its UTC timestamp
  strings retain BCE-safe astronomical year numbering outside Python's
  `datetime` range.
- The NASA lunar-compatibility repair changes no contact vessel, numerical
  solver, facade method, FastAPI route, request/response schema, native C++
  path, or kernel resource. It intentionally changes NASA-compatible
  `canon_method`, `source_model`, and numerical results; native eclipse
  semantics remain unchanged.
- The four detailed occultation-topology surfaces are additive. The existing
  four event-route and four path-summary-route paths, facade method signatures,
  and response-vessel field shapes remain unchanged. Existing profile-aware
  lunar-graze APIs continue
  to own arbitrary limb providers; those providers are intentionally excluded
  from the nominal two-sided topology because they can produce disconnected
  micro-topology. Left/right means intrinsic side relative to increasing UT1,
  not north/south latitude, and exact poles use canonical longitude zero.
- The topographic lunar-contact surface is additive and engine-only through
  direct imports from `moira.lunar_occultation_contacts` and
  `moira.lunar_limb`. It adds no `Moira` facade method, FastAPI route, OpenAPI
  operation, or request/response schema, and leaves the existing nominal
  occultation path and graze contracts unchanged.
- Code that mutates the relationship result vessels or their nested maps must
  switch to constructing a new value. Invalid phenomena, planetary observer,
  planetary-hour, and house inputs that were previously tolerated may now
  raise explicit engine errors or return REST validation responses.
- Readiness clients must treat HTTP 503 with the existing `ReadyResponse` body
  as "not ready". This corrects the previous HTTP 200/`ready=false` mismatch.

### Validation
- Added hash-chain and manifest-transition coverage for the additive Pancha
  Pakshi context decision, plus configured-reader, exact-sunset boundary,
  capability/admission gate, explicit-paksha, immutable-policy, aware-datetime
  adapter, service, REST, OpenAPI, and no-offset-materialization tests. These
  establish composition and transport integrity; they are not an external
  Pancha Pakshi oracle or independent-witness corroboration.
- Restored the complete sidereal external-reference fixture to the hosted
  acceptance lane, including the 1625 epoch under its documented
  `0.01`-degree cross-engine corroboration envelope; the obsolete deselection
  and narrower stale comment were removed.
- Added complete primary-directions engine, facade, and REST coverage for
  quadrant continuity, spherical-plane and inverse-domain behavior, immutable
  vessel and enum contracts, all canonical presets, target/relation/perfection
  identity, OA-Ascendant wiring, method/space capability, relation-specific
  rapt motion and target containment, explicit solar-rate provenance,
  house-cusp-derived aspect materialization, Morinus context identity,
  relation/profile arc ownership, ordered-network path realizability,
  submitted-versus-search mode, empty transport results, zero-longitude
  ownership, policy conflict rejection, reduction provenance, and preservation
  of all eight route paths. Historical
  evidence is classified honestly: Morin's rounded Hemminga Mars-to-Jupiter
  example is checked at `0.06 degree` with a current residual of about
  `0.11 arcminute`; Makransky's shared Campanus-Regiomontanus conjunction and
  Topocentric under-the-pole examples are checked at `0.03` and `0.02 degree`,
  respectively; Polich's named-pole oblique ascension is checked separately;
  the signed-primary-motion public preset emits the Makransky Topocentric
  product as one converse arc within the same `0.02 degree` gate while the
  traditional role-exchange result remains covered as a compatibility
  invariant;
  and Lilly's Vega and Jupiter-antiscion rows constrain only their historical
  zero-latitude zodiacal products. Bundled catalog fixtures remain regression
  evidence, and rounded Ptolemaic/Morinus examples remain scoped corroboration
  rather than whole-family authority proof. Added kernel-free and DE441-backed
  request-to-engine parity for all five advanced REST input families, including
  strict OpenAPI and resolved-provenance witnesses.
- Added engine, facade, REST, and OpenAPI regression coverage for fractional-H
  non-truncation, zero-Aries canonical-branch truth, strict numeric rejection,
  integer range doctrine, Addey projected/source orb equivalence, explicit and
  legacy policy provenance, and composite identity. Added sampled forecast
  coverage for both mixed-origin modes, complete-arc rejection of pairwise
  chains, immutable inputs/results, cross-origin body identity, window
  splitting, duration filtering, deterministic peak selection, request work
  bounds, serialization, and the no-parity/no-exact-contact claim boundary.
- Added individual primary-authority lunar-contact comparisons for every
  applicable P1, U1, U2, U3, U4, and P4 instant in named NASA/GSFC 2023
  penumbral, 2024 partial, 2025 total, and limiting 2027 penumbral figures.
  The fixture preserves the official figure URL and SHA-256 digest, published
  UT, adopted Delta T, and the figure-owned `VSOP87/ELP2000-85` plus `CdT
  (Danjon)` lineage. Comparisons occur on common TT: native UT1 crosses the
  content-identified DE441 clock and NASA-compatibility contacts use their
  stored TT fields. The repaired compatibility default is also checked against
  the 2025 figure's printed apparent geocentric Sun/Moon right ascension and
  declination, independently proving the light-time-then-annual-aberration
  reduction before contact solving. Ordinary per-instant cross-model ceilings
  are `120 s` native and `10 s` compatibility; the `0.0014`-magnitude 2027 row
  uses separate `240 s` native and `30 s` compatibility robustness ceilings
  while retaining its independent P4-P1 duration gate. Greatest eclipse uses
  a `10 s` compatibility gate. These are regression envelopes, not source
  precision, uncertainty estimates, UTC claims, or exact-model parity.
- Added a coherent NASA/GSFC 2015-03-20 polar central-path fixture pairing the
  official DE405 WGS 84 path table with its Besselian page. The executable
  DE441 comparison covers searched greatest time (`1 s`), greatest, five named
  central-line rows, and both tangency endpoints (`3 km`), greatest width
  (`3 km`), local central durations (`3 s`), magnitude (`0.005`), and physical
  cone clearance at available published limits (`3 km`). These are cross-model
  regression envelopes, not uncertainty estimates or full-atlas parity.
- Added NASA/GSFC Table 2 anchor comparisons for the 2003 one-limit-connected
  and 2006 two-limit/two-loop partial-visibility products. Contact and named
  north/south boundary anchors are compared on a common TT scale under honest
  `5 s` and `40 km` cross-model ceilings. Those bounds cover NASA's
  DE200/LE200 plus published `k1` convention versus Moira's DE441 physical
  mean-limb model; they are not uncertainty estimates. Both NASA rows are
  total solar eclipses whose penumbral footprints exercise the admitted
  topologies; an actually partial event's greatest point is invariant-backed,
  not externally anchored by those rows. NASA does not publish a dense
  numerical penumbral-track corpus for these products, so dense-track parity
  is not claimed. Independent unit and integration checks enforce contact
  ordering, immutable vessel contracts, closure of each penumbral component,
  and both admitted topology classes. Added a 1991 DE441 folded-envelope
  regression and a 1992 sub-minute polar-reversal regression proving stable
  component/segment graph identity at requested sample counts `9`, `99`,
  `181`, `257`, and `721`, shared fold incidence, continuous fixed-site maximum
  admission, and the absence of spatial splices.
- Added a bounded JPL Horizons authority fixture for the 2026-10-05 lunar
  occultation of Mars at the geographic North Pole. Airless topocentric
  apparent directions, equatorial angular diameters, and `UT1-UTC` establish
  outside/inside containment and place ingress and egress in separate `0.5 s`
  source brackets. Moira's DE441 contacts are admitted under a distinct `2 s`
  cross-model regression gate. The fixture records that Horizons used
  predictive EOP at retrieval and requires a post-event refresh; neither gate
  is an uncertainty estimate. Independent spherical invariants, rather than
  an unavailable external dense-track corpus, enforce boundary zero
  clearance, epoch/branch ordering, center-to-limit half-widths, total width,
  and polar continuity. Full external left/right track and width parity is not
  claimed, and existing IOTA ordinary-graze evidence remains separate. Added
  synthetic regressions for transitive connected-support coalescence,
  non-coalescing tangent-only support, cache-independent greatest tangents,
  multimodal component-global greatest selection and range suppression, and
  no more than `0.02 km` width change across two equivalent greatest witnesses
  `0.160973 s` apart.
- Added a frozen IOTA authority corpus for the observed 2024 Spica lunar-graze
  contact chronologies at two observing sites. The fixture preserves the
  reported disappearance/reappearance ordering, GPS-referenced UTC timings,
  site coordinates and heights, source timing-error semantics, source URLs,
  document lengths, and SHA-256 identities; a network-marked check detects
  authority-document drift. A separate network-marked DE441/LE441 and official
  LOLA-RDR comparison refreshes the STAC mapping, pre-admits sixteen exact COPC
  byte identities, and finds a unique optimum under the declared monotone
  same-kind matcher for all ten Dunham1 and all eight Dunham2
  observed contacts. Maximum absolute residuals are `0.381008 s` and
  `0.337355 s`, inside a Moira-owned `0.5 s` cross-model regression envelope.
  Dunham1 has no model-only contacts; Dunham2 retains and requires a leading
  model-only disappearance/reappearance pair about `1.529 ms` wide because it
  exceeds the declared `1 ms` scan feature guarantee. The
  envelope is not source uncertainty, absolute accuracy, or GRAZPREP/LUNLIMB
  parity.
- Added primary-authority per-field cross-model validation for instantaneous
  solar Besselian elements using named NASA/GSFC partial, total, hybrid, and
  annular rows at five TT epochs per event. The admitted residual envelopes
  are `1.0e-4` Earth equatorial radii for `x`, `y`, `l1`, and `l2`; `0.003`
  degrees for `d`; `0.007` degrees circular for `mu`; and `3.0e-6` for each
  dimensionless cone tangent. These compare NASA's VSOP87/ELP2000-82 and
  published `k1`/`k2` convention with DE441 and Moira's mean-limb physical
  radii; they are cross-model regression bounds, not exact parity or
  uncertainties.
- Added direct engine/facade/REST/OpenAPI coverage for Parallel and
  Contra-Parallel applying, exact, separating, stationary, and indeterminate
  motion, including signed-error formulas, equator/hemisphere rejection,
  immutable policy, provenance, and legacy import identity.
- Added focused regression coverage for synastry immutability and network
  identity, corrected-Davison wrap rejection and MC residual, antipodal
  midpoint ambiguity, spherical greatest elongation, conjunction range bounds,
  proximity threshold/wrap behavior, shared solar thresholds, planetary-hour
  solar-altitude and BCE behavior, house policy/ordering/input validation,
  planetary frame/rate/topocentric contracts, and server prewarm success and
  failure states.
- Added adversarial native constructor and payload tests plus AVX2/scalar
  Chebyshev parity at `1e-14` absolute tolerance. Existing DE441 engine/REST
  parity, house external-comparator, OpenAPI, cache, route-discovery, import,
  documentation-consistency, and native-boundary slices remain part of the
  focused verification posture.

### Western Electional Foundation

The following work was staged under the internal `4.3.0` version during
development but was never tagged or published. It is folded into and released
as part of `5.0.0`; public upgrade comparisons therefore begin at `4.2.1`.

#### Added
- **Lilly Classical Perfection**: Added the source-owned
  `lilly_1647_perfection_v1` event analysis through
  `lilly_perfection_at(...)`, `Moira.lilly_perfection_at(...)`, and
  `POST /v1/electional/western/classical-perfection`. The bounded response
  preserves exact-aspect, station, and sign-ingress chronology plus separate
  direct, translation, collection, prohibition, refranation, and frustration
  witnesses without scoring or complete-judgement claims.
- **Neutral Lunar Ecliptic Direction**: Added
  `LunarEclipticDirectionWitness` through
  `lunar_ecliptic_direction_at(...)`, the `Moira` facade, and
  `POST /v1/electional/western/lunar-ecliptic-direction`. The witness exposes
  latitude, latitude rate, independent hemisphere/motion states, adjacent
  exact sign-changing node crossings, event direction and UT1 time, and the
  nearest crossing relation without supplying a doctrinal node orb.
- **Neutral Lunar Connection Flow**: Added `MoonConnectionFlow` through
  `moon_connection_flow_at(...)`, the `Moira` facade, and
  `POST /v1/aspects/moon-connection-flow`. Callers explicitly select the
  previous-event window; results expose exact prior separation, current signed
  motion, next sign-bounded connection, event times, signed residuals, sign
  bounds, and no-event reasons without astrological interpretation.
- **Signed Aspect Motion Witness**: Added immutable, kernel-free
  `AspectMotionWitness` analysis through `aspect_motion_witness(...)`, the
  `Moira` facade, and `POST /v1/aspects/motion-witness`. Results expose the
  signed branch error, relative speed, orb rate, exactness, stationary reasons,
  orb policy, and caller-declared frame/timescale without claiming a future
  perfection search.
- **Sahl Moon Condition**: Added the source-owned, non-scored
  `sahl_moon_condition_v1` profile through the engine, facade, and
  `POST /v1/electional/western/sahl-moon-condition`, preserving the burnt-path
  and Arabic/Latin eighth-rule variants explicitly.
- **Sahl Fourth-House Matter Profiles**: Added separate building, demolition,
  land, wells/rivers, planting, and sowing profiles for *On Elections*
  §§43-55 through `sahl_matter_profile_at(...)`, the `Moira` facade, and
  `POST /v1/electional/western/sahl-matter-profile`. Responses preserve every
  source clause and typed indeterminacy without scoring or recommendation.
- **Dorotheus Moon Condition**: Added the eleven-clause
  `dorotheus_moon_condition_v1` profile and separate V.6.15 remedy witness
  through engine, facade, and REST.
- **Dorotheus Rooted Context**: Added `dorotheus_rooted_context_v1`, including
  Moon-as-root, Moon-sign-lord-as-outcome, the sign-bounded next connection,
  six V.31 matter families, and explicit ephemeral/radical natal contracts.
- **Dorotheus Construction Profile**: Added the first source-complete matter
  profile, `dorotheus_construction_v1`, covering V.2-V.7 through
  `POST /v1/electional/western/dorotheus-construction`.
- **Dorothean Matter Profiles**: Added named V.8 demolition, V.9 leasing, and
  V.11 land-purchase profiles through `dorotheus_matter_profile_at(...)`, the
  `Moira` facade, and
  `POST /v1/electional/western/dorotheus-matter-profile`. Results preserve
  source-ordered clauses and angular topics without scoring or recommendation.
- **Expanded Sahl Matter Registry**: Added independent lending, investment,
  purchase, sale, and business-partnership profiles beside the fourth-house
  sequence. Each profile retains its own source-ordered stakes, explicit
  inputs, unresolved vocabulary, and non-scored result rather than collapsing
  Sahl's subjects into one generic election.
- **Expanded Dorothean Matter Registry**: Added buying/selling, lunar-price
  timing, travel, ship acquisition/construction/launch, land/sea travel,
  partnership, debt/payment, and will-writing profiles. Sign-nature,
  Moon-flow, radical-context, and previous-event-window policies remain
  explicit wherever the source or computation requires them.
- **Western Electional Judgement**: Added
  `western_electional_judgement_v1` through the engine, `Moira` facade, and
  `POST /v1/electional/western/judgement`. It composes exactly one admitted
  matter profile with its Moon, rooted-context, perfection, remedy,
  fortification, unresolved-requirement, authority, and provenance evidence;
  the summary precedence is inspectable and never erases component truth.
- **Caller-Weighted Electional Ranking**: Added
  `western_electional_ranking_v1` and
  `POST /v1/electional/western/ranking` for 2–64 caller-supplied candidate
  instants. Only complete-under-profile results are scored, weights are
  explicit finite nonzero inputs, and impeded or indeterminate candidates
  remain in a separate evidence-bearing partition. No hidden historical
  weights, advice, or recommendation are introduced.
- **Observed Judgement Windows**: Added
  `western_electional_judgement_windows_v1` and
  `POST /v1/electional/western/judgement-windows` with explicit span, sample,
  evaluation, refinement, event-seed, window, transition, and cadence bounds.
  Event hints may seed partial refinement, but only an observed full judgement
  change is reported as a transition; the sampled product does not claim exact
  or continuously true boundaries.
- **Named Western Profile Windows**: Added
  `scan_western_electional_profile(...)`,
  `Moira.western_electional_profile_windows(...)`, and
  `POST /v1/electional/western/profile-windows` for bounded, discrete status
  scanning of the Ramesey, Sahl, and Dorotheus Moon profiles.
- **Scan Evidence**: Every scan point now reports its status, qualification
  truth, triggered rule IDs, and not-evaluable rule IDs.

#### Changed
- Dorotheus V.6 southern descent and V.7 northward crossing now consume the
  same neutral lunar geometry under separate source policies. Solar
  disengagement exposes both signed Sun-Moon conjunction motion and independent
  latitude evidence. All three clauses remain indeterminate where the primary
  wording supplies no interval or combination law.
- Sahl moment and profile-scan callers must explicitly select a burnt-path
  policy. The source-faithful selection performs no interval test; the two
  computational alternatives expose cited half-open `[199, 213)` and
  `[195, 225)` intervals.
- V.9 leasing requests now require an explicit lunar-flow previous-window
  policy and REST responses embed the complete neutral flow. The V.9 clause
  remains indeterminate because the surviving source does not assign the two
  events to its four leasing stakes.
- **Bounds Doctrine Correction**: Replaced the duplicated Ptolemaic table with
  the source-transmitted Ptolemaic terms and replaced the unsupported
  `chaldean` table with explicit `chaldean_day` and `chaldean_night` variants.
  Bounds table and lookup REST responses now carry their primary-source
  citation.
- Scan callers must explicitly provide `qualification_statuses`; Moira no
  longer assumes an all-clear predicate that some source-incomplete profiles
  cannot satisfy.
- Ramesey and Sahl scans reuse range-level void-of-course windows instead of
  rebuilding the same sign-level search at every sampled instant.
- The construction result now distinguishes `complete_matter_profile=true`
  from `complete_electional_judgement=false`. It remains
  `source_complete=true` and `numerically_complete=false` while unresolved
  source clauses remain visible.
- Dorotheus V.7 increasing-in-calculation now uses a visible signed lunar
  equation derived from the IERS 2010 mean lunar longitude; the existing REST
  construction clause exposes both longitudes and the equation direction.
- Dorotheus V.31 bad places now use the source-defined whole-sign places 3, 6,
  8, and 12 and are serialized as evaluated booleans through the rooted-context
  and construction REST responses. V.31 now exposes under-rays,
  made-unfortunate, Ascendant-relation, and bad-place testimonies separately;
  the non-exclusive "made unfortunate" phrase remains a typed source gate.
- Dorotheus V.6.29 now exposes the editorial ninth-part lord, sect-aware
  Lot-of-Fortune lord for inception, and next lunar connection for outcome as
  distinct REST witnesses. The Moon-sign lord remains the primary V.6.22
  outcome indicator; there is no selector or fallback between them.
- Ramesey's urgent-time remedy now reports non-erasing tri-state fulfillment
  with clause evidence. Moon/Ascendant and fortune/Ascendant conditions are
  evaluated, the planetary-hour lord is identified, and the source-undefined
  fortification predicates remain explicitly indeterminate.

#### Compatibility
- The Ramesey profile version is now `1.1.0`. Its remedy response replaces the
  instruction-only assessment literal with typed tri-state fulfillment fields.
  This intentionally corrects a currently unconsumed provisional electional
  contract.
- The previously unreleased Dorotheus rooted-context profile version is now
  `1.2.0` and its REST response adds fortification and supplementary-indicator
  witnesses.
- Bounds callers using the incorrect `chaldean` doctrine value must select
  `chaldean_day` or `chaldean_night`. This intentional correction prevents a
  sect-dependent table from being exposed under an ambiguous identifier. The
  ambiguous `CHALDEAN_BOUNDS` constant is replaced by
  `CHALDEAN_DAY_BOUNDS` and `CHALDEAN_NIGHT_BOUNDS`.
- All new electional routes and engine objects are additive relative to 4.2.1.
- `qualification_statuses` is required on the new, previously unreleased
  `/v1/electional/western/profile-windows` request.
- `moon_flow_policy` is required on the new, previously unreleased V.9 leasing
  matter-profile request so the prior-event window cannot be implicit.
- `burnt_path_variant` is required on the previously unreleased Sahl moment
  and Sahl scan requests. Provisional enum values were replaced by names that
  distinguish Sahl's indeterminate wording, the Dykes glossary/fall-degree
  interpretation, and the later fifteen-degree convention.
- The previously unreleased construction response replaces the misleading
  `complete_electional_judgement=true` value with
  `complete_matter_profile=true` and `complete_electional_judgement=false`.
- No score, rank, advice, recommendation, or continuous-boundary claim is
  introduced.

#### Validation
- Added synthetic-root and DE441 sign-change evidence, Dorotheus clause
  integration, public-export/facade governance, REST serialization, and OpenAPI
  coverage for lunar ecliptic direction.
- Added lunar-flow policy, event-order, signed-motion, no-event, DE441,
  leasing-embedding, facade, REST, and OpenAPI coverage.
- Added signed-aspect wrap, exactness, station, relative-standstill,
  missing-speed, branch-ambiguity, facade, REST, and OpenAPI coverage.
- Added primary-source rule, ambiguity-policy, public-export, facade, REST,
  OpenAPI, and DE441 integration coverage for all admitted electional objects.
- Added DE441 parity between optimized range-level VOC scanning and the
  independent single-moment Ramesey and Sahl evaluators.
- Added compact sample-witness and explicit-qualification contract tests.

## [4.2.1] - 2026-07-14

### Fixed
- **Relationship REST Completion**: `POST /v1/composite/chart` and
  `POST /v1/davison/chart` now embed position-owned aspect analysis under a
  required `aspects` member. Website consumers no longer need to extract the
  returned longitudes and make a second `/v1/aspects/from-longitudes` request.
- **Derived-Chart Policy Wiring**: The existing `tier`, `orb_factor`, and
  `include_nodes` relationship request fields now govern composite and Davison
  aspect analysis instead of being ignored by those two routes. Omitted or
  null values resolve to tier `1`, orb factor `1.0`, and node inclusion.

### Compatibility
- Existing composite and Davison chart, house, computation-truth,
  classification, relation, and condition-profile fields are unchanged.
- The response addition is intentional and additive. Strict REST consumers
  that reject unknown response members must admit the new `aspects` member.
- The standalone `POST /v1/aspects/from-longitudes` route remains available
  for arbitrary supplied-position products.
- Embedded analysis remains position-only: `applying` is null and no speed,
  stationary, retrograde, or applying/separating state is fabricated.

### Validation
- Added OpenAPI assertions that both relationship responses require the shared
  `AspectsFromLongitudesResponse` schema.
- Added REST policy-propagation and engine-parity checks for both composite
  methods and all five Davison methods, plus invalid-policy rejection.

## [4.2.0] - 2026-07-14

### Added
- **Western Electional Moon Condition**: Added the source-owned
  `ramesey_moon_condition_v1` profile through the engine, facade, and
  `POST /v1/electional/western/ramesey-moon-condition`. The result evaluates
  William Ramesey's ten impediments of the Moon as visible rule evidence; it
  is not a generic auspiciousness score or recommendation engine.
- **First-Class Derived-Position Analysis**: Added
  `aspects_from_longitudes(...)`, `Moira.aspects_from_longitudes(...)`, and
  `POST /v1/aspects/from-longitudes` for composite, Davison, harmonic,
  draconic, and other position-only products. The route does not fabricate a
  birth moment, speeds, applying/separating state, or ephemeris provenance.
- **Planet Reduction Visibility**: Promoted `PlanetReductionBreakdown`,
  `PlanetReductionStage`, and `planet_reduction_breakdown_at` through the
  curated public package surfaces.

### Fixed
- **Davison Planetary Time Scale**: Corrected every Davison variant to pass
  UT1 to the planetary evaluator. The previous path passed TT into a UT1
  parameter that performs its own TT conversion, shifting planetary positions
  by approximately 58 seconds of motion while leaving the declared chart
  instant unchanged.
- **Native SPK Coverage Enforcement**: Added explicit descriptor coverage
  metadata and bounded evaluation checks so out-of-coverage epochs do not
  silently enter native Type 13 evaluation.
- **Asteroid Observation Arcs**: Bound limited-arc bodies such as Icarus and
  Apollo to their actual observation intervals during unified-catalog builds,
  with retry handling for transient JPL responses and recorded provenance.

### Changed
- **Gauquelin Geometric Default**: The default horizon is now the explicit
  geometric center crossing at 0 degrees. Non-rising, circumpolar, and
  horizon-coincident geometries no longer emit invented numbered sectors;
  their sector-derived fields are `None` and their horizon status remains
  visible.
- **Progressed Integration Mesh**: `max_samples` now requires at least three
  samples so numerical integration cannot admit a degenerate mesh.
- **Composite Truth Completion**: Midpoint composites now populate the
  existing common house-system and midpoint-MC truth fields when those values
  are lawfully available.

### Compatibility
- Existing callers that intentionally require the former Gauquelin
  refraction-only threshold must now pass `horizon_altitude=-0.5667`
  explicitly. REST clients must allow nullable sector fields for bodies
  without ordinary rise/set geometry.
- Progressed-integration requests with `max_samples` below three are rejected.
- Davison longitudes change to the correctly cast midpoint or corrected
  instant; request and response shapes are unchanged.
- All other additions are additive. Existing composite and Davison REST
  envelopes remain distinct and retain their established routes.

### Validation
- Added DE441-backed Western electional regression cases plus kernel-free rule,
  facade, REST, and adversarial policy coverage.
- Added direct and REST position-only aspect tests for normalization, wrap
  geometry, exact orb boundaries, deterministic ordering, node filtering, and
  absent motion semantics.
- Added all-variant Davison invariants against canonical chart casts at each
  declared used instant, plus relationship REST parity.
- Added Gauquelin pole, boundary, immutability, undefined-sector, and explicit
  horizon-policy coverage; native DAF/SPK coverage tests; asteroid build and
  provenance tests; and strict release-surface checks.

## [4.1.0] - 2026-07-12

### Added
- **Church of Light Natal Astrodynes**: Added source-owned dignity, house-power,
  aspect, parallel, harmony/discord, mutual-reception, aggregation, summary,
  network, facade, and strict REST/OpenAPI products, validated against three
  captured Church of Light reports under explicit-geometry semantics.
- **Church of Light Progressed Astrodynes**: Added fixed carry, aspect-power,
  terminal, practical-distribution, minor/transit, reenforcement, and total-
  influence doctrine with exact and manual-staged arithmetic kept distinct.
- **Chart-Backed Progression Geometry**: Added Limiting Date, major and Minor
  Ephemeris Date, progressed M.C./Ascendant, radical/major/minor/transit
  terminal derivation, and complete chart assembly through the facade and
  `POST /v1/astrodynes/progressed/chart`.
- **Progressed Contact Search and Integration**: Added bounded one-degree
  entry/perfection/closest-approach/exit search, named minor reenforcement
  peaks, and explicitly Moira-owned variable-rate quadrature at
  `POST /v1/astrodynes/progressed/{search,integrate}`. Numerical policy,
  clipping, sample limits, convergence evidence, and the source constant-rate
  comparator remain visible.

### Fixed
- **Primary-Publication Discrepancy Honesty**: Recorded six inconsistent dated
  rows and three arithmetically inconsistent aggregate statements in the
  worked manual example. Executable results follow the declared formulas
  rather than reproducing publication errors.
- **Paran Crossing Work Duplication**: Removed repeated nutation evaluation and
  duplicate MC/IC solves, and added request-scoped immutable crossing reuse with
  active-reader identity retained for planetary truth.
- **Native Heliacal Parity**: Replaced the mislabeled five-term native nutation
  approximation with the packaged IERS 2000_R06 series, aligned fixed-star
  elongation, twilight, altitude, rising, setting, custom disappearance policy,
  Delta-T drift, and metadata with the Python doctrine, and made the validated
  native search the default fixed-star accelerator.

### Changed
- **Paran Performance**: Meridian searches now use verified Newton estimates
  with scan fallback; stellar and planetary horizon searches use analytic
  estimates followed by exact altitude refinement; latitude-independent fixed-
  star meridian truth is reused within bounded packet/field scopes. Public
  paran and rise/set contracts are unchanged.
- **Heliacal Performance**: Native catalogue searches use an explicit
  request-scoped nutation cache and a policy-owned eight-worker default. The
  Python manuscript remains selectable with `use_native_heliacal=False` for
  audit and differential validation.

### Validation
- The focused natal/progressed/facade/parity/adapter/search/REST acceptance set
  passes 177 tests under strict known-issue expiry. Documentation consistency,
  compilation, native import, OpenAPI registration, and diff checks also pass.
- The protected paran/rise-set/heliacal/native/server acceptance set passes 455
  tests. Full two-degree planet and star latitude sweeps agree with the original
  scan event sets and remain below 0.5 seconds timing tolerance; the opt-in
  local performance smoke passes all recorded budgets.
- Native R06/scalar/ERFA, initialization, concurrency, observable, single-star,
  catalogue, custom-policy, adversarial, and packet slices pass. A five-star
  setting search improved from 5.31 s to 0.97 s locally; a 175-star native
  search completes in 20.69 s while the Python comparator exceeded 120 s.

## [4.0.1] - 2026-07-12

### Added
- **Engine-Owned Paran Star Canon**: Added a deterministic working fixed-star profile for paran consumers, with Royal, Behenian, Ptolemaic, and working-canon membership tags exposed through the facade and `GET /v1/parans/star-canon`. The profile reuses sovereign catalog identities rather than duplicating coordinates or provenance.
- **Crossing Availability Diagnostics**: Added opt-in four-circle inventories that distinguish found crossings, always-above-horizon stars, always-below-horizon stars, and solver failures. Existing `find_parans()` and `natal_parans()` list-returning contracts remain unchanged; detailed callers use the new inventory surfaces or `include_crossing_inventory=true` over REST.
- **Natal Angular Contacts**: Added `natal_angular_contacts()` and `POST /v1/parans/natal-angular-contacts` as a distinct birth-moment product. It does not redefine the existing full-birth-day paran search.
- **Named Paran Policies**: Added immutable `permissive` and `star_planet_only` presets and propagated explicit policy selection through search, natal, site, field, contour, path, structure, and website packet requests.
- **Workspace Paran Packet**: Added `POST /v1/website/parans/packet`, composing selected canon, paran, crossing-inventory, natal-angular-contact, and optional heliacal truth without moving doctrine into transport.
- **Fixed-Star Field Proof**: Added live kernel-free Regulus-Capella coverage through site evaluation, grid sampling, field analysis, contour extraction, path consolidation, higher-order structure, and REST serialization.

### Fixed
- **Paran Field Threshold Serialization**: Restored threshold-crossing REST serialization by importing the response vessel used when a sampled field actually crosses its declared threshold.
- **Circumpolar Empty-State Honesty**: Paran consumers can now distinguish no match from a body that remains above or below the adopted stellar horizon throughout the search day.

### Changed
- **Documentation and Workspace Discoverability**: Expanded the README/LLM-facing Vedic API documentation and updated the paran, star, API-reference, OpenAPI, and implementation-checklist documentation for the admitted fixed-star surfaces.

### Compatibility
- This is an additive patch release. Default paran matching remains permissive, `find_parans()` still returns `list[Paran]`, and `natal_parans()` still searches the complete birth day.
- Star-star paran computation remains kernel-free. Optional heliacal packet content requires planetary-kernel access for solar ephemeris truth and reports an explicit warning when that prerequisite is unavailable.

### Validation
- The project `.venv` on Python 3.14 passed the complete paran/public-surface/rise-set/canon slice, kernel-free packet and fixed-star field routes, OpenAPI route discoverability, focused existing phenomena routes, documentation consistency, compilation checks, and all three offline JPL Horizons paran reference cases at the fixture's 5-second event-time tolerance.

## [4.0.0] - 2026-07-08

### Breaking Changes
- **Native-Only Kernel Reader**: The jplephem runtime fallback has been removed from `moira.spk_reader`. SPK segment types not supported by Moira's native reader now raise a sovereign error instead of silently falling back; jplephem is no longer a runtime dependency (it remains an optional dev-only parity oracle whose tests skip when absent).
- **Small-Body Kernel Loading**: The single-file supplemental kernels (`comets.bsp`, `centaurs.bsp`, `minor_bodies.bsp`) no longer auto-load; existing installs carrying those files stop using them. All small bodies now load from sharded Type-13 manifests (`moira/kernels/asteroids/manifest.json`, `moira/kernels/comets/manifest.json`) discovered under every kernel search root. The shard sets are distributed via website download rather than shipped in the wheel; `available_kernels` now reports planetary kernels only.
- **Canonical Comet Identity**: The canonical comet name in REST responses is now the standard numbered designation (`"1P/Halley"`, not `"Halley"`); curated short aliases remain accepted as inputs. The comet list route's `catalog_scope` is now `numbered_periodic_comet_identity_mapping`.

### Added
- **Yoga Engine** (`moira.yogas`, `POST /v1/yogas/evaluate`): 60 classical yogas per chart across six families — Pancha Mahapurusha (BPHS 75.1-2), Chandra (7, incl. the Parashara-strict Gajakesari gates and the full Kemadruma bhanga catalog), Surya (4), all 32 Nabhasa (BPHS Ch. 35 / Brihat Jataka Ch. 12 with Bhattotpala's precedence doctrine), Raja core (Kendra-Trikona with the 34.15 dilution, Yogakaraka, Dharma-Karmadhipati, Viparita with all three conflicting primary formulations as policy, Neecha Bhanga per Phaladeepika 7.26-30), and Dhana core (2-11, the Uttara Kalamrita IV.28 network with dusthana contamination, Lakshmi, Maha/Khala/Dainya Parivartana). Every yoga returns as a proof object: formation conditions with observed evidence, cancellation (bhanga) clauses evaluated first-class, per-yoga primary-source citations, and Nabhasa precedence suppression made visible.
- **Shadbala Completion**: Bhava Bala (house strength, Raman Part II — Bhavadhipati/Bhava Dig/Bhava Drishti per house with rank, no invented pass/fail threshold), inline Ishta/Kashta Phala on every planet (BPHS Ch. 27, derived from the displayed Uchcha and Chesta), Graha Yuddha transfer disclosure (`shashtiamsas_transferred`), the exact `ayanamsa_degrees` used, and the single-call `POST /v1/shadbala/chart/full` envelope (chart + profile + network + bhava from one support-truth derivation).
- **Upagrahas** (`moira.upagrahas`, `POST /v1/upagrahas/*`): the five kalavelas (Gulika, Kala, Mrityu, Ardhaprahara, Yamaghantaka — BPHS 3.66-70 eight-fold day/night division with ascendant materialization) with portion-point, Mandi-mode, and lord-sequence lineage policies, plus the five Sun-derived upagrahas (BPHS 3.61-64) with the verse-stated self-check (Upaketu + 30° ≡ Sun) enforced as an invariant.
- **Avasthas** (`moira.avasthas`, `POST /v1/avasthas/evaluate`): Baladi (with Vriddha honestly unnumbered), Jagradadi, Deeptadi as four per-source rule tables (BPHS-9 / Saravali-9 / Jataka-Parijata-10 / Phaladeepika-11 — never merged), and the six non-exclusive Lajjitadi flags with evidence strings.
- **Jaimini Extended** (`moira.jaimini_extended`, `POST /v1/jaimini/extended/*`): rasi drishti, arudha padas A1-A12 (Rath/JHora exception default, Raman variant as policy; classical-seven vs Jaimini co-lords lordship), argala with virodha pairs and the Ketu reversal, karakamsa with both lineage readings named (Rath D9 vs K.N. Rao D1 — never collapsed), and first-cycle Chara Dasha in K.N. Rao's named lineage.
- **Ashtakavarga Refinements**: kakshya-level transit evaluation (`kakshya_transit`, JP II.71 Saturn-first lord order; favorability tests the specific kakshya lord's contribution) and Shodhya Pinda (`shodhya_pinda`, BPHS Ch. 69 Rasi+Graha Pinda with verified multiplier tables), validated exactly against BPHS's own worked example (Sun 148, Moon 158) and Patel's Standard Horoscope; served at `POST /v1/ashtakavarga/{kakshya-transit,shodhya-pinda}`.
- **Vimshopaka Bala + Vargottama** (`POST /v1/varga/vimshopaka`): the BPHS 20-point varga-dignity strength over all four classical groups with per-division vargavishwa breakdown, plus vargottama detection.
- **Tara Bala + Chandra Bala** (`POST /v1/muhurta/personal/score`): the nine-tara cycle and Chandra Shuddhi (with Chandrashtama flagged and double-weighted) as a natal-personalized muhurta overlay; the long-dormant Tara placeholder in `_classify_nakshatra` now computes.
- **Sade Sati** (`moira.sade_sati`, `POST /v1/sade-sati/{status,windows}`): phase classification (rising/peak/setting) with Ashtama and Kantaka Shani flags, and kernel-timed phase windows via Saturn sidereal sign-ingress bisection with retrograde re-entries as separate honest windows.
- **Numbered Periodic Comet Catalog**: 497 comets (1P-516P) from JPL Horizons as sharded Type-13 kernels (1600-2500, sub-mas interpolation fidelity, apparition-dependent accuracy honestly recorded in the manifest), with a data-driven `COMET_NAIF` registry.
- **Unified Asteroid Catalog**: 1,382 asteroids (up from 369) covering all 119 asteroid families, rebuilt from JPL Horizons at 1600-2500 as 56 Type-13 shards with generic multi-manifest discovery.

### Fixed
- **Primary Directions**: Morinus directions corrected to Morin's Book 22 law; converse directions computed by role exchange rather than arc negation; raw requested-key tokens preserved verbatim.

### Changed
- **Progressions OpenAPI Depth**: the full dispatched progression method menu is advertised as enums in the OpenAPI schema.
- **Port Compliance**: `comets.py`, `shadbala.py`, and `ashtakavarga.py` no longer carry `from __future__ import annotations` (Python 3.14 port standard).

### Validation
- Every new Vedic engine was implemented from primary-source research passes (BPHS Santhanam, Brihat Jataka, Saravali, Phaladeepika, Uttara Kalamrita, Jataka Parijata, Jaimini Upadesa Sutras across editions, Patel & Aiyar 1957, Raman) with per-rule citations; source disagreements are policy switches or recorded notes, never silent choices. Shodhya Pinda reproduces BPHS Ch. 69's own worked example to the digit. The comet and asteroid catalogs verify at sub-mas interpolation fidelity against fresh Horizons queries. ~400 new unit and route tests pass in the project virtual environment.

## [3.4.3] - 2026-07-04

### Added
- **Draconic Chart Frame**: Added the node-anchored `moira.draconic` module (`draconic_longitude`, `draconic_positions`, `draconic_chart`, `draconic_chart_from_positions`, and the `DraconicAnchor` / `DraconicChart` / `DraconicPosition` vessels) exposed through the facade, plus a bounded `/v1/draconic/*` REST family — longitude rotation, caller-supplied positions, and engine-backed chart — for mean- and true-node draconic frames.
- **Chart-Shape Handle Identity**: Added an authoritative `handle_bodies` frozenset to the `ChartShape` vessel and its `ChartShapeResponse`, separating the display label (`handle_planet`, e.g. `"Neptune/Pluto"`) from the actual handle body set, enforced by real `__post_init__` invariants (non-empty, subset of `clusters[1]`, disjoint from `clusters[0]`).

### Fixed
- **Draconic Longitude Precision**: `draconic_longitude` now reduces both operands to `[0, 360)` before subtraction, so multi-revolution longitudes reach the rotation by one exact floating-point path.
- **Seesaw Seam Classification**: Fixed `chart_shape` Seesaw detection so a clean two-cluster chart with one cluster crossing the 0/360 longitude seam is no longer misclassified as Splash (VALIDATION CODEX RULE-20).

### Changed
- **Chart-Shape Doctrine Docs**: Synced the frozen chart-shape docstrings and VALIDATION CODEX to the implemented behavior — bowl-core Bucket metrics, the strict `> 60` handle threshold, tight conjunction-pair handles, unconditional Splash fallback, and seam-safe Seesaw.

### Validation
- Draconic and chart-shape engine unit tests, docstring governance, and the draconic and relationship REST route tests pass in the project virtual environment. The new public surface is additive; existing facade and REST semantics are unchanged.

## [3.4.2] - 2026-06-27

The `v3.4.1` and `v3.4.2` tags point to the
[same source commit](https://github.com/TheDaniel166/moira/commit/de1816cffb41e784d97bf678775974a56c9706d1).
The package metadata at that commit reads `3.4.1`.

### Added
- **Website Planet Pipeline Visibility**: Added first-class per-stage planetary reduction breakdowns to the REST pipeline surface, including ordered physical stages, arcsecond longitude deltas, compatibility intermediate longitudes, and pre-topocentric geocentric longitude.

### Validation
- This is a REST transport and visibility patch release. It exposes already-owned apparent-reduction truth for HTTP clients and does not intentionally change final planetary position semantics.

## [3.4.0] - 2026-06-24

### Added
- **Profile Bundle REST Routes**: Added REST profile-bundle routes composing Western and Vedic chart profiles for frontend and workspace consumers.
- **Mixed-Subject Astrocartography Routes**: Added mixed-subject astrocartography REST routes.
- **Modern-Planet Dignities**: Extended dignity computation to include modern planets and additional policies.

### Changed
- **Solar Event Approximation**: Refined solar-event approximation with supporting tests.

### Validation
- Release cut with Git LFS checkout skipped during the PyPI release workflow.

## [3.3.4] - 2026-06-15

### Fixed
- **PyPI macOS Wheel Runners**: Replaced the retired `macos-13` Intel runner with the supported `macos-26-intel` label and moved the arm64 macOS wheel job to `macos-26`.

### Validation
- This is a packaging and release-workflow patch release. No runtime computation, REST route, or facade semantics changed from `3.3.0`.

## [3.3.3] - 2026-06-15

### Fixed
- **PyPI Wheel Matrix Scope**: Constrained Linux and Windows release wheels to 64-bit architectures and updated cibuildwheel to `4.1.0` so the release workflow can build the intended CPython 3.10-3.14 wheel set without entering unsupported 32-bit native-extension targets.

### Validation
- This is a packaging and release-workflow patch release. No runtime computation, REST route, or facade semantics changed from `3.3.0`.

## [3.3.2] - 2026-06-15

### Fixed
- **PyPI Wheel Matrix Build Constraints**: Updated the PyPI release workflow to use current cibuildwheel dependency constraints so isolated wheel builds can satisfy the `packaging>=24.2` build requirement on macOS and other runners.

### Validation
- This is a packaging and release-workflow patch release. No runtime computation, REST route, or facade semantics changed from `3.3.0`.

## [3.3.1] - 2026-06-15

### Fixed
- **PyPI Wheel Build Isolation**: Declared `packaging>=24.2` in the build-system requirements so isolated wheel builds satisfy modern setuptools license-expression normalization on GitHub Actions.

### Validation
- This is a packaging-only patch release. No runtime computation, REST route, or facade semantics changed from `3.3.0`.

## [3.3.0] - 2026-06-15

### Added
- **Expanded FastAPI Surface**: Admitted a large set of typed REST route families for Vedic, classical, spatial, catalog, specialist, electional, orbital, phenomena, sidereal utility, and harmonic products.
- **Server Transport Standards**: Added backend standards and transport design records for the newly admitted route families, including explicit deferrals for doctrine-heavy or specialist surfaces.
- **Facade Convenience Parity**: Added `Moira` convenience wrappers for admitted Vedic, Huber, Nine Parts, Lord of the Orb, and sidereal utility surfaces while preserving owner-module doctrine.
- **Astrocartography Rendering Support**: Added a rendering-adapter workflow and server support for map-oriented astrocartography consumers.

### Changed
- **REST Reference Truth**: Updated the REST reference and architecture ledgers to reflect the live server route registry and facade/init gap audit.
- **Route Admission Discipline**: Formalized post-Phase-9 and post-Phase-10 workflow boundaries for sidereal chart derivation, small-body/star astrocartography admission, and rendering support.

### Validation
- This release expands public transport, facade, standards, and documentation surfaces. The changes are additive and route-supporting; no intentional breaking public API changes were made.

## [3.2.4] - 2026-06-08

### Fixed
- **Release Lineage**: Reconciled the `v3.2.1` release branch into `main` so the release tag is contained in current history.
- **House Boundary Membership**: Preserved the documented half-open interval rule for `assign_house()`, so longitudes strictly below a closing cusp remain in the prior house while exact cusp hits enter the opening house.
- **Package Data Policy**: Made wheel builds obey the declared package-data policy so `.bsp` kernels are not silently bundled into PyPI artifacts.
- **Version Truth**: Aligned runtime metadata and release-facing doctrine tests with the `3.2.4` package version.

## [3.2.3] - 2026-05-30

### Added
- **Primary Directions REST Surface (P8-14)**: Completed the dedicated per-significator condition surface with a first-class typed `PrimaryDirectionsConditionResponse`, exposing `evaluate_primary_direction_condition` results through the `/profile` endpoint when `include_condition=true`.
- **Policy Ergonomics**: Extended conventional time-key derivation (`_get_chosen_key`) to all seven supported presets in the primary directions router, with explicit client key override always taking precedence.

### Changed
- Improved hardening and documentation around combined policy + submitted-arcs + enrichment paths in the primary directions transport layer (P8-14). Remaining 422 cases on the richest combinations are now explicitly documented rather than masked.

## [3.2.2] - 2026-05-23

### Added
- **High-Latitude House Solver**: Added experimental branch-aware Placidus solver (`experimental_placidus`) to search for unique ordered cusp cycles under polar conditions.
- **Supplemental Kernel Diagnostics**: Enhanced engine initialization to handle optional supplemental kernels and report missing ones gracefully.

## [3.2.1] - 2026-05-18

### Fixed
- **Adversarial House Singularities**: Corrected coordinate normalization at 360-degree bounds, zero-vector inputs, and resolved julian day/SPK evaluation edge cases (DEF-004/005/006 and TDF-001/002/003).

## [3.2.0] - 2026-05-15

### Added
- **Native Planetary Evaluator**: Introduced C++ `NativePlanetaryEvaluator` executing center chaining, rotation matrix operations, and light-time iterations natively.
- **SPK Kernel Compiler (GUI)**: Added Tkinter-based custom SPK Type 13 builder utility (`moira-daf-writer`).
- **Aspect Properties**: Added `is_partile` and `is_platic` properties to `AspectData`.
- **Zodiacal Helpers**: Added `house_of` function in `moira.houses`.
- **Sovereign Shards**: Bundled Git LFS-tracked Type 13 asteroid kernels (`sb441_type13`) for license-independent asteroid fleet calculations.

### Changed
- **Asteroid Pipeline**: Routed asteroid evaluations through the shared apparent reduction pipeline (`_apparent_geocentric_ecliptic`).

## [3.1.0] - 2026-05-10

### Added
- **Native House Engine**: Integrated C++ native house system engine bindings.

## [3.0.0] - 2026-05-08

### Changed
- **Immutable Result Semantics**: Frozen dataclass structures across all primary coordinate and chart outputs to enforce immutability.

## [2.2.0] - 2026-05-04

### Added
- **Sovereign Star Registry**: Full implementation of a license-independent, Gaia DR3-anchored registry of 1,809 named stars with sub-arcsecond epoch propagation.
- **Harmograms Engine**: Mathematically explicit research engine for planetary intensity spectra (Strata H1-H5), including zero-Aries parts and spectral projection.
- **Astrocartography (ACG)**: Planetary lines (MC, IC, ASC, DSC) and zenith-nadir calculations with full topocentric support.
- **Multiple Star Systems**: Keplerian orbital mechanics for visually resolvable binaries (Sirius AB, Alpha Centauri AB) across VISUAL, WIDE, SPECTROSCOPIC, and OPTICAL types.
- **Solar/Lunar Eclipse Cartography**: Besselian sample-based shadow band and contour extraction.
- **Void of Course Moon**: Integrated window detection and last-aspect analysis.
- **Jones Chart Shapes**: Automatic temperament type classification (all 7 Jones shapes).

### Changed
- **Facade Refactor**: Introduced `CoreFacadeMixin` and a unified constants library to modularize astronomical calculations.
- **Registry Performance**: Optimized star lookup speeds through binary-mapped substrate headers.

## [2.1.3] - 2026-04-25

### Added
- **Galactic Porphyry Houses**: Implemented the Galactic Porphyry house system with tests.
- **Triplicity Backend**: Added the triplicity computation backend with tests and documentation.
- **Electional Scoring**: Added scoring for electional windows with refined boundary handling.
- **Facade Mixins**: Introduced internal facade mixins (kernel, predictive, relationships, spatial, special topics).
- **Docstring Governance**: Added docstring-governance tests and behavior-preservation checks.

### Changed
- **Placidus Cusps**: Enhanced Placidus cusp calculation with a Newton-Raphson solver.
- **APC Houses**: Completed the APC primary-source re-derivation and oracle campaign.
- **Delta T Hybrid Model**: Refined physical Delta T accuracy and uncertainty; added tests.
- **SPK Reader**: Refactored SPK reader integration onto the KernelReader protocol.

### Fixed
- **README**: Corrected the DOI badge link format.

## [2.1.2] - 2026-04-16

### Changed
- **Code Cleanup**: General code and test cleanup across modules.

## [2.1.1] - 2026-04-16

### Added
- **Swiss Ephemeris Attribution**: Added source attribution for Swiss Ephemeris-derived code in `houses.py`.

## [2.1.0] - 2026-04-16

### Added
- **Traditional Dignities**: Complete Hellenistic and Medieval dignity suite including Sect, Hayz, Domicile, Exaltation, Triplicity, Terms, and Face.
- **Predictive Techniques**: High-fidelity implementations of Firdaria, Zodiacal Releasing (Valens method), and Annual/Monthly Profections.
- **Vedic Suite**: Comprehensive Jyotish tools including Vimshottari Dasha, Varga/divisional charts (D9, D10, D12, etc.), Shadbala, Ashtakavarga, and Panchanga.
- **Longevity Engine**: Hyleg and Alcocoden calculation with explicit planetary condition profiling.
- **Ayanamsa Systems**: Implementation of 40+ sidereal systems including star-anchored "True" ayanamsas.
- **Primary Directions**: Placidus semi-arc and mundane directions with speculum computation.
- **Heliacal Phenomena**: General visibility surface (V5) for rising/setting, acronychal events, and lunar crescent visibility.
- **Fixed Star Lore**: Integration of 499 Arabic Parts (Lots) and 36 Hermetic decans with ruling stars.

## [2.0.4] - 2026-04-15

### Added
- **Comet SPK Kernel Builder**: Added a script to build comet SPK kernels from JPL Horizons data.

### Changed
- **License Remediation**: Refined the license-remediation log and removed Swiss Ephemeris references from documentation.

## [2.0.3] - 2026-04-10

### Changed
- **Release Maintenance**: Version bump to 2.0.3 (release/CI maintenance; no distinct runtime changes).

## [2.0.2] - 2026-04-10

### Fixed
- **CI Hardening Gate**: Stabilized the hardening gate so it runs without kernels.

## [2.0.1] - 2026-04-10

### Fixed
- **CI Workflows**: Fixed acceptance and hardening workflow failures.

## [2.0.0] - 2026-04-10

### Added
- **Phase α Accuracy Certification**: Transition to a sub-arcsecond accurate substrate grounded in IAU ERFA/SOFA standards.
- **JPL DE441 Support**: Integration of high-precision long-term planetary ephemerides.
- **IAU 2006 Standards**: Implementation of the full IAU 2000A/2006 precession and nutation models.
- **Relativistic Reduction Pipeline**: Geometric positions corrected for light-time, gravitational deflection, annual aberration, and frame bias.
- **Unified Facade**: Introduction of the `Moira` class and `Chart` objects as the stable public surface.

## [1.2.1] - 2026-04-06

### Fixed
- **Facade Bugs**: Fixed latent facade bugs.

### Changed
- **Galactic Positions**: Refactored galactic position calculation to convert Julian date from UT.

## [1.2.0] - 2026-04-06

### Added
- **Classical Framework Modules**: Added the essentials, classical, and predictive astrology framework modules.
- **Quadrant / Huber / Manazil**: Added Rudhyar quadrant emphasis, the diurnal quadrant framework, the Huber engine, and the Manazil engine, with tests.
- **API Drift Guards**: Added public-API drift tests and facade duplicate-entry detection scripts.
- **Eclipse Convenience**: Added a module-level `next_solar_eclipse_at_location` wrapper.

### Changed
- **Kernel Safety**: Improved error handling in `daf_writer` and hardened `download_kernels`.

## [1.0.3] - 2026-04-05

### Added
- **Synodic Phase Detection**: Added phase detection for synodic phases.
- **Dispositorship**: Added modern and multi-doctrine dispositorship foundations and handling.
- **Kernel Management GUI**: Added a Tkinter kernel-management GUI and auto-discovery of planetary kernels.
- **Apparent Magnitude**: Added apparent-magnitude calculations with tests.
- **Repository Hygiene**: Added issue/PR templates and fixed cross-repo pytest collection bleed.

### Changed
- **Ephemeris Handling**: Refactored ephemeris handling and expanded kernel documentation.

_(Version 1.0.2 was skipped.)_

## [1.0.1] - 2026-04-01

### Fixed
- **Kernel Download Links**: Corrected the JPL DE441 kernel download links in the README and `download_kernels.py`.

### Changed
- **README**: Updated to reflect stable status and improved kernel handling.

## [1.0.0] - 2026-04-01

### Added
- **Initial Stable Release**: Core planetary positions, house systems (17 systems), and zodiacal aspects.
- **Kernel Management**: Integrated CLI and GUI tools for JPL kernel acquisition and configuration.

## [0.4.0] - 2026-03-27 — ACCIDENTAL TAG

- This tag was cut from a commit reporting "No code changes detected; skipping commit" and is out of sequence with the surrounding `0.1.x` development line. It introduced no changes and should be treated as an accidental tag; recorded here only for provenance.

## [0.1.7] - 2026-04-01

### Added
- **Kernel Path Resolution**: Added kernel path resolution and download functionality.

### Changed
- **Delta T**: Delta T refinements.

## [0.1.6] - 2026-03-30

- Release/version marker tagged immediately after 0.1.5 with no distinct code changes.

## [0.1.5] - 2026-03-30

### Added
- **Primary Directions Subsystem**: Added the primary-directions subsystem — roadmap, doctrine, core classes, presets, and Placidus rapt-parallel logic — with tests.
- **Physical Delta T**: Added planetary, stellar, and physical Delta T modules, including a physics-based hybrid computation with OAM/AAM proxy data and validation.

## [0.1.4] - 2026-03-27

### Added
- **Star Catalog**: Added a comprehensive star catalog with Gaia DR3 integration and constellation-specific APIs.
- **Egyptian Bounds**: Added the Egyptian bounds subsystem with tests.
- **Variable-Star Condition Profile**: Added `VarStarConditionProfile` and related void-of-course snapshots.

### Changed
- **Dependency Removal**: Removed executable dependence on Gaia loaders and Swiss star files; constellation modules now resolve by star name.
- **Corrections**: Enhanced atmospheric refraction and geocentric corrections.

## [0.1.3] - 2026-03-25

### Added
- **Multi-Body Deflection & Refraction**: Enhanced gravitational deflection with multi-body support and added atmospheric refraction.
- **Void-of-Course Tests**: Added comprehensive void-of-course tests covering all VALIDATION CODEX rules.

### Changed
- **Performance**: Added NumPy support for rotation-matrix composition; improved lazy loading and chart calculation.

## [0.1.2] - 2026-03-24

### Added
- **NumPy Nutation Acceleration**: Added NumPy acceleration for nutation calculations.

### Changed
- **Packaging**: Configured the PyPI publishing workflow and set the package name to `moira-astro`.

_(Version 0.1.1 was skipped.)_

## [0.1.0] - 2026-03-24

### Added
- **Initial Public Release**: First public release of the Moira astronomy-first astrology engine, establishing the public API and foundational modules (orbits, stars, planets, phenomena).
- **Gaia DR3 Integration**: Added Gaia DR3 star-catalog download and processing and the Light Box Doctrine for transparent computation.
- **Core Subsystems**: House systems, parans, synastry, void-of-course Moon, variable stars, and an eclipse catalog, with extensive unit and integration tests.
- **Packaging**: GitHub Actions workflow for PyPI publishing.

---

_Entries for versions 0.1.0 through 2.1.3 (and 3.4.0) were reconstructed from git commit history and may be less detailed than contemporaneously written entries. Version tags 0.4.0 and 0.1.6 are recorded as accidental/marker tags._
