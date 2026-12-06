# Ebertin’s graphic declination ephemeris

`moira.ebertin_declination_ephemeris` returns plot-ready dataclasses for an interval of UT1 Julian days. It uses actual transiting positions on the calendar. The apparent geocentric equatorial declination retains its north or south sign, while the plot uses its magnitude on a common scale. [Ebertin, *Astrological Healing*, pp. 347–348 and Fig. 146](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)

The engine solves equality of the signed declinations for a parallel and equality of opposite declinations for a contraparallel. A meeting on the equator is recorded once as a parallel. A supplied cosmogram contributes its signed natal declination lines. Choose moving planets with `bodies=`, including the Moon when requested. Each track inserts exact contacts, equator vertices, and extrema between regular samples.

```python
from moira import ebertin_declination_ephemeris, julian_day
from moira.spk_reader import SpkReader

with SpkReader("path/to/de441.bsp") as reader:
    graph = ebertin_declination_ephemeris(
        julian_day(1976, 7, 15),
        julian_day(1976, 7, 26),
        bodies=("Sun", "Venus", "Mercury", "Neptune"),
        reader=reader,
    )
```

## July 1976 replay

Ebertin names the Sun, Venus, and Mercury crossing Neptune’s line in Fig. 146. An independent DE441 calculation from apparent ecliptic coordinates and true obliquity identifies all three crossings as contraparallels. The dates below are calculated with Moira. The text associates the diagram with 21–24 July, while the Venus and Sun crossings occur earlier in the replay. The public text and caption establish the named geometry. The plotted timestamps on the printed plate could not be transcribed from that extract. [Ebertin, *Astrological Healing*, pp. 347–348 and Fig. 146](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)

| Crossing with Neptune | Exact DE441 time | Shared magnitude |
| --- | --- | --- |
| Venus | 17 July 1976, 13:22:23 UT1 | 20.62958° |
| Sun | 20 July 1976, 07:06:07 UT1 | 20.62518° |
| Mercury | 21 July 1976, 12:07:59 UT1 | 20.62339° |
