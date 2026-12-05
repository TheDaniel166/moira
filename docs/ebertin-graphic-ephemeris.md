# Ebertin’s 45° graphic ephemeris

`moira.ebertin_graphic_ephemeris` returns frozen plot data for a closed interval of UT1 Julian days. Time runs horizontally and longitude modulo 45° runs down the page. The apparent geocentric tropical positions are computed on the full zodiac. Conjunctions, semisquares, squares, sesquiquadrates and oppositions share the folded scale. Each solved crossing retains its original angle and directed branch. [Fehling’s annual diagrams, Fig. 4](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=142) · [Ebertin’s 1982 Argentina example](https://www.astro.com/astrologie/hue150302_g.htm?lang=s&nho2=2&nhor=1)

- **Moving tracks.** Draw each returned segment separately. A seam crossing ends one segment at 45° and starts the next at 0°, or the reverse in retrograde motion. Both endpoints carry the same epoch. A stationary touch keeps the track on the same edge. A regular sample within the solver’s seam uncertainty may also be pinned to that segment’s edge. Its stored longitude remains the calculated value. New- and full-Moon markers are available on the Sun track. Supply `bodies=` to choose the moving planets, including the Moon as a track. [Ebertin’s markers in *Astrological Healing*, Fig. 135 and Table 18](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)
- **Natal lines.** Pass an `EbertinCosmogram` to overlay its natal positions. Set `include_midpoints=True` to add natal half-sum lines. Each line carries its own factor names and full-zodiac longitude, including when several lines share one folded degree. [Ebertin’s example of a plotted half-sum in *Astrological Healing*, Fig. 135](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)
- **Exact contacts.** Moving–moving and moving–natal contacts are solved separately from the plot samples. A transverse crossing requires a bracketed sign change or a sampled zero. A stationary touch or a contact at a study endpoint requires the evaluated phase to reach zero. The bracketed solver uses tolerances of 0.05 seconds and 0.0000001°. The finite search budget accounts for interval length, phase speed, and target count, including for a full-year Moon track with half-sum lines. An unresolved scan reports a diagnostic. `plot_step_days` sets the plotting cadence.
- **Applying intervals.** For a fixed natal or midpoint line, the one-degree approach ends at exactness. The start is recorded as a one-degree entrance, an intervening station, or the study start when clipped. This keeps a retrograde pass that begins inside one degree separate from an earlier pass. Moving–moving contacts give the exact meeting and relative motion. [Ebertin’s one-degree discussion in *Die Arbeitsmethode*](https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12)

```python
from fractions import Fraction

from moira import ebertin_cosmogram, ebertin_graphic_ephemeris, julian_day

fehling = ebertin_cosmogram({
    "Mars": 298 + Fraction(59, 60),
    "Saturn": 208 + Fraction(45, 60),
})
diagram = ebertin_graphic_ephemeris(
    julian_day(1976, 1, 1),
    julian_day(1977, 1, 1),
    cosmogram=fehling,
    bodies=("Neptune",),
    include_lunations=False,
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
