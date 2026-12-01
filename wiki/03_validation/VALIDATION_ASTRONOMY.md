# Astronomy Validation: Methods, Results, and Limits

**Version:** 2.3

**Date:** 2026-12-01

**October calculation baseline:** Moira 6.11.1 at `b5bc031b2085621aa2d21179ea3f6b128945279a`

**December planetary baseline (Sections 5.2–5.3):** Moira 6.15.0, published Windows wheel

**Eclipse Stage 7 generating revision (Section 6.1):** `b6d2ad89ef38f88ca71d03bc50f5a9543d465150`

**October and December planetary runtime:** Python 3.14.8

**Fixed-star baseline (Section 8):** `ff97e87`

**Previous revision:** 2.2, 2026-10-29

**Planetary kernel:** JPL DE441

**Overall status:** partially validated; every result below is product-specific

## Abstract

Moira does not have one universal astronomy-accuracy number. Its astronomy
layer contains different products—reference-frame transformations, planetary
places, event searches, eclipse circumstances, occultation paths, rise/set
times, and visibility models—and each product has its own authority, frame,
time scale, correction regime, corpus, and acceptance envelope.

The strongest current numerical results are:

- The December 1 Moira 6.15.0 rerun passed all 120 apparent geocentric
  major-body comparisons against JPL Horizons. The maxima were
  `0.244422 arcsecond` and `0.587 m`, against gates of `0.35 arcsecond`
  and `0.1 km`.
- The same rerun passed all 80 geometric ICRF vector comparisons against
  JPL Horizons. The largest vector residual was `0.983 mm`, and the largest
  angular-equivalent residual was `8.20e-11 arcsecond`, against gates of
  `0.01 km` and `0.001 arcsecond`.
- IAU 2006/2000A frame and Earth-rotation functions agree with their matching
  ERFA functions within `0.001 arcsecond` across the declared test epochs.
- Lunar orientation matches five JPL Horizons geocentric/topocentric cases at
  the declared `0.001 degree` surface and `0.002 degree` axis gates
  (`0.02 degree` for Horizons' rounded bright-limb angle), while three rounded
  NASA SVS holdouts pass `0.01 degree` after applying SVS's distinct
  J2000-north convention.
- Fixed-star space motion agrees with ERFA `pmsafe` for all 1,809 catalog
  stars within `0.01 arcsecond` at 1800 and 2200 (worst `0.0048 arcsecond`),
  and the apparent place agrees with ERFA `apcg`/`atciq` within
  `0.001 arcsecond` (worst `0.00014 arcsecond`). Sirius A and α Centauri A
  and B follow their published orbits, checked against orbit catalogs, HST,
  ALMA, and Hipparcos measurements.
- Eclipse Stage 7 accepted five-millennium catalogs with 11,898 native
  solar, 12,068 native lunar, and 12,069 NASA-compatible lunar events. For
  the 92 selected solar events, the widest certified geographic-width
  interval returned by the evidence API spanned less than `0.942 km`.
- NASA/GSFC, JPL Horizons, IOTA, USNO, and source-specific visibility corpora
  validate additional named eclipse, occultation, rise/set, and visibility
  slices.

The two planetary suites now enforce exact target identity and exact
ephemeris-epoch identity. Older planetary residuals that mixed planet centers
with system barycenters or sent a different time basis to Horizons are retired
and are not evidence about Moira's accuracy.

## 1. How to read this paper

The word **validated** means only that a named product satisfied a named gate
over a named corpus. It does not mean every body, epoch, observer, kernel, or
public API route has the same error bound.

Every quantitative claim should answer these questions:

1. What object was compared?
2. Which authority or independent evidence governed that object?
3. What body identity, origin, frame, time scale, and correction regime were
   used?
4. How many cases were exercised?
5. What units and acceptance threshold were enforced?
6. What remains outside the claim?

If one of those answers is absent, the statement is not a complete accuracy
claim.

### 1.1 Evidence classes

| Evidence class | What it establishes | What it does not establish |
|---|---|---|
| Authority validation | Agreement with a product-relevant primary standard or publication under matched semantics | Accuracy outside the named corpus or the authority's own model |
| Cross-model comparison | A bounded difference between two explicitly different models | Same-model parity or a physical uncertainty estimate |
| Cross-engine corroboration | Agreement with another implementation | Primary scientific authority |
| Physical or structural invariant | Required geometry, ordering, continuity, conservation, or topology | External numerical accuracy by itself |
| Regression evidence | A result remains stable after it has been admitted | Independent truth |
| Native/Python differential | Two implementations of the same admitted computation agree | A second scientific oracle |
| Release-artifact evidence | A named artifact installs and reproduces its declared checks | Publication, deployment, or downstream adoption |

An acceptance threshold is a test gate, not automatically an uncertainty bar.
Catalog rounding, model-basis differences, source resolution, numerical search
tolerances, atmosphere variability, and observational uncertainty remain
separate quantities.

## 2. System under test and reproducibility

The October validation baseline was run on 2026-10-28 against Moira 6.11.1 at
calculation baseline `b5bc031`, using Python 3.14.8 and the discovered DE441
resource with downloads disabled, `MOIRA_TEST_MODE=1`, and
`MOIRA_STRICT_KNOWN_ISSUES=1`. The repository's `tests/KNOWN_ISSUES.yml`
contained no active entries. The engine checkout carried unrelated
uncommitted horary work that none of the suites below import.

Revision 2.1 incorporated four engine changes to reported quantities and
comparison contracts:

- `690359d` corrects the IAU 2006 Fukushima-Williams `gamma_bar` coefficient
  and preserves SPK record time, and corrects the TT/TDB epoch sent to
  Horizons by the geometric vector suite (Section 5.3);
- `0b7d739` corrects observer polar motion and stellar aberration;
- `29965ae` evaluates SPK Chebyshev segments record by record; its
  differential is bit-identical to whole-segment evaluation; and
- `b350715` finds orb windows narrower than the timing scan step.

The October offline run of the suites then named in the paper, with live cases
deselected, collected 777 tests: 773 passed, 3 were skipped and 1 failed. The
failure is
`test_orbital_elements_kernels.py::test_packaged_twenty_five_asteroids_have_strict_receipted_elements`:
the test admits only the `moira-asteroids@2026.10.10.1` release, while this
machine has `moira-asteroids@2026.09.18.1` installed. The same resource
mismatch skips the Halley and Encke current-solution holdouts. It predates
these engine commits (it is the asteroid-admission case listed in
[the 2026-10-27 repair receipt](PRECESSION_SPK_PRECISION_REPAIR_2026-10-27.md))
and is a local-resource gap, not a numerical residual; it was not suppressed.

Later the same day, the admitted `moira-asteroids@2026.10.10.1` release was
installed. Its 40 rebuilt shards and its metadata came from the public
archive. Its other 409 shards are byte-identical to the `2026.09.18.1` release
and were reused. `verify_release` accepted every byte. With that release
installed:

- the 25-asteroid check passes;
- the release-bound full-catalog suites now run and pass: finite receipted
  elements and geometric nodes for all 11,720 bodies, plus the 203-case
  asteroid apparent-position fixture; and
- the six September 28 catalog holdouts (Ceres, Hektor, Atira, Apophis,
  1P/Halley, 2P/Encke) were at first skipped.

They skipped because their admission record binds them to the older
`2026.09.18.1` asteroid and `2026.07.28.1` comet releases, and only one
release can serve a given body. On 2026-10-29 a successor admission re-admitted
the four asteroid holdouts on `2026.10.10.1`, and a second successor admitted
the two comet holdouts on `moira-comets@2026.10.10.1` against freshly frozen
Horizons records. All six passed on those releases. Section 5.6 also records
the December 1 asteroid successor admission on `2026.11.24.1`.
The regression tests added by the four commits pass (77 passed, 6 skipped as
out of scope by their own declarations).

Revision 2.2 added Section 8, the fixed-star account. Its evidence was run on
2026-10-29 at `ff97e87`, which carries four fixed-star commits after
`b5bc031`: `c1f45ca` (one shared space-motion core and per-row reference
epochs), `38cfe6e` (catalog radial velocities), `59e5a02` (named position
products and one shared Earth stage), and `ff97e87` (binary components on
their orbits).

Revision 2.3 adds the November 18 eclipse acceptance, the December 1 live
Horizons planetary results, and the December 1 asteroid successor
admission. The planetary run used the published Moira 6.15.0 Windows wheel
with DE441 and Python 3.14.8. It applied the existing assertions to 20 live
discrete `TLIST` queries, one per target for each product, and confirmed the
four reported maxima with individual requests. A source-checkout replay at
`f912079a` reproduced all 200 residual rows from the same responses. The
dated receipt records the release, kernel, time scales, per-case residuals,
and executed test paths. [December planetary receipt](../../tests/artifacts/oracle/planetary_horizons_validation_2026-12-01.json)

DE441 is the kernel used for the numerical results in this paper. Moira can
open other compatible SPK kernels, but this paper does **not** transfer the
DE441 residuals to DE430, DE440, or any other kernel without a separate run.

The test environment distinguishes three kinds of evidence:

- **Live external comparisons** query an authority such as JPL Horizons and
  require the explicit `external_network` test boundary.
- **Frozen authority fixtures** retain source URLs, query semantics,
  retrieval dates, units, and tolerances so the admitted comparison can run
  offline.
- **Internal invariants and regressions** require no external network and are
  never relabelled as external truth.

The calculation path under test is the Python-governed engine with its required
native computational substrate. Native/Python agreement is reported only
where a dedicated differential exists; it is not assumed for every product.

## 3. Results at a glance

| Product | Evidence and corpus | Enforced gate | Claim status |
|---|---|---|---|
| IAU frames and Earth rotation | Official SOFA C 2023-10-11 frame fixture plus secondary ERFA parity | Matrix-specific binary64 gates | Authority-validated on the named epochs and declared frame-router boundaries |
| Apparent geocentric major bodies | JPL Horizons; 10 targets × 12 epochs = 120 | `<= 0.35 arcsecond`, `<= 0.1 km` | December maxima of `0.244422 arcsecond` across reduction models and `0.587 m` in same-target, same-epoch distance |
| Geometric geocentric major-body vectors | JPL Horizons; 10 targets × 8 epochs = 80 | `<= 0.001 arcsecond`, `<= 0.01 km` | December maxima of `8.20e-11 arcsecond` angular-equivalent and `0.983 mm` in matched DE441 ICRF vectors |
| Topocentric apparent RA/Dec | JPL Horizons; 18 cases | Per-case RA `15–30 arcseconds`, Dec `4–12 arcseconds` | Authority-validated on the named sites/epochs; not an azimuth/altitude claim |
| Osculating orbital elements | Frozen exact-JDTDB JPL Horizons VECTORS and ELEMENTS; 4 calibration, 7 planet holdout, 6 current-catalog holdout cases | Exact-kernel gates from `2e-14` to `5e-10 degree`; sampled-catalog product gates from `1e-5 AU` to `0.05 degree` | Four asteroid holdouts passed on `2026.11.24.1` on 2026-12-01; two comet holdouts passed on `2026.10.10.1` against the October fixture. The October 11,720-body runtime inventory passed on the two `2026.10.10.1` releases (Section 5.6). |
| Heliocentric distance extrema | JPL Horizons vectors; 8 bodies | `<= 1 day`, `<= 3e-4 AU` | Authority-validated for the next local extrema in each case |
| Asteroid apparent ecliptic positions | Frozen JPL Horizons fixture; 203 cases, 61 bodies | `0.5 arcsecond` default; four named TNO exceptions at `1.5` or `5.0 arcseconds` | Product-specific authority fixture; not the planetary threshold |
| Delta T policies | Source-priority, continuity, policy, and compatibility tests | Product-specific invariants and source envelopes | Documented/partially validated; no universal Delta-T accuracy claim |
| Lunar orientation and libration | Native/SPICE matrices, JPL Horizons quantities 14-17, NASA SVS 2026 hourly data | Matrix `<= 3e-12`; Horizons surface `<= 0.001 degree`, axis `<= 0.002 degree`, rounded bright-limb `<= 0.02 degree`; SVS `<= 0.01 degree` | Authority-validated on two calibration and six disjoint holdout cases, including one topocentric site |
| Solar and lunar eclipses | NASA/GSFC catalogs and detailed products, plus Stage 7 five-millennium catalogs and selected geometry proofs | Product-specific classification, time, coordinate, and topology gates | 1901–2100 NASA completeness check and three accepted Stage 7 model catalogs. Section 6.1 reports the catalog counts and selected width enclosures. |
| Lunar occultations | JPL Horizons, IOTA, LOLA, cached Swiss cases, and invariants | Product-specific time/path/topography gates | Mixed authority, corroboration, and invariant evidence |
| Fixed-star space motion | ERFA `pmsafe`; all 1,809 catalog stars at 1800 and 2200, plus 4 anchor stars at 7 epochs over 1000-3000 | `<= 0.01 arcsecond`; anchors `<= 0.0004 degree` | Authority-validated straight-line motion; the second-order light-time term is declared (Section 8.2) |
| Fixed-star apparent place | ERFA `apcg` with Moira's DE441 Earth state, then `atciq`; 12 stars × 6 epochs = 72 | `<= 0.001 arcsecond` | Authority-validated stage 2 (parallax, light deflection, aberration) |
| Binary-star components | ORB6, Bond et al. 2017 HST, Akeson et al. 2021 ephemeris and ALMA, Hipparcos | Per-check gates, Section 8.4 | Authority-validated for Sirius A, α Cen A and α Cen B only |
| Rise, set, and transit | Four frozen JPL Horizons cases plus USNO checks | `<= 2 seconds` on the Horizons corpus | Authority-validated on the named bodies/sites/windows |
| Yallop lunar criterion | Yallop 1997 Table 4; 295 rows | `q`- and boundary-family gates | Criterion validation, not guaranteed human sighting |
| Physical point-source visibility | Independent equations, libRadtran holdouts, external event goldens, invariants | 16-cell release matrix; 12 timed cells within `60 seconds` | Admitted only inside the declared clear-sky model and data-pack domain |

## 4. Reference frames, Earth rotation, and time

### 4.1 ERFA/SOFA-aligned functions

`tests/integration/test_erfa_validation.py` compares Moira with the matching
ERFA functions for:

- Gregorian/Julian calendar identity at two BCE anchors;
- Greenwich Mean Sidereal Time (`erfa.gmst06`);
- Earth Rotation Angle (`erfa.era00`);
- IAU 2006 mean obliquity (`erfa.obl06`);
- IAU 2000A nutation with IAU 2006 adjustment (`erfa.nut06a`);
- IAU 2006 precession (`erfa.pmat06`);
- the combined precession-nutation matrix (`erfa.pnm06a`);
- true obliquity; and
- Greenwich Apparent Sidereal Time.

Most comparisons use 12 epochs from 500 BCE through 2100 CE and enforce
`< 0.001 arcsecond`. Full `erfa.gst06a` GAST parity is separately enforced at
eight modern epochs from J1500 through J2100.

Since `690359d`, the Fukushima-Williams precession angles use the IAU 2006
bias-inclusive `gamma_bar` linear coefficient `10.556378 arcsecond` per
century in the Python, native and interval-frame paths.
`tests/unit/test_precession_fw06_precision.py` checks it against ERFA and an
exact-rational reference; the measurement is recorded in
[the 2026-10-27 repair receipt](PRECESSION_SPK_PRECISION_REPAIR_2026-10-27.md).
Since `0b7d739`, the observer station is carried from ITRS to TIRS with the
transpose of the polar-motion matrix, as in ERFA `pvtob`, and the occultation
star ray receives diurnal aberration. `tests/integration/test_polar_motion_erfa.py`
and `tests/unit/test_occultation_observer_motion.py` compare these stages with
ERFA `pom00`, `pvtob` and `ab`; see
[the observer-motion receipt](observer_motion_precision_2026_10_27.md). Both
groups pass on this revision's baseline.

Before J1000, Moira's equation-of-equinoxes construction and ERFA's
equation-of-origins construction can differ by about `1.1 arcseconds`. That is
a declared model-basis difference. It is not described as ERFA parity, and it
is not dismissed merely because historical Delta T may be larger.

### 4.2 Time-scale boundaries

Moira keeps civil or caller-facing time separate from ephemeris time. Tests
bind astronomy calculations to the reader that supplies the relevant
ephemeris clock, and external comparisons send the resulting epoch with an
explicit Horizons time type.

Orbital Core Stage 1 makes the SPK boundary explicit: public reader methods
accept TT, convert exactly once with the official NAIF `naif0012.tls` implicit
TDB-minus-TT equation, and pass only TDB to raw segment evaluation. The frozen
time fixture records the NAIF source URL, 5,257-byte artifact and SHA-256
`678e32bdb5a744117a467cd9601cd6b373f0e9bc9bbde1371d5eee39600a039b`.
Round trips are bounded to one binary64 ULP and strict orbital results expose
both numerical epochs and the conversion receipt.

The principal Delta-T policies are:

| Policy | Intended use |
|---|---|
| `hybrid` | Default source-priority table/scenario policy |
| `physical` | Explicit source-priority/scenario surface with uncertainty and accounting vessels |
| `nasa_canon` | Compatibility with NASA eclipse-publication conventions |
| `fixed` | Controlled sensitivity and reproducibility experiments |

### 4.3 Lunar orientation and libration

`tests/integration/test_lunar_orientation_spice_oracle.py` compares the native
binary-PCK type-2 evaluator and the composed
`J2000 -> MOON_ME_DE440_ME421` matrix with `spiceypy.pxform`. The five epochs
include the PCK coverage endpoints and the shared segment boundary. The
maximum permitted matrix-element residual is `3e-12`; SPICE is test-only and
is not part of the production computation.

`tests/integration/test_lunar_orientation_authority.py` separates calibration
from holdout evidence. The two-case Horizons calibration contains an Earth
geocentre query and a WGS-84 New York observer query. Three disjoint
geocentric dates are retained as Horizons holdouts. Quantities 14 through 17
govern sub-observer and subsolar longitude/latitude, apparent subsolar-point
position angle (the bright limb), and apparent north-pole position angle.
Surface coordinates must agree within `0.001 degree`; the north-pole angle
uses a `0.002 degree` gate, which covers the measured true-of-date reduction
difference. Horizons rounds the bright-limb value to `0.01 degree`, so its gate
is `0.02 degree`.

Three further hourly cases come from NASA SVS's 2026 Moon Phase and Libration
JSON. Surface coordinates and the converted axis angle must agree within
`0.01 degree`. SVS defines `posangle` against J2000 celestial north, whereas
Moira's public value and Horizons quantity 17 use true-of-date north. The test
therefore derives a J2000-basis diagnostic from the same lunar pole; it does
not compare unlike angle conventions directly.

All fixtures retain source URLs, query quantities or source-asset identity,
retrieval time, byte length, SHA-256, and explicit longitude/position-angle
conventions. The separate acquisition script is
`scripts/build_lunar_orientation_authority_fixtures.py`. These results cover
the named 2026 cases and admitted DE440/DE441 resource identities; they are
not a universal error bound for every epoch in the PCK coverage interval.

`tests/integration/test_delta_t_hybrid.py` and
`tests/integration/test_delta_t_model_comparison.py` enforce policy routing,
source-priority identity, continuity, finite extrapolation behavior, and the
distinction between the canonical and physical paths. Those tests do not use a
fabricated Horizons or IERS fixture and do not claim one universal historical
Delta-T error.

For ancient eclipse comparisons, NASA catalog TT and Moira TT retain their own
declared Delta-T bases. The `360-second` ancient gate is a cross-authority
regression envelope, not an estimate of ancient timing uncertainty.

## 5. Planetary and small-body validation

### 5.1 Target identity is part of the result

The DE441 routes exposed by Moira do not all terminate at planet centers. The
Horizons target must match the final SPK target exactly:

| Moira body | Horizons target used in the major-body suites |
|---|---|
| Sun | `10` — Sun center |
| Moon | `301` — Moon center |
| Mercury | `199` — Mercury center |
| Venus | `299` — Venus center |
| Mars | `4` — Mars system barycenter |
| Jupiter | `5` — Jupiter system barycenter |
| Saturn | `6` — Saturn system barycenter |
| Uranus | `7` — Uranus system barycenter |
| Neptune | `8` — Neptune system barycenter |
| Pluto | `9` — Pluto system barycenter |

Both major-body test files contain an executable identity assertion against
`NAIF_ROUTES`. A comparison to `499`, `599`, or another planet center would be
a different product and cannot be mixed into these residuals.

### 5.2 Apparent geocentric positions

**Test:** `tests/integration/test_horizons_planet_apparent.py`

**Corpus:** 10 bodies × 12 epochs from 1900-01-01 through 2025-09-01

**Origin:** geocentric

**Moira reduction:** ICRF geometry reduced with IAU 2006 precession and IAU
2000A nutation

**Horizons product:** Earth-based apparent RA/Dec and range, quantities 2 and 20

**Epoch contract:** reader-bound ephemeris JD sent as discrete `TLIST` with
`TIME_TYPE=TT`

All 120 December cases passed the angular separation gate of
`0.35 arcsecond` and the distance difference gate of `0.1 km`.

| Recorded maximum | 2026-10-28, Moira 6.11.1 | 2026-12-01, Moira 6.15.0 |
|---|---|---|
| Angular separation | `0.244422 arcsecond`, Moon, 1900-01-01 | `0.244422 arcsecond`, Moon, 1900-01-01 |
| Distance difference | `15.717 m`, Mercury, 1950-06-15 | `0.587 m`, Mercury, 2025-09-01 |

Revision 2.0 recorded `0.277781 arcsecond` (Saturn system barycenter, 1900)
and `0.066846 km` (Mercury, 1933) on 2026-08-13. The gates are unchanged; the
lower maxima follow the corrected precession coefficient and SPK record time
and a later Horizons service state, and are not separated between those
causes here.

The angle compares two reduction models. Moira uses IAU 2006/2000A
true-of-date reduction. Horizons apparent quantity 2 uses its EOP-corrected
IAU 1976/1980 true equator and equinox of date. The distance comparison
holds target and epoch fixed. The two dates record the engine and Horizons
service as tested on each run. [JPL Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html)

### 5.3 Geometric ICRF vectors

**Test:** `tests/integration/test_horizons_planet_vectors_wide.py`

**Corpus:** 10 bodies × 8 epochs from 1800-06-24 through 2150-01-01

**Product:** geometric, uncorrected geocentric ICRF vectors

**Horizons correction:** `VEC_CORR=NONE`

**Epoch contract:** Moira's reader receives TT and converts it to TDB once at
the SPK boundary; Horizons receives that same converted TDB instant as a
discrete `TLIST` with `TIME_TYPE=TDB`

All 80 December cases passed the angular-equivalent gate of
`0.001 arcsecond` and the absolute vector difference gate of `0.01 km`.

| Recorded maximum | 2026-10-28, Moira 6.11.1 | 2026-12-01, Moira 6.15.0 |
|---|---|---|
| Angular-equivalent residual | `0.000021255 arcsecond`, Moon, 2150-01-01 | `8.20e-11 arcsecond`, Saturn system barycenter, 2150-01-01 |
| Euclidean vector residual | `2.472 m`, Mercury, J2000 | `0.983 mm`, Neptune system barycenter, 1950-06-15 |

The angular equivalent is the arcsine of the Euclidean vector residual
divided by the Moira range, expressed in arcseconds. It includes radial
residuals. Horizons identified both Earth and every target as DE441 in the
December run, so these figures quantify matched-kernel agreement at the
sampled epochs. [December planetary receipt](../../tests/artifacts/oracle/planetary_horizons_validation_2026-12-01.json)

Revision 2.0 sent the unconverted TT value to Horizons labelled as TDB, a
difference of up to about `1.7 milliseconds` in epoch. Its maxima
(`0.000021829 arcsecond`, `0.002937 km`) were measured under that mismatch
and are retired.

This isolates target and vector geometry. Orbital Core Stage 1 separately
locks the public-TT/private-TDB conversion and compares strict orbital states
at an identical frozen JDTDB instant; the older vector corpus is no longer
used as evidence for the clock boundary.

### 5.4 Retired planetary results

Earlier versions of this report published apparent residuals of
`0.577850 arcsecond / 1684.977 km` and vector residuals of
`0.762685 arcsecond / 10201.934 km`. Those comparisons mixed Moira
system-barycenter routes with Horizons planet centers and did not hold the
ephemeris epoch contract constant. They are comparator-contract defects, not
measurements of DE441 or Moira, and must not be reused.

### 5.5 Topocentric sky positions

`tests/integration/test_horizons_sky.py` contains 18 live Horizons cases for
the Sun, Moon, Mercury, Venus, Mars, Jupiter, Saturn, and Pluto at Greenwich
and New York epochs. It compares topocentric apparent right ascension and
declination. Per-case gates range from `15–30 arcseconds` in right ascension
and `4–12 arcseconds` in declination.

All 18 cases pass in the isolated live run of 2026-10-28, after the observer
polar-motion correction of `0b7d739`.

The current test does not assert its stored azimuth and altitude tolerances.
Therefore this section makes no azimuth/altitude parity claim from that file.

### 5.6 Osculating elements and distance extrema

Orbital Core Stage 1 uses three disjoint, frozen JPL Horizons corpora generated
with exact `TLIST` JDTDB and explicit `TIME_TYPE=TDB` for both uncorrected ICRF
VECTORS and J2000-ecliptic ELEMENTS:

- four calibration cases: Mercury, Earth, Jupiter, and Earth-centered Moon;
- seven planet holdouts: Venus, EMB, Mars, Saturn, Uranus, Neptune, and Pluto;
- six catalog holdouts: Ceres, Hektor, Atira, Apophis, 1P/Halley, and 2P/Encke.

`tests/integration/test_orbital_elements_kernels.py` proves raw state, TT-wrapper,
element, gravity, time, frame, and source-receipt parity against the installed
kernel subset. Planet state coordinates are gated at `1e-5 km`; tight
field-specific element gates range from `2e-14` for eccentricity to
`5e-10 degree` for angles. `tests/integration/test_horizons_orbits.py` retains
an isolated live-primary drift audit and never rewrites accepted fixtures.

Orbital Core Stage 2 replaces the older sampled-distance comparison with a
frozen official JPL Horizons passage corpus and an isolated live-primary drift
audit. Horizons requests use geometric uncorrected ICRF VECTORS, exact TDB
epochs, and radial velocity `dot(r, v) / |r|`; sign crossings are refined and
confirmed by distances on both sides. The frozen planet gates are `1e-4 day`
for event time and `1e-9 AU` for distance. The disjoint calibration/holdout set
covers Mercury through the Pluto system, Earth versus the Earth-Moon
barycenter, Eros, Chiron, 1P/Halley in 2061, 2P/Encke, Sedna near its 2076
pericenter, and Eris near its 2257 pericenter.

Deterministic synthetic tests separately cover forward/reverse and exact-start
inclusion, explicit windows, flat radius, initially hyperbolic motion, fixed
evaluation budget, route gaps, an admitted continuous seam with an extremum
on the seam, and a rejected discontinuous seam. Real DE441 checks prove TT in
legacy `DistanceExtremes`, verified inverse UT1 in `PhenomenonEvent`, the
Earth-centered Moon rule, and the immutable route/evaluation receipt.

The ten installed DE441 planet/system cases pass those gates. At the September
28 checkpoint, the catalog releases did not carry a reviewed Stage 2 apsidal-passage
accuracy admission, so their six passage-time authority comparisons were `NOT RUN`, not
silently accepted under wider gates. This is a separate event-search
validation frontier from the orbital-element and geometric-node release
admission below. A runnable Eros search proves catalog routing without
substituting that smoke test for passage-time authority parity. The September
28 follow-up refreshed Encke from `JPL#K273/14` to `JPL#K273/17` and isolated
the comet defect: the installed 30-day/5-node release misses Halley's
perihelion by `8985.653 seconds`, Encke's perihelion by `16862.339 seconds`,
and Encke's aphelion by `43.564 seconds`. Reconstructing the same Type-13
products with the asteroid catalog's 10-day/7-node base policy plus exact
daily, nonuniform nodes around
every radial extremum reduces those timing residuals to `0.000322`, `0.008570`,
and `0.005713 seconds` without widening the existing `8.64-second` / `1e-9 AU`
gates. The candidate also bounds each Horizons refinement query to 32 Julian
years; a centuries-wide TLIST was shown to add measurable long-span
propagation drift even after interpolation was repaired. The source-receipted
probe is
`tests/artifacts/oracle/comet_apsidal_sampling_probe_2026-09-28.json`.
The refreshed authority corpus is retained separately as
`tests/fixtures/horizons_apsidal_passages_reference_2026_09_28.json`; the
September 15 predecessor remains byte-identical to its historical release
receipt.

The 10-day/7-node baseline by itself still fails the strict passage-distance
gate for the high-curvature comet cases, so the daily extremum nodes are an
additional event-accuracy requirement rather than a substitute for catalog
parity. This diagnoses and repairs the catalog builder, not the apsidal root
solver.
That September probe was not release admission: the complete 497-comet catalog
still needed a new sealed release and release-bound validation. The immutable
`2026.07.28.1` release was not rewritten. The published replacement and its
current-solution evidence are recorded below.

The same question was then closed exhaustively for the asteroid release rather
than inferred from Icarus alone. The governed audit in
`tests/artifacts/oracle/asteroid_type13_apsidal_sampling_audit_2026-09-28.json`
partitions all 11,223 admitted identities. For all 126 bodies whose current
JPL SBDB perihelion distance is below 1.3 AU, it compares the existing
10-day/7-node Type-13 representation with a same-start/stop 5-day Horizons
VECTORS series at every off-grid witness adjacent to every radial-velocity
sign crossing across the body's catalog coverage. All paired replies agree
exactly at their shared epochs, so the measured residuals are interpolation
error rather than different Horizons integrations. Fifty-nine bodies fail the
unchanged `1e-9 AU` (`0.1495978707 km`) radial-distance gate, occupying 40 of
the 449 release shards. The other 11,097 admitted bound bodies are covered by
a worst-case elliptic Type-13 invariant at the 1.3 AU boundary: eccentricity
`0.0000` through `0.9999` and every 0.1-day grid phase produce a worst radial
residual of `0.000173152 km`, an `863.97x` margin inside the gate.

This is an exhaustive catalog partition for apsidal sampling, not a general
all-epoch close-encounter position audit. It did not itself admit the September
asteroid release for apsidal passages: the exact 59-body/40-shard repair roster
still required rebuilding and release-bound validation. That work is now
complete for the published replacement, without rewriting the historical audit.

#### October 12, 2026 rebuilt-catalog closure

Both catalogs `2026.10.10.1` are published and active. The asteroid release
rebuilds 40 shards for the 59 audited bodies and reuses 409 byte-identical
shards after full server-hash verification. All 497 comet trajectories use
certified adaptive sampling. The ten-day/seven-node base remains; local
refinement starts at one day and is halved as needed, with policy floors of
1.5 hours for the repaired asteroids and 11.25 minutes for comets. Those floors
are limits, not uniform sampling intervals.

Final sealed-release integration checks all 11,720 bodies for native
state/element, identity, coverage and provenance invariants, plus four frozen
asteroid element holdouts, six anchored asteroid apsidal events and three
current-solution comet events. The latter bind Halley `JPL#75` and Encke
`JPL#K273/22`; their largest measured timing residual is `0.000603497 seconds`.
The independent-event gates remain `8.64 seconds` and `1e-9 AU`.
The final comet freshness census checked all 497 solutions; 38 bodies were
refreshed and 459 trajectory segments remained byte-identical.

This closes the rebuild/publication work, not every possible small-body
accuracy question. Internal convergence and all-body structural checks are
not an independent all-body/all-epoch event oracle. Comet distant-apparition
and upstream solution limitations remain. Public manifest identities and
release-bound evidence are listed in
[the release closure](SMALL_BODY_CATALOG_RELEASE_2026_10_10_1.md).

#### Historical September 28 element/node admission

The packaged 25-asteroid wheel remains a fallback implementation check. The
September 28 element/node admission binds the independently refreshed exact-JDTDB
catalog holdout to `moira-asteroids@2026.09.18.1` (manifest SHA-256
`1956b613f072a0dbd78c45d74552dbadb169fafc64fe4d28f02261752e3b667e`)
and `moira-comets@2026.07.28.1` (manifest SHA-256
`31fbbedbb3ea7ba276fa9d49d52211ae41d90f76c74fb49ec0a6bafb014f07a1`).
It uses the pre-existing live-product gates from
`test_orbital_elements_match_horizons`: `1e-5 AU` for semi-major axis and
apsidal distances, `1e-5` eccentricity, `0.001 degree` inclination/node, and
`0.05 degree` argument/mean anomaly. These are intentionally distinct from the
strict-core extraction gates because the release kernels are 10-day asteroid
and 30-day comet sampled Type-13 products, not raw one-epoch Horizons replies.

All six authority cases in that historical admission pass those declared gates. The largest
measured residual is Encke at `1.203e-6 AU` in semi-major axis and
`0.000107 degree` in mean anomaly. The isolated live-primary drift audit passes
all 17 calibration and holdout cases after Horizons advanced Encke from
`JPL#K273/14` to `JPL#K273/17`; the historical fixture and receipts remain
unchanged.

The September 28 receipt stays bound to the September releases and is not
relabelled. A successor receipt,
`tests/artifacts/oracle/small_body_orbital_catalog_admission_2026-10-29.json`,
admits `moira-asteroids@2026.10.10.1` for the four asteroid holdouts. It uses
the same frozen authority fixture and the same pre-existing gates, and binds
the byte-exact archived manifest
`tests/fixtures/small_body_release_manifests/asteroids-2026.10.10.1.json`.
Every holdout state is served by that release at its exact frozen TDB epoch.
The largest residuals against Horizons are:

- `2.4e-10 AU` in semi-major axis;
- `3.8e-10` in eccentricity;
- `2.0e-9 AU` in pericenter and apocenter distance;
- `6.9e-9 degree` in node;
- `1.1e-6 degree` in argument of pericenter; and
- `2.1e-6 degree` in mean anomaly.

Atira's shard was rebuilt for `2026.10.10.1`; the other three holdouts use
shards byte-identical to the September release. The live drift audit of
2026-10-29 passes for all four asteroid records, so the frozen asteroid
authority still matches Horizons.

On 2026-12-01 a [successor admission](../../tests/artifacts/oracle/small_body_orbital_catalog_admission_2026-12-01_asteroids.json)
qualified `moira-asteroids@2026.11.24.1` on Ceres, Hektor, Atira and Apophis.
The test reused their frozen Sun-centered J2000 ecliptic elements at the
same TDB epochs and applied the existing gates. Fresh Horizons VECTORS and
ELEMENTS queries reproduced all four frozen references within the drift
gates. All four states came from the sealed release's Type 13 shards, with
the manifest and shard SHA-256 identities recorded in the successor receipt.
The largest distance-element residual was `2.803e-11 AU` for Apophis's
pericenter, and the largest angular residual was `6.134e-9 degree` for
Hektor's argument of pericenter.

The comet holdouts needed a new frozen authority record, because Horizons had
changed Encke's solution. `scripts/build_orbital_elements_fixtures.py`
regenerated all 17 Stage 1 authority records on 2026-10-29, outside
`tests/fixtures`, and each candidate was compared with its frozen
counterpart:

- the requests were identical;
- 16 records were unchanged in values and solution, Halley among them
  (`JPL#75`); and
- only Encke differed: solution `JPL#K273/24` instead of `JPL#K273/17`,
  elements up to `1.0e-6 AU` and `7.4e-5 degree` apart, and a position about
  `163 km` apart at the frozen epoch.

Only the two comet records were promoted, as
`tests/fixtures/horizons_orbital_elements_catalog_holdout_2026_10_29.json`.
That fixture declares the September comet records it supersedes; the
September fixture itself is unchanged.

A comet successor receipt,
`tests/artifacts/oracle/small_body_orbital_catalog_admission_2026-10-29_comets.json`,
admits `moira-comets@2026.10.10.1` against the new fixture under the same
gates, and binds the archived manifest
`tests/fixtures/small_body_release_manifests/comets-2026.10.10.1.json`. The
release was built from Encke solution `JPL#K273/22`, which Horizons no longer
serves, so Encke's residual includes the difference between solutions `/22`
and `/24`. The largest comet residuals are:

- `1.8e-7 AU` in semi-major axis;
- `1.3e-7` in eccentricity;
- `3.1e-7 AU` in pericenter distance;
- `8.6e-6 degree` in inclination; and
- `1.5e-5 degree` in argument of pericenter.

All of these are Encke's, and each is at least 30 times inside its gate.
Halley's residuals are below `1.1e-9 AU` and `8.6e-8 degree`. The December 1
local run selected the October records for both comets and the four newly
admitted asteroid holdouts. With the local test-selection update, the
orbital-element and geometric-node suites and their focused admission checks
passed 58 tests with zero skips. The September comet records remain bound to
the exact `2026.07.28.1` release for historical replay.

The 2026-10-28 rerun of that audit passes 15 of the 17 cases and fails two.
Both failures are changes in the authority, not Moira residuals: the audit
compares live Horizons replies with the frozen Horizons records and does not
evaluate Moira. For 2P/Encke, Horizons now reports solution `JPL#K273/24`
where the record holds `JPL#K273/17`. For 1P/Halley, the solution label is
still `JPL#75`, but one distance element moved from `35.14382535810686` to
`35.14382535708947 AU`, about `1.0e-9 AU` against the audit's `2e-10 AU`
gate. The frozen records were not refreshed.

The 2026-10-29 rerun passed 16 of the 17 cases: Halley's difference did not
recur, and only Encke's solution change remained. The audit now checks each
superseded record's replacement instead of the record itself. After the comet
records were refreshed, it passes all 17 cases.

On the release host, all 11,223 asteroids and 497 periodic comets
(11,720 bodies) pass the exhaustive orbital-element coverage, finiteness,
identity, and manifest/shard receipt gate. The September admission receipt
is `tests/artifacts/oracle/small_body_orbital_catalog_admission_2026-09-28.json`.
On 2026-10-29 the same exhaustive gate passed again for the `2026.10.10.1`
asteroid and comet releases, as recorded in the successor receipt.

### 5.7 Orbital Core Stage 3 geometric nodes

Stage 3 removes the independent state, gravity, frame, and conic pipeline from
`planetary_nodes.geometric_node`. The public signature and `OrbitalNode` vessel
remain unchanged, but every result now adapts one strict
`osculating_elements` computation with a Sun center and
`TRUE_ECLIPTIC_OF_DATE`. The perihelion field maps the projected pericenter
vector longitude rather than the inclined-orbit dogleg `Omega + omega`.

Deterministic adapter tests prove exact field mapping, one core call, canonical
identity, Boolean-input rejection, typed failure when a required legacy-vessel
field is undefined, preservation of frame-range errors, and absence of the old
duplicate pipeline. DE441 integration covers Mercury through Pluto including
Earth; all nine results map exactly to their independently requested strict-core
result. Requests on either side of JD(TT) `2415020.0`--`2488070.0` fail with
`OrbitalFrameUnavailableError`.

The loaded representative checks map Ceres, Hektor, Atira, Apophis,
1P/Halley, and 2P/Encke exactly to the same true-date core and their receipted
catalog routes. All six current frozen catalog-Horizons numeric cases now run
and pass under the same release-bound product admission used by the direct
orbital-element tests. The admission binds fixture SHA-256
`1e0b5fa423a87087c084f00f4e4e2be377a96f30602c1b3ca8b2374871f33395`,
the exact two manifest hashes, and the established live-product gates; no
catalog manifest or older historical receipt was rewritten.

The historical September 28 inventory-wide Stage 3 check passes all 11,223 bodies in the verified
`moira-asteroids@2026.09.18.1` release and all 497 bodies in
`moira-comets@2026.07.28.1`. All 11,720 sovereign bodies receive finite node
checks, exact true-date mapping, canonical resolution, manifest/kernel receipt
checks, and coverage checks. The packaged wheel is present as a fallback but is
not substituted for either full-release gate.

### 5.8 Measured Stage 1 compatibility shifts

The Stage 1 compatibility harness replays the pre-change baseline
`29dd164c80c2a6788aa598a832eff3d4fd8e727a` and the implementation worktree
against identical, path-free resource identities. All 19 required probes are
green in both captures. The corpus covers raw reader routes, `planet_at`,
native and Python `all_planets_at`, a packaged asteroid and comet, transit and
fixed-star searches, eclipses, lunar geometry, phase and phenomena products,
end-to-end Shadbala, and four protected frame-consumer families.

The reader-clock receipt proves, to `1e-12` in the recorded state units, that:

- the old public result is reproduced by the candidate's explicit-TDB
  operation when given the old numeric argument;
- every candidate public-TT adapter equals exactly one TT-to-TDB conversion;
- a second conversion is observably different on every sampled raw route; and
- admitted native and forced-Python planetary paths agree within `1e-9`.

Across the heterogeneous reader-clock probes, 84 of 137 shared numeric fields
move and the largest raw absolute delta is `0.0017674416303634644`. These fields
mix kilometres, kilometres per day, degrees, Julian days, and derived doctrine
units, so that maximum is a change detector, not one physical error measure or
accuracy threshold.

The frame receipt compares 188 shared fields, of which 121 move; its largest
heterogeneous raw delta is `0.00237959623336792`. The direct matrix probe is a
frame-only comparison at fixed TT epochs. Planetary, eclipse, and lunar-geometry
probes deliberately show the combined clock and frame correction; their clock
component is separately accounted for in the reader-clock receipt. Frame truth
itself remains governed by the frozen official IAU SOFA 2023-10-11 matrices.

The focused Stage 1 gate and isolated 52-case element audit pass on this
worktree. The Stage 2 live exact-TDB event audit passes its Earth and Neptune
sentinels, including Neptune's first perturbed local maximum that the retired
`period/100` sampled-distance validator skipped. At the Stage 1 checkpoint,
release readiness was blocked by the then-unresolved full-asteroid prerequisite
and by a repository-wide non-network command that terminated in pre-existing
harness-import, hybrid-eclipse-topology, and asteroid fixture/resource failures
reproduced on the untouched baseline. The Stage 3 release-host inventory gate
later satisfied the full-asteroid prerequisite; the remaining live-primary,
catalog-admission, and inherited repository gates stay explicit. The plan's
exact changed-file Ruff command also reports the same 66 inherited
findings on candidate and baseline; the new Stage 1 files are clean when
checked separately. None of these conditions is represented as orbital
validation.

### 5.9 SPK routing and kernel scope

Moira resolves each body's NAIF chain and selects a segment that covers the
requested epoch. The planetary validation suites exercise those routes over
historical and future epochs, but passing output comparisons do not replace
the dedicated resource, segment-selection, cache-ownership, and provenance
tests.

The numbers in this paper belong to DE441. Kernel compatibility is an API
capability; numerical transfer to another kernel requires a new corpus run.

The [2026-11-09 SPK handoff receipt](SPK_HANDOFF_VALIDATION_2026-11-09.md)
records a separate DE441 and DE433 comparison against CSPICE at genuine
descriptor boundaries, including reception light time and native routing.

### 5.10 Asteroid positions use a separate acceptance policy

`tests/integration/test_horizons_asteroid_apparent.py` uses a frozen,
provenance-bearing Horizons fixture containing 203 cases across 61 bodies.
The default longitude/latitude gate is `0.5 arcsecond` for 57 bodies. Four
named distant TNOs have explicit kernel-solution allowances:

- Varuna and Quaoar: `1.5 arcseconds`;
- Orcus and Ixion: `5.0 arcseconds`.

These are asteroid-product thresholds. They do not inherit the current
`0.35 arcsecond` major-body apparent-position threshold, and agreement within
a widened TNO gate must not be described as shared planetary-pipeline
accuracy.

## 6. Eclipse validation

Eclipse validation is split by product. Classification, greatest-event time,
Besselian elements, central-path geography, visibility footprints, and lunar
contact instants are not interchangeable claims.

### 6.1 Catalog classification and search

`tests/integration/test_eclipse_nasa_reference.py` binds NASA/GSFC catalog
time semantics explicitly:

- 23 solar maxima across ancient, modern, and future eras are classified by
  event family;
- 15 lunar maxima across eras are classified by event family;
- all 229 NASA/GSFC lunar catalog rows from 1901–2000 are classified at their
  published TD/TT maxima, preserving the Danjon shadow convention;
- four modern solar event classes are recovered against NASA's separately
  published UT labels within `1 second`;
- the 2049 hybrid event is recovered within a named `30-second` cross-model
  gate; and
- representative ancient and future searches use separate `360-second` and
  `60-second` cross-authority regression envelopes.

The ancient gate is not an ancient-eclipse accuracy claim. It keeps distinct
Delta-T and ephemeris models visible while preventing silent regression.

#### Completeness against the NASA Five Millennium catalogs (2026-10-28 audit)

A diagnostic audit compared `solar_eclipses_in_range` and
`lunar_eclipses_in_range` with every event in NASA's Five Millennium solar
(NASA/TP-2008-214170) and lunar (NASA/TP-2009-214173) catalogs. The catalog
files were retrieved on 2026-10-28 with SHA-256 `c07e7b5e...` (solar) and
`d47586fc...` (lunar). Events were paired by greatest eclipse within one
day, after converting catalog TD to UT with the catalog's own Delta T and
reading catalog dates as Julian before 1582 October 15.

`tests/integration/test_eclipse_nasa_completeness.py` makes 1901-2100
executable. It reads a sourced extract of both catalogs
(`tests/fixtures/nasa_five_millennium_eclipses_1901_2100.json`, 452 solar and
457 lunar rows), built by `scripts/build_nasa_eclipse_completeness_fixture.py`,
which records each source file's SHA-256. For each family it requires a
one-to-one pairing within `0.5 day`, greatest-eclipse times within a `300 s`
cross-model envelope, and agreement of the type family except at the two
declared limits below. It runs 2001-2100 on the native route and 1901-2000 on
the Python route, because that range crosses the 1969 segment boundary. The
December 1 replay recovered all 452 solar and 457 lunar events. The longer
windows in the table below are from the October diagnostic audit.

| Window (UT) | Solar: Moira / NASA / paired | Lunar: Moira / NASA / paired | Largest timing difference |
|---|---|---|---|
| 1000 BCE to 1 BCE | 2373 / 2372 / 2372 | 2391 / 2391 / 2391 | 9.1 min |
| 1000 CE to 2000 CE | 2383 / 2383 / 2383 | 2435 / 2433 / 2433 | 2.7 min |
| 2000-01-01 to 2100-01-01 | 226 / 226 / 226 | 228 / 228 / 228 | 2.7 min |
| 2000 to 3000 | 2390 / 2390 / 2390 | 2413 / 2413 / 2412 | 27.0 min |

The timing differences grow with distance from the present, as the two Delta
T models diverge; they are not graded here. The only unpaired events have
eclipse magnitude near `0.0005`:

- Moira-only: a solar partial on -742 November 29, magnitude `0.00061`;
- Moira-only: a penumbral lunar eclipse on 2696 August 5, penumbral magnitude
  `0.00055`; and
- Moira-only: penumbral lunar eclipses on 1318 February 24 and 1571 July 17
  (proleptic Gregorian dates), penumbral magnitudes `0.00035` and `0.00059`;
  and
- NASA-only: the penumbral lunar eclipse of 2791 February 11, catalog
  penumbral magnitude `0.0006`.

Moira's NASA-compatibility lunar search (`next_lunar_eclipse_canon`) agrees
with NASA on all four lunar cases. These are threshold events whose existence
depends on the ephemeris, shadow and Delta-T model; they are not search
omissions.

In the 2000-2100 window, type families agree on every paired event except
2015 April 4. NASA lists it as total, with umbral magnitude `1.0008`; Moira's
physical model classifies it as partial.
[The eclipse catalog comparison](ECLIPSE_CATALOG_COMPARISON.md) and
`wiki/02_standards/ECLIPSE_MODEL_STANDARD.md` document that limiting case.
In the 1000-2000 CE window, five paired events differ in type family, all at
a classification limit:

- four NASA hybrids are total or annular in Moira's model: 1564 June 8 and
  1703 January 17 (total), and 1804 February 11 and 1986 October 3
  (annular; for 1986, magnitude `0.99995` against NASA's `1.0000` with a
  1 km path); and
- 1001 March 12 is a total lunar eclipse in Moira and a partial in NASA's
  catalog.

These are model differences at the limit, not search defects.

Earlier engines were less complete. A rebuild of the July 21 engine
(`753c3b7`) misses three solar and five lunar events from 2000 to 2100, all
extreme grazing events (solar gamma `-1.49` to `-1.54`, lunar gamma `1.50` to
`1.54`). The lunar events were restored by the 5.1.2 lunar discovery
superset (`4664cd1`); the solar events by `fff4416`, which classifies
overlap from exact WGS84 cones.

**October repair.** From `fff4416` until `fab7e670`,
`next_solar_eclipse`, `previous_solar_eclipse` and `calculate_jd` raised
`_SearchLimitReached` on the 1986 October 3 eclipse. So did every range search
that took the Python route, such as one crossing DE441's 1969 internal segment
boundary. The penumbral greatest-point refinement ran out of moves on a
clearance ridge about 100 km long and a few km wide. It is now a Hooke-Jeeves
pattern search with the same objective, step schedule and stopping rule.
`tests/integration/test_eclipse_limiting_regressions.py` covers the event on
the forward, backward, Python-range and native-range paths, and checks that no
point within 30 km beats the returned site. The 1000-2000 CE row above ran
through the repaired Python route. Chained `next_solar_eclipse` and
`next_lunar_eclipse` searches over 1900-2100 complete with no failures.

#### Five-millennium catalog acceptance (2026-11-18)

Stage 7 regenerated three DE441 catalogs over TT Julian dates
`[990923.5, 2817152.5)` from the frozen source and model configurations.
Every discovery row had a detail row and passed the identity, time-scale,
contact-order, and availability checks.

| Model | Discovery rows | Detail rows |
|---|---:|---:|
| Native solar | 11,898 | 11,898 |
| Native lunar | 12,068 | 12,068 |
| NASA-compatible lunar | 12,069 | 12,069 |

The acceptance ledger documents individual differences found in the NASA
and other source comparisons, including 20 solar type disputes, five
presence anomalies, and 26 lunar discrepancies. Among the occurrence cases,
three exclusions were certified over their full eight-hour UT1 intervals
and the WGS 84 surface. Two positive occurrence witnesses were also
verified. [Stage 7 acceptance record](../../docs/architecture/ECLIPSE_STAGE7_READINESS.md)

For 92 selected solar events, Stage 7 enclosed the central-footprint
boundaries over the full event domains. The maximum two-sided spatial
error bound was `73.303 km`. The separate time-stamped geographic-width
intervals spanned less than `0.201 km` in the detailed replay. All 92
bounded evidence API requests met the default `1 km` width-interval
target with the 4,096-predicate budget. The widest returned interval
spanned less than `0.942 km`. [Stage 7 acceptance record](../../docs/architecture/ECLIPSE_STAGE7_READINESS.md)

The source-width audit checked 424 NASA widths and 17 EclipseWise widths
using the published Besselian inputs and their historical width convention.
Every comparison interval overlapped at the precision of the source table.
The solar closure records the source convention and the definition of the
Moira geographic width. [Stage 7 solar closure](../../docs/architecture/ECLIPSE_STAGE7_CLOSURE.md)

### 6.2 Besselian elements and central paths

`tests/integration/test_eclipse_besselian_nasa_reference.py` compares four
NASA events—partial, total, hybrid, and annular—at five time offsets. Each
Besselian field has its own unit and tolerance; for example, `x`, `y`, `l1`,
and `l2` use `0.0001` Earth equatorial radii, while `d` and `mu` use separate
angular gates.

`tests/integration/test_eclipse_path_nasa_reference.py` validates four named
NASA path products. The gates include:

- greatest latitude `0.25 degree`;
- greatest longitude `0.5 degree` unless a fixture row names another limit;
- central path width `2 km`;
- central duration `5 seconds`;
- magnitude `0.005`; and
- central-axis separation `0.001 degree`.

Those tests do not claim dense ingress-to-egress track parity where NASA does
not publish a matching numerical product.

### 6.3 Solar partial-visibility footprints

`tests/integration/test_eclipse_footprint_nasa_reference.py` validates two
NASA/GSFC total-eclipse penumbral products, including the one-limit/two-limit
topology, contact order, sparse boundary anchors, and WGS 84 surface
invariants. The external-comparison ceilings are `5 seconds` for anchor time
and `40 km` for surface position. They cover a named DE200/LE200-to-DE441/LE441
comparison and source rounding; they are not NASA uncertainty estimates.

### 6.4 Lunar contact instants

`tests/integration/test_eclipse_lunar_contacts_nasa_reference.py` compares the
14 applicable P1/U1/U2/U3/U4/P4 instants in four modern NASA/GSFC detailed
figures on a common TT basis. Ordinary native and NASA-compatibility gates are
`120 seconds` and `10 seconds`. A magnitude-`0.0014` limiting event has
separate `240-second` and `30-second` gates and an independent duration check.

These are named mean-limb/shadow-model comparisons. They do not validate
site-specific observed lunar-limb contacts.

## 7. Occultation validation

Moira keeps three occultation evidence tracks separate.

### 7.1 Local event corroboration

`tests/integration/test_occultations_external_reference.py` compares local
Venus and Regulus lunar-occultation midtimes with cached Swiss `t.exp` rows at
the fixture's sites and altitudes, using a `180-second` gate. This is
cross-engine corroboration, not primary authority validation.

### 7.2 Modern/future nominal path geometry

`tests/integration/test_eclipse_occultation_where_reference.py` exercises
named live IOTA graze/limit slices for El Nath, Spica north and south, epsilon
Ari, Alcyone, Merope, Asellus Borealis, and Regulus. The admitted
graze-boundary latitude gate is `0.18 degree`. Site altitude is used when the
source declares it.

The polar-safe topology has a separate primary-authority case: the
2026-10-05 lunar occultation of Mars at the geographic North Pole.
`tests/fixtures/jpl_horizons_polar_occultation_reference.json` preserves
airless JPL Horizons rows with two `0.5-second` contact brackets. Moira's DE441
contacts must fall no more than `2 seconds` outside each bracket.

That fixture validates pole containment and the two pole-boundary contacts.
It does not externally validate the complete left/right tracks or total path
width; those are covered by spherical zero-clearance, continuity, ordering,
and great-circle invariants. The frozen Horizons Earth-orientation prediction
must be refreshed after the 2026-10-05 event when measured EOP data are
available.

### 7.3 Topographic lunar contacts

The topographic contact product is a distinct observed/profile-conditioned
surface. Its named two-site Spica slice combines IOTA reductions with official
USGS LOLA assets and finite-resolution lunar-limb reconstruction. That evidence
characterizes the admitted sites and profile resolution; it is not a universal
topographic-contact accuracy statement. Release-specific details remain in
`wiki/03_validation/RELEASE_VALIDATION_5_1_TO_5_2.md`.

Ancient occultation reconstruction is a separate historical-reduction program
and is not validated by the modern IOTA or polar-path corpus.

## 8. Fixed-star positions

The governing record is
[the fixed-stars backend standard](../02_standards/FIXED_STARS_BACKEND_STANDARD.md).
Every catalog star runs through one pipeline:

1. **space motion** from the star's own reference epoch;
2. **Earth-based effects** for the apparent product only; and
3. **rotation** to the true ecliptic and equinox of date.

### 8.1 Products and catalog

A star has three positions, and every result names the one it carries in
`position_product`:

- `apparent` (the default since 2026-10-30): as seen from Earth's centre,
  with annual parallax, light deflection by the Sun, Jupiter and Saturn, and
  annual aberration from the DE441 Earth state.
- `astrometric`: the catalog direction moved to the date; needs no kernel.
- `geometric`: where the star physically is, the astrometric direction one
  light-travel time later.

The legacy flag `true_position` is now true only for `geometric`. Before
`59e5a02` it was set on the astrometric default, a mislabel.

The sovereign registry holds 1,809 stars in ICRS. Each row records its own
reference epoch. Radial velocities come from SIMBAD (retrieved 2026-10-29
through its CfA mirror): 1,619 rows are measured at quality grade A-D, and the
other 190 are `unknown` and propagate as zero. Sources for each row's
position, proper motion, parallax and radial velocity are in
`moira/data/star_provenance.json`.

### 8.2 Space motion against ERFA

`tests/integration/test_stars_erfa_reference.py` compares Moira's
straight-line space motion with ERFA `pmsafe`, using the same catalog row,
reference epoch and radial velocity, then rotates both with the IAU 2006/2000A
frame:

- **Whole catalog:** all 1,809 rows at 1800 and 2200 must agree within
  `0.01 arcsecond`. The worst is `0.0048 arcsecond`, Barnard's Star.
- **Anchors:** Sirius, Algol, Spica and Aldebaran at seven epochs from 1000
  to 3000 must agree within `0.0004 degree`.

For Sirius, Rigil Kentaurus and Toliman both checks use the straight-line path
of the catalog row, because these three stars are placed on their orbits
instead (Section 8.4).

`pmsafe` also corrects for the changing light-travel time along the line of
sight (the Rømer effect); Moira's straight-line model does not. A catalog
proper motion is already the observed rate, so this is a second-order effect.
Over the whole catalog it reaches at most:

| Window | Largest Rømer term | Star |
|---|---|---|
| 1800-2200 | `0.005 arcsecond` | Barnard's Star |
| 1000 CE | `0.11 arcsecond` | Barnard's Star |
| 1000 BCE | `0.82 arcsecond` | Barnard's Star |

This is a declared residual, not a tested gate beyond the two dates above.

### 8.3 Apparent place against ERFA

`tests/integration/test_stars_apparent_erfa.py` builds ERFA's star-independent
astrometry with `apcg`, from Moira's own DE441 barycentric Earth position and
velocity and the heliocentric Earth position. It then applies `atciq` and
compares the geocentric ICRS-oriented direction before frame rotation.

- **Sample:** 12 stars × 6 epochs from 1800 to 2100, 72 comparisons.
- **Result:** median `0.0000025 arcsecond`; worst `0.00014 arcsecond`
  (Barnard's Star, 2100, the light-time term above).
- **Gate:** `0.001 arcsecond`.

Moira also deflects light by Jupiter and Saturn, which `atciq` omits; away
from those planets that is a micro-arcsecond effect. The same test checks
physical bounds:
- aberration never exceeds `20.5 arcseconds`, and parallax never exceeds the
  catalog parallax;
- the geometric product is the astrometric direction one light-time later;
- an unknown product is refused, and the apparent product fails closed
  without a planetary kernel.

The apparent stage is shared with the occultation star rays. Before
`59e5a02`, those rays passed a unit vector to the deflection step, which
treated the star as 1 km away and removed the Sun's deflection. Measured on
80 rays, the repair moved them by a median of `0.003 arcsecond` and at most
`0.22 arcsecond` (Spica a few degrees from the Sun in October 2024).

### 8.4 Binary components

A star in a resolved binary with a published orbit is placed about the
system's centre of mass:

- **Centre of mass:** it moves in a straight line in space.
- **Relative orbit:** gives the offset of B from A.
- **Component offset:** with q = m_B / (m_A + m_B), A sits at −q times that
  offset and B at (1 − q) times it.

Its result reports `motion_model: binary_orbit`. Three registry stars are
covered:

| Registry star | Orbit | Centre of mass |
|---|---|---|
| Sirius (A) | Bond et al. 2017, Table 4 | Hipparcos 1997 orbital solution for HIP 32349 |
| Rigil Kentaurus (α Cen A) | Akeson et al. 2021, Table 8 | refit, below |
| Toliman (α Cen B) | Akeson et al. 2021, Table 8 | refit, below |

Two of the inputs need explanation:

- **Sirius:** the Hipparcos catalogue solved Sirius with an orbital model
  (multiplicity flag `O`, astrometric reference flag `+`), so its astrometry
  already describes the centre of mass.
- **α Centauri:** Akeson's published centre-of-mass proper motion follows
  constant rates in right ascension and declination. Their Table 12
  ephemeris is reproduced to `0.3 mas` that way. That path departs from
  straight-line motion in space by 0.1-0.2 mas/yr², and with the published
  motion the Hipparcos position of A is missed by `47 mas`. The
  centre-of-mass position and proper motion are therefore refit to the same
  ALMA and Hipparcos measurements with straight-line motion, holding Akeson's
  orbit, parallax, radial velocity and mass fraction fixed. The test
  re-derives the stored values.

`tests/integration/test_stars_binary_orbits.py`, with
`tests/fixtures/binary_star_orbit_references_2026_10_29.json`:

| Check | Sample | Result | Gate |
|---|---|---|---|
| Relative orbits vs ORB6 ephemerides (equinox of date) | 2 systems × 5 years, 2025-2029 | `0.04 degree`, `0.0004 arcsecond` | `0.06 degree`, `0.0008 arcsecond` |
| Sirius B vs Bond et al. HST measures | 17 epochs, 1997-2016 | median `0.006`, worst `0.016 arcsecond` | `0.025 arcsecond` |
| α Cen B relative to A vs Akeson Table 12 | 41 years, 2010-2050 | worst `0.0014 arcsecond` | `0.003 arcsecond` |
| α Cen A and B vs ALMA, with DE441 parallax | 18 positions, 2018-2019 | RMS `7.1 mas`, worst `14.6 mas` | `10`, `20 mas` |
| α Cen A and B vs Hipparcos, J1991.25 | 2 positions | A `1.4 mas`; B `57 mas` (2.7σ) | 3σ per coordinate |
| Centre-of-mass motion vs ERFA `pmsafe` | 2 systems × 1000, 1800, 2200, 3000 | below `0.01 arcsecond` | `0.01 arcsecond` |

Invariants hold from 1000 BCE to 3000 CE: a component never strays from the
centre of mass by more than its orbit allows, and the two offsets balance.

Without the orbit model, straight-line propagation of the α Centauri rows,
which carry instantaneous Hipparcos proper motions, strays from it by:

| Star | 1800 | 1000 CE |
|---|---|---|
| α Cen A | 50 arcseconds | 234 arcseconds |
| α Cen B | 28 arcseconds | 114 arcseconds |

Every other catalog star and all 60 deep-sky objects are bit-identical with
and without the orbit model at seven epochs from 1000 BCE to 2200 (regression
parity).

### 8.5 What this section does not claim

- Only Sirius A and α Centauri A and B are placed on orbits. Every other
  star, including Proxima Centauri and the other catalog binaries, moves in a
  straight line from its own row.
- Three star techniques default to the astrometric star and offer the
  apparent star as a policy choice: ayanamsa anchors (the `(apparent)`
  systems, enclosed by the Gochara interval search), the fixed-star heliacal
  search (native and Python agree on apparent events within 0.05 s), and star
  rise/set and parans. The general visibility search in `heliacal.py` stays
  astrometric for stars.
- δ Indi and σ² Ursae Majoris carry long-term Hipparcos-to-Gaia proper
  motions (standard, Section 3.3). Their orbits are not modelled, so a
  residual orbital wobble of up to about 0.03 arcsec (δ Indi) remains.
- An earlier Swiss Ephemeris cross-engine star comparison predates these
  commits and used DE431-based files. It is not evidence for this section.
- Agreement with ERFA validates the computation from a catalog row. It does
  not make the catalog's own astrometry more accurate than its source.

## 9. Rise, set, transit, and visibility

### 9.1 Rise, set, upper transit, and lower transit

`tests/fixtures/horizons_rise_set_reference.json` contains four frozen JPL
Horizons cases:

- the Sun in New York at the March equinox;
- the Moon in New York;
- Venus in Sydney; and
- the Sun in Tromso at midsummer, including explicit no-rise/no-set behavior.

The source tables were sampled at one-minute cadence and crossings were
interpolated. Every expected event is the first matching event in the next
24 hours from `jd_start`. `tests/integration/test_horizons_rise_set_reference.py`
enforces `2 seconds` for the four cases. Published USNO tables provide
supplemental fixed-star checks; cached Swiss rows remain secondary
corroboration.

The `2-second` result belongs to these bodies, sites, dates, altitude
thresholds, and window semantics. It is not a universal rise/set bound.

### 9.2 Historical Sothic evidence

The Sirius/Sothic slice uses Censorinus's 139 CE record and declared
latitude-order expectations. It is a bounded historical corroboration under an
explicit visibility doctrine and calendar uncertainty, not an exact observed
timestamp oracle.

### 9.3 Yallop lunar-crescent criterion

`tests/integration/test_visibility_validation.py` uses the 295 rows extracted
from Yallop 1997 Table 4. The admitted audit reports:

- 293/295 rows within `±0.03` in `q`;
- 295/295 within `±0.05`;
- 289/295 exact class matches; and
- all six class mismatches are boundary-sensitive adjacent-class cases.

Non-boundary rows use a `±0.035` `q` gate with exact class agreement;
boundary-sensitive rows use `±0.03` without a false exact-class promise.
Criterion agreement does not guarantee a human observation under arbitrary
weather, terrain, optical aid, or observer conditions.

### 9.4 Opt-in physical point-source visibility

The current authority for the opt-in
`clear_sky_naked_eye_point_source_v1` model is
[Physical Heliacal-Visibility Validation and Admission](PHYSICAL_HELIACAL_VISIBILITY_VALIDATION_2026-08-05.md).
The model combines primary equation checks, independent libRadtran holdouts,
a bounded Tousey-Koomen comparison, property/invariant tests, external event
goldens, native/Python differential evidence, and offline artifact checks.

Its Phase 7 release matrix has 16 cells: 12 independently reconstructed event
times and four explicit no-event/domain regressions. All 12 timed cells pass a
fixed `60-second` external-grid limit; the largest recorded engine/oracle
difference is `5.8789461851119995 seconds`.

That is numerical event-geometry evidence inside the exact clear-sky,
point-source, target-profile, observer-protocol, and data-pack domain. It is
not second-level human-visibility truth. Clouds, live weather, optical aids,
extended objects, generic stellar inference, global site transfer, and
observer-population probability remain excluded.

## 10. Limits and non-claims

This paper deliberately does not claim:

1. one universal Moira accuracy figure;
2. that passing cases prove all supported bodies, epochs, observers, or
   kernels;
3. that DE441 residuals transfer unchanged to DE430 or DE440;
4. that cross-model residuals are uncertainty estimates;
5. that the apparent Horizons suite is same-model frame parity;
6. that the geometric vector suite independently validates TT-to-TDB;
7. that the topocentric RA/Dec suite validates azimuth and altitude;
8. minute- or second-level observational visibility truth outside each named
   model and corpus;
9. dense eclipse or occultation track parity where no matching external
   numerical product exists;
10. universal topographic lunar-contact accuracy from two sites;
11. precise ancient event timing beyond the admitted Delta-T/model envelope;
12. that regression snapshots, benchmarks, native/Python agreement, or a
    clean artifact install are independent scientific authorities;
13. that an engine result has been published, deployed, or adopted merely
    because its local validation passed; or
14. orbital placement for any binary star other than Sirius A and α Centauri
    A and B, or fixed-star accuracy beyond the catalog's own astrometry.

The absence of one of these broad claims is not a hidden failure. It is the
boundary that keeps a narrower result scientifically meaningful.

## 11. Reproducing the admitted checks

Use the repository's project environment and disable downloads. On Windows:

```powershell
$env:MOIRA_NO_DOWNLOAD = "1"
$env:MOIRA_TEST_MODE = "1"
$env:MOIRA_STRICT_KNOWN_ISSUES = "1"
```

Small offline examples:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\integration\test_erfa_validation.py -q
.\.venv\Scripts\python.exe -m pytest tests\integration\test_horizons_rise_set_reference.py -q
.\.venv\Scripts\python.exe -m pytest tests\integration\test_eclipse_nasa_reference.py -q
.\.venv\Scripts\python.exe -m pytest tests\integration\test_eclipse_nasa_completeness.py -q
.\.venv\Scripts\python.exe -m pytest tests\integration\test_occultation_polar_topology_horizons_reference.py -q
.\.venv\Scripts\python.exe -m pytest tests\integration\test_lunar_orientation_authority.py -q
.\.venv\Scripts\python.exe -m pytest tests\integration\test_stars_erfa_reference.py tests\integration\test_stars_apparent_erfa.py tests\integration\test_stars_binary_orbits.py -q
```

Live Horizons validation must be isolated to explicitly selected external
tests:

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tests\integration\test_horizons_planet_apparent.py `
  tests\integration\test_horizons_planet_vectors_wide.py `
  -m external_network --run-external-network -q
```

The live suite depends on the current Horizons service and should record its
date, target identities, query semantics, and result envelope. A later run can
legitimately differ if the authority data, EOP inputs, or service behavior
changes.

The full five-millennium acceptance uses frozen inputs and a separate
catalog-generation and replay procedure. [Stage 7 acceptance record](../../docs/architecture/ECLIPSE_STAGE7_READINESS.md)

Documentation and publication guards:

```powershell
.\.venv\Scripts\python.exe scripts\check_doc_consistency.py
.\.venv\Scripts\python.exe scripts\build_website_docs_bundle.py --check
.\.venv\Scripts\python.exe scripts\sync_git_wiki.py --check
```

These documentation checks verify consistency and generated mirrors. They do
not rerun the scientific oracles.

## 12. Authorities and evidence records

Primary or product-relevant authorities used by the named suites include:

- [IAU SOFA](https://www.iausofa.org/) and its ERFA implementation for
  reference-frame and Earth-rotation algorithms;
- [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/) for target-identified
  vectors, apparent places, observer tables, and named contact evidence;
- [NAIF SPK Required Reading](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/spk.html)
  for SPK object and segment semantics;
- [NAIF PCK Required Reading](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/pck.html)
  and the DE440 lunar PCK/FK resources for lunar rotation and frame semantics;
- [NASA SVS Moon Phase and Libration 2026](https://svs.gsfc.nasa.gov/5587/)
  for rounded hourly lunar surface and J2000-axis holdouts;
- [NASA/GSFC Eclipse Web Site](https://eclipse.gsfc.nasa.gov/) for the named
  solar and lunar catalog and detailed-product comparisons;
- [IOTA](https://occultations.org/) for named modern occultation limit and
  observed-contact products;
- [USGS Lunar Orbiter Laser Altimeter](https://astrogeology.usgs.gov/search/map/moon_lro_lola_dem_118m)
  for the admitted lunar topography assets;
- [SIMBAD](https://simbad.cds.unistra.fr/simbad/) for catalog astrometry and
  radial velocities, the [Sixth Orbit Catalog](http://www.astro.gsu.edu/wds/orb6/)
  for binary-star ephemerides, Bond et al. 2017 (ApJ 840, 70) for the Sirius
  orbit, Akeson et al. 2021 (AJ 162, 14) for the α Centauri orbit and
  ALMA astrometry, and the Hipparcos Catalogue (ESA 1997; van Leeuwen 2007);
- [U.S. Naval Observatory](https://aa.usno.navy.mil/) for supplemental
  rise/set tables and observational-visibility cautions; and
- Yallop 1997 Table 4 and the source ledger named by the physical-visibility
  validation record for criterion and point-source model evidence.

Repository evidence records with more detail include:

- `wiki/03_validation/RELEASE_VALIDATION_5_1_TO_5_2.md`;
- `wiki/03_validation/PHYSICAL_HELIACAL_VISIBILITY_VALIDATION_2026-08-05.md`;
- `wiki/03_validation/PHYSICAL_HELIACAL_VISIBILITY_CAPABILITY_MATRIX.generated.md`;
- `wiki/03_validation/PHYSICAL_HELIACAL_VISIBILITY_API_INVENTORY.generated.md`;
- `tests/artifacts/oracle/planetary_horizons_validation_2026-12-01.json`;
- `docs/architecture/ECLIPSE_STAGE7_READINESS.md` and
  `docs/architecture/ECLIPSE_STAGE7_CLOSURE.md`;
- `tests/fixtures/eclipse_nasa_reference.json`;
- `tests/fixtures/eclipse_nasa_lunar_1901_2000.json`;
- `tests/fixtures/nasa_solar_besselian_reference.json`;
- `tests/fixtures/nasa_solar_penumbral_footprint_reference.json`;
- `tests/fixtures/nasa_lunar_contact_instants_reference.json`;
- `tests/fixtures/jpl_horizons_polar_occultation_reference.json`;
- `tests/fixtures/lunar_orientation_horizons_calibration.json`;
- `tests/fixtures/lunar_orientation_horizons_holdout.json`;
- `tests/fixtures/lunar_orientation_svs_2026_holdout.json`;
- `tests/fixtures/horizons_rise_set_reference.json`;
- `tests/fixtures/binary_star_orbit_references_2026_10_29.json`;
- `wiki/02_standards/FIXED_STARS_BACKEND_STANDARD.md`; and
- `tests/fixtures/physical_visibility_phase7_evidence_registry.json`.

## 13. Current status

This revision replaces the former mixed bug ledger with a current,
product-owned validation account. Historical defects are retained only where
they change how a published number must be interpreted—most importantly, the
retired planetary target/time mismatches. Open work belongs in the roadmap or
a dedicated dated evidence record, not in the current-results table.

The overall report remains **partial** because its component products have
different evidence maturity and because no finite corpus can prove every
supported astronomical condition. That status is a truthful boundary, not a
failure of the validated slices above.

Open items from the 2026-10-28 rerun:

- the current comet release was built from Encke solution `JPL#K273/22`,
  which Horizons has since replaced; a future comet release would rebuild
  Encke on the current solution (Section 5.6); and
- the Swiss star comparison, which has not been rerun on DE441-based files
  (Section 8.5).

Calculation speed is reported separately in Appendix A as performance
evidence.

## Appendix A. Calculation speed (performance evidence)

This appendix is performance evidence, not scientific validation. A timing says
nothing about accuracy, and nothing in Sections 3 through 9 depends on it. The
numbers belong to one machine, one kernel and one run; they are not a
guaranteed service level.

### A.1 Run conditions

| Item | Value |
|---|---|
| Date | 2026-10-28 |
| Engine | Moira 6.11.1 at `b5bc031`; the checkout carried unrelated uncommitted horary work |
| Runtime | Python 3.14.8, project `.venv`, native module built from `b5bc031` |
| Hardware | AMD Ryzen 7 8700F, 8 cores / 16 threads, 31.6 GB RAM; Windows 11 build 26300 |
| Kernel | JPL DE441 (`de441.bsp`, 3,307,878,400 bytes), downloads disabled |
| Environment | `MOIRA_NO_DOWNLOAD=1`, `MOIRA_TEST_MODE=1`, `MOIRA_STRICT_KNOWN_ISSUES=1`; no other benchmark or test running |

### A.2 Method

`scripts/benchmark_astronomy_speed.py` times each public product
single-threaded on one warm reader. Each product gets one untimed warm-up
pass, then five timed passes (three for event searches). The harness runs
garbage collection before each pass and times it with `time.perf_counter`.
Each pass shifts its epochs by 0.137 day, so no pass reuses an earlier epoch.
The tables report the median pass divided by the calls in it, with the best
pass beside it.

Position products run on two sets of 200 epochs. The `modern` set spans
1900-2100. The `mixed-era` set is spread evenly across DE441's whole Sun
coverage, which exercises SPK records far apart in the kernel.
`scripts/benchmark_native_bulk_eclipse_ranges.py` is the existing bulk-eclipse
benchmark, run unchanged. The raw results are
`tests/artifacts/benchmarks/astronomy_speed_2026-10-28.json` and
`tests/artifacts/benchmarks/native_bulk_eclipse_ranges_2026-10-28.json`.

### A.3 Positions and Earth orientation

Time per call, in milliseconds:

| Product | Call | Modern median | Modern best | Mixed-era median | Mixed-era best |
|---|---|---:|---:|---:|---:|
| Raw SPK position, SSB to Sun | `SpkReader.position` | 0.0098 | 0.0097 | 0.0122 | 0.0116 |
| Apparent geocentric place, one body | `planet_at` | 0.173 | 0.164 | 0.195 | 0.188 |
| Apparent places, 10 bodies at one epoch | `all_planets_at` | 1.22 | 0.84 | 0.86 | 0.81 |
| Topocentric RA/Dec/Az/Alt with refraction, one body | `sky_position_at` | 0.254 | 0.251 | 0.302 | 0.289 |
| Full chart: default bodies, nodes and Lilith | `Moira.chart` | 2.34 | 2.18 | — | — |
| Catalog star position (astrometric; the default was astrometric when measured) | `Moira.fixed_star` | 0.129 | 0.126 | — | — |
| IAU 2000A nutation | `nutation_2000a` | 0.060 | 0.059 | — | — |
| IAU 2006 precession matrix | `precession_matrix` | 0.0065 | 0.0062 | — | — |
| Apparent local sidereal time | `apparent_sidereal_time_at` | 0.171 | 0.161 | — | — |

The passes of `all_planets_at` on the modern set spread from 0.84 to 1.70 ms
per call. Read its median as noisy; the best pass and the mixed-era row agree
at about 0.8 ms.

### A.4 Event searches

| Search | Call | Span per call | Median | Best |
|---|---|---|---:|---:|
| Rise, set and both transits for one body | `find_phenomena` | one day | 12.0 ms | 11.3 ms |
| Mercury stations | `Moira.stations` | one year | 0.52 s | 0.50 s |
| Lunar phases | `Moira.moon_phases` | one year | 2.51 s | 2.33 s |
| Lunar occultations, default targets | `Moira.occultations` | 30 days | 1.56 s | 1.54 s |

Global eclipse searches from J2000 with the bulk native candidate route:

| Span | Solar events | Solar time | Lunar events | Lunar time | Python-route time (solar / lunar) |
|---|---:|---:|---:|---:|---:|
| 1 year | 4 | 0.10 s | 2 | 0.024 s | 0.80 s / 0.50 s |
| 10 years | 22 | 0.42 s | 24 | 0.20 s | 4.75 s / 5.13 s |
| 100 years | 226 | 6.8 s | 228 | 4.1 s | not run |
| 1000 years | 2390 | 84 s | 2413 | 58 s | not run |

The 1- and 10-year rows are medians of three runs. The 100- and 1000-year
rows are single runs. On the 1- and 10-year spans, the native and Python
routes return the same events, with eclipse instants differing by at most
0.016 s.

### A.5 Comparison with earlier timing artifacts

- The July 21 run of the bulk-eclipse benchmark (Moira 5.0.0, artifact
  `native_bulk_eclipse_ranges.json`) found 223 solar and 223 lunar eclipses
  in the 100-year span. This run finds 226 and 228, which matches NASA's
  catalogs event for event. Section 6.1 traces the difference to grazing
  events that the July engine missed. Because the searches now do more work,
  times are not directly comparable between the two runs. As one example,
  the 1000-year solar search took 55 s in July and 84 s in this run.
- The May 2026 public-surface artifacts (`native_phase2_planet_at.json`,
  `planetary_flow_stage_timing.json`) used a different epoch set and
  cold-reader runs. Their scripts are archived and write to fixed artifact
  paths, so they were not rerun.

### A.6 Reproducing

```powershell
$env:MOIRA_NO_DOWNLOAD = "1"
.\.venv\Scripts\python.exe scripts\benchmark_astronomy_speed.py --output <path>.json
.\.venv\Scripts\python.exe scripts\benchmark_native_bulk_eclipse_ranges.py --output <path>.json
```

Timings vary with hardware, power state, background load and operating-system
file cache. Compare runs only on the same machine and kernel.
