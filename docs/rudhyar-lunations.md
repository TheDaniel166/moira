# Rudhyar lunation methods

Moira implements three Sun–Moon workflows from Dane Rudhyar’s articles. The geocentric positions use Moira’s apparent tropical ecliptic of date. The functions are available from `moira` and `moira.facade`.

## Natal lunation type

`rudhyar_lunation_type(sun_longitude, moon_longitude)` computes the directed arc `(Moon − Sun) mod 360°`. The eight sectors begin at 0°, 45°, 90°, 135°, 180°, 225°, 270°, and 315°. In order they are New Moon, Crescent, First Quarter, Gibbous, Full Moon, Disseminating, Last Quarter, and Balsamic. The lower boundary belongs to its sector and the upper boundary starts the next one. A 360° arc wraps to New Moon. The result carries the phase, directed elongation, and interval. [Rudhyar’s eight types and examples](https://www.khaldea.com/rudhyar/astroarticles/lunationbirthday_4.php)

## Progressed lunation timeline

`rudhyar_progressed_lunation_cycle(natal_jd_ut1, start_age_years, end_age_years)` finds all eight phase events of the **progressed Moon relative to the progressed Sun**. The interval includes its start and excludes its end. A preceding New Moon provides context when the interval begins during a cycle. It can precede birth when it anchors the initial cycle.

The event carries the UT1 bracket, directed angular residual, and two distinct epochs. The ephemeris epoch is the actual Sun–Moon event. Its number of days since birth is the symbolic age in years. The life epoch is the natal JD UT1 plus that age times the year length in Moira’s `ProgressionTimeKeyPolicy`. The default tropical year is 365.24219 days. [Rudhyar’s progression method](https://www.khaldea.com/rudhyar/astroarticles/progressedlunationcharts.php)

`rudhyar_progressed_new_moon_chart(event, latitude, longitude, house_system=...)` casts a located chart at the event’s **ephemeris** epoch, including a New Moon at age zero. Supply the person’s location on that childhood day. Use the chosen source’s house system for a reproduction. The engine default for ordinary charts is Placidus.

## New Moon Before Birth

`rudhyar_prenatal_new_moon_chart(natal_jd_ut1)` finds the strictly preceding conjunction and calculates the planets at that event. The conjunction longitude sets symbolic cusp I and each succeeding cusp advances 30°. Both luminaries occupy cusp I, with their raw calculated positions preserved alongside the event search evidence. Other planets exactly on a cusp enter the house that begins there. [Rudhyar’s prenatal chart instructions](https://www.khaldea.com/rudhyar/astroarticles/newmoonbeforebirth.php)

```python
from moira import (
    HouseSystem,
    RudhyarLunationPhase,
    julian_day,
    rudhyar_lunation_type,
    rudhyar_prenatal_new_moon_chart,
    rudhyar_progressed_lunation_cycle,
    rudhyar_progressed_new_moon_chart,
)

natal_jd = julian_day(1882, 1, 31, 1.75)
natal_type = rudhyar_lunation_type(310.0, 340.0)
timeline = rudhyar_progressed_lunation_cycle(natal_jd, 0, 60)
new_moon = next(event for event in timeline.events if event.phase is RudhyarLunationPhase.NEW_MOON)
located = rudhyar_progressed_new_moon_chart(
    new_moon, 41.781, -73.933, house_system=HouseSystem.CAMPANUS,
)
prenatal = rudhyar_prenatal_new_moon_chart(natal_jd)
```

## Historical verification

- **Natal types.** The DE441 replays classify Freud as New Moon and Lincoln as Balsamic. With the reproduction’s local mean times and the stated approximate longitudes, the Sun and Moon agree with the linked charts within 1′. [Freud chart](https://www.khaldea.com/charts/freud.shtml) · [Lincoln chart](https://www.khaldea.com/charts/abrahamlincoln.shtml)
- **Roosevelt’s progressed New Moons.** The article gives February 17 at 9:50 p.m. and March 19 at 7:17 a.m. in 1882. Interpreting these as EST, DE441 gives February 18 at 02:49:58 and March 19 at 12:17:35 UT1. These are within one minute of the article and three seconds of the archive redraws. The 1959 text names Hyde Park. The 2002 redraws specify New Hyde Park, EST, and Campanus. The Hyde Park replay reproduces the tested sign and house placements from the article. Approximate New Hyde Park coordinates reproduce the two redraws’ Ascendants and Midheavens within 1′. [1959 article](https://www.khaldea.com/rudhyar/astroarticles/progressedlunationcharts.php) · [First redraw](https://khaldea.com/charts/fdr1stprognewmoon.shtml) · [Second redraw](https://khaldea.com/charts/fdr2ndprognewmoon.shtml)
- **Roosevelt’s symbolic dates.** Using the published approximate birth time of 8:45 p.m. as EST, Moira’s day-for-year key maps the events to February 16, 1900 and July 10, 1929 UT1. Rudhyar gives mid-January 1900 and early July 1929. The ephemeris and life epochs remain separately inspectable.
- **Prenatal charts.** The DE441 events agree within 1′ with Rudhyar’s published conjunction degrees for Sri Aurobindo (August 4, 1872, about 12°15′ Leo) and Alexander Graham Bell (February 15, 1847, about 26°13′ Aquarius). Bell’s birth followed a later Full Moon. The calculation selects the preceding New Moon and places its longitude at cusp I. [Rudhyar’s examples](https://www.khaldea.com/rudhyar/astroarticles/newmoonbeforebirth.php)
