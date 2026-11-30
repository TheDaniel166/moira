# Vimshottari timing fixture provenance

`vimshottari_reference.manual.json` and `vimshottari_reference.json` contain the same three cases. The birth instants, mahādasha dates, and sampled antardashas in the later mahādashas come from the historical Moira fixture introduced in `0ea230be`. The antardashas in the birth mahādashas were recalculated from the retained first mahādasha ends. The fixtures use lunar-arc birth balances, Lahiri, and a 365.25-day dasha year.

## Derivation of the birth antardashas

BPHS 46.12–16 assigns the lord order, full major-period lengths, and birth balance. BPHS 51.1–2 gives the subperiod’s duration as the full parent years times the sub-lord’s years, divided by 120. The subperiod order starts with the parent lord and follows the major-period cycle. Rao’s Example 50 and §16.3 explain how the complete first mahādasha is partitioned and how its earlier subperiods can finish before birth. [BPHS Vol. II, pp. 507–508](https://elibraryofyoga.com/server/api/core/bitstreams/c4881ae4-af7a-4952-8194-71e42f2c7a5e/content#page=17) · [BPHS Vol. II, pp. 618–621](https://elibraryofyoga.com/server/api/core/bitstreams/c4881ae4-af7a-4952-8194-71e42f2c7a5e/content#page=128) · [Rao, pp. 211–212](https://www.vedicastrologer.org/articles/vedic_astro_textbook.pdf#page=223)

For each case, subtract the parent lord’s full duration from the fixture’s first mahādasha end. Starting there, accumulate the proportional antardasha durations. Intersect the resulting intervals with the post-birth portion of the parent. The fixtures include every visible birth-parent antardasha. The dates are calculated on the existing fixture clock. The pre-1972 values retain the fixture’s historical UT1 proxy convention.

| Case | Full parent start | Retained parent end | Antardasha at birth | First visible antardasha end |
|---|---|---|---|---|
| J2000 noon | 1982-09-19 01:51:26 | 2000-09-18 13:51:26 | Rahu–Mars | 2000-09-18 13:51:26 |
| India independence | 1946-09-10 07:30:44 | 1965-09-10 01:30:44 | Saturn–Saturn | 1949-09-13 02:33:44 |
| August 1985 | 1976-04-18 22:26:49 | 1993-04-19 04:26:49 | Mercury–Mars | 1985-10-15 18:23:49 |

## Independent checks

JPL Horizons quantity 31 supplied apparent geocentric DE441 lunar longitudes of 223.3237860°, 117.1053658°, and 137.6341079° for the three cases in table order. A separate calculation combined those longitudes with Moira’s stated J2000 Lahiri anchor and ERFA precession and nutation. It reproduced all three visible subperiod sequences, with dates inside the existing one-day integration tolerance. The fixture values use the retained parent ends in the table. [Horizons quantity 31 documentation](https://ssd.jpl.nasa.gov/horizons/manual.html) · [Horizons three-epoch query](https://ssd.jpl.nasa.gov/api/horizons.api?format=json&COMMAND=301&EPHEM_TYPE=OBSERVER&CENTER=500%40399&TLIST_TYPE=CAL&TIME_TYPE=UT&QUANTITIES=31&CSV_FORMAT=YES&EXTRA_PREC=YES&TLIST=%272000-01-01+12%3A00%27+%271947-08-14+18%3A30%27+%271985-08-16+00%3A00%27)

Rao’s Chart 80 corroborates the India event at 00:00 IST on 15 August 1947 and gives the Moon at Cancer 3°59′. Applying the fixture’s year basis to that rounded longitude independently places the end of Saturn–Saturn on 13 September 1949. The timing table above retains the original fixture’s first Saturn mahādasha end for its anchor. [Rao, Chart 80, p. 463](https://www.vedicastrologer.org/articles/vedic_astro_textbook.pdf#page=475)
