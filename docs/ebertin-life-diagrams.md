# Ebertin life diagrams

`moira.ebertin_life_diagram` returns frozen plot data. Age runs from left to right, with a default span from 0 to 60. A supplied `EbertinCosmogram` provides the horizontal radix lines and preserves its original factor names and positions. Without one, Moira calculates ten planetary radix lines at the birth epoch. A supplied chart can add Ascendant, Midheaven and an ascending lunar node as fixed references. [Ebertin, *Die Arbeitsmethode*](https://www.astro.com/astrologie/hue150302_g.htm?nho2=1&pa=nmo)

| Mode | Moving track | Vertical scale |
| --- | --- | --- |
| `secondary_longitude` | Each planet's apparent tropical longitude one day after birth per year of life | Longitude modulo 45°, increasing down the page |
| `solar_arc` | Each chosen radix factor plus the apparent progressed Sun's advance from the birth Sun | The same 45° scale |
| `progressed_declination` | Each planet's signed apparent equatorial declination on the same day-for-year clock | Declination magnitude on a shared north/south scale |

The longitude modes preserve all eight directed 45° branches on the full zodiac. They split tracks at the 0°/45° seam so plotting one segment at a time avoids lines across the entire scale. In secondary longitude the Moon is a fixed line by default and can be requested as a moving track. Retrograde and direct stations are included in the moving tracks. Solar arc can direct every factor in the supplied radix, including angles. Use `solar_arc_key="one_degree"` for Ebertin's one-degree-per-year rough survey. The optional `include_midpoints=True` adds radix half-sums to either longitude diagram. [Ebertin, *Kosmopathie*, Fig. 6 and pp. 118–119](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=144) · [Ebertin, *Astrological Healing*, Fig. 43 and pp. 240–242, 273–275](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)

For declination, the result retains the hemisphere in `coordinate_deg` and places both hemispheres on the same `plot_deg` scale. An exact crossing is a parallel for equal signed values and a contraparallel for opposite signs. At the equator two zero values produce one parallel. A supplied declination chart uses the signed values present in its cosmogram. [Ebertin, *Astrological Healing*, Figs. 61, 67, and 78](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)

Each plotted sample and crossing carries age, a modeled life date in UT1 Julian days, and the ephemeris epoch used for the moving coordinate. Life dates use Moira's mean tropical year of 365.24219 days. The symbolic one-degree key solves on the closed age interval using the round-trip decimal values of the supplied ages and stored radix longitudes. Its moving ephemeris epoch is absent.

A crossing records its position on the fixed line and the residual from the solve. The declination tracks insert solved contacts, equator vertices, and extrema between the regular plot samples. This keeps a pair of crossings visible even when both lie between two samples. `plot_step_years` controls regular sample density while the contact search runs independently. Ebertin discusses broader applying orbs when interpreting the diagrams.

## Fehling replay

Ebertin's Fig. 6 labels ages 10–60 for calendar years 1934–1984, draws Venus turning retrograde near age 48, and shows progressed Jupiter reaching the two close Mars and Saturn lines. The text dates the contacts approximately to 1980. The plate gives 22 April 1924 and Fig. 3 prints the natal positions to minute resolution, with no birth clock printed. For the DE441 replay, matching the printed Moon at 18°47′ Sagittarius gives an inferred epoch near 21:12 UT1. The test uses the printed Mars and Saturn longitudes as the fixed lines. [Ebertin, *Kosmopathie*, Figs. 3 and 6](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=141)

| Feature | Moira replay | Date range under printed rounding |
| --- | --- | --- |
| Venus stations retrograde | Age 48.151, at 17.583° on the folded scale | |
| Progressed Jupiter semisquare natal Mars | Age 52.435, 28 September 1976 | 3 September–23 October 1976 |
| Progressed Jupiter semisquare natal Saturn | Age 54.320, 17 August 1978 | 23 July–11 September 1978 |

Independent DE441 root solves reproduced both crossings within 0.02 ephemeris seconds. The date ranges vary the printed Moon and each printed target independently by ±0.5′, treating the printed minutes as rounded to the nearest minute. This puts the inferred clock between about 21:11 and 21:13 UT1 and leaves both crossings earlier than Ebertin's approximate 1980 date. The printed chart gives no clock, and at the Moon-matched epoch the DE441 Sun and Venus differ from the printed longitudes by about 3.25′ and 4.98′ respectively. The source of the remaining timing difference is undetermined. [Ebertin, *Kosmopathie*, p. 119](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=145)

```python
from fractions import Fraction
from moira import ebertin_cosmogram, ebertin_life_diagram
from moira.spk_reader import SpkReader

radix = ebertin_cosmogram({
    "Mars": 298 + Fraction(59, 60),
    "Saturn": 208 + Fraction(45, 60),
})
with SpkReader("path/to/de441.bsp") as reader:
    diagram = ebertin_life_diagram(
        2423898.3834405458,
        cosmogram=radix,
        bodies=("Jupiter",),
        age_start_years=10,
        reader=reader,
    )
for hit in diagram.crossings:
    print(hit.line.name, hit.angle_deg, round(hit.point.age_years, 3))
```
