# L431 and Valens’ First Table

L431 is the second worked example in the Greek *Additamenta vetusta* transmitted with Valens. It reports a birth in the third seasonal hour of the night of Tybi 14–15, year 147 of Diocletian, in the fourth *klima*. The replay uses the example’s adjusted time of **2⅓ seasonal hours after sunset**. The source’s deduction of two-thirds of an hour belongs to its gnomon procedure and is supplied as an input here. [Kroll, p. 365, lines 3–28](https://upload.wikimedia.org/wikipedia/commons/6/68/Vettii_Valentis_Anthologiarum_libri.pdf#page=384) · [*Greek Horoscopes*, pp. 137 and 140](https://mc.dlib.nyu.edu/files/books/isaw_aphs000001/isaw_aphs000001_lo.pdf#page=156)

## Collation

The reported Sun is at Capricorn 19°02′. At night, Ptolemy’s method starts from the degree opposite the Sun at sunset. The example uses row **Cancer 19**, whose oblique ascension is 93°07′. The Vatican *Handy Tables* and Halma’s Greek and French pages give the row a seasonal-hour arc of 17°55′. [*Almagest* II.9](https://terre-plate.org/library/Book%20Collection/Ptolemy_s%20Almagest%20%20%28Ptolemy%2C%20Claudius%20_%20Toomer%29.pdf#page=112) · [Vat. gr. 1291, f. 30v](https://digi.vatlib.it/view/MSS_Vat.gr.1291/0066) · [Halma, pt. 2, pp. 28–29](https://www.e-rara.ch/i3f/v20/29764176/full/1250,/0/default.jpg)

- Kroll prints **17°53′** at line 11 in the preliminary calculation and records the resulting night arc as **215°**. The exact products are 214°36′ from 17°53′ and 215° from 17°55′.
- Kroll prints **17°55′** at line 19 in the final calculation. The text gives **41°48′** for the elapsed arc and **134°55′** for the total. Adding the recorded 41°48′ to 93°07′ produces 134°55′ exactly.
- Kroll’s apparatus at line 20 proposes **41°42′**. Adding that to 93°07′ yields **134°49′**. The replay preserves the proposal with its source and uses the table and text readings as inputs to the two exact calculations. [Kroll, p. 365, text and apparatus](https://upload.wikimedia.org/wikipedia/commons/6/68/Vettii_Valentis_Anthologiarum_libri.pdf#page=384) · [*Greek Horoscopes*, p. 140, notes 3–8](https://mc.dlib.nyu.edu/files/books/isaw_aphs000001/isaw_aphs000001_lo.pdf#page=156)

## Worked calculation

Both computations start from the Cancer 19 anchor and advance **2⅓ seasonal hours**. Carrying the preliminary 17°53′ reading into this step shows how that number affects the reconstruction. The two brackets use adjacent rows of the same fourth-*klima* table. [Vat. gr. 1291, f. 30v](https://digi.vatlib.it/view/MSS_Vat.gr.1291/0066)

| Seasonal-hour reading | Exact elapsed arc | Exact oblique ascension | Fourth-climate bracket |
| --- | --- | --- | --- |
| 17°53′, preliminary text | 41°43′40″ | 134°50′40″ | Leo 22°–23° |
| 17°55′, final text and *Handy Tables* | 41°48′20″ | 134°55′20″ | Leo 23°–24° |

The text’s **134°55′** falls exactly on the table’s **Leo 23°** row. That reported row governs the First Table lookup. The Greek table prints coefficient **22** and an Alexandrian result of **73 years 11 months**. For the fourth *klima*, the local seasonal hour at Leo 23 is **16°45′** and twelve such hours give **201°**. The historical calculation gives `201 × 22/60 = 737/10` symbolic years. [Valens, First Table, Kroll p. 324](https://upload.wikimedia.org/wikipedia/commons/6/68/Vettii_Valentis_Anthologiarum_libri.pdf#page=343) · [L431, Greek text](https://upload.wikimedia.org/wikipedia/commons/6/68/Vettii_Valentis_Anthologiarum_libri.pdf#page=384)

```python
from moira.historical_chart_reconstruction import replay_valens_l431

case = replay_valens_l431()
print(case.reported_ascendant_row.sign, case.reported_ascendant_row.degree)  # Leo 23
print(case.coefficient, case.historical_table_years)                       # 22 737/10
```
