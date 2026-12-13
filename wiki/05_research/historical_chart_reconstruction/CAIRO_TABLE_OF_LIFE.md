# The Cairo Table of Life example

The Arabic worked example is in the lower margin of Cairo, Dār al-Kutub, mīqāt 1108, f. 20v (King’s MS G). The page contains the Arabic table alongside a marginal calculation dated Wednesday, 29 Shawwāl 1006 AH. The source for the recorded angles is the Arabic facsimile in fig. 3e. King translates the note in Appendix C and checks the geometry in §6. [Arabic folio in King, p. 688, fig. 3e](https://www.academia.edu/34693243/224_KING_2004_A_Hellenistic_astrological_table_worthy_of_being_penned_in_gold_Pingree_Festschrift_pdf)

## Recorded quantities

| Quantity | Arabic witness |
| --- | --- |
| Oblique ascension at sunrise | 57°50′ |
| Time since sunrise, measured in equatorial degrees | 63°13′ |
| Oblique ascension at birth | 121°03′ |
| Ascendant | Leo 9°20′ (absolute longitude 129°20′) |
| Table lookup for the Ascendant | Leo row 9, coefficient 30 |
| Diurnal arc at the rising degree | 201°44′ |

The note denotes the birth oblique ascension with the abjad groups `قكا ج` (121 and 3) and the degrees and minutes of Leo with `ط ك` (9 and 20). The recorded elapsed arc already uses equatorial degrees. Adding `57°50′ + 63°13′` reproduces the recorded `121°03′` exactly. King identifies the stated solar position as Gemini 13°13′ in his discussion of the manuscript date. [Facsimile and discussion, pp. 688 and 698–699](https://www.academia.edu/34693243/224_KING_2004_A_Hellenistic_astrological_table_worthy_of_being_penned_in_gold_Pingree_Festschrift_pdf)

## Spherical calculation

At the same oblique ascension, subtracting 90° gives an equatorial meridian of 31°03′, or 31.05° of right ascension. Moira’s ARMC angle solver uses latitude **30° N** and obliquity **23°35′**, the historical Cairo parameters King attributes to Ibn Yūnus on p. 699. The reconstruction uses the supplied equatorial arc and these stated spherical parameters. [King, §4 eq. 3 and §6](https://www.academia.edu/34693243/224_KING_2004_A_Hellenistic_astrological_table_worthy_of_being_penned_in_gold_Pingree_Festschrift_pdf)

| Reading | Ascendant |
| --- | --- |
| Arabic manuscript | Leo 9°20′ |
| Moira, at 121°03′ of oblique ascension | Leo 9°23′57″, or Leo 9°24′ to the nearest arcminute |

Moira’s longitude is about 3′57″ east of the recorded longitude. Converting the computed intersection forward to oblique ascension recovers 121°03′. King also obtains Leo 9°24′ at that precision.

## Historical table calculation

The Arabic note uses row 9 for its recorded Leo 9°20′. The recorded diurnal arc of 201°44′ multiplied by 30/60 yields **100 + 52/60 symbolic years**. The product group in the facsimile appears to read `ا م نب` (sexagesimal digits 1, 40 and 52), consistent with King’s arithmetic on p. 699. The English translation in Appendix C prints the digits 1, 47 and 52. The replay returns the exact arithmetic on the recorded coefficient and arc. [Arabic folio, p. 688, comparison on p. 699 and translation on p. 706](https://www.academia.edu/34693243/224_KING_2004_A_Hellenistic_astrological_table_worthy_of_being_penned_in_gold_Pingree_Festschrift_pdf)

```python
from moira.historical_chart_reconstruction import replay_cairo_table_of_life

case = replay_cairo_table_of_life()
print(case.reported_ascendant_longitude_arcminutes)    # 7760, or 129°20′
print(round(case.recomputed_ascendant_longitude_deg * 60))  # 7764, or 129°24′
print(case.coefficient, case.historical_table_years)  # 30 1513/15
```

The other worked cases are the Greek [L419 daylight example](L419_VALENS_FIRST_TABLE.md) and [L431 night-time example](L431_VALENS_FIRST_TABLE.md).
