# Moira Varga Backend Standard

Version: 1.2
Date: 2026-10-07
Status: Current engine/REST truth, including the Santhanam BPHS sign profile

## Governing Principle

The Moira Varga backend is a Vedic divisional-chart placement subsystem. It
maps caller-supplied sidereal ecliptic longitudes into divisional placements.
Full-position calculations return an immutable `VargaPoint` with mapped
degrees. The Santhanam BPHS profile returns the sign and edition provenance.

This document reflects current implementation truth. It does not claim that the
module performs tropical-to-sidereal conversion, derives chart positions, or
implements every specialized school-specific varga variant.

---

## Part I - Architecture Standard

### 1. Authoritative Computational Definitions

#### 1.1 Varga point

A **VargaPoint** in Moira is:

> One body's placement inside one Vedic divisional chart, computed from one
> caller-supplied sidereal longitude.

| Field | Meaning |
|---|---|
| `varga_name` | Display name of the division |
| `varga_number` | Division number, such as `9` for Navamsha |
| `longitude` | Normalized source longitude |
| `varga_longitude` | Mapped longitude in the varga sign |
| `sign` | Varga sign name |
| `sign_symbol` | Varga sign symbol |
| `sign_degree` | Degree within the varga sign |
| `deity` | Nullable named D60 enrichment; generic D60 remains null |
| `d60_method` | Actual full-position D60 convention (`harmonic`, `pvr_textbook_linear` or `classical_derived_linear`); null for non-D60 or unknown legacy/manual metadata |
| `d60_source_references` (property) | Applied source/derivation chain, copied to REST; empty for non-D60 or unknown manual metadata |
| `d60_degree_attribution` (property) | `generic_harmonic`, `modern_composed`, `classical_derived`, or null for non-D60/unknown metadata; a derived policy is not a direct classical D60 degree prescription |

`VargaPoint` is frozen and slotted. This matches its machine contract: the
result vessel is read-only once constructed.
Its D60 receipt rejects a sign-only method or an inapplicable division.

#### 1.2 Generic varga formula

The generic formula divides each 30-degree sign into `n` equal segments and
maps the segment index through the zodiac:

```text
segment_idx, remainder = divmod(exact_binary_longitude * n, 30)
sign_idx = segment_idx % 12
sign_degree = representable_inside_sign(remainder)
```

This is the active computation for:

- `calculate_varga(...)`
- `navamsa`
- `saptamsa`
- `dashamansa`
- `dwadashamsa`
- `trimshamsa`
- `shashthamsha`
- `ashtamsha`
- `shodashamsha`
- `vimshamsha`
- `chaturvimshamsha`
- `shashtiamsha`

#### 1.3 Legacy sign-offset wrappers

The backend also implements specific sign-offset rules for five divisions:

- `hora` / D2
- `chaturthamsha` / D4
- `saptavimshamsha` / D27
- `khavedamsha` / D40
- `akshavedamsha` / D45

These wrappers compute the sign by their respective offset rules and return a
`VargaPoint`. The legacy D4 and D45 offsets differ from the Santhanam rules
below.

#### 1.4 Santhanam BPHS sign placement

`VargaPlacementProfile.BPHS_SANTHANAM` is the explicit `bphs_santhanam`
sign-only profile. The authority is R. Santhanam, *Brihat Parasara Hora
Sastra*, volume I, Ranjan Publications, chapter 6, printed pp. 68–83
(one-based PDF pp. 67–82). The inspected volume has SHA-256
`13609f1af89541e070c798b8c70c6bfd74a8b9a71a71388913bf898e9f9ddf3f`.
Verses 2–4 fix the bundle order. [Library scan, volume I](https://elibraryofyoga.com/items/13b2600f-95fd-4bb5-86b4-a18396c68993)

The following cases use degrees within the named natal sign. The evidence
comes from the specula, the supplied examples, or the stated rule.

| Division | Placement rule | Printed locator and check |
|---|---|---|
| D1 | Natal sign | 6.5–6, p. 68. Taurus 1° gives Taurus. |
| D2 | Odd signs give the solar then lunar Hora, with the opposite order for even signs. The sign projection uses the ruler's domicile. | 6.5–6, pp. 68–69. Aries 14° gives the solar Hora (Leo), Taurus 14° the lunar Hora (Cancer). |
| D3 | Count the natal, fifth and ninth signs | 6.7–8, pp. 69–70. Taurus 15° gives Virgo. |
| D4 | Count the natal, fourth, seventh and tenth signs | 6.9, pp. 70–71. Aries 8° gives Cancer. |
| D7 | Advance from the natal sign in odd signs and its seventh in even signs | 6.10–11, p. 71. Taurus 5° gives Sagittarius. |
| D9 | Start at the natal, ninth or fifth sign for movable, fixed or dual signs | 6.12, p. 72. Gemini 1° gives Libra. |
| D10 | Advance from the natal sign in odd signs and its ninth in even signs | 6.13–14, p. 73. Taurus 1° gives Capricorn. |
| D12 | Advance from the natal sign | 6.15, pp. 73–74. Taurus 1° gives Taurus. |
| D16 | Start at Aries, Leo or Sagittarius for movable, fixed or dual signs | 6.16, pp. 74–75. Gemini 1° gives Sagittarius. |
| D20 | Start at Aries, Sagittarius or Leo for movable, fixed or dual signs | 6.17–21, pp. 75–77. Taurus 1° gives Sagittarius. |
| D24 | Start at Leo for odd signs and Cancer for even signs | 6.22–23, pp. 77–78. Aries 1° gives Leo and Taurus 1° gives Cancer. |
| D27 | Start at Aries, Cancer, Libra or Capricorn for fire, earth, air or water | 6.24–26, pp. 78–79. Gemini 12° gives Leo under the air-sign rule. |
| D30 | Use the five unequal bands for the natal sign's parity | 6.27–28, pp. 79–80. Aries 2° gives Aries–Mars and Taurus 5° gives Virgo–Mercury. |
| D40 | Start at Aries for odd signs and Libra for even signs | 6.29–30, pp. 80–81. Taurus 0°15′ gives Libra. |
| D45 | Start at Aries, Leo or Sagittarius for movable, fixed or dual signs | 6.31–32, pp. 81–82. Taurus 0°20′ gives Leo. |
| D60 | Count each half-degree part forward from the natal sign | 6.33 commentary, p. 83. Venus at Capricorn 13°25′ gives Pisces. |

The p. 79 D27 table prints sign number 3 for the Gemini column on its
11th/23rd row. The air-sign rule and the Libra and Aquarius columns in that
row give 5, Leo. The profile follows that reading for both Gemini parts.

The D30 odd-sign bands start at 0°, 5°, 10°, 18°, and 25° with the lords
Mars, Saturn, Jupiter, Mercury, and Venus. Even-sign bands start at 0°,
5°, 12°, 20°, and 25° with the lords Venus, Mercury, Jupiter, Saturn, and
Mars. Each cut belongs to the band it begins. Saptavargaja uses the same
D30 band lookup. The D2 receipt labels its sign basis `hora_lord_domicile`.
The sign-only vessel carries no mapped degree. D60 uses the admitted
Santhanam commentary calculation and keeps its existing source locator.

The regression cases in `tests/unit/test_varga_santhanam.py` cover the
printed cases, both unequal D30 sequences, and the floating-point values at
and beside every equal subdivision cut.

#### 1.5 Santhanam BPHS Vimshopaka

Vimshopaka applies the chapter 6 sign placements to the scoring rules in
Santhanam, volume I, 7.17–27, printed pp. 95–98, and 3.55–58, printed
pp. 40–42. Take the classical lord of each occupied divisional sign. Use
the planet's directed compound relationship to that lord from the natal
D1 signs. Temporary friendship applies to relative signs 2, 3, 4, 10, 11,
and 12. An own sign earns 20 Varga Viswa. Extreme friendship, friendship,
neutrality, enmity, and extreme enmity earn 18, 15, 10, 7, and 5,
respectively. Multiply the division weight (Swavisva) by Varga Viswa and
divide by 20, then sum the contributions.
[Scoring and worked chart, volume I](https://elibraryofyoga.com/server/api/core/bitstreams/0a9652fc-4c10-4904-82bd-7e0c331f1961/content#page=94)

| Group | Weights | Venus score out of 20 |
|---|---|---:|
| Shadvarga | D1 6, D2 2, D3 4, D9 5, D12 2, D30 1 | 16.8, printed p. 99 |
| Saptavarga | D1 5, D2 2, D3 3, D7 2.5, D9 4.5, D12 2, D30 1 | 15.8, reconstructed |
| Dashavarga | D1 3, D60 5, and 1.5 each for D2, D3, D7, D9, D10, D12, D16, D30 | 16.625, reconstructed |
| Shodashavarga | D1 3.5, D2 1, D3 1, D9 3, D16 2, D30 1, D60 4, and 0.5 for each other classical division | 16.525, reconstructed |

Each group totals 20 in weight. The Saptavarga allocation follows verse 18
on p. 95 with D7 in the chapter 6 division order. The summary table on p. 97
puts D7 after D30 and prints the four weights against D9, D12, D30, and D7
in that order. The verse-based reading also matches Moira's existing weights.

The chart on p. 98 is for New Delhi, 17 February 1984 at 22:35 IST. The
printed Venus position is Capricorn 4°32′30″. Read the other D1 signs from
the chart: Sun in Aquarius, Moon in Leo, Mars and Saturn in Libra, Mercury
in Capricorn, and Jupiter in Sagittarius. The fixture uses sign interiors
for these six bodies, whose exact degrees are unnecessary for Venus's D1
relationships. The Shadvarga calculation reproduces every printed row.

| Division | Sign | Lord | Varga Viswa | Weight | Points |
|---|---|---|---:|---:|---:|
| D1 | Capricorn | Saturn | 18 | 6 | 5.4 |
| D2 | Cancer | Moon | 5 | 2 | 0.5 |
| D3 | Capricorn | Saturn | 18 | 4 | 3.6 |
| D9 | Aquarius | Saturn | 18 | 5 | 4.5 |
| D12 | Aquarius | Saturn | 18 | 2 | 1.8 |
| D30 | Taurus | Venus | 20 | 1 | 1.0 |

The other three scores apply the chapter 6 placements and chapter 7
weights to that same chart. For D60, Venus is in the tenth half-degree
part of Capricorn, yielding Libra and its full own-sign weight. The
regression checks verify every contribution for Venus in each group.

The optional `placement_profile` applies to the entire group. The per-division
sign rule and the scoring sources are returned with the result. The two
groups that contain D60 use `bphs_santhanam_sign` and report its applied
method and sources. Omit a separate `d60_method` when selecting a placement
profile. Omitting `placement_profile` uses the existing Vimshopaka sign
and D60 conventions.

##### Reading the Vimshopaka score

`d1_lord_relationship` exposes the natural and temporary relations that
produced each non-own-sign dignity. In the worked chart, Venus in Capricorn
counts Libra, Saturn's natal sign, as the tenth. That makes Saturn both a
natural and temporary friend and accounts for the 18 earned in Saturn's
signs, including D9 Aquarius. Venus counts the Moon in Leo as the eighth.
The Moon is both a natural and temporary enemy and accounts for D2's 5.
D30 Taurus earns 20 from Venus's own domicile.

Santhanam's commentary on 7.30–32, printed p. 101, assigns ranges to eight
grades. `commentary_grade` returns the matching grades and the raw score
as a percentage of the 20-point maximum. At a shared endpoint both ranges
apply, in the printed order. The two lowest ranges are retained from the
source table. The unadjusted weighted calculation has a floor of 5.
[Santhanam's commentary table](https://elibraryofyoga.com/server/api/core/bitstreams/0a9652fc-4c10-4904-82bd-7e0c331f1961/content#page=100)

| Grade | Points out of 20 |
|---|---:|
| Atipoorna | 17.5–20 |
| Poorna | 15–17.5 |
| Atimadhya | 12.5–15 |
| Madhya | 10–12.5 |
| Swalpa | 7.5–10 |
| Atiswalpa | 5–7.5 |
| Heena | 2.5–5 |
| Atiheena | 0–2.5 |

The printed Shadvarga example gives Poorna at 16.8 points, or 84% of the
maximum. A boundary fixture uses Venus at Taurus 5.7°, the Moon and Mars
in Scorpio, Mercury and Jupiter in Capricorn, Saturn in Gemini, and the
Sun in Cancer. Its Shodashavarga score is exactly 12.5 (62.5%). Both
Atimadhya and Madhya apply. Summing the weighted Varga Viswa numerators
before dividing by 20 preserves this endpoint exactly.

The percentage is Santhanam's comparative scale applied to the raw
score. The passage also calls for considering planetary rising and setting
in a dasha judgment. The grade here measures the varga contribution alone.

---

### 2. Layer Structure

The Varga backend is intentionally small:

```text
P1  - Truth preservation             (VargaPoint)
P3  - Inspectability                 (__repr__)
P10 - Hardening                      (range tests, frozen vessel contract)
P12 - Public API curation            (__all__, root/vedic/classical/facade exports)
```

Layer boundary rules:

- All public computation functions consume sidereal longitudes.
- The module does not compute ayanamsa.
- The module does not compute chart positions.
- Wrapper functions delegate result materialization to `calculate_varga(...)` or
  `_build_varga_point(...)`.
- A REST adapter must not hide tropical-to-sidereal reduction inside this
  module's transport family.

---

### 3. Public Surface

All public names are declared in `moira/varga.py`.

#### Vessel

| Name | Meaning |
|---|---|
| `VargaPoint` | Frozen result vessel for one divisional placement |
| `D60Method` | Harmonic, Santhanam sign-only, composed PVR textbook/linear or classical-derived proportional selection |
| `D60SignResult` | Frozen sign-only placement; no mapped longitude/degree |
| `VargaPlacementProfile` | Explicit source selection for sign placement |
| `VargaSignPlacement` | Sign, scope, and division-specific source reference, plus the D30 planetary lord where applicable |
| `ClassicalShodashavarga` | Ordered placements and the source reference for the sixteen-division roster |

#### Computation functions

| Function | Division | Rule |
|---|---:|---|
| `calculate_varga` | arbitrary `n` | generic |
| `varga_sign` | classical division number | Explicit `bphs_santhanam` sign placement |
| `classical_shodashavarga` | D1 through the sixteen named divisions | Ordered bundle under the explicit source profile |
| `vimshopaka_bala`, `vimshopaka_all` | Six, seven, ten, or sixteen divisions | Chapter 7 weights and directional D1 relationships with optional chapter 6 sign placement |
| `navamsa` | D9 | generic |
| `saptamsa` | D7 | generic |
| `dashamansa` | D10 | generic |
| `dwadashamsa` | D12 | generic |
| `trimshamsa` | D30 | generic computational alternative |
| `hora` | D2 | Parashari odd/even Cancer/Leo rule |
| `chaturthamsha` | D4 | Legacy sequence of adjacent signs from the natal sign |
| `shashthamsha` | D6 | generic |
| `ashtamsha` | D8 | generic |
| `shodashamsha` | D16 | generic |
| `vimshamsha` | D20 | generic |
| `chaturvimshamsha` | D24 | generic |
| `saptavimshamsha` | D27 | Parashari triplicity-start rule |
| `khavedamsha` | D40 | Parashari odd/even Aries/Libra rule |
| `akshavedamsha` | D45 | Legacy odd/even Aries/Capricorn rule |
| `shashtiamsha` | D60 | harmonic default, `pvr_textbook_linear` or `classical_derived_linear` |
| `d60_sign` | D60 sign only | harmonic default, `bphs_santhanam_sign`, `pvr_textbook_linear` or `classical_derived_linear` |

The [D60 source standard](D60_SOURCE_ADMISSION_STANDARD.md) owns the selected
edition, sign formula, four corrected deity names, strict method applicability,
strength effects and limits of continuous-degree evidence. The Santhanam source
method is accepted by `d60_sign`, `varga_sign_index` at divisor 60 and Vimshopaka
groups containing D60. It is rejected by full-position wrappers and facade
methods before chart work. Harmonic numeric defaults are retained.
The separately named PVR profile admits full positions through scalar, chart
and Shodashvarga consumers with two source locators. It combines dated modern
primary prescriptions; direct classical continuous-D60-degree prescription is unestablished.
Its direct inputs are strict finite numbers and it cannot select another named
division. Deity naming still uses the identified Santhanam table.

The classical-derived profile is also complete through the same consumers.
It shares the proportional coordinates with a different reviewed source
chain and an explicit Moira derivation receipt. [Its adjudication](../06_roadmap/D60_CLASSICAL_DERIVED_ADMISSION_2026-10-07.md)
separates D60 sign authority, general subdivision arithmetic, D12 fractional
correspondence, Raman's D9 degree notes and the D60 extension. Source-profile
groups normalize the shared input before evaluating other divisions, including
tiny negative wrap limits. This retains each division's own sign doctrine.

---

### 4. Determinism and Failure Doctrine

#### 4.1 Determinism

- Longitudes are normalized with modulo 360.
- Sign order is Aries through Pisces, index `0` through `11`.
- `sign_degree` is always intended to remain in `[0, 30)`.
- `varga_longitude` is always intended to remain in `[0, 360)`.
- The same longitude and division always produce the same `VargaPoint`.

#### 4.2 Failure doctrine

Current implementation truth:

- Existing full-position helpers retain their numeric input behavior; this
  package is not a general Varga input audit. The new `d60_sign` helper rejects
  bool/string/nonfinite inputs explicitly and requires an actual `D60Method`.
- REST transport must reject non-finite longitude inputs before calling the
  engine.
- `VargaPoint` is immutable after construction.

No dedicated `validate_varga_output(...)` helper is currently exposed. The
current backend hardening is provided by vessel immutability, output range
tests, boundary tests, and wrapper-specific rule tests.

---

## Part II - Validation Codex

### 5. Validation Scope

The Varga backend is currently validated through:

- `tests/unit/test_varga.py`
- `tests/unit/test_varga_santhanam.py`
- `tests/server/test_server_vedic_phase2_routes.py`
- `tests/unit/test_shodashvarga.py`
- `tests/unit/test_d60_deities.py`
- `tests/unit/test_vedic_chara_d60_admission.py`
- `tests/server/test_vedic_chara_d60_admission.py`
- `tests/unit/test_d60_full_position.py`
- `tests/server/test_d60_full_position.py`
- public API surface checks in `tests/unit/test_api_surface_adversarial_audit.py`

### 6. Validation Claims

The following claims are currently verified:

1. D1 identity behavior is preserved.
2. Generic segment boundaries advance signs and reset degrees correctly.
3. 360-degree wrapping and periodicity are preserved.
4. `sign_degree` is scaled from segment remainder.
5. Convenience wrappers preserve declared varga names and numbers.
6. Output `varga_longitude` and `sign_degree` ranges hold across samples.
7. `VargaPoint.__repr__` exposes name, division, sign, and minutes.
8. `VargaPoint` is immutable.
9. D2, D4, D27, D40, and D45 sign-offset rules are covered by focused tests.
10. Generic Shodashvarga wrappers preserve names, division numbers, ranges, and
    longitude wrapping.
11. Sign names and symbols remain consistent.

### 7. Validation Commands

The minimum verification slice for this standard is:

```powershell
.\.venv\Scripts\python.exe -m py_compile moira\varga.py tests\unit\test_varga.py tests\unit\test_shodashvarga.py
.\.venv\Scripts\python.exe -m pytest tests\unit\test_varga.py tests\unit\test_shodashvarga.py -q
.\.venv\Scripts\python.exe -m pytest tests\unit\test_public_doctrine_surfaces.py tests\unit\test_api_surface_adversarial_audit.py -q
```

---

## Part III - Admitted REST Surface

Eight placement routes cover generic, named, Shodashvarga, direct batches and
three chart-derived shapes. The chart adapter owns tropical-to-sidereal
reduction and returns its ayanamsa/context provenance. Every point preserves
canonical nullable `deity`, applied `d60_method` and positional source locators
through the shared serializer.

`POST /v1/varga/sign` and `POST /v1/varga/shodashvarga/classical` accept
a finite sidereal longitude and the required `profile="bphs_santhanam"`.
The single-point route also accepts a classical `division`. The bundle's
`placements` follow the order in verses 2–4. Each row identifies its sign
basis and source reference.

`POST /v1/varga/d60/sign` exposes the typed sign-only result. Seven named/full
Shodashvarga request schemas admit `harmonic` and `pvr_textbook_linear`; source-only or unknown
selections receive HTTP 422 before chart derivation. Vimshopaka exposes the
selected D60 method for groups containing D60 and copies its actual receipt.
See [REST reference](../02_services/REST_API_REFERENCE.md) and the
[implementation receipt](../03_validation/VEDIC_CHARA_D60_VALIDATION_2026-10-07.md)
and [full-profile receipt](../03_validation/D60_FULL_POSITION_VALIDATION_2026-10-07.md).

## Numerical boundaries — 9 October 2026

Generic placement uses the exact integer ratio of the supplied finite binary
float for one partition decision. Sign, degree and mapped longitude stay on
the same half-open side of every boundary. A nonzero negative residue whose
modulo rounds to360 is represented by `nextafter(360,0)`; exact turns remain0.
Booleans, nonfinite and nonnumeric values reject. Named mappings retain their
own doctrine and reuse normalization/partition where appropriate. This changes
numerically incorrect boundary assignments without changing source-specific D60
policy. The separate Shadbala source D7/D12/D30 helpers do not change the public
harmonic selectors. Independent corpus:65,880 D1–D60 boundary cases plus4,320
explicit D60 profile consistency cases; see the repair validation receipt.
