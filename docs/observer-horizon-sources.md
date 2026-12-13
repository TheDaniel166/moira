# Observer and local horizon · Stage 0

**Frozen 13 December 2026** against [Moira 7.0.0, revision 3cb5c546](https://github.com/TheDaniel166/moira/tree/3cb5c54601c33f3a2d98eee2fc5543d38ccf03d6). The control is the unmodified engine. This record describes the calculations that an opt-in observer model must leave reproducible.

- [Source manifest](../tests/fixtures/observer_horizon/sources.json) contains independent readings, query parameters and SHA-256 digests. The almanac digest covers the named PDF inside the archive. Other document digests cover the downloaded document bytes. Web pages and Horizons response headers can change on a later retrieval.
- [Numerical baseline](../tests/fixtures/observer_horizon/baseline.json) contains Moira results, site inputs, kernel identity, clock branches, Earth-orientation files, event keys and the stable parts of REST responses. These are regression expectations. A known discrepancy is recorded separately below.
- [Conventions](../tests/unit/test_observer_conventions.py), [numerical and authority comparisons](../tests/integration/test_observer_baseline.py) and [REST replay](../tests/server/test_observer_conventions_api.py) run offline. No test writes expected values. Preserve this revision if a later method needs a new reference set.

## 1. Which height belongs to which calculation?

| Quantity | Primary source and interpretation | Stage 0 witness |
|---|---|---|
| Position of the observer | [NGA WGS 84](https://earth-info.nga.mil/?action=wgs84&dir=wgs84) defines `a = 6,378,137 m` and `1/f = 298.257223563`. [IAU SOFA Astrometry Tools, C, rev. 1.13](https://www.iausofa.org/s/sofa_ast_c.pdf) specifies geodetic latitude, east longitude and ellipsoidal height. | Check the undated [station vector](../moira/corrections.py#L461) against ERFA `gd2gc` at six sites including both poles and negative height. With LST equal to longitude the axes align. Absolute component tolerance is 10⁻¹¹ km. |
| Earth orientation | [IERS Conventions, ch. 5, eq. 5.1, 10 August 2012](https://iers-conventions.obspm.fr/content/chapter5/icc5.pdf) specifies the terrestrial to celestial rotation chain. | The [dated station tests](../tests/unit/test_occultation_observer_motion.py) use the transpose of `pom00` for ITRS → TIRS, zero TIO locator and GAST in `pvtob` for the equinox-of-date basis. The limits are 10⁻¹⁴ in the matrix and 10⁻¹¹ km in position. ERFA checks the transform independently of the kernel. |
| Atmospheric height | [Milbert & Smith, NOAA NGS, Fig. 1](https://geodesy.noaa.gov/PUBS_LIB/gislis96.html) give `h = H + N` for compatible references. `h` is ellipsoidal height, `H` is orthometric height and `N` is signed geoid undulation. [HMNAO Note 63, section 3](https://assets.admiralty.co.uk/public/documents/2025-08/naotn63.pdf?VersionId=yR9m_ZlDi5p7I9mQjnBLr5NWfotPx064#page=6) specifies height above the geoid and weather at the station. | The [existing façade](../moira/_facade_core.py#L72) describes sea-level metres. The station formula treats the number as ellipsoidal metres. Current sky reduction forwards the same number to optics. Preserve this numerical behavior for old calls. No datum conversion was inferred. |
| Height of eye over water | [Freiesleben, 1934, Fig. 1 and eq. 1](https://journals.lib.unb.ca/index.php/ihr/article/download/28093/1882520848) distinguishes geometric and refracted dip. The printed small-height coefficient is 1.93 arcminutes per square root metre. | For an airless sphere the tangent triangle gives `cos(d) = R / (R + e)`. With `R = 6,371,000 m` and `e = 100 m`, `d = 0.321019184692°`. The legacy [extended refraction helper](../moira/coordinates.py#L996) returns 0.293°. Its coefficient is preserved without assigning it an unverified origin. |

The last two angles are separate experiments. The [USNO rise/set service, Height](https://aa.usno.navy.mil/data/mrst) allows a change of station height with a level horizon. A view over water needs an explicit sightline. Terrestrial refraction of that boundary is another problem. [Tschudin 2016](https://doi.org/10.1364/AO.55.003104) and the [correction to equation 13a](https://doi.org/10.1364/AO.57.003479) are references for later investigation only. This baseline makes no empirical sea-dip claim.

## 2. Distinct event definitions

[USNO’s definitions](https://aa.usno.navy.mil/faq/RST_defs) put the nominal solar center 50′ below horizontal from 34′ of refraction and 16′ of radius. For geocentric lunar coordinates USNO combines refraction, variable lunar radius and horizontal parallax. Moira's topocentric ray already contains the station displacement. Adding the geocentric parallax term again would change that ray.

| Path | Behavior to preserve |
|---|---|
| [General rise/set](../moira/rise_set.py#L597) | With no policy, Sun and Moon use −0.8333° and other bodies use −0.5667°. Explicit `RiseSetPolicy()` gives −0.8334° for the Sun and −0.8392° for the Moon. An explicit `altitude` takes precedence over `policy.horizon_altitude`, including zero. Both are absolute angles in degrees. |
| Disc and weather | Keep limb, center, bottom, Hindu rising and refraction choices distinct. Toggling `fixed_disc_size` currently leaves the threshold unchanged. The geometric altitude signal ignores pressure and temperature. The standard thresholds already contain their conventional allowance. |
| Stars, transits and twilight | Astrometric stars work without a BSP. The apparent product is explicit. Preserve upper and lower meridian events, absent rise/set keys, the 24-hour window, and the façade's UTC civil-date selection before UT1 conversion. Solar twilight uses −6°, −12°, −18° and the sunrise pair uses −0.8333°. |
| [Solar day](../moira/_solar.py#L105) and planetary hours | Keep −0.833°, the enclosing sunrise, weekday, 24 rulers and next sunrise. Pancha Pakshi fixes zero elevation and −0.833°. Sayanadi refuses a civil date with more than one sunrise. |
| [Daily Panchanga](../moira/daily_panchanga.py#L40) | Preserve −47′, −50′ and 0°, a level horizon at zero elevation and the interval from sunrise inclusive to the next sunrise exclusive. |
| Parans | [Timed crossings](../moira/parans.py#L2333) use −0.5667° even for Sun and Moon. [Fixed-direction contacts](../moira/paran_contacts.py#L289) default to 0°. Keep both meridian branches separate. |
| Visibility, eclipses and occultations | Preserve the [apparent directional profile](../moira/heliacal.py#L1493), data-pack altitude floor and legacy extinction model. Compare local eclipse directions at the same global events. A local obstruction cannot move the astronomical contact. |

**Dated institutional check.** The [Positional Astronomy Centre, English Rashtriya Panchang 1948 SE, 2026–27](https://packolkata.imd.gov.in/download/EnglishRP2627.zip), PDF page 11, specifies 31′ of refraction plus 16′ of solar radius. PDF page 68, 31 Bhadra, gives sunrise 05:49 and sunset 17:56 IST on 22 September 2026 at the central station, 23°11′ N, 82°30′ E. Moira returned 05:48:50.352 and 17:56:26.397. The existing [institutional test](../tests/integration/test_daily_panchanga.py) allows 60 s. The three local convention replays use 0.001 s against their own saved values.

**Crescent convention.** [Yallop, HMNAO Note 69, April 1998 revision, sections 1 and 4, eq. 4.1](https://webspace.science.uu.nl/~gent0113/islam/downloads/naotn_69.pdf#page=5) uses an unrefracted geocentric altitude difference and a best time four ninths of the way from sunset to moonset. The 20 March 2026 evening case retains its sunset, moonset, lag, geometry, width, score and class A. This checks the prescription and Moira’s output. It supplies no evidence of a sighting.

## 3. Worked solar and lunar case

**20 March 2026, 40° N, 0° E.** Midnight UTC corresponds to JD 2461119.5000006654 UT1. DUT1 is +0.0575093 s, TT − UT1 is 69.1264907 s and polar motion is approximately (+0.106145″, +0.400850″). Moira uses the bundled [IERS data](https://datacenter.iers.org/products/eop/rapid/standard/csv/finals2000A.all.csv). JPL reported `eop.261211.p270309`. Both use DE441. These are independent reductions of a shared ephemeris.

### Station height only

Four [Horizons API](https://ssd-api.jpl.nasa.gov/doc/horizons.html) requests used `coord@399`, geodetic coordinates, quantities 4 and 42, airless output and two fixed UTC epochs. Site height is in kilometres in [Horizons](https://ssd.jpl.nasa.gov/horizons/manual.html), metres in Moira. The angles saved in the manifest are true-north clockwise azimuth and elevation. The table shows changes in elevation angle for a station raised from 0 to 2,000 m with the same level reference.

| UTC | Body | Horizons | Moira |
|---|---|---:|---:|
| 06:03:39 | Sun | −0.0027648″ | −0.0027678″ |
| 06:31:30 | Sun | −0.0027648″ | −0.0027666″ |
| 06:03:39 | Moon | −1.1084256″ | −1.1083920″ |
| 06:31:30 | Moon | −1.1161008″ | −1.1160709″ |

Across eight directions the maximum absolute coordinate difference was 0.250061″, within the 2″ comparison band. The largest discrepancy in the height-induced change was 0.00003357″, within 0.0001″. The second check can detect an ignored solar height even when the absolute angle check passes.

### Threshold only

A fifth Horizons request sampled the airless Sun at zero station height from 06:00 to 06:21 UTC in one-minute steps. For each target, the manifest retains the two adjacent elevations. Interpolate linearly in UTC, then convert the reference instant to UT1. The published samples and interpolated times are separate fields. No preset visual horizon or automatic terrain correction was used.

| Effective center target | Interpretation | Interpolated UTC | Moira UTC |
|---:|---|---|---|
| −0.8333° | Conventional sunrise | 06:03:39.035 | 06:03:39.057 |
| +1.1667° | Conventional target raised by 2° | 06:14:04.959 | 06:14:04.980 |
| 0° | Airless center at horizontal | 06:07:59.815 | 06:07:59.837 |
| +2° | Airless center at ridge | 06:18:25.829 | 06:18:25.850 |
| −0.321019184692° | Airless center at the synthetic 100 m dip angle | 06:06:19.353 | 06:06:19.375 |
| +1.696105803849386° | Geometric ray for the 2° optical control below | 06:16:50.683 | 06:16:50.704 |

The largest residual was 0.021971 s against a 2 s comparison band. This is a numerical comparison at fixed angles. The synthetic ridge and sea cases include no measured terrain or weather. In a separate kernel-free control, the existing scan must recover both roots of a constant-declination trajectory to 0.1 s. This establishes neither completeness over uneven terrain nor field timing accuracy.

At the same site the explicit default policy moves the Sun’s rise 0.031382 s earlier and the Moon’s 1.921695 s earlier. Planetary hours start at 06:03:39.132 UTC. Comparing rounded minutes would conceal these differences.

## 4. Refraction and an elevated solar example

[Hohenkerk & Sinclair, HMNAO Technical Note 63, April 1985, Table 1](https://assets.admiralty.co.uk/public/documents/2025-08/naotn63.pdf?VersionId=yR9m_ZlDi5p7I9mQjnBLr5NWfotPx064#page=8) tabulates **observed** zenith distance. At 50° N, sea level, 1005 mbar, 7 °C, 80% relative humidity, 0.574 μm and a 6.5 K/km lapse rate, the final 80° row gives 319.18″ of refraction in the authors’ column. Start the inverse calculation at `10° − 319.18″` and recover 10°. The largest bending residual in the six [existing table rows](../tests/evidence/lightbox/sky_refraction_reference.json) was 0.003465″ against 0.02″. The independent [angular quadrature](../tests/support/generate_sky_refraction_reference.py) follows a different integration variable, consistent with [Auer & Standish 2000](https://doi.org/10.1086/301325). Its existing tolerance is 0.01″.

The [sky reducer](../moira/_sky_refraction.py#L110) reaches apparent horizontal. Just below its weather-dependent geometric limit it retains the airless angle and reports `below_model_horizon`. Keep this diagnosis visible. The legacy dip helper and Schaefer component extinction are separate regression witnesses. At 10° apparent altitude, 40° N, 50% humidity and solar RA 0°, the latter gives 2.123536 and 1.021196 magnitudes at 0 and 2,000 m respectively. These are model outputs.

[Reda & Andreas, NREL/TP-560-34302, January 2008 revision, Appendix A.5](https://docs.nlr.gov/docs/fy08osti/34302.pdf#page=37) gives 17 October 2003, 12:30:30 local standard time at UTC−7. Follow their UT convention to obtain 19:30:30 and JD 2452930.312847222. The published JD is rounded to six decimals. Use 39.742476° N, 105.1786° W, the printed 1,830.14 m, 820 mbar and 11 °C. No additional height correction was inferred. Moira uses its default dry atmosphere because the example supplies no humidity.

| Calculation | North-clockwise azimuth | Zenith distance |
|---|---:|---:|
| Published Table A5.1 | 194.34024° | 50.11162° |
| Moira with the published ΔT of 67 s | 194.340109164° | 50.112366959° |
| Moira with its own ΔT policy | 194.340145266° | 50.112361837° |

Only the fixed-ΔT row is compared to the paper. The residuals of −0.471″ and +2.689″ are within a 10″ cross-model check. The different ephemeris and refraction conventions preclude inferring subarcsecond accuracy from the printed digits. Retain both Moira rows for regression.

### Change the atmosphere alone

Hold the March station and the +2° center criterion fixed. Use 1005 mbar, 7 °C and 80% humidity at the 40° N site. The independent quadrature gives 0.303894196150614° of bending at 2° apparent altitude. Its acquisition call is `observed_bend(2, 1005, 7, 0.8, 0, 40)` with SciPy 1.17.1. Subtract this once from the observational target, solve the old geometric threshold, and project the result through the production optical model. Both morning and evening must recover 2° within 0.01″. The morning optical crossing precedes the airless +2° crossing by 95.146 s. This is a test composition of existing functions. The general rise/set solver still accepts an absolute angle.

## 5. Contact geometry and a pre-existing discrepancy

[Local eclipse circumstances](../moira/eclipse.py#L2434) are frozen at 0 and 2,000 m. The solar example uses the next total event after JD 2451400 at 50° N, 0° E. The lunar example uses native analysis of the next total event after JD 2451560 at 51.5° N, 0.1° W. Both retain the same global maxima across heights. The local lunar direction and solar overlap geometry respond to height.

**Moon covering Mars, 8 December 2022.** Reproduce with [`lunar_occultation`](../moira/occultations.py#L3926), Mars, start JD 2459921.499999763 UT1, 0.5-day window, 40° N, 105° W. Heights are metres. The saved default-step contacts use the engine’s 0.2605° mean lunar radius criterion. This is a regression check, with no claim of measured limb-contact accuracy.

| Height | Ingress JD at 0.25, 0.10 and 0.05 d steps | Ingress JD at 0.02 d step | Delay |
|---|---:|---:|---:|
| 0 m | 2459921.6136702094 | 2459921.6199997636 | 546.873 s |
| 2,000 m | 2459921.6136516250 | 2459921.6199997636 | 548.479 s |

The three wider scans agree on ingress and egress at each height. At 0 m the separation minus the threshold changes from +0.434″ to −0.434″ within one second on either side of the default ingress. At the short-step ingress the residual is already −230.166″. The [contact bisection](../moira/occultations.py#L3971-L3999) starts at the left edge of a local minimum bracket without first checking that the edge lies outside the disc. In this case it converges to that edge. Egress agrees across all four steps. Retain the 0.02-day result as a diagnostic only. Investigate bracketing separately before using this path as a reference for local horizon contacts.

## 6. Replay and interpretation

The numerical fixture uses absolute tolerances of 0.001 s for event times and 10⁻⁸ degree for directions. The crescent record uses 10⁻⁸ in each non-JD numeric field’s own units, including lag in minutes, and extinction uses 10⁻¹⁰ magnitude. Default choices, state codes, returned keys and nulls are exact. REST checks UTC timestamps to the event tolerance and retain the elevation-field refusal apart from the generated request identifier. No test uses a relative tolerance on a Julian date.

Run from the engine repository in PowerShell with a locally admitted DE441. The comparisons use the project environment and forbid live oracle requests.

```powershell
$env:MOIRA_NO_DOWNLOAD = "1"
$env:MOIRA_TEST_MODE = "1"
$env:MOIRA_STRICT_KNOWN_ISSUES = "1"
.\.venv\Scripts\python.exe -m pytest tests/unit/test_observer_conventions.py tests/integration/test_observer_baseline.py tests/server/test_observer_conventions_api.py -m "not external_network" -rs
```

The [four older Horizons cases](../tests/fixtures/horizons_rise_set_reference.json) retain their 2 s per-case limits. The [USNO New York Sirius row](https://aa.usno.navy.mil/calculated/mrst?body=-20&date=2025-11-04&height=0&label=New+York%2C+NY&lat=40.73&lon=-73.92&reps=5&submit=Get+Data&tz=5&tz_sign=-1) gives rise 22:40, transit 03:47 and set 08:49 EST on 4 November 2025. Its [published-table test](../tests/integration/test_rise_set_published_reference.py) keeps the existing 120 s allowance for that minute-resolution comparison.

For a new candidate compare like inputs and report any difference before changing a fixture. A changed timing definition, EOP file, kernel, optical model or datum requires an explicit comparison against this historical baseline. No Stage 0 case validates a measured terrain profile, a downward optical ray or a new sunrise rule for traditional calculations.
