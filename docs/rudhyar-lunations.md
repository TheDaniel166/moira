# Rudhyar lunation methods

Moira implements Dane Rudhyar’s natal and prenatal Sun–Moon charts, forward and converse phase timelines, and directions from a progressed New Moon chart. The geocentric positions use Moira’s apparent tropical ecliptic of date. The functions are available from `moira` and `moira.facade`.

## Natal lunation type

`rudhyar_lunation_type(sun_longitude, moon_longitude)` computes the directed arc `(Moon − Sun) mod 360°`. The eight sectors begin at 0°, 45°, 90°, 135°, 180°, 225°, 270°, and 315°. In order they are New Moon, Crescent, First Quarter, Gibbous, Full Moon, Disseminating, Last Quarter, and Balsamic. The lower boundary belongs to its sector and the upper boundary starts the next one. A 360° arc wraps to New Moon. The result carries the phase, directed elongation, and interval. [Rudhyar’s eight types and examples](https://www.khaldea.com/rudhyar/astroarticles/lunationbirthday_4.php)

## Progressed lunation timeline

`rudhyar_progressed_lunation_cycle(natal_jd_ut1, start_age_years, end_age_years)` finds all eight phase events of the **progressed Moon relative to the progressed Sun**. The interval includes its start and excludes its end. Moira preserves exact age cutoffs and event ages, returning fractions when a float would lose precision. A preceding New Moon provides context when the interval begins during a cycle. It can precede birth when it anchors the initial cycle. The search reads up to the requested end and uses the prior lunation for context.

The event carries the UT1 bracket, directed angular residual, and two distinct epochs. The ephemeris epoch is the first representable JD UT1 at or after the Sun–Moon crossing. When the crossing falls between adjacent floats, the event uses the upper one and preserves both bracket ends. For an adjacent pair the chart check accounts for the spacing of the kernel’s time coordinates relative to J2000. Its number of days since birth is the symbolic age in years. The life epoch is the natal JD UT1 plus that age times the year length in Moira’s `ProgressionTimeKeyPolicy`. The default tropical year is 365.24219 days. [Rudhyar’s progression method](https://www.khaldea.com/rudhyar/astroarticles/progressedlunationcharts.php)

`rudhyar_progressed_new_moon_chart(event, latitude, longitude, house_system=...)` casts a located chart at the event’s **ephemeris** epoch, including a New Moon at age zero. Use the reader that produced the event so the chart and event positions agree. Supply the person’s location on that childhood day. Use the chosen source’s house system for a reproduction. The engine default for ordinary charts is Placidus.

## Directions from a progressed New Moon chart

`rudhyar_progressed_new_moon_directions(chart, elapsed_months)` moves each radix planet and the lunation point forward by 1° per symbolic month. It verifies the chart epoch and luminary positions against the New Moon event. The result includes the base and directed planet longitudes, the accumulated `arc_deg`, and its wrapped value. Use each directed position’s `radix_house` for its assignment in the original chart. Moira calculates that assignment from the exact directed angle before converting the longitude to a display float. A planet exactly on a cusp enters the house that begins there. Direct input in months supports fractional offsets and replay of the author’s stated arcs. [Rudhyar’s fixed monthly rate and Roosevelt directions](https://www.khaldea.com/rudhyar/astroarticles/progressedlunationcharts.php)

`rudhyar_progressed_new_moon_directions_at(chart, cycle, life_jd_ut1)` binds the projection to two consecutive New Moons in the forward timeline. The life interval begins at the opening event’s reported life JD and ends just before the next New Moon’s reported life JD. The closing event’s bracket, Sun–Moon separation, and stored residual must agree. The function maps elapsed days into twelve equal symbolic months per year using the timeline’s declared key. The result carries the requested life JD, the closing event, and the key.

## Converse progressed lunations

`rudhyar_converse_lunation_cycle(natal_jd_ut1, start_age_years, end_age_years)` finds New Moons strictly before birth. An ephemeris day before birth corresponds to one positive year of symbolic age. The result lists events in increasing life-age order, so the ephemeris JDs decrease as the life JDs increase. The window includes its starting age and excludes its ending age. Event ages and interval bounds remain exact and are returned as fractions when floats would lose precision. The reported birth conjunction, when present, belongs to the forward timeline. Supply `phases` to request other exact phase crossings, with their labels measured in forward astronomical motion. Each event identifies its direction and retains the same UT1 bracket and signed residual as the forward solver. [Rudhyar’s converse progression method and examples](https://www.khaldea.com/rudhyar/astroarticles/converseprogressions.php)

## New Moon Before Birth

`rudhyar_prenatal_new_moon_chart(natal_jd_ut1)` finds the strictly preceding conjunction using the same UT1 event rule as the progressed timeline. At the reported conjunction epoch, birth belongs to the new cycle and the prenatal chart uses the previous New Moon. The conjunction longitude sets symbolic cusp I and each succeeding cusp advances 30°. Both luminaries occupy cusp I, with their raw calculated positions preserved alongside the event search evidence. Other planets exactly on a cusp enter the house that begins there. [Rudhyar’s prenatal chart instructions](https://www.khaldea.com/rudhyar/astroarticles/newmoonbeforebirth.php)

Set `MOIRA_KERNEL_PATH` to the path of your installed DE441 kernel to run this example.

```python
from os import environ

from moira import (
    HouseSystem,
    RudhyarLunationPhase,
    julian_day,
    rudhyar_converse_lunation_cycle,
    rudhyar_lunation_type,
    rudhyar_prenatal_new_moon_chart,
    rudhyar_progressed_lunation_cycle,
    rudhyar_progressed_new_moon_chart,
    rudhyar_progressed_new_moon_directions,
    rudhyar_progressed_new_moon_directions_at,
)
from moira.spk_reader import SpkReader

natal_jd = julian_day(1882, 1, 31, 1.75)
natal_type = rudhyar_lunation_type(310.0, 340.0)
with SpkReader(environ["MOIRA_KERNEL_PATH"]) as reader:
    timeline = rudhyar_progressed_lunation_cycle(natal_jd, 0, 60, reader=reader)
    new_moon = next(event for event in timeline.events if event.phase is RudhyarLunationPhase.NEW_MOON)
    located = rudhyar_progressed_new_moon_chart(
        new_moon, 41.781, -73.933, house_system=HouseSystem.CAMPANUS, reader=reader,
    )
    published_arc = rudhyar_progressed_new_moon_directions(located, 259)
    dated_arc = rudhyar_progressed_new_moon_directions_at(
        located, timeline, julian_day(1921, 8, 10),
    )
    converse = rudhyar_converse_lunation_cycle(natal_jd, 0, 60, reader=reader)
    prenatal = rudhyar_prenatal_new_moon_chart(natal_jd, reader=reader)
```

## Historical verification

- **Natal types.** The DE441 replays classify Freud as New Moon and Lincoln as Balsamic. With the reproduction’s local mean times and the stated approximate longitudes, the Sun and Moon agree with the linked charts within 1′. [Freud chart](https://www.khaldea.com/charts/freud.shtml) · [Lincoln chart](https://www.khaldea.com/charts/abrahamlincoln.shtml)
- **Roosevelt’s progressed New Moons.** The article gives February 17 at 9:50 p.m. and March 19 at 7:17 a.m. in 1882. Interpreting these as EST, DE441 gives February 18 at 02:49:58 and March 19 at 12:17:35 UT1. These are within one minute of the article and three seconds of the archive redraws. The 1959 text names Hyde Park. The 2002 redraws specify New Hyde Park, EST, and Campanus. The Hyde Park replay reproduces the tested sign and house placements from the article. Approximate New Hyde Park coordinates reproduce the two redraws’ Ascendants and Midheavens within 1′. [1959 article](https://www.khaldea.com/rudhyar/astroarticles/progressedlunationcharts.php) · [First redraw](https://khaldea.com/charts/fdr1stprognewmoon.shtml) · [Second redraw](https://khaldea.com/charts/fdr2ndprognewmoon.shtml)
- **Roosevelt’s symbolic dates.** Using the published approximate birth time of 8:45 p.m. as EST, Moira’s day-for-year key maps the events to February 16, 1900 and July 10, 1929 UT1. Rudhyar gives mid-January 1900 and early July 1929. The ephemeris and life epochs remain separately inspectable.
- **Roosevelt’s monthly directions.** Rudhyar uses arcs of 259°, 40°, and 44°. Applied to the printed radix longitudes, these give the lunation point at 18°24′ Scorpio, 8°48′ Taurus, and 12°48′ Taurus. The DE441 radices reproduce the three directed longitudes within 1′. Enter the published offsets to replay the source arithmetic. The date-based projection uses the computed life dates above. [Roosevelt’s directions](https://www.khaldea.com/rudhyar/astroarticles/progressedlunationcharts.php)
- **Rudhyar’s own converse New Moons.** Using March 23, 1895 at 00:42 Paris LMT for the replay, DE441 gives the February 24 and January 25 conjunctions at about 5°51′19″ Pisces and 5°42′50″ Aquarius. These correspond to ages 26.326 and 56.130. He publishes 5°51′ Pisces and 5°43′ Aquarius at about 26 and 56. Other recorded birth times are a source of variation in the symbolic ages. [Rudhyar’s converse examples](https://www.khaldea.com/rudhyar/astroarticles/converseprogressions.php) · [Birth-time records](https://www.astro.com/astro-databank/Rudhyar%2C_Dane)
- **Prenatal charts.** The DE441 events agree within 1′ with Rudhyar’s published conjunction degrees for Sri Aurobindo (August 4, 1872, about 12°15′ Leo) and Alexander Graham Bell (February 15, 1847, about 26°13′ Aquarius). Bell’s birth followed a later Full Moon. The calculation selects the preceding New Moon and places its longitude at cusp I. [Rudhyar’s examples](https://www.khaldea.com/rudhyar/astroarticles/newmoonbeforebirth.php)
- **Alice Bailey’s prenatal New Moon.** The archived article gives 1860. Bailey gives 1880 in her autobiography. Using June 16, 1880, DE441 places the June 7 conjunction at 17°26′38″ Gemini, about 4′22″ earlier in longitude than the article’s 17°31′. [Rudhyar’s example](https://www.khaldea.com/rudhyar/astroarticles/newmoonbeforebirth.php) · [Bailey’s autobiography](https://www.lucistrust.org/it/online_books/the_unfinished_autobiography_obooks/chapter_i_part1)
