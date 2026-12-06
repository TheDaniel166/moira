# Ebertin’s 45° graphic ephemeris

`moira.ebertin_graphic_ephemeris` returns frozen plot data for a closed interval of UT1 Julian days. Time runs horizontally and longitude modulo 45° runs down the page. The apparent geocentric tropical positions are computed on the full zodiac. Conjunctions, semisquares, squares, sesquiquadrates and oppositions share the folded scale. Each solved crossing retains its original angle and directed branch. [Fehling’s annual diagrams, Fig. 4](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=142) · [Ebertin’s 1982 Argentina example](https://www.astro.com/astrologie/hue150302_g.htm?lang=s&nho2=2&nhor=1)

- **Moving tracks.** Draw each returned segment separately. A seam crossing ends one segment at 45° and starts the next at 0°, or the reverse in retrograde motion. Both endpoints carry the same epoch. A stationary touch keeps the track on the same edge. A regular sample within the solver’s seam uncertainty may also be pinned to that segment’s edge. Its stored longitude remains the calculated value. New- and full-Moon markers are available on the Sun track. Supply `bodies=` to choose the moving planets, including the Moon as a track. [Ebertin’s markers in *Astrological Healing*, Fig. 135 and Table 18](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)
- **Natal lines.** Pass an `EbertinCosmogram` to overlay its natal positions. Set `include_midpoints=True` to add natal half-sum lines. Each line carries its own factor names and full-zodiac longitude, including when several lines share one folded degree. [Ebertin’s example of a plotted half-sum in *Astrological Healing*, Fig. 135](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)
- **Moving half-sums.** Pass `moving_midpoints=(("Sun", "Moon"), ("Jupiter", "Saturn"))` to plot those changing pairs. The result puts them in `midpoint_tracks` with the two factors retained. The search includes their meetings with planet tracks, other requested pairs, and fixed natal lines. Pass `bodies=()` for a chart of moving half-sums alone. [Ebertin’s 45° midpoint diagrams, *Combination of Stellar Influences* supplement, pp. 234–235](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)
- **Exact contacts.** Moving–moving and moving–natal contacts are solved separately from the plot samples. A transverse crossing requires a bracketed sign change or a sampled zero. A stationary touch or a contact at a study endpoint requires the evaluated phase to reach zero. The bracketed solver uses tolerances of 0.05 seconds and 0.0000001°. The finite search budget accounts for interval length, phase speed, and target count, including for a full-year Moon track with half-sum lines. An unresolved scan reports a diagnostic. `plot_step_days` sets the plotting cadence.
- **Applying intervals.** For a fixed natal or midpoint line, the one-degree approach ends at exactness. The start is recorded as a one-degree entrance, an intervening station, or the study start when clipped. This keeps a retrograde pass that begins inside one degree separate from an earlier pass. Moving–moving contacts give the exact meeting and relative motion. [Ebertin’s one-degree discussion in *Die Arbeitsmethode*](https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12)

Each half-sum is calculated from the apparent tropical longitudes on the full zodiac. Its two endpoints are 180° apart and coincide on the 45° scale. At an opposition of the operands, the shorter-arc endpoint can switch by 180° while the folded track remains continuous. The full-wheel sample uses the shorter-arc endpoint, or the lower endpoint at exact opposition. The search adds the supplied longitudes exactly in doubled longitude so rounding the sum cannot create a seam or clipped contact. It refines turns and brackets transverse half-sum contacts down to adjacent representable UT1 epochs. A near miss stays a near miss even within the angular tolerance. `directed_angle_deg` measures the returned full-wheel endpoints. `directed_angle_branches_deg` gives the single applicable branch or both branches, 180° apart, when either moving half-sum has exactly opposed operands at the contact. The operands appear in `body_factors` or `target_factors`. [Ebertin, *Combination of Stellar Influences*, supplement, pp. 231 and 234–235](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)

```python
from fractions import Fraction

from moira import ebertin_cosmogram, ebertin_graphic_ephemeris, julian_day
from moira.spk_reader import SpkReader

fehling = ebertin_cosmogram({
    "Mars": 298 + Fraction(59, 60),
    "Saturn": 208 + Fraction(45, 60),
})
with SpkReader("path/to/de441.bsp") as reader:
    diagram = ebertin_graphic_ephemeris(
        julian_day(1976, 1, 1),
        julian_day(1977, 1, 1),
        cosmogram=fehling,
        bodies=("Neptune",),
        include_lunations=False,
        moving_midpoints=(("Sun", "Moon"),),
        reader=reader,
    )
```

## Worked-example checks

The times below come from Moira using DE441. The sources give graphical positions or approximate dates.

| Printed example | Solved crossing or comparison |
| --- | --- |
| Fehling, 1976 Neptune across the Saturn and Mars lines | Neptune semisquares natal Saturn on **February 16, April 13 and December 7** and natal Mars on **December 13**, all at 45° on the full zodiac. The spring turn falls about **0.70′** short of the printed Mars line. |
| Fehling, 1980 Saturn and Neptune | Moving squares at **March 26 13:32:48 UT1** and **June 22 18:20:21 UT1**. |
| Argentina, early April 1982 | Saturn and Uranus are exactly in semisquare on **April 3 05:59:47 UT1**, at **19.36808°** on the folded scale. A second pass occurs on **July 11 05:00:34 UT1**. Ebertin places the first crossing around April 1. |
| Argentina, natal Moon and Jupiter lines | Ebertin’s published account gives no exact radix epoch for the overlays. A separate July 9, 1816 noon local mean time reconstruction for Tucumán (16:20:52 UT1) puts the Moon line **0.20038°** from the April 3 encounter. Saturn and Uranus cross that Moon line on **April 5** and **April 11**, respectively. Jupiter crosses its natal line on **June 23** and **July 2** around its direct station. These dates belong to that reconstruction. |

[Fehling’s printed positions, Fig. 3](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=141) · [Fehling’s annual diagrams, Fig. 4](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=142) · [Ebertin’s Argentina account](https://www.astro.com/astrologie/hue150302_g.htm?lang=s&nho2=2&nhor=1) · [Independent noon chart convention](https://astrologyweekly.com/tools/charts/countries/argentina/?v=1)

### February 1960 half-sum plates

The supplement captions E/11 and E/12 give birth dates of 8 October 1932 and 9 October 1922, and mark 17 and 29 February 1960. Ebertin describes Saturn contacting the natal Sun in both cases. The public text extract provides the captions and discussion. The replay uses noon UT1 for the natal Sun and verifies the geometry independently with DE441. [Ebertin, *Combination of Stellar Influences*, supplement, pp. 234–235](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)

| Case | Printed February date | Saturn square using noon UT1 for the birth | Range across the printed birth date | UT1 birth clock that puts the crossing on the printed day |
| --- | --- | --- | --- | --- |
| E/11 | 17 February | 20 February, 07:23:52 UT1 | 15–25 February | About 04:19:12–06:40:00 on 8 October 1932 |
| E/12 | 29 February | 24 February, 18:56:50 UT1 | 19 February–1 March | About 20:56:16–22:59:29 on 9 October 1922 |

The published birth dates admit the printed crossing dates under the DE441 replay. The last column gives calculated sensitivity intervals under the Saturn-square assumption. The caption extract gives no birth clock. An independent DE441 solve puts the reconstructed Sun/Moon and Jupiter/Saturn axes together on 18 February at 19:38:44 UT1. These pairs are selected for the reconstruction. Individual curves and printed line placements on the plate remain to be transcribed from a legible image.
