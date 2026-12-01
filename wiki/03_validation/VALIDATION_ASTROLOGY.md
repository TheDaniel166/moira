# Moira Validation Report - Astrology

**Version:** 1.8
**Date:** 2026-12-01
**Runtime target:** Python 3.14
**Validation basis:** source rules and geometric invariants establish the
calculation. External engines corroborate cases with comparable definitions.
Regression fixtures preserve previously verified behavior.

> **Recent release evidence.** The source-scoped Pancha Pakshi boundary,
> dignity policy controls, Gauquelin g5 corpus, spatial house-boundary
> geometry, and node/family evidence added in Moira 5.1-5.2 is indexed in the
> [5.1-5.2 release validation ledger](RELEASE_VALIDATION_5_1_TO_5_2.md).
>
> **Hellenistic engine gate evidence.** Current source ownership, admission
> qualifications, and exclusions are recorded in the
> [Hellenistic source validation audit](HELLENISTIC_SOURCE_VALIDATION_2026-07.md).
> The [capability matrix](HELLENISTIC_CAPABILITY_MATRIX.generated.md) and
> [API inventory](HELLENISTIC_API_INVENTORY.generated.md) are generated from
> the current runtime and fail their test gate when they drift.

---

VED-010 source-selected Lagna, Navamsa, placement restrictions and optional
Shadbala composition are recorded in the [9 October 2026 receipt](MUHURTA_LAGNA_VALIDATION_2026-10-09.md).
Its source audit also corrects exact D9 boundaries and the directional
Venus-to-Moon natural relationship in their shared owners.

## 1. Executive Statement

This document covers the astrological convention layer of Moira: techniques
that are built on top of the astronomy engine but involve definitional choices
specific to astrological tradition.

The validation standard here differs from the astronomy layer:

- House geometry, sidereal conventions, and aspect semantics each have a
  technique-specific authority and tolerance.
- Cross-engine cases supply the same inputs and declare differences in
  conventions, such as polar fallback or exact-aspect motion.
- The paper validates calculations and source-defined rules. Empirical claims
  about interpretation and predictions are outside its scope.

### 1.1 Current Rerun Receipt

The 2026-12-01 comparison ran from the project `.venv` on Python 3.14.8,
with the local DE441 resource for the ephemeris-bound fixture tests.
The Moira source baseline was 6.15.0 (`dd715c3b1504`) with the validation
changes described on this page.
The three external-reference pytest modules passed all **61 tests**, with zero
skips. The J1900 test executed against all ten bodies and confirmed zero major
aspects within 1°. The Swiss house command completed **7,416 rows** with zero
failures, including 7,386 numerical comparisons and 30 exact-equator geometry
checks. The pinned non-Swiss comparisons are described below.
The broader selection of house, sidereal, aspect and Vimshottari tests
passed **2,671 tests** with zero skips during the house pass.
The follow-up selection covered sidereal and motion, rule engines, timing,
directions, external fixtures, and Hellenistic and Vedic contracts. It
passed **3,966 tests** with zero failures or skips across four workers. Its
resource receipt recorded 256 successful DE441 uses. A separate selection
of Vedic and Western source-rule tests and native calendar parity passed
**1,424 tests** with zero skips. These selections overlap, so their totals
are recorded separately.

The May 2026 whole-paper rerun remains historical evidence. The December
checks are reported by the specific fixture, technique, or test selection.

### 1.2 Additional engine comparisons

The house probes use ecliptic cusp longitudes in degrees and circular
residuals. Zodiacs.org receives the same ARMC, geographic latitude and true
obliquity as Moira. Astrolog receives those inputs plus the same Ascendant and
Midheaven, isolating the cusp construction. LibEphemeris receives ARMC and
true obliquity from Moira for the existing Azimuthal rows.

| Comparator | Executed coverage | Result |
|---|---|---|
| [Zodiacs.org Engine 3.0.0](https://www.npmjs.com/package/@zodiacs/engine/v/3.0.0) | 390 cusp cases across 13 systems, 12 polar cases, 30 major-aspect cases, eight custom ayanamsa cases and 20 named mean-ayanamsa diagnostics | Largest cusp residual 0.00000263″. All polar and aspect cases met their stated policies. Largest custom ayanamsa residual 0.00116″. |
| [LibEphemeris 4.0.0](https://pypi.org/project/libephemeris/4.0.0/) | 432 Azimuthal rows from the cached `swe_t.exp` corpus | 402 numerical Moira comparisons within 0.00000271″ and 30 explicit geometry checks. LibEphemeris reproduced the same 30 unordered Swiss cusp cycles. Its largest residual against the Swiss fixture was 0.00405″. |
| [Astrolog](https://github.com/CruiserOne/Astrolog/tree/5bf172ea231c4b6ea3d7e09ca307571354a41e8a) | 90 native cusp cases across Śrīpati, Pullen Sinusoidal Delta and Pullen Sinusoidal Ratio | Largest residual below 0.000001″ with identical supplied angles. The probe calls `ComputeHouses()` in a build with `MATRIX` enabled and both `SWISS` and `PLACALC` disabled. |

The same pinned Zodiacs.org run also compares supplied-input midpoint,
annual profection, Firdaria, Zodiacal Releasing, nakshatra, Navamsa and
Vimshottari calculations. The relevant sections give the common inputs,
denominators, and policy limits. [Zodiacs.org timing methods](https://github.com/zodiacs-org/engine/blob/main/docs/timing-hellenistic.md) ·
[Zodiacs.org Vedic methods](https://github.com/zodiacs-org/engine/blob/main/docs/vedic.md)

For the synthetic tropical house grid, ARMC is 17°, 47°, 92°, 211°, 278° or
337°, obliquity is 23.44°, and latitudes are −60°, −45°, 0°, 52° and 60°.
Moira, Zodiacs.org, and Astrolog use a `1e-6°` numerical acceptance threshold
for cases on this domain. The additional +75° Zodiacs.org cases assert polar
policy directly. Zodiacs.org used Whole Sign in all 12 Placidus and Koch cases.
Moira used Porphyry in eleven and retained an ordered Placidus solution at
ARMC 92°. LibEphemeris uses the Swiss fixture threshold of 3.6″. Its use of the
same compatibility convention at the exact equator limits corroboration
there. [Zodiacs.org house source](https://github.com/zodiacs-org/engine/blob/main/src/houses.ts) ·
[LibEphemeris Azimuthal source](https://github.com/g-battaglia/libephemeris/blob/python-v4.0.0/core/src/houses/specialized_systems.rs#L23)

### 1.3 Replaying the comparisons

For the Swiss fixture and the project test slice, run these commands from the
repository root in PowerShell.

```powershell
$env:MOIRA_NO_DOWNLOAD = '1'
$env:MOIRA_STRICT_KNOWN_ISSUES = '1'
.\.venv\Scripts\python.exe -X utf8 scripts/compare_swetest.py --offline
.\.venv\Scripts\python.exe -m pytest tests/integration/test_houses_external_reference.py tests/integration/test_sidereal_external_reference.py tests/integration/test_aspects_external_reference.py -o addopts='' -q
```

Replay the ayanamsa source rules, independent frame calculations, REST
contracts, and the institutional Lahiri event corpus with these commands.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_ayanamsa_doctrine.py tests/unit/test_ayanamsa_anchor_product.py tests/unit/test_galactic_ayanamsa.py tests/unit/test_sidereal.py tests/unit/test_sidereal_nakshatra_boundaries.py tests/integration/test_ayanamsa_polar_erfa.py tests/integration/test_galactic_ayanamsa_erfa.py tests/integration/test_sidereal_external_reference.py tests/server/test_server_ayanamsa_doctrine.py tests/server/test_server_sidereal_routes.py tests/server/test_server_sidereal_context.py -m 'not external_network' -o addopts='' -q
.\.venv\Scripts\python.exe -m pytest tests/integration/test_erfa_validation.py -k general_precession -o addopts='' -q
.\.venv\Scripts\python.exe scripts/reconcile_pac_solar_ingresses.py
```

The named timing and condition references can also be replayed directly.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/integration/test_progressions_external_reference.py tests/integration/test_vimshottari_external_reference.py tests/integration/test_parans_external_reference.py tests/integration/test_gauquelin_external_reference.py tests/unit/test_primary_direction_campanus_topocentric_authority.py tests/unit/test_primary_direction_special_target_authority.py tests/unit/test_hellenistic_source_goldens.py tests/unit/test_hellenistic_inventory_generation.py -m 'not external_network' -o addopts='' -q
```

Prepare the non-Swiss tools outside the checkout. The install commands fetch
packages and Astrolog source. Subsequent comparisons run offline. The receipt
used Node 24.15.0, NumPy 2.4.3, and GCC 15.2 under WSL for Astrolog. The
`vendor` directory should be accessible from Windows and your Linux shell.

```powershell
$vendor = Join-Path $env:TEMP 'moira-astrology-comparators'
New-Item -ItemType Directory -Force -Path $vendor | Out-Null
npm.cmd install --prefix $vendor --ignore-scripts --no-audit --no-fund @zodiacs/engine@3.0.0
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --target "$vendor/libephemeris-wheel" libephemeris==4.0.0 numpy==2.4.3
git clone https://github.com/CruiserOne/Astrolog.git "$vendor/astrolog"
git -C "$vendor/astrolog" checkout --detach 5bf172ea231c4b6ea3d7e09ca307571354a41e8a
```

In Bash, set `vendor` and `moira` to the Linux paths of that directory and the
Moira checkout. Build in a separate directory from the Astrolog checkout.

```bash
mkdir -p "$vendor/astrolog-build/source"
git -C "$vendor/astrolog" archive HEAD | tar -x -C "$vendor/astrolog-build/source"
cd "$vendor/astrolog-build"
sed -i -E 's@^#define (SWISS|PLACALC|X11|GRAPH|JPLWEB|ATLAS|PS|META|SVG|WIRE|TIME) @//#define \1 @' source/astrolog.h
flags=(-O2 -ffunction-sections -fdata-sections -Wno-write-strings -Wno-narrowing)
g++ "${flags[@]}" -Dmain=astrolog_original_main -c source/astrolog.cpp
g++ "${flags[@]}" -c source/{calc,atlas,charts0,charts1,charts2,charts3,data,express,general,intrpret,io,matrix}.cpp
g++ "${flags[@]}" -I source -Wl,--gc-sections "$moira/scripts/astrolog_house_probe.cpp" ./*.o -o astrolog_house_probe
```

Set `$probeWsl` to the absolute Linux path of that executable, then run from
the Moira checkout in PowerShell. The command fails on missing tools,
incomplete corpora, or a failed assertion. The scripted comparisons are a
local validation target, with no Moira runtime or CI dependencies added.

```powershell
.\.venv\Scripts\python.exe scripts/compare_astrology_engines.py --vendor $vendor --astrolog-source "$vendor/astrolog" --astrolog-command wsl.exe -e $probeWsl
```

---

## 2. Validation Surface

| Domain | Oracle / basis | Enforcement | Status |
|---|---|---|---|
| Sidereal systems and ayanamsas | Textual and astronomical sources, ERFA, Indian Positional Astronomy Centre, scoped software comparisons | `pytest` + comparison scripts | Seven model families covering named and custom epoch models, modern stellar anchors, source-specific historical models, and eight Galactic presets |
| House systems | Geometric invariants, Swiss `setest/t.exp`, Zodiacs.org, LibEphemeris and Astrolog | `pytest` + comparison scripts | 27 recognized codes and 19 distinct systems represented in the cross-engine evidence |
| Aspects | Angular geometry, Horizons-validated position substrate, Zodiacs.org | `pytest` + comparison script | 10 passing fixture cases and 30 supplied-geometry major-aspect cases. Additional aspect families have dedicated tests. |
| Antiscia / contra-antiscia | Formula derivation + invariants (Valens, Lilly) | `pytest` | Validated |
| Midpoints | Formula derivation, invariants and Zodiacs.org | `pytest` + comparison script | Five matched angular cases and two explicit antipodal-policy cases supplement the dial-specific tests |
| Lots / Arabic Parts | Source-owned formula/output goldens for the four unified-profile lots; typed dependency tests for the broader catalog | `pytest` | Profile subset validated; heterogeneous catalog qualified |
| Dignities | Source-owned bounds and planetary-joy tables; typed component truth; explicit policy tests | `pytest` | Validated with named source/policy qualifications |
| Harmonics | Formula derivation + round-trip invariant (Addey) | `pytest` | Validated |
| Profections | Annual/monthly arithmetic, 12-year cycle, explicit civil-anniversary policy, Zodiacs.org | `pytest` + comparison script | 72 shared sign, house and ruler cases. Calendar projection tested separately |
| Planetary hours | Chaldean sequence + day-ruler derivation (Porphyry, Hephaestio) | `pytest` | Validated |
| Secondary progressions | Offline Swiss `swetest` fixture at progressed dates + doctrine validation | `pytest` | Validated |
| Solar arc directions | Offline Swiss `swetest` fixture for arc and directed longitudes + doctrine validation | `pytest` | Validated |
| Primary directions | Method-specific geometry, published examples, fixed targets and time keys | `pytest` | Source evidence is scoped by method, direction and target |
| Dashas | Source-owned clocks and periods, manual fixture, Zodiacs.org | `pytest` + comparison script | 688 shared Vimshottari periods at two year bases. Elapsed-nakshatra time and Kalachakra have separately scoped evidence |
| Parans | Horizons-derived offline paran fixture + validated event substrate + paran logic tests | `pytest` | Validated |
| Gauquelin sectors | Canonical diurnal-arc formula + plus-zone invariants (Gauquelin) | `pytest` | Validated |
| Manazil / lunar mansions | Equal-station arithmetic, source-named stations and modifiers | `pytest` | Tropical and sidereal frames, source tables and boundaries checked |
| Decennials L1/L2 | Valens VI.6-8 source-owned units and arithmetic; typed sequence invariants | `pytest` | Validated; L3/L4 are a closed exclusion |
| Zodiacal Releasing | Valens IV.4 start and bond rules, typed angularity, Zodiacs.org | `pytest` + comparison script | Moira supports four levels. Cross-engine comparison covers 174 L1/L2 periods, including five bond jumps |
| Firdaria | Medieval sequence tables, structural invariants, Zodiacs.org | `pytest` + comparison script | 232 shared periods by elapsed age. Separate from the unified Hellenistic profile |
| Unified Hellenistic profile | Exact composition receipts, curated-export identity, serializers, REST models, and OpenAPI | `pytest` + generated inventory check | Validated non-interpretive contract |
| Vedic placements and electional rules | Edition-scoped tables, real-resource and transport receipts, Zodiacs.org | `pytest` + comparison script | 108 shared nakshatra/pada and Navamsa inputs. The other Vedic and electional claims are source-scoped |

Coverage is scoped to the named products and evidence. Modern thresholds
and calendar projections remain explicit policy. Source evidence for a
profile subset applies only to that subset.

### 2.1 Python vs C++ Route Semantics

The paper follows the Python public calculation and policy contracts. C++
implements selected numerical operations, including SPK evaluation and
under-the-pole primary-direction helpers. Native parity verifies the
corresponding implementation boundary. External authority comes from the
sources and comparators named for each technique.

The `Moira.houses()` datetime route converts UTC to UT1 before the direct
house calculation. The fixed-star datetime route converts UTC to TT and
passes the selected star product and bound reader to `star_at()`. Apparent
is the public default, with astrometric and geometric products available
by explicit choice. Compare routes with the same product and time scale.
The test corpus uses separate route-specific numerical budgets.

The native calendar cases covering the proleptic Gregorian and historical
boundaries passed in the December selection. The primary-direction native
parity tests cover the under-the-pole primitives and batching.

---

## 3. Sidereal Systems

Moira exposes **seven ayanamsa model families**. The public named registry
contains 17 entries. The typed API adds 35 finite source or preset selections
and caller-defined J2000 anchors with optional drift. Each model declares
the rule, epoch or direction that sets its sidereal zero. The model can be
selected per calculation.
[Ayanamsa doctrine standard](../02_standards/AYANAMSA_DOCTRINE_STANDARD.md)

### 3.1 Models and source choices

| Model family | Moira implementation |
|---|---|
| Named epoch polynomial | Lahiri, Fagan–Bradley, Krishnamurti, Raman, Yukteshwar, Djwhal Khul and De Luce. A J2000 reference is propagated by IAU 2006 accumulated general precession in longitude, `p_A`. True mode adds nutation in longitude. |
| User-defined epoch polynomial | An immutable mean J2000 reference with optional drift per Julian century. The calculation reports the reference, precession, drift and applicable nutation separately. |
| Modern ecliptic star anchor | Five star-target pairs, each with an astrometric base system and an apparent variant. True mode places Spica at 180°, Revatī at 359°50′, Aldebaran at 45°, Puṣya at 106° or Shaula at 240°. Mean mode uses the documented epoch-polynomial path. Apparent true-mode evaluation requires a planetary reader. |
| Grahalāghava textual formula | Gaṇeśa's rule gives `(Śaka − 444) / 60` in degrees. Current and elapsed Śaka numbering each have annual stepping or continuous interpolation. Moira records its reconstructed mean-solar year boundary and the selected stepping. |
| Siddhāntic polar star | Sūrya Siddhānta and Grahalāghava each supply five junction-star targets. Moira projects the star's hour circle onto the ecliptic of date with an explicit astrometric or apparent product. For example, the texts place Citrā at 180° and 183° respectively in polar longitude. |
| Historical libration and trepidation | Sūrya Siddhānta libration with the 600- or 30-cycle reading, and the separate ±24° rule transmitted by Sūryadeva. These are reconstructions with their epoch, phase, and source layer recorded. |
| Galactic anchor | Eight presets covering direct Sgr A* longitude, Wilhelm's hour-circle projection, and oriented ecliptic nodes of the Liu 2011 and AllWISE 2024 planes. Mean and true frames use the coherent IAU 2006/2000A model within ±50 Julian centuries of J2000 TT. |

`ayanamsa_doctrine()` reports the source layer, definition, coordinate
type, attestations and identification certainty where applicable.
`ayanamsa_with_truth()` reports the effective path, UT and TT epochs,
resolved terms, anchor product or projection, and any fallback. It
preserves the unwrapped result alongside the wrapped longitude. The
conversion, nakshatra and sidereal-chart APIs preserve the relevant
computation record. REST exposes named-system discovery, typed selections
and a dedicated Galactic preset catalogue. A request selects one named or
typed model according to the receiving endpoint's contract.
[Original-text research](../05_research/fixed_stars/AYANAMSA_ANCHORS_IN_ORIGINAL_TEXTS.md) ·
[Fixed-star product standard](../02_standards/FIXED_STARS_BACKEND_STANDARD.md) ·
[REST sidereal utilities](../02_services/REST_API_REFERENCE.md#sidereal-and-nakshatra-utility-rest-admission-boundary)

### 3.2 Source and astronomical validation

| Evidence | Executed scope and result |
|---|---|
| IAU 2006 general precession | All 16 TT samples passed against ERFA `p06e`, including J2000, the 1956 origin, BCE and modern epochs, and the ±50-century endpoints. The threshold is 0.001″. The scalar accumulated precession is zero at J2000. |
| Institutional Lahiri calendar | All 13 published 2026–27 nirayana solar ingresses from India's Positional Astronomy Centre passed the 60-second acceptance limit with DE441, true Lahiri and apparent geocentric solar longitude. The worst residual was 25.296 seconds against a table printed to the minute. |
| Named live-star anchors | The five apparent variants place each apparent star at its own target. Dedicated tests verify the paired astrometric products, provenance, and the apparent path's error when a reader is unavailable. |
| Grahalāghava and historical reconstructions | Tests reproduce the published values 18°10′, 22°45′ and 24°36′ at Śaka 1534, 1809 and 1920, and exercise year boundaries. The 600-cycle libration reproduces Burgess's 1860 worked value of 20°24′38.67″ within 0.01″. The Sūryadeva tests exercise the 5,808-year period and ±24° extrema. |
| Siddhāntic polar geometry | An independent ERFA right-ascension projection checked five stars at four TT epochs for the true-mode astrometric Sūrya Siddhānta branch. The maximum residual was 0.00000749″ at a 0.001″ threshold. Separate tests check source-table targets, the inverse reduction and mean-mode behavior. |
| Galactic geometry | Eight presets × two modes × ten Julian epochs gave 160 ERFA validations, including both P03 endpoints. The maximum residual was 0.000436″ at a 0.001″ threshold. The checks also exercise the orientation and plane membership of the chosen node. This residual measures the reduction of the selected source coordinates. |

The December catalogue sweep exercised all 52 named and finite typed
selections, plus one caller-defined model, at UT1 JD 2461041.25. All 106
selection/mode pairs returned finite offsets and round-tripped 359.75°
within `1e-12°` with the local DE441 reader for the apparent cases. The
dedicated sidereal selection and precession test together passed **588
tests with zero skips**.
[Precession and PAC reconciliation](SIDEREAL_GENERAL_PRECESSION_RECONCILIATION.md) ·
[ERFA `p06e`](https://github.com/liberfa/erfa/blob/v2.0.1/src/p06e.c) ·
[Positional Astronomy Centre 2026–27 edition](https://packolkata.imd.gov.in/rashtriya-panchang-english.php) ·
[Galactic source definitions and evidence](../02_standards/AYANAMSA_DOCTRINE_STANDARD.md#25-galactic-anchors)

### 3.3 Software corroboration

The offline Astro.com `swetest` fixture covers 12 base names at two UT
epochs in mean and true modes. All **48 values plus one coverage assertion**
passed. Its model-comparison thresholds are 36″ for non-star systems and
126″ for the star-anchored family. The independent evidence above uses
model-specific inputs and tolerances.

The matched-input comparison uses a custom 24° mean anchor at J2000.0 TT,
with no extra drift. It samples 12:00 TT on January 1 of 1995, 2000, 2024 and
2050. The maximum residual is **0.000107″ in mean mode** and **0.00116″ in
true mode**, against a 0.01″ corroboration threshold for this span. Moira
uses general precession in longitude and IAU 2000A nutation. Zodiacs.org
uses ecliptic-frame transport and the shorter IAU 2000B series. The common
anchor isolates propagation and the nutation addition.

The same four epochs give these diagnostic residuals for built-in names.
Each engine uses its own definition, so these values describe the effect of
selecting that name in both engines.

| Built-in mean ayanamsa | Largest circular residual |
|---|---:|
| Lahiri | 0.00031″ |
| Fagan-Bradley | 0.00090″ |
| Krishnamurti | 0.0712″ |
| Raman | 7.478″ |
| Yukteswar (Moira `Yukteshwar`) | 249.868″ |

For example, the Zodiacs.org Raman and Yukteswar definitions use fixed rates
of 50⅓″ and 54″ per Julian year respectively. Moira advances both from their
own J2000 anchors using IAU 2006 general precession. The software
comparisons cover these specific shared products and named diagnostics.
[Zodiacs.org definitions](https://github.com/zodiacs-org/engine/blob/main/docs/vedic.md)

---

## 4. House Systems

**Primary proof:** Moira-owned geometric and structural covenant suites  
**Secondary oracle:** Official Swiss Ephemeris `setest/t.exp`  
**Fixture:** `tests/fixtures/swe_t.exp`  
**Threshold:** 0.001 degrees (3.6 arcseconds)  
**Test files:**
- `tests/unit/test_house_projection_geometry.py`
- `tests/unit/test_house_polar_branch_selection.py`
- `tests/unit/test_house_quadrant_assembly.py`
- `tests/unit/test_moira_polar_houses.py`
- `tests/unit/test_polar_house_breadth_gauntlet.py`
- `tests/unit/test_polar_chart_public_gauntlet.py`
- `tests/integration/test_houses_external_reference.py`
- `tests/integration/test_houses_polar_external_reference.py`
- `python -X utf8 scripts/compare_swetest.py --offline`

The Swiss corpus represents 15 systems: Placidus, Koch, Campanus,
Regiomontanus, Porphyry, Equal, Whole Sign, Alcabitius, Morinus, Topocentric,
Vehlow, Meridian, Azimuthal, Krusinski-Pisa and APC. Equal from MC is covered
by Zodiacs.org. Astrolog adds Śrīpati and the two Pullen systems. The union
represents 19 of the 27 currently recognized house codes. Specialized systems
outside that union rely on their individual provenance and tests. Moira's
geometry suites assert plane intersections, branch selection, cycle order
and quadrant symmetry.

### 4.1 Corpus composition

The offline validator selects tropical degree cusp arrays from the Swiss
house section. The fixture also contains radian output, sidereal cases,
house-position queries and other families with different output contracts.

| Input route | Fixture rows | Numerical checks at 3.6″ | Equatorial geometry checks |
|---|---:|---:|---:|
| Dated tropical (`swe_houses()` and `swe_houses_ex(iflag=0)`) | 3,888 | 3,870 | 18 |
| ARMC-direct (`swe_houses_armc()`) | 3,528 | 3,516 | 12 |
| **Total** | **7,416** | **7,386** | **30** |

Stress cases covered across all 7,416 validated iterations:
- equatorial latitudes
- polar edge and polar fallback behavior
- deep southern latitudes
- multiple east/west longitudes
- ARMC sweep across full 24-hour range (2-hour increments)

At exact latitude zero, 30 Azimuthal rows from Swiss give overlapping or
unordered cusps. The validator retains each as a checked row and requires
Moira to produce a strictly ordered cycle with six antipodal cusp pairs.
The local-horizon unit suite also tests Azimuthal branch choice and the
separate case where the geometric projection collapses.

### 4.2 ARMC-direct validation

The 3,528 ARMC-direct blocks exercise `houses_from_armc()` - Moira's
equivalent of Swiss `swe_houses_armc()`. In these blocks the fixture supplies
the ARMC value directly (degrees) rather than deriving it from a Julian date
and geographic longitude. Moira computes obliquity independently from the
block's JD_UT via its own TT conversion and IAU 2006 pipeline.

This holds ARMC fixed while preserving Moira's own obliquity reduction. For
fallback cases the validator selects the matching Swiss row for the effective
system at the same inputs.

### 4.3 Sidereal house fixture scope

The 1,080 `iflag=65536` blocks exercise Fagan–Bradley, True Chitrapaksha and
Swiss J2000. They are outside the tropical 7,416-row denominator. An earlier
audit recorded 2013 cusp residuals of about 1.24″ for Fagan–Bradley and 10″
for the astrometric True Chitrapaksha policy. Those historical diagnostics
combined cusp geometry and the choice of sidereal frame. The December
Zodiacs.org run isolates the ayanamsa calculation as described in §3.3.

---

## 5. Aspects

**Validation layers:**

- **Layer A - position substrate:** ecliptic longitudes are produced by
  Moira's `planet_at()` pipeline, which is externally validated against JPL
  Horizons. Storing those positions in the fixture anchors aspect geometry to a
  validated astronomical substrate.
- **Layer C - angular-distance arithmetic:** for every body pair the fixture
  records the expected angular separation. The tests recompute those
  separations from scratch and verify they match the stored values to within a
  pure-geometry threshold.

**Fixture:** `tests/fixtures/aspects_reference.json`

**Historical generator:** `scripts/archive/one_shot_debug_and_diagnostics/build_aspects_fixture.py`

**Threshold:** `1e-6` degrees  
**Test file:** `tests/integration/test_aspects_external_reference.py`  
**Aspect tier:** major aspects only  
**Tight-orb window:** 1.0 degree  
**Epochs:** J1900, J1950, J2000, J2024  
**Bodies:** 10 major bodies (Sun through Pluto)

All ten integration cases pass. For the empty J1900 fixture, the test
recomputes positions for all ten bodies from local DE441 and asserts zero
qualifying aspects across the 45 unique pairs. Major and minor longitude
aspects, optional H13/H32/H36/H40 families, and declination parallels and
contraparallels have dedicated tests in `test_aspects.py`,
`test_optional_aspects.py`, and `test_declination_aspects.py`.

### 5.1 Zodiacs.org major-aspect comparison

The synthetic input set uses identical Mercury and Mars ecliptic longitudes
and velocities in degrees per day. For conjunction, sextile, square, trine
and opposition it checks an inside-orb case, the inclusive orb boundary, an
outside-orb case, applying motion, equal-speed stationary motion, and exact
perfection. The orb caps are 8°, 4°, 7°, 7° and 8° respectively. All **30**
cases passed at `1e-9°` for separation and orb. The five perfection cases
assert shared geometry and each engine's own motion label. Zodiacs.org
labels perfection separating and Moira leaves its applying state unset.
[Zodiacs.org aspect source](https://github.com/zodiacs-org/engine/blob/main/src/aspects.ts)

### 5.2 Signed motion and exact harmonic patterns

The signed-motion receipt covers both sides of an aspect, direction of
relative and orb motion, opposition and longitude seams, exactness, and
stationary or missing velocities. Moira tests the optional H13, H32, H36
and H40 sets for exact fraction identity and explicit admission policy.
The mathematical-pattern tests distinguish exact structure from a pattern
admitted by loose aggregate orbs. The comparison in §5.1 supplies external
evidence for the five major aspects. [Signed aspect motion receipt](SIGNED_ASPECT_MOTION_VALIDATION_2026-07-15.md)

---

## 6. Rule-Engine Validation

**Primary test file:** `tests/unit/test_rule_engine_validation.py`

The following modules are pure arithmetic / rule-table engines with no
ephemeris dependency. Their validation is therefore formula-derivation and
invariant-based rather than external-oracle comparison.

### 6.1 Antiscia and Contra-antiscia

**Canon:** Vettius Valens, *Anthology* II.37; William Lilly, *Christian
Astrology* (1647) p. 90  
**Formula:** antiscion = `(180 - lon) mod 360`; contra = `(360 - lon) mod 360`  
**Validation:** hand-derived reference table, round-trip invariants, contact
detection, and seam-edge cases

### 6.2 Midpoints

**Canon:** Reinhold Ebertin, *The Combination of Stellar Influences* (1940);
Alfred Witte, *Rules for Planetary Pictures*  
**Formula:** shorter-arc midpoint; labelled dial coordinate
`longitude mod (360 / harmonic)`. The separate 360-degree harmonic-chart
coordinate is `(longitude * harmonic) mod 360` and is not reused as a dial
label.

**Validation:** hand-derived midpoint table, commutativity, self-midpoint,
pair-count, sort-order, seam-crossing invariants, exact dial-modulus
periodicity, rejection of finer false aliases, preservation of a 22.5-degree
separation on the 90-degree dial, and a fixed Einstein DE441 oracle whose
tightest modern-planet picture is Saturn = Uranus/Neptune at 0.390462 degrees

Five supplied pairs agreed with Zodiacs.org within `1e-10°`, including both
orders across 0/360°. Two checks cover the antipodal convention. For 30° and
210°, Moira returns 120° in either order. Zodiacs.org returns the midpoint
90° east of the first argument, so reversing the inputs returns 300°.
[Zodiacs.org midpoint convention](https://github.com/zodiacs-org/engine/blob/main/docs/techniques.md#composite-charts)

### 6.3 Profections

**Canon:** Chris Brennan, *Hellenistic Astrology* (2017), Ch. 9; Vettius
Valens, *Anthology*, Book IV  
**Formula:** profected ASC = `(natal_asc + age * 30) mod 360`; house =
`(age mod 12) + 1`  
**Validation:** hand-derived table across ages 0-30, house-range guard,
monthly-lord length and first-lord invariants, 12-year cycle identity, exact
anniversary boundaries, and February 29 handling

The sign-cycle doctrine and the civil projection are separate claims.
Completed civil anniversaries and leap-day handling are explicit Moira
calendar policies. Across all 12 origin signs at six completed ages, the
72 matched-input Zodiacs.org cases agreed on activated house, sign and
traditional ruler. The comparison calls the age-based rule directly.
Zodiacs.org dates its chart-based years by solar returns, so the civil
projection has its own Moira tests. [Zodiacs.org profection conventions](https://github.com/zodiacs-org/engine/blob/main/docs/timing-hellenistic.md)

### 6.4 Planetary Hours

**Canon:** Porphyry, *Introduction to Tetrabiblos*; Hephaestio of Thebes,
*Apotelesmatika* I  
**Validation:** Chaldean sequence, weekday day-ruler mapping, first night-hour
derivation, 24-hour completeness, and the next-day `+3` shift invariant

### 6.5 Harmonics

**Canon:** John Addey, *Harmonics in Astrology* (1976)  
**Formula:** harmonic longitude = `(natal_lon * H) mod 360`  
**Validation:** hand-derived table, H1 identity, output-range invariant,
sorting, and harmonic-number clamping

### 6.6 Lots / Arabic Parts

**Canon:** Paulus Alexandrinus, *Introductory Matters*; Vettius Valens,
*Anthology* Books II-IV  
**Formula:** `ASC + Add - Sub` modulo 360, with night reversal where doctrine
requires it  
**Validation:** source-owned day/night formulas and concrete outputs for
Fortune, Spirit, Valens Eros, and Valens Necessity; dependency completeness,
range guards, and the Fortune/Spirit complement invariant

This source claim is limited to the four lots admitted by
`HellenisticChartProfile`. The wider catalog has mixed Hellenistic, medieval,
and modern authorities and remains source-qualified item by item.

### 6.7 Dignities

**Canon:** William Lilly, *Christian Astrology* Book I; Ptolemy,
*Tetrabiblos* I.17-22  
**Validation:** complete source-owned Egyptian/Ptolemaic bounds and
sect-explicit Chaldaean construction rules; source-owned planetary-joy houses;
typed essential, sect, solar phase/proximity, besieging, and reception truth;
policy-scoped score projection invariants; mutual reception; deterministic ordering;
and fail-closed dependency behavior

Solar proximity thresholds and the besieging enclosure orb remain named
policies. Halb and Hayz are qualified medieval admissions. The supporting
dispositorship APIs expose comparison, network and subsystem receipts.
Tests distinguish final dispositors, terminal cycles and unsupported
subjects. The unified profile retains its existing component list.
[Hellenistic source audit](HELLENISTIC_SOURCE_VALIDATION_2026-07.md) ·
[Supporting API inventory](HELLENISTIC_API_INVENTORY.generated.md)

---

## 7. Timing and Extended Technique Validation

Each section identifies the computation exercised and the extent of its
source, cross-engine, or fixture evidence.

### 7.1 Secondary Progressions and Solar Arc Directions

The cached `progressions_swetest_reference.json` contains three secondary
progression cases and three solar arc cases. The secondary cases compare
planetary ecliptic longitudes at curated progressed epochs. The solar arc
cases compare the progressed-minus-natal Sun arc and directed planetary
longitudes. All six use a circular tolerance of 1″.

The `test_moira_progressions.py` and public-API suites exercise secondary
time keys, tertiary and minor progressions, longitude and right-ascension
variants, Naibod and true solar arcs, converse motion, and daily-house-frame
policy. Progressed and directed angles have internal geometry and policy
evidence. The Swiss fixture covers planetary values.

### 7.2 Dashas

The three-case manual Vimshottari fixture uses Lahiri and a 365.25-day
Julian year. The offline suite verifies each case and checks fixture
completeness. Dedicated unit suites cover birth nakshatra, hierarchy through
Prana, lords and proportional lengths, half-open boundaries, and the
unclipped interval used to subdivide the birth period.

In the Zodiacs.org comparison, both engines receive the same four sidereal
Moon longitudes at the same synthetic birth instant. Each is tested with
365.25-day Julian and 360-day Savana years. All eight birth balances and
**688 Mahadasha and Antardasha intervals** agree. Zodiacs.org returns the
full period starting before birth. The test compares its full start with
Moira's retained full start, then clips the visible start at birth for both
engines. Using unrounded boundary values, the largest difference is about
**25 microseconds** at a threshold of `1e-7` days (8.64 milliseconds).
This is a comparison of lunar-arc balances on fixed day counts.
[Zodiacs.org Vimshottari method](https://github.com/zodiacs-org/engine/blob/main/docs/vedic.md)

The opt-in elapsed-nakshatra-time birth balance uses the actual entry and
exit instants of the Moon's natal nakshatra and has its own boundary tests
and DE441 case. Yogini and Ashtottari have separate sequence and admission
tests. Kalachakra has edition-specific Santhanam and Rao profiles with
their own transcriptions, exact proportions, and worked examples.
[Kalachakra validation and source cases](VEDIC_KALACHAKRA_VALIDATION_2026-10-12.md)

### 7.3 Primary Directions

Moira exposes eight method families. They are Placidus Mundane, Ptolemy
Semi-Arc, Placidian Classic Semi-Arc, Meridian, Morinus, Regiomontanus,
Campanus and Topocentric. The tests exercise speculum data, method-specific
arc and branch geometry, direct versus converse conventions, targets,
ordering, and the separate symbolic or dynamic time-key conversion. The
native under-the-pole parity suite checks the corresponding implementation
boundaries.

The source ledger distinguishes analytic checks, reconstructions, and
published worked cases. Its explicit examples include shared Campanus and
Regiomontanus mundane geometry, Polich's Topocentric laws, the Lilly Vega
and Jupiter-antiscion directions, Sepharial's zodiacal parallel, Placidian
rapt parallels, and a Morinus sextile projection. Signed Topocentric
converse and traditional role-exchange converse are distinct products.
Each example carries its own target, motion convention, and tolerance.
[Primary directions external-authority ledger](PRIMARY_DIRECTIONS_EXTERNAL_AUTHORITY_LEDGER_2026-07-19.md)

### 7.4 Parans

The three-case `parans_horizons_reference.json` corpus checks body and
crossing identities, both UT event times, the midpoint, and their time
separation. Its default endpoint tolerance is five seconds, with the
orb tolerance propagated from the two endpoints. The high-latitude empty
case checks that no pair satisfies the policy.

The contact and field suites exercise geometry, event matching, policy,
contours, and failure behavior. Fixed-star and lunar contacts have dedicated
tests, with resource-backed cases in `test_paran_contacts_de441.py`. The
Horizons paran fixture supplies the curated external event evidence.

### 7.5 Gauquelin Sectors

**Current validation surface:** `tests/unit/test_experimental_validation.py`,
`tests/unit/test_session_fixes.py`,
`tests/integration/test_gauquelin_external_reference.py`,
`scripts/validate_g5_gauquelin_sectors.py`, and
`wiki/03_validation/GAUQUELIN_G5_HISTORICAL_VALIDATION_2026-07-20.md`

Validated against the canonical diurnal-arc sector model:
- sector falls in 1-36 when ordinary rise/set geometry exists and is `None`
  otherwise
- primary plus zones are exactly sectors 1-3 and 10-12
- Ascendant-anchored half-open boundary numbering is explicit: sectors 1, 10,
  19, and 28 begin at ASC, MC, DSC, and IC respectively
- zone labels match plus-zone membership
- circumpolar, never-rising, and horizon-coincident inputs expose
  `horizon_status` while leaving sector-derived quantities undefined
- cached Swiss `swe_gauquelin_sector()` method-0 Sun rows match within the
  fixture precision of `1e-3` sector units
- 1,107 of 1,120 historical CFEPP Mars assignments match exactly after the
  source's 12-sector grouping is applied; all 13 differences are adjacent-bin
  cases within `0.535°` of a 12-sector boundary
- 904 of 916 explicit-LMT Müller Mars assignments match exactly at 36-sector
  resolution; seven differences are adjacent bins and five remain source
  outliers

The g5 results are from the dated historical run. The private input archive
remains outside the repository. The December suite rechecks the aggregate
fixture contract and the cached Swiss method-0 comparisons.
[Historical g5 ledger](GAUQUELIN_G5_HISTORICAL_VALIDATION_2026-07-20.md)

### 7.6 Manazil / Lunar Mansions

Moira places 28 equal stations from zero of the chosen tropical or
sidereal zodiac, with span `360 / 28`. The dedicated `test_manazil.py`
suite covers exact boundaries, wraparound, named traditions, and the
sidereal frame. Agrippa II.33 describes the nearly 12°51′26″ span.
Al-Bīrūnī §164 supplies Arabic names and descriptive marker stars. These
stars identify stations and never move the station boundaries. Electional
attributes depend on the selected source and are undefined for the
al-Bīrūnī profile.

### 7.7 Hellenistic Time Lords and Separately Scoped Firdaria

**Decennials.** Valens VI.6–8 source cases check the 129 symbolic months of
each L1 period, rotated minor-period allotments at L2, and the 30-day month
projection. L3 and L4 are outside the admitted Decennials contract.

**Zodiacal Releasing.** The source tests cover the same-sign Fortune/Spirit
start adjustment, the 211-month bond rule, four-level scaling, and typed
Fortune-relative angularity. The Zodiacs.org probe uses three supplied
origins, the 360-day year, and a window of 73 symbolic years from birth.
It agrees on the sign, ruler, start and end day for **174 L1/L2 periods**,
including **five loosing-of-the-bond transitions**. This supplied-origin
comparison leaves chart-based lot selection and L3/L4 to Moira's tests.

**Firdaria.** Two sects and both nocturnal orders yield four cycle cases.
All **232 major and subperiods** agree in lord order and elapsed-age
boundaries at `1e-9` years. This comparison uses the common 75-year
sequence and leaves dated projections to each engine's policy. The
unified Hellenistic profile excludes Firdaria. [Hellenistic source audit](HELLENISTIC_SOURCE_VALIDATION_2026-07.md) ·
[Zodiacs.org timing conventions](https://github.com/zodiacs-org/engine/blob/main/docs/timing-hellenistic.md)

### 7.8 Unified Hellenistic Profile

**Current validation surface:** `tests/unit/test_hellenistic_profile.py`,
`tests/unit/test_hellenistic_contract_parity.py`,
`tests/server/test_server_hellenistic_profile.py`, and the generated capability
and OpenAPI inventory checks.

The profile composes exact score-free atomic receipts for Whole Sign framing
and aspects, dignity components and planetary condition, triplicity, bounds,
ordinary faces, four source-locked lots, annual profection, Decennials L1/L2,
and Zodiacal Releasing. Curated imports, facade methods, serializers, REST
models, and OpenAPI schemas preserve the same policy and provenance.

Firdaria, medieval almutens, later electional rules, unscoped primary
directions, Decennial L3/L4, Hermetic geometry, and Valens distribution
interpretation are typed exclusions. No chart-wide score, recommendation, or
interpretive narrative is admitted.

The refreshed capability and API inventories report 57 operations across
the dedicated, supporting and adjacent families. The count includes the
three supporting dispositorship routes and preserves the closed Hermetic
geometry and Decennial L3/L4 exclusions.

### 7.9 Vedic placements and applied techniques

The Zodiacs.org replay checks **108 supplied sidereal longitudes**, one in
each nakshatra pada. The nakshatra index, pada and lord, and the Parāśari
Navamsa sign agree at every point. The exact rational cut tests remain the
authority for Moira's classification at and immediately around boundaries.
Moira's Santhanam sixteen-varga sign profile is scoped to the named edition.
D60 placement, Chara recipes, Argala, and other profiles have separately
identified source and runtime tests. [D60 evidence](D60_CLASSICAL_DERIVED_VALIDATION_2026-10-07.md) ·
[Chara, Argala and D60 receipt](VEDIC_CHARA_ARGALA_VALIDATION_2026-10-12.md)

Gochar dates and windows bind a frame, body, astronomical event and rule
window to an explicit profile. The Muhurta corpus similarly ties named
electional rules to their own source cases, chronology and DE441 checks.
Yoga admissions have individual source support and explicit profile limits.
[Gochar window validation](GOCHARA_WINDOWS_VALIDATION_2026-10-11.md) ·
[Muhurta purpose-election validation](PURPOSE_ELECTION_VALIDATION_2026-10-11.md) ·
[Yoga-extension validation](YOGA_EXTENSION_VALIDATION_2026-10-12.md)

### 7.10 Western electional rules

The Western electional receipts cover named Dorothean and Ramesey
testimonies, six Sahl matter profiles, and Lilly's perfection products.
They record the edition, applied predicates, typed limits when a source
does not specify a closed rule, and selected DE441/public-contract cases.
[Dorotheus and Ramesey](WESTERN_ELECTIONAL_PHASE4_VALIDATION_2026-07-15.md) ·
[Sahl matter profiles](WESTERN_ELECTIONAL_PHASE5_SAHL_MATTER_VALIDATION_2026-07-15.md) ·
[Lilly perfection](WESTERN_ELECTIONAL_PHASE6_LILLY_PERFECTION_VALIDATION_2026-07-15.md)

---

## 8. Limits of the External Comparisons

| Surface | Limit of the current external evidence |
|---|---|
| Sidereal | The software comparisons cover selected modern names and a shared custom anchor. The source, ERFA and institutional checks define the evidence for the other model families in §3.2. |
| Aspects | The software comparison covers major longitude aspects. Minor and exact harmonic families, declination aspects, and school-specific partile or out-of-sign rules use their own tests. |
| Directions | The six Swiss progression and solar-arc cases cover planetary longitudes. The primary-direction ledger covers only the methods, targets and motion conventions of its worked examples. |
| Time lords | Shared-input comparisons cover annual profection arithmetic, Firdaria age-based periods, Zodiacal Releasing L1/L2 and lunar-arc Vimshottari L1/L2. Calendar projection, deeper levels and the alternative Vimshottari clock use separate tests. |
| Parans and lunar mansions | The Horizons fixture covers three curated event cases. The Manazil geometry and source-table checks are separate from lunar date assignments against a second engine. |
| Vedic and Western elections | The published evidence belongs to the named profiles and their stated predicates. Its scope includes neither a general ranking of outcomes nor empirical efficacy. |

---

## 9. Astrology Validation Status

The non-Swiss replay is a local validation command. The checked-in
fixtures, source goldens and current-runtime Hellenistic inventory check
remain part of the automated test coverage. The coverage table and limits
above define the result for each technique.

