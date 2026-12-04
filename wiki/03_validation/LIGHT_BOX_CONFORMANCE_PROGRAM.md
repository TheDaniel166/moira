# Light Box Conformance Program

This program implements GAP-007 without weakening the Light Box doctrine. Its governing object is conformance evidence, not a new claim that every calculation is correct. A source pointer proves ownership. A test-file mention is an evidence lead. Neither is an exact-release receipt.

## Seven stages

1. **Family register and priority boundary.** Generate the complete public calculation denominator from `moira.facade.__all__` and OpenAPI, resolve aliases, assign every canonical calculation to one primary family, and keep product priority separate from conformance.
2. **Strongest existing exemplars.** Admit bounded partial contracts for mature reduction vessels, alternative-frame receipts, Pancha Pakshi, western electional composition, Hellenistic profile, signed motion witness, progressions, and primary directions. Residual and exact-release fields remain unresolved until replayed.
3. **Production-user coverage.** Scan the Website and Workspace authoring repositories at exact Git revisions. Promote only exact REST path literals and explicit public-Python imports to P0. Dynamic or indirect use remains a named limitation rather than an inference.
4. **Phenomena and relationship review.** Review event searches, stations, rise/set, eclipses, occultations, heliacal work, aspects, relationship, composites, Davison, and patterns. Preserve the audit's major-gap or mixed disposition where transport evidence varies.
5. **Vedic, classical, specialist, and facade-only closure.** Give every remaining family a reviewed structural disposition and evidence leads. `Reviewed` means its gap is classified; it does not mean the family passed the doctrine.
6. **Runtime repair and release enforcement.** Add replayable evidence contracts, an assurance matrix, stale-artifact detection, and a changed-surface gate. Runtime mathematics changes only when a reproduced defect—not an absent receipt—requires one.
7. **Exact release and public conformance status.** Generate a machine-readable and human-readable status for the exact source/inventory identity. The engine artifact may be prepared locally; publication, website edits, package release, and deployment require their own authorization.

## Evidence vocabulary

- `conformant`: every required contract field is resolved and the exact release is verified by receipts.
- `partial`: a bounded subset of the contract is supported; the unresolved fields remain visible.
- `not_applicable`: a reviewed field or calculation class has no meaningful application, with a reason and evidence.
- `unresolved`: evidence is absent, stale, contradictory, or not yet reviewed deeply enough.

Family review uses `strong_exemplar`, `partial`, `mixed`, `major_gap`, and `unresolved`. Those labels guide work; they never replace the per-surface conformance status.

## Generated-artifact maintenance

Repository-wide maintenance belongs to release preparation or explicit metadata
audits/documentation publication. Routine engine development uses focused tests
and the relevant scientific evidence, with direct commits/pushes when requested.
Source documentation can change without regenerating global inventories or
publishing the Git wiki. Deferred artifacts retain their earlier evidence
identity; they must not be described as current-worktree validation.

For release maintenance, use the project interpreter with the optional
development and server dependencies installed. From the repository root on Windows:

```powershell
.\.venv\Scripts\python.exe scripts\maintain_generated.py --check
.\.venv\Scripts\python.exe scripts\maintain_generated.py --refresh
```

`--check` is read-only and stops at the first stale or failed stage. `--refresh`
writes mechanical generator outputs in the current checkout, stops at the first
review/replay blocker, and runs the complete check sequence after a successful
refresh. Earlier outputs can have changed when a later stage fails; review the
scoped Git diff before publishing. Both modes use the invoking interpreter,
resolve imports from this checkout, disable automatic downloads, and retain
strict known-issue checking.

The dependency order is:

1. Generated REST reference blocks and Hellenistic inventories, which are inputs
   to the documentation index.
2. Calculation inventory, conformance manifest, family register, and assessment.
3. Assurance matrix, public status, and the existing source gate.
4. Git wiki mirror, after all canonical Markdown outputs are ready.

The product-usage snapshot, reviewed release baseline, conformance admissions,
and execution receipts retain their existing review and replay processes. When
an inventory change blocks generation, the command identifies the affected
stage and the review or replay needed. Review the new surface membership and
bindings, preserve original consumer-audit provenance, and execute the admitted
contracts when fresh evidence is required. Resume `--refresh` after resolving
the blocker. Execution receipts retain their actual originating source identity;
exact-release verification remains a separate release gate.

The wiki refresh uses `--no-prune` and discovers Git-tracked canonical pages.
Stage newly authored canonical pages explicitly before mirroring them. Review
the generated diff, publish the nested wiki first, then commit its gitlink with
the scoped parent changes. Use an isolated checkout when unrelated source work
is in progress; the command performs no staging, commit, push, or evidence replay.

### Separate fingerprint and execution identities

The v2 inventory records two hashes:

| Identity | Includes | Excludes | Used by |
|---|---|---|---|
| `surface_fingerprint_sha256` | The complete inventory payload, including its structural hash, engine label, discovery links, counts, and source locations | Its own hash field | Report identity and generated-artifact freshness |
| `structural_fingerprint_sha256` | Public export/route membership, aliases, ownership paths/names, classifications, direct Python declarations, and each REST operation's reachable schema constraints | Source line numbers, Markdown/test mention paths, owner-resolution diagnostics, classification prose, REST tags/prose, engine label, discovery counts | Reviewed baseline, product-use snapshot, manifest, family reports, and receipt binding |

Structural projection is versioned as
`moira.lightbox-structural-fingerprint/v1`. All consuming artifact schemas move
to v2; their existing `inventory_fingerprint_sha256` field now explicitly means
the structural hash. The v1 whole-report hash is never silently reinterpreted.
JSON hashing uses sorted object keys, compact separators, and UTF-8; surface
collections are sorted by stable surface ID for structural hashing. Python
declarations serialize explicit AST node fields, including empty and optional
fields; they do not depend on interpreter-specific `ast.dump()` presentation.

Python declaration hashes include parameter kinds, annotations, direct default
expressions, decorators, class bases, and directly declared result fields and
method signatures. They omit comments, docstrings, source positions, and function
bodies. REST hashes include request/response constraints and transitively
referenced schemas, including recursive schemas. Descriptions, examples, and
titles are annotations; fields actually named `description` or `title` and
their constraints remain part of the contract.

The inventory records FastAPI and Pydantic renderer versions as discovery
provenance, outside the structural hash. Use the recorded renderer profile when
reproducing a committed snapshot. The current snapshot uses FastAPI 0.136.3 and
Pydantic 2.14.1. A dependency upgrade that changes actual emitted constraints
still changes API identity and requires review; it must not be normalized away
as documentation drift. For example, Pydantic 2.14.1 adds
`additionalProperties: false` to eleven dataclass response schemas across five
routes. Those closed-object constraints are retained in the structural hash.
An unchanged API under a different renderer version retains its structural hash,
while the complete report records the new provenance. Validate such upgrades in
an isolated project environment to preserve concurrent work's dependencies.

This is API identity, not proof that implementations are equivalent. Transitive
Python dependencies, evaluated defaults referenced through other constants,
native code, resource contents, and function bodies still require their own
source/resource review and appropriate execution. A stable structural hash does
not refresh a receipt's source revision, engine version, timestamp, output,
contract digest, or release status. Exact-source replay and release checks retain
their existing boundary. Selective dependency-based replay is a separate task.

After a documentation edit or a source-line shift, run `--refresh` normally.
Discovery artifacts and the wiki must still be regenerated when stale;
`--check` compares their complete rendered content. Untracked local Markdown can
still change discovery links, so an isolated checkout remains useful for
preserving drafts. Such metadata drift no longer requires rebinding the reviewed
baseline, consumer audit, or execution receipts. Actual API changes still block
those bindings and require deliberate review and the appropriate replay.

#### One-time migration of retained local receipts

Retain the matching v1 inventory before generating v2, then migrate explicitly:

```powershell
.\.venv\Scripts\python.exe scripts\replay_lightbox_receipts.py --migrate-legacy-inventory C:\path\to\retained-v1-inventory.json
```

The command verifies the old inventory digest, its receipt binding, unchanged
contracts, and matching legacy membership/classification/ownership. It preserves
each original receipt byte-for-byte as a JSON value, including receipt IDs and
execution history. The v2 envelope records the old header and full receipt-set
digest so the old artifact can be reconstructed and checked. This reviewed
current API binding does not establish declaration/schema shapes at the time of
the old execution: v1 did not record them. Only local unreleased receipts may
use this migration; exact-source v1 evidence requires a fresh v2 replay.

Migration does not run tests. Maintenance never invokes it automatically.
Baseline and product-use snapshot schema migration is a separate reviewed edit
that preserves coverage thresholds, audit dates, consumer revisions, and
callsites. `--reclassify-existing` cannot migrate schemas or rebind a changed
structural hash; migrated execution records remain immutable. The assurance
matrix verifies receipt digests and migration history and cannot promote a
migration to exact-source evidence.

### Release checks and optional PRs

Release Hardening and Release Acceptance are manual/reusable workflows. They
do not run automatically for ordinary main pushes or PRs. PyPI's tag workflow
calls both from the same source commit and waits for both to succeed before
building distributions or publishing. No failure is ignored: docstring,
generated-artifact, minimum-Python compatibility, source/contract and scientific
regression checks remain part of release validation.

The **Generated Artifact Gate** still checks the read-only maintenance command,
its regression tests and the published wiki submodule at release time. The
full native/docstring and broader test jobs retain their dependency ordering.
Kernel-dependent checks still require their local resources and evidence;
hosted kernel-free acceptance is not a substitute.

The maintainer's normal workflow is focused local validation followed by a
direct commit/push when requested. Open PRs only on explicit request. Do not
introduce mandatory PRs or pre-push status checks as part of feature work.
GitHub protections are separate from workflow YAML; preserve force-push and
deletion safeguards and change settings only when explicitly authorized.

## Release boundary

The generated current-status artifacts are source-tree truth until an exact release receipt binds them to a source commit and package. They must not be described as deployed or current-production evidence before that release boundary is crossed. The Website and Workspace remain separate consumers and are not edited by this engine program.

Exact evidence binds receipts to the inventory fingerprint and contract digest:

1. `scripts/replay_lightbox_receipts.py --require-exact-source` records the clean source revision when `HEAD` and the clean worktree remain unchanged from the beginning through the end of the replay. `--reclassify-existing` only re-evaluates retained results under the same structural binding; it cannot update their execution identity or supply fresh release evidence.
2. The manifest, assurance matrix, and current status are regenerated from the applicable receipts and synchronized to `moira.wiki` via `scripts/sync_git_wiki.py`.
3. `scripts/check_lightbox_release_gate.py --exact-release` accepts either the bounded pre-commit worktree (containing only the approved generated evidence paths and optional `moira.wiki` gitlink) or any clean committed worktree whose nested `moira.wiki` checkout is clean and matches the gitlink. It does not require a separate two-commit parent-SHA ceremony.

### Civil calendar conversion

The `LB-FOUNDATION-TIME-TRUTH` replay directly measures `jd_from_datetime` and
`datetime_from_jd`. Each direction exercises 14 cases with both the Python and
native calendar implementations. The corpus covers years 1 and 9999, dates
around the Gregorian reform, century leap rules, fractional seconds, and
midnight boundaries. Forward cases include east and west offsets that cross
a UTC date boundary and a fractional-hour offset. The comparison uses the
proleptic Gregorian calendar throughout. [ERFA cal2jd](https://raw.githubusercontent.com/liberfa/erfa/master/src/cal2jd.c)
and [ERFA jd2cal](https://raw.githubusercontent.com/liberfa/erfa/master/src/jd2cal.c).

The forward oracle combines ERFA's two-part midnight JD with independently
normalized UTC clock time. The measured residual must be less than 50
microseconds in absolute value, allowing for binary64 JD rounding. The final
microsecond of year 9999 can round to the first Julian date of year 10000.
The inverse oracle decomposes the same binary64 JD with ERFA and checks the
calendar date, UTC label, and an absolute fraction-of-day residual below one
microsecond.

The contract also checks refusal of datetimes without a defined UTC offset,
UTC normalization outside the Python datetime range, nonfinite and
unrepresentable Julian dates, and inverse results outside years 1–9999.
Leap-second representation, historical calendar adoption, and UTC-to-UT1 or
UTC-to-TT conversion are outside this comparison. Each row has its own
measurement and requires a matching exact-source receipt for Conformant.

### Time scales and historical time

The same time contract measures the public `utc_to_tt`, `utc_to_ut1`, and
`delta_t_from_jd` outputs independently. For the atomic-era comparison, the
test constructs the civil date in ERFA and separately constructs the
nominal-day JD consumed by Moira. This preserves the different representations
on the 2016 leap day. Samples cover the first admitted daily EOP row, both
signs of DUT1, a positive leap step, and within-day interpolation of UT1−TAI.
DUT1 inputs come from the Bulletin A column of `finals2000A.all`, checked
against the admitted snapshot. [IERS product](https://datacenter.iers.org/versionMetadata.php?filename=latestVersionMeta%2F9_FINALS.ALL_IAU2000_V2013_019.txt)
and [ERFA UTC-to-UT1](https://raw.githubusercontent.com/liberfa/erfa/master/src/utcut1.c).

The historical comparison uses published HPIERS knots and their documented
DE430/LE430 tidal basis, including the selected later rows at duplicate
epochs, an intermediate interpolation, an ancient polynomial case and
the bridge into the first HPIERS knot. The no-EOP probes also reconstruct
representative aggregate epochs and rounded means from the admitted USNO
monthly samples before checking model routing. [Historical table](https://hpiers.obspm.fr/eop-pc/earthor/ut1lod/lod-eclipses.html),
[USNO monthly series](https://maia.usno.navy.mil/ser7/deltat.data), and
[ancient polynomial](https://eclipse.gsfc.nasa.gov/SEcat5/deltat.html).

Controlled fixtures verify the historical UT1 proxy and its final-day 1972
handoff, zero DUT1 as valid data, internal gap interpolation, both outer
tapers and fallback without EOP. The future probes verify the numerical
scenario and the use of the last admitted atomic offset. The conversion
limits are 100 microseconds and the scalar Delta T limit is 5 microseconds
for these reproduction comparisons. Those limits measure agreement with the
selected sources and policy equations. Physical uncertainties remain those
of the source products. Future Earth rotation, future leap decisions, and
civil labels for the inserted leap second are outside the corpus. The three
scalar receipts bind each named case to the exact input Julian date and
reference offset in the [reviewed operand fixture](../../tests/evidence/lightbox/time_scale_reference.json).
During replay, the independent test recomputes the reference before it
records the reviewed value. A receipt with a substituted Julian date or
reference offset fails validation.

### Local sidereal time

The `LB-FOUNDATION-TIME-TRUTH` replay records 50 signed angular residuals for
`local_sidereal_time_with_truth`. Five UT1 epochs from J1500 to J2100 each cover
both TT sources in mean mode and in the four apparent correction combinations.
The fixture uses five east-positive longitudes from −180° to +180°. Both sides
use identical time coordinates. Explicit TT is deliberately displaced by two
days from UT1 to detect accidental substitution, and caller corrections are
synthetic operands chosen to distinguish their source from derived values.

PyERFA `gmst06` supplies Greenwich mean sidereal time and `gst06a` supplies
Greenwich apparent sidereal time for the derived path. For caller corrections,
`ee00` evaluates the equation of the equinoxes using the supplied inputs plus
`nut06a` or `obl06` where a correction is absent. The comparison adds the same
longitude and wraps the angular residual to ±180°. Its absolute value must be
below 0.001 arcseconds for every case. The contract also checks the reported
time and correction operands, source labels, normalization, and invalid-input
refusals. The receipt records the epoch pairs, scenario labels, longitude,
PyERFA version, and per-case residual. The comparison measures the sidereal
reduction under those operands. The underlying Delta T model and physical
accuracy of user-supplied corrections are outside the corpus.

The manifest keeps the row Partial for local, historical-source, or earlier
apparent-only evidence. It marks the row Conformant when the complete measured
corpus passed from a clean exact source and the engine source still matches
that receipt. Generated attestation reports can change after replay while
retaining that source binding.

The same contract records a separate 60-case residual for the public
`local_sidereal_time` angle. Each of the five UT1 epochs crosses both TT
paths, the omitted nutation default and positive and negative caller nutation,
and the native and Python implementations. The oracle uses PyERFA `gmst06`
plus `ee00` with mean obliquity from `obl06`, then adds east longitude and
wraps to [0, 360) degrees. The explicit TT offset remains a synthetic routing
probe. [ERFA GMST](https://github.com/liberfa/erfa/blob/master/src/gmst06.c)
and [equation of the equinoxes](https://raw.githubusercontent.com/liberfa/erfa/master/src/ee00.c).

The scalar check validates dispatch, default equivalence with explicitly
supplied zero nutation, compatibility obliquity, longitude wrap, and refusals
of nonfinite inputs. The default retains the complementary terms. A J2000
probe distinguishes those terms from a mean-only result. Each wrapped
residual must have an absolute value below 0.001 arcseconds. Both sides use the same
UT1 and TT, so the comparison is bounded to the sidereal reduction. The
scalar row requires its own measurement and a matching exact-source receipt.

### Geometric horizontal coordinates

The `LB-FOUNDATION-FRAME-SINGULARITY-TRUTH` replay measures
`equatorial_to_horizontal_with_truth` against PyERFA `hd2ae` for ten defined
cases. The corpus includes both hemispheres, the horizon, the azimuth wrap,
and directions close to the vertical and to the geographic pole. Recovering
altitude and azimuth from the east, north and up components keeps the angles
stable near the vertical. Azimuth increases clockwise from north.

Four separate cases verify the analytic altitude at the zenith, nadir and both
geographic poles. These cases require `azimuth_defined=False` with the legacy
zero placeholder. They carry an unavailable azimuth residual in the receipt.
Every defined angle comparison uses a strict 0.001 arcsecond limit. The
contract also verifies input refusals and canonical angle ranges. Refraction,
polar motion, epoch inference and body ephemerides are outside this admission.

The manifest records the altitude and azimuth residuals and the singular-case
invariant. A matching clean exact-source replay is required for Conformant.

The same 14 cases exercise the public `equatorial_to_horizontal` tuple
directly. The contract checks `(azimuth, altitude)` ordering, ranges, and
invalid-input refusals. In the four singular cases the tuple's azimuth element
must equal its 0° placeholder, and the receipt records an unavailable azimuth
residual. The manifest records the tuple measurement independently and
requires a matching exact-source receipt. [ERFA horizontal transform](https://raw.githubusercontent.com/liberfa/erfa/master/src/hd2ae.c).

### Aspect strength and chart assembly

The `aspect_strength` receipt compares the admitted orb, allowed orb, and
surplus with rational arithmetic. It independently computes exactness as the
ratio of remaining headroom to the admitted window, with a categorical value
of one for whole-sign aspects. Seven cases exercise longitude, both
declination relations, whole-sign mode, and the numeric window boundary.
Separate tests reject invalid operands. The evidence starts after aspect
admission and makes no claim about interpretation.

The `POST /v1/chart-shape/classify` receipt exercises all seven Jones decisions
through HTTP with controlled whole-chart longitudes. The comparison rebuilds
the gaps, boundary orbs, clusters and detector outcomes. Coincident
longitudes have a full 360-degree closing gap and a zero-degree occupied arc.
Ties are ordered by body name so changing the input order preserves the
result. Bundle and Bowl threshold cases, a wrapped Seesaw and rejected body
sets are included. These are tests of Moira's declared deterministic
implementation of the source method. [Jones, Essentials of Astrological Analysis, chapter 2](https://sabianpublishingsociety.org/books/essentials_2.html).

The `POST /v1/chart` and `POST /v1/chart/reduction` receipts each carry separate
comparisons to frozen DE441 Horizons observer quantities 20 and 31. The
authority sample uses all ten default bodies at J2000 and the April 2024
topocentric Moon. For the geocentric sample, the direction, range and
longitude-rate limits are 1 arcsecond, 0.25 km and 0.002 degrees/day. The Moon
topocentric comparison uses 2 arcseconds and 2 km. Its returned speed is
geocentric, so the topocentric motion is outside the rate comparison.
Horizons uses the IAU76/80 ecliptic of date and Moira uses its IAU 2006/2000A
realization. [Horizons observer manual](https://ssd.jpl.nasa.gov/horizons/manual.html#output)
and [frozen reference data](../../tests/evidence/lightbox/chart_horizons_reference.json).

Eight separate composition cases per route verify default, explicit, empty,
unknown-time, observer, historic, mixed-catalog and topocentric asteroid selections,
including optional lunar nodes and a warm cache response. The historical
case checks both clocks explicitly. The legacy `jd_tt` is the civil-clock
TT used for chart obliquity and Delta T. The additive
`major_body_ephemeris_jd_tt` field gives the reader-bound TT for the sampled
major-body evaluation and is null when no major body is returned. Request
validation is exercised separately. The receipt measures the stated
chart assembly and sampled major-body authority comparisons. Individual
catalog orbit and node accuracy remain governed by their own evidence.

### Dated houses and true lunar apogee

- `calculate_houses` replays 3,888 dated tropical figures in the existing
  Swiss Ephemeris 2.10.02a corpus, using normal dispatch and the Python house
  path. The receipt records each system's maximum wrapped cusp residual.
  For coincident Horizontal cycles at the equator, the ordered-opposite cusp invariant governs the equatorial limit.
- Both dated Houses routes compare all 12 cusps per figure and check system
  selection, requested and applied policy, classification, and fallback
  provenance. All 27 systems have direct dated comparisons. The added
  Alova-Topocentric, Carter, Equal from MC, Makransky Sunshine, Sun-Anchored
  Equal, Porphyry (5° Prespan), Pullen SD/SR, Solar Sign, Savard-A, Śrīpati and
  Zariel cases evaluate independent solar, equatorial and ecliptic
  constructions. The source packets in [house doctrines](../01_doctrines/houses/)
  identify the published laws and worked examples. ERFA derives the local
  orientation, and the admitted UT1-to-TT policy supplies its TT input.
- The [experimental polar proof register](EXPERIMENTAL_POLAR_HOUSE_PROOF.md)
  supplies the 18 dated witnesses for Placidus, Koch, Regiomontanus, Topocentric,
  Campanus and Alcabitius. The numeric timestamp is treated as UT1, as in that
  register's Python example. The HTTP replay finds the civil instant that
  normalizes to that UT1. P3 and K3 use the equivalent longitude −70° in the
  admitted input range. In A3, the printed MC differs from the independent
  dated meridian by 0.003273°, while the rising cusp agrees. The receipt uses
  a separate reconstruction from the rising right ascension and trisected
  equatorial arcs for A3. The historical table remains in the proof register.
- The public evidence also checks regular and compressed Pullen quadrants,
  explicit and ephemeris-derived solar inputs, tropical and shifted labels,
  available boundary planes and disclosed cusp-only geometry, valid and
  refused experimental searches for each solver, strict and default choices,
  unknown codes, chained fallbacks, Porphyry/Equal/Whole Sign policies,
  an unordered APC figure, and a rejected degenerate fallback. Both HTTP
  variants verify the unknown-time and invalid-datetime responses.
- `true_lilith` computes the Earth-centered osculating apogee from the lunar
  position and velocity, then rotates into the true ecliptic of date. The rate
  is a wrapped central difference over a fixed TT half-span of 0.002 days.
  The frozen comparator uses JPL Horizons DE441 state vectors and CSPICE
  reads of the official short INPOP19a SPK, with a vector triple-product
  expansion and ERFA IAU 2006/2000A rotation.
- An exact receipt can advance `true_lilith` when both of its supported lunar
  state routing branches were measured. The six DE441 cases require the
  normal engine kernel. Set `MOIRA_INPOP19A_SHORT_BSP` to the official short
  IMCCE SPK listed in the fixture to replay its two route cases. The offline
  tests verify the BSP digest. A DE441-only replay records the six residuals
  and retains Partial status.

### Relative planets and dated position routes

- The relative-planet replay compares geometric center-target ICRF vectors
  from [JPL Horizons](https://ssd-api.jpl.nasa.gov/doc/horizons.html). ERFA
  rotates each epoch into the true equinox and ecliptic of date. The
  center and the two UT1 stencil endpoints test direction, distance and
  signed longitude rate, including a wrap through 0°. The optional
  official short INPOP19a SPK is compared with independently read CSPICE
  vectors. The default contextual reader and explicit reader are replayed.
- The dated REST position envelopes preserve `jd_tt` from the civil instant
  and identify the serving clock separately as `ephemeris_jd_tt`. The
  observer sidereal angle and obliquity follow the reader's epoch and
  selected mean or true frame. The planetary reduction exposes the actual
  final center and names its single-body pipeline. The replay checks its
  terminal stage at six-decimal longitude precision.
- Ordinary and reduction planet routes replay the frozen apparent Horizons
  chart samples through their own entry points. Geometric vectors verify
  the mean and true modes and a historical clock. The correction matrix,
  asteroid and comet selection, and refused body or observer requests have
  separate result and truth witnesses. The catalog cases verify composition
  and coverage behavior against the corresponding engine calculations.
- The airless sky comparison measures topocentric directions and range
  against Horizons quantities 2, 4 and 20. Correction combinations and
  asteroid and comet routing have separate result and trace witnesses.
- Sky altitude can include optical bending from the spherical two-layer
  atmosphere of [Hohenkerk and Sinclair](https://assets.admiralty.co.uk/public/documents/2025-08/naotn63.pdf?VersionId=yR9m_ZlDi5p7I9mQjnBLr5NWfotPx064).
  The production integrator evaluates the radius integral with a fourth-root
  change of variable and solves for the apparent angle. The atmospheric
  profile uses observer pressure, temperature, relative humidity, latitude
  and elevation. It uses 0.574 µm light and a 6.5 K/km lapse rate.
- The model traces rays from the zenith down to the apparent astronomical
  horizon. The corresponding geometric limit depends on the observer and
  weather, and can be below 0°. Outside that ray range the result retains
  airless altitude with `below_model_horizon` in the truth response. The
  tested environment supports pressure above 0 and at most 1100 mbar,
  temperature from −60 to 50 °C, relative humidity from 0 to 1 and observer
  elevation from −500 to 9000 m. Water-vapour pressure must be lower than
  total pressure. An out-of-model environment returns airless altitude with
  `outside_model_environment`. Disabling refraction reports `disabled`.
  Both response forms expose the geometric altitude, applied bend, model
  and grazing limit when available. Geometric horizon dip, terrain
  visibility, local inversions and ducting are outside this model.
- The replay compares both REST forms against 15 frozen samples generated
  by an independent angular-variable quadrature, including the zenith,
  geometric horizon, both sides of the grazing limit, the former −4.4°
  failure and weather and elevation extremes. The altitude and model
  boundary must agree within 0.01 arcsec. Six published HMNAO table values
  provide a separate 0.02 arcsec check. Seven policy cases cover disabled
  correction and weather bounds. Five paired airless/refracted Horizons
  matches compare the altitude increment under its nominal atmosphere.
  The comparison bands are 45 arcsec for the sampled near-horizon cases and
  12 arcsec for the two higher cases, reflecting the difference between
  atmospheric models. The fixture records the source URLs and digests.
- To advance the geometric and planetary receipts, set
  `MOIRA_INPOP19A_SHORT_BSP` to the official short IMCCE BSP linked in
  `tests/evidence/lightbox/position_reference.json`. The test verifies the
  BSP digest. DE441-only replay retains its numerical evidence and Partial
  status for these entries.

### Dated ayanamsa and single-longitude Nakshatra placement

- The public scalar and dated REST ayanamsa calls replay 17 named systems,
  35 typed selections and three caller-defined J2000 anchors in mean and
  true modes at two UT1 epochs. This includes all ten modern live-star
  names, both source catalogues and products for all five polar stars,
  both readings of the libration, the Sūryadeva reconstruction, the four
  Grahalāghava year/stepping selections and all eight Galactic presets.
  The single-position Nakshatra route replays the same selections in true
  mode. Ayanamsa inputs are UT1 Julian days, and the receipt compares the
  operative TT with the clock at the same epoch after one conversion.
- [ERFA P03 precession](https://github.com/liberfa/erfa/blob/v2.0.1/src/p06e.c)
  and IAU 2000A provide the frame reduction. Independent ERFA stellar and
  Galactic paths use the same catalogue operands and DE441 where relevant.
  Textual arithmetic uses the published rules and worked examples in the
  [ayanamsa source dossier](../05_research/fixed_stars/AYANAMSA_ANCHORS_IN_ORIGINAL_TEXTS.md).
  The replay accepts strictly below 0.001 arcsec for polynomial, textual
  and Galactic paths and below 0.01 or 0.02 arcsec for astrometric and
  apparent star paths, respectively. The named `swetest` fixture measures
  cross-model agreement in its separately documented bands.
- Both REST routes use the serving engine's reader for apparent stars and
  report the requested and actual reduction. Kernel-free selections can
  still resolve without a reader, while an apparent selection without a
  reader returns a kernel-readiness error. Named missing-star and
  missing-registry fallbacks are tested separately from reader failures.
  The scalar preserves its documented unwrapped offset and the REST
  offset is in [0°, 360°).
- [The PAC Panchang explanation](https://packolkata.imd.gov.in/panchang/en/explanation)
  defines the 27 equal 13°20′ divisions used by the single-position route.
  The corpus exercises all 107 internal boundaries of the four quarters
  per mansion, a value on either side of each, each immediately preceding
  binary64 value and the 0°/360° seam. Exact boundaries begin the new
  quarter. The first predecessor of an internal mansion boundary retains
  the documented recovery rule; the zodiac seam retains the preceding
  mansion for negative values below zero.
- The result certifies the recorded model reductions and partition, with
  the source-choice and catalogue limits described in the
  [ayanamsa doctrine standard](../02_standards/AYANAMSA_DOCTRINE_STANDARD.md).

### Chart-wheel packet

The replay calls the engine's chart-wheel packet through HTTP. It checks
the nested chart and house vessels against their direct engine routes and
reconstructs the zodiac, cusp endpoints, house arcs, plotted bodies and
aspect chords with an independent complex-plane rotation. Directed
half-open arcs independently determine house membership, including at 0°.
All four orientations, five preset configurations, both glyph sets, four
label modes, enabled and disabled aspect selection, tier 0/1/2 and null,
all four optional harmonic sets, node overrides, default and selected
bodies, unknown time, topocentric input, empty input, and admitted catalog
objects have direct packet cases. The 27 house systems are exercised at a
temperate latitude. A separate polar Koch case checks the default
Porphyry fallback and its reported reason.

- Coordinates must agree within 1e-12 wheel units. Angular projections,
  aspect orbs and label separation must agree within 1e-9 degrees.
  Independent graph connectivity tests transitive collision groups across
  the seam and weighted examples measure label displacement. A symmetric
  group with zero resultant uses a deterministic member longitude and
  reports the choice in `center_method`. Empty and hidden labels have
  no separation warning, and dense feasible packing reports the actual
  available separation. Labels preserve the astronomical point geometry.
- [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/manual.html) provides
  frozen DE441 apparent directions and ranges for the geocentric J2000
  chart and a New York topocentric eclipse Moon. The direction/range
  limits are 1 arcsec/0.25 km and 2 arcsec/2 km respectively. A dated
  Placidus packet directly compares its cusp primitives with the frozen
  Swiss Ephemeris house corpus at a 0.001-degree tolerance.
- Validation probes non-finite config values, an orb scale that would
  overflow the allowed orb, unknown options and bodies, unavailable
  house orientation, unknown-time house requests, invalid observers and
  naive timestamps. Decision and provenance checks require zero
  mismatches. The receipt covers engine primitives. Font metrics and
  pixel placement belong to the renderer.

### True obliquity

The `LB-FOUNDATION-FRAME-SINGULARITY-TRUTH` replay compares both true-obliquity
surfaces at five TT epochs from J1500 to J2100. It independently checks the
mean component against PyERFA `obl06`, the nutation in obliquity against
`nut06a`, and the sum against both public calculations. Each epoch exercises
registered native nutation and the Python evaluator. Every recorded residual
is strictly below 0.001 arcseconds. The contract checks the recorded TT input
and model identities, exact scalar agreement with the truth sum, and refusal
of nonfinite epochs.

### Ecliptic to equatorial coordinates

The same replay compares the tuple and truth surfaces independently with
PyERFA's spherical-to-Cartesian conversion and rotation about the x-axis by
the supplied obliquity. The 18 cases include longitude wrap, signed and
wrapped obliquity, both ecliptic poles, and near or exact equatorial poles.
Direction and declination are measured in all cases. A numeric RA residual
is recorded for each of the 15 geometrically defined cases. The bound for
the full fixture set is 0.001 arcseconds, with the original three fixtures
retaining their 1e-8 arcsecond limit.

The vector projection uses the same polar threshold as the nullable frame
transform. A target planar norm at or below 1e-14 gives undefined RA. Both
numeric entry points return 0° as their placeholder, and the receipt records
an unavailable RA residual for those cases. The nullable transform exposes
the undefined coordinate directly. The comparison covers rotation at a
single supplied epoch and checks the input and frame metadata, angle ranges,
and invalid-input refusals.

Each of these four public surfaces has separate residual fields. A matching
clean exact-source replay is required for each Conformant disposition.

### Conjunction searches and nominal orbital resonance

The conjunction contract measures each public scalar or truth entry point.
The geocentric reference uses airless apparent ICRF right ascension and
declination from JPL Horizons quantity 45. The heliocentric reference uses
geometric ICRF Sun-centered vectors at the same TDB epoch, with no
light-time correction. Independent ERFA IAU 2006/2000A rotations reduce both
to true ecliptic longitude of date. The frozen authority fixture preserves
the API parameters, response digests, and five near-root observations per
body. A six-hour survey identifies each candidate window. A local cubic
root and a central quadratic cross-check recover the dated reference events.
The comparison is bounded to these samples and their time/frame conventions.
[Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html)

The corpus covers the 1980–81 Jupiter–Saturn triple conjunction, their
December 2020 crossing, the November 2019 Mercury–Sun crossing,
Mercury–Earth and Venus–Earth heliocentric conjunctions, and empty ranges
in each frame. Separate geocentric verified-interval cases check event
ownership, signed crossing and derivative bounds, serving DE441 record
identities, and absence of unresolved intervals in the reviewed windows.
The numeric acceptance limits are 0.1 seconds in TT and 0.002 arcseconds
in wrapped longitude. Event and policy mismatches must be zero. Sampled
searches retain their documented resolution and do not prove unobserved
intervals free of additional crossings.

Resonance compares all 72 ordered distinct pairs of the nine existing
nominal Earth-day periods. Exact rational arithmetic independently computes
the period ratio and beat interval. Enumeration of denominators 1 through
50 checks the discrete rational selection. The emitted period fields are
also checked directly on the truth surface. The frozen operands preserve
Moira's nominal table for this test. The current NASA Saturn fact sheet
lists a different nominal period. Both resonance entries retain Partial
status pending provenance and precision review of the adopted periods.
Approximation errors in this
contract concern the nominal model and do not establish dynamical libration
or predict the recurrence of observed events. [NASA Saturn fact sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/saturnfact.html)

### Stations and retrograde state

The planetary cases for the three HTTP paths use independent frozen Horizons airless apparent
ICRF angles from DE441. The source fixture preserves request parameters,
response digests, and near-station directional samples. ERFA rotates the
directions into the true ecliptic of date. A local longitude fit and its
wrapped centered difference at ±0.002 TT days independently establish
the station and rate references. The corpus includes all eight
retrograding planetary bodies, 21 stations over the recorded windows,
and positive and negative rates for each body. [JPL Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html)

Search tests the entire sampled event sequence. Next checks the first
event and its null headers. The state route tests the strict negative
rule, including a zero rate. The evidence also covers Sun and Moon,
explicit and default coarse steps, a deliberately coarse cell that
misses an interior pair of sign changes, and invalid operands. The
timing, longitude, and rate tolerances are 2 seconds, 0.002 arcseconds,
and 2e-7 degrees per day. UTC labels are independently transformed back
to TT with a 100-microsecond acceptance limit. The station formatter
converts UT1 to UTC and can serialize a leap-second label.

The catalog cases use the installed `moira-asteroids 2026.11.24.1` SPKs for
Ceres, Vesta, Pallas, Chiron, Eros, and Sedna. CSPICE evaluates the kernel
with converged light time. ERFA applies finite-distance deflection,
aberration, and the true-ecliptic rotation. The reference uses a wrapped
central difference at Â±0.5 TT days with obliquity at the central epoch.
The 2024 window includes nine stations and 20 signed-rate samples.
Eros exercises the empty search and next-station reason.

The replay checks the actual routed asteroid state on all three paths
and records the target, SPK type, catalog version, manifest hash, and
kernel hash in each measured case. The station response describes the
planetary context for these bodies. Install the catalog release named
in the [reference fixture](../../tests/evidence/lightbox/station_asteroid_reference.json)
for replay. Moira discovers it from the usual kernel directories or
`MOIRA_SOVEREIGN_SMALL_BODY_MANIFEST`. A different serving kernel
requires a new numerical comparison for its data. The evidence covers
the sampled windows under the sign-change search policy.

The offline reference builder is `scripts/build_lightbox_asteroid_station_reference.py`.

### Rise, set, and twilight

The two REST routes replay frozen DE441 observer tables from JPL Horizons.
The fixture records the requests, response digests, one-minute airless
altitude and hour-angle brackets, and UT1 minus UTC at those brackets.
The tests interpolate the crossings, then compare the route's UT1 Julian
dates and UTC labels separately. Rise/set uses the requested geometric
threshold. Meridian transits use upper and lower hour-angle crossings.
The measured body cases are Sun, Moon, Venus, and Sirius. The Sirius
test applies ERFA to Moira's published stellar operands for astrometric
and apparent place, checks their difference, and compares both to the
minute-resolution USNO table. [JPL Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html)

The rise/set cases check default, centre and lower limb, fixed mean
disc, refraction off, the legacy Hindu threshold, and explicit horizon
precedence. The fixed-disc selector currently uses the same mean-disc
constants in either state. These are model-defined horizon crossings
using the sampled observers.

Twilight pairs dawn and dusk with the local solar date. The solver
uses geometric Sun-centre altitudes of -6, -12, and -18 degrees for
civil, nautical, and astronomical twilight. Its sunrise and sunset
threshold is -0.8333 degrees. Cases cover next-UTC-day dusk, midsummer
polar daylight with no events, and midwinter twilight without sunrise
or sunset. The published Boston and Hartford times are the frozen USNO
table rows exercised in the integration suite. [USNO rise, set, and twilight definitions](https://aa.usno.navy.mil/faq/RST_defs)

The evidence requires timing residuals below 0.25 seconds for Horizons
and 0.5 seconds for the ERFA stellar cases. Published minute-resolution
comparisons use a 120-second tolerance. The returned civil labels must
agree with the UT1 events within 0.002 seconds. The serializers use the
shared UTC calendar conversion, including inserted leap seconds.
