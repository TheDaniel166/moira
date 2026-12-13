# Historical Ascendant reconstruction

`moira.historical_chart_reconstruction.reconstruct_historical_ascendant` accepts a time observation and a reconstruction model. A seasonal time specifies elapsed hours from sunrise (`day`) or sunset (`night`). The beginning of the fourth hour is three elapsed hours. An observation already expressed in equatorial arcminutes supplies its sunrise or sunset oblique ascension and the elapsed arc. Both forms retain their source locator.

| Model | Input for seasonal hours | Ascendant result |
| --- | --- | --- |
| `HistoricalRisingTimeTable` | The explicit row for the Sun by day or the degree opposite the Sun by night | A matching degree, two adjacent rows bracketing the answer, or a gap in the transcribed rows |
| `HistoricalSphericalGeometry` | The Sun's longitude, plus the model's latitude and obliquity | The rising longitude and ARMC, in degrees |

Each result carries the observation, model, anchor, elapsed arc, and resulting oblique ascension. An optional recorded longitude is preserved in arcminutes from Aries 0°. Table calculations use exact fractions and report the bracket without interpolating. For spherical seasonal hours, Ptolemy's rule gives the daytime arc of the Sun at sunrise or the daytime arc of its opposite as the length of the night. One seasonal hour is one twelfth of that arc. The spherical inversion uses the rising branch of Moira's horizon geometry. [Ptolemy, *Almagest* II.9](https://terre-plate.org/library/Book%20Collection/Ptolemy_s%20Almagest%20%20%28Ptolemy%2C%20Claudius%20_%20Toomer%29.pdf#page=112)

The [L419](L419_VALENS_FIRST_TABLE.md), [L431](L431_VALENS_FIRST_TABLE.md), and [Cairo](CAIRO_TABLE_OF_LIFE.md) replays use this entry point and expose the same case-specific results, including the Valens variants and the Cairo manuscript's recorded Ascendant.

## Rhetorius L428

The Greek example records the fifth *klima*, year 145 of Diocletian, Thoth 10–11, and the beginning of the fourth hour of the night. It gives the Sun at **Virgo 14°19′**, the Ascendant at **Taurus 25°16′**, and the Midheaven at **Aquarius 3°37′**. Rhetorius takes the supplied Ascendant as a starting point for his house calculation. The replay uses the stated hour and Sun and carries the recorded Ascendant alongside the computed result. [CCAG VIII.1, p. 221, lines 1–12](https://www.wilbourhall.org/astrology/CCAGTome08Part1.pdf#page=115)

The spherical run uses latitude **40°56′ N** for the fifth *klima*, obliquity **23°51′20″**, and the recorded Sun's opposite **Pisces 14°19′** at sunset. The table run explicitly selects the whole-degree **Pisces 14°** row, whose oblique ascension is **350°53′** and whose seasonal hour is **14°05′** of equatorial arc. The bounding Taurus rows in the same witness are 22° at **32°37′** and 23° at **33°23′**. These are two reconstructions of the stated time under the chosen models. [*Almagest* II.6](https://terre-plate.org/library/Book%20Collection/Ptolemy_s%20Almagest%20%20%28Ptolemy%2C%20Claudius%20_%20Toomer%29.pdf#page=94) · [*Almagest* I.12](https://geometor.github.io/ptolemy/almagest_geometry/ch_12/ch_12-en.html) · [Vat. gr. 1291, f. 33v, Pisces](https://digi.vatlib.it/view/MSS_Vat.gr.1291/0072) · [Vat. gr. 1291, f. 32r, Taurus](https://digi.vatlib.it/view/MSS_Vat.gr.1291/0069)

| Reading | Oblique ascension | Ascendant |
| --- | --- | --- |
| Recorded | | Taurus 25°16′ |
| Fifth-*klima* table | 33°08′ | Between Taurus 22° and 23° |
| Spherical | About 33°20′ | Taurus 23°03′ |

The spherical result is about **2°13′ earlier in zodiacal longitude** than the recorded Ascendant. The fifth *klima* is a latitude band convention. The difference remains part of the result under the stated latitude, obliquity, and time assumptions.

```python
from fractions import Fraction

from moira.historical_chart_reconstruction import (
    HistoricalRisingTimeTable,
    HistoricalSeasonalHours,
    HistoricalSphericalGeometry,
    RisingTimeRow,
    reconstruct_historical_ascendant,
)

taurus = "BAV, Vat. gr. 1291, f. 32r"
observation = HistoricalSeasonalHours(
    "Rhetorius, CCAG VIII.1, p. 221",
    "night",
    3,
    anchor_row=RisingTimeRow(
        "Pisces", 14, 350 * 60 + 53, 14 * 60 + 5, "BAV, Vat. gr. 1291, f. 33v",
    ),
    solar_longitude_deg=Fraction(164 * 60 + 19, 60),
)
table = HistoricalRisingTimeTable(
    "Handy Tables, fifth climate",
    taurus,
    (
        RisingTimeRow("Taurus", 22, 32 * 60 + 37, 17 * 60 + 49, taurus),
        RisingTimeRow("Taurus", 23, 33 * 60 + 23, 17 * 60 + 51, taurus),
    ),
)
sphere = HistoricalSphericalGeometry(
    "Almagest II.6 and I.12", 40 + 56 / 60, 23 + 51 / 60 + 20 / 3600,
)
recorded = 55 * 60 + 16
tabular = reconstruct_historical_ascendant(
    observation, table, recorded_ascendant_longitude_arcminutes=recorded,
)
spherical = reconstruct_historical_ascendant(
    observation, sphere, recorded_ascendant_longitude_arcminutes=recorded,
)
```
