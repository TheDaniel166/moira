# L419 and Valens’ First Table

L419 is a worked horoscope in the late antique Greek *Additamenta* transmitted with Valens. The replay starts from the text’s adjusted half seasonal hour after sunrise. Its solar lookup uses Cancer 7 in the fourth *klima*. Its First Table lookup uses the text’s reported Ascendant near Cancer 14. These are separate table entries. [Kroll, pp. 365–366](https://upload.wikimedia.org/wikipedia/commons/6/68/Vettii_Valentis_Anthologiarum_libri.pdf#page=384)

## Collation

- **Valens, *Anthologies* VIII.1 and VIII.5.** The fixture transcribes all 360 coefficient cells of Kroll’s printed First Table, pp. 321–324. The recurrence from VIII.1 matches 358 cells. Kroll prints 9 at Libra 11, where VIII.1 and the Pingree extract give 4. He prints 3 at Aries 15, where his own apparatus proposes 6. The computed values follow the stated construction. The fixture retains the two printed readings. Kroll’s Cancer 14 cell has coefficient 10 with an Alexandrian result of 34 years, 10 months and 15 days. L419 quotes that entry with whole months and then recalculates for the fourth *klima*. [Kroll, First Table](https://upload.wikimedia.org/wikipedia/commons/6/68/Vettii_Valentis_Anthologiarum_libri.pdf#page=340) · [Pingree extract in King, fig. 1a](https://www.academia.edu/34693243/224_KING_2004_A_Hellenistic_astrological_table_worthy_of_being_penned_in_gold_Pingree_Festschrift_pdf) · [L419 translation and commentary](https://mc.dlib.nyu.edu/files/books/isaw_aphs000001/isaw_aphs000001_lo.pdf#page=152)
- **Ptolemy, *Handy Tables*, fourth climate, parallel of Rhodes.** The selected rows were read directly from the Vatican manuscript and from Halma’s edition. The witness fixture retains Halma’s French Cancer 8 seasonal hour of 14°05′. Halma’s facing Greek page and the Vatican manuscript give 18°05′. The label in L419 is the climate of Spain, mapped to the fourth climate in *Greek Horoscopes*. [Vat. gr. 1291, f. 30v](https://digi.vatlib.it/view/MSS_Vat.gr.1291/0066) · [Halma, 1823, pt. 2, p. 28](https://www.e-rara.ch/i3f/v20/29764175/full/1250,/0/default.jpg) · [Halma, p. 29](https://www.e-rara.ch/i3f/v20/29764176/full/1250,/0/default.jpg)

| Cancer row | Cumulative oblique ascension | Equatorial arc per seasonal hour |
| --- | --- | --- |
| 7 | 79°07′ | 18°05′ |
| 11 | 83°41′ | 18°04′ |
| 12 | 84°51′ | 18°02′ |
| 14 | 87°12′ | 18°00′ |
| 15 | 88°23′ | 17°59′ |

Both table witnesses put 88°23′ on row 15. *Greek Horoscopes*, pp. 136–137, attributes that value to row 14. This matters for an inverse lookup even though the historical Cancer 14 First Table step is independently attested. [Vatican manuscript](https://digi.vatlib.it/view/MSS_Vat.gr.1291/0066) · [Halma, p. 29](https://www.e-rara.ch/i3f/v20/29764176/full/1250,/0/default.jpg) · [*Greek Horoscopes*, p. 137](https://mc.dlib.nyu.edu/files/books/isaw_aphs000001/isaw_aphs000001_lo.pdf#page=153)

## Worked calculation

The method in *Almagest* II.9 adds the equatorial arc elapsed since sunrise to the local oblique ascension of the Sun. Half a seasonal hour of 18°05′ gives an exact arc of 9°02′30″. The ancient text uses 9° in its displayed arithmetic. [*Almagest* II.9, Toomer p. 104](https://terre-plate.org/library/Book%20Collection/Ptolemy_s%20Almagest%20%20%28Ptolemy%2C%20Claudius%20_%20Toomer%29.pdf#page=112)

| Reading | Solar anchor | Exact sum | Fourth-climate rows around the sum |
| --- | --- | --- | --- |
| Printed L419 | 75°07′ | 84°09′30″ | Cancer 11–12 |
| Fourth-climate Cancer 7 lookup | 79°07′ | 88°09′30″ | Cancer 14–15 |

The text reports 88° and an approximate Cancer 14 Ascendant. Moira retains the bracket and the reported table row. At Cancer 14, the local diurnal arc is `12 × 18° = 216°`. The ancient First Table calculation is `216 × 10/60 = 36` symbolic years. The supplied half hour is part of the source record. Its derivation from the gnomons and the conversion of the original calendar date fall outside the replay.

```python
from moira.historical_chart_reconstruction import replay_valens_l419

case = replay_valens_l419()
angles = case.handy_tables_replay
print(angles.lower_row.degree, angles.upper_row.degree)  # 14 15
print(case.coefficient, case.historical_table_years)     # 10 36
```

The companion [L431 night-time replay](L431_VALENS_FIRST_TABLE.md) applies the First Table to the fourth-climate sunset calculation.
