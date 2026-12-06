# Ebertin’s Contact Cosmogram

`moira.ebertin_contact_cosmogram` compares labeled charts on concentric 90° rings. Supply the tropical longitudes in degrees, in plotting order from the inner ring out. The result is a frozen `EbertinContactCosmogram` with the original longitude and the folded position of every factor. The chart takes two or more natal rings and up to eight rings in total, including an optional ring of supplied transit or directed positions. The ring arrangement and timing overlay follow Ebertin’s *Applied Cosmobiology* (1972), pp. 67–71 and 83–85. [Edition record](https://books.google.com/books/about/Applied_Cosmobiology.html?id=StXHygAACAAJ) · [Moira’s source notes for these pages](https://moira-astro.com/lexicon/contact-cosmogram)

- `direct_contacts` compares individual factors in different natal rings. It records the conjunction, square or opposition in the full zodiac.
- `midpoint_contacts` compares a factor from one natal ring with a half-sum formed within another natal ring. Both chart directions are evaluated. The short-arc midpoint is calculated before folding. If the operands are exactly opposite, the lower endpoint is displayed and `angle_options_deg` retains both interpretations where they differ.
- `same_pair_contacts` compares corresponding half-sums, such as Venus/Mars in one chart with Venus/Mars in the other. The selected ascending Node can match under different conventions. Each contact retains the Node name used by its own ring.
- `overlay_contacts` compares the selected overlay’s factors with each natal ring’s factors and midpoint axes. Use `overlay_ring=` to mark that ring and `overlay_kind="direction"` for directed positions. An overlay defaults to `"transit"`. Supply positions computed for the time of interest. The result records `overlay_kind` and `overlay_orb_deg`.

Contacts within each list are ordered by increasing orb. The default contact orb is **1° inclusive** and can be changed with `orb_deg=`. For overlays, the engine takes the smaller of the selected orb and Ebertin’s inclusive ceiling of **1° for transits** or **0°30′ for directions**. Seams, half-sums and boundaries are evaluated on the supplied coordinates before rounding the output. Pass a `Fraction` when transcribing exact degrees and minutes. [Ebertin, *The Combination of Stellar Influences*, pp. 26–27](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)

Use the same factors as in the [natal cosmogram](ebertin-cosmogram.md), with one ascending lunar node per ring. If a ring supplies several node conventions, use `nodes={"Chart label": "True Node"}` or the corresponding node name. Omit unavailable positions, including Ascendant and Midheaven when the time is unknown.

```python
from moira import ebertin_contact_cosmogram

comparison = ebertin_contact_cosmogram(
    {
        "First chart": {"Sun": 351, "Venus": 89, "Mars": 91},
        "Second chart": {"Sun": 180, "Venus": 269, "Mars": 271},
        "Transit positions": {"Jupiter": 90},
    },
    overlay_ring="Transit positions",
)

for hit in comparison.midpoint_contacts:
    print(hit.first_ring, hit.first_factors, hit.angle_deg, hit.second_ring, hit.second_factors)
```

## Fabiola and Baudouin replay

Ebertin names several groups in the Fabiola–Baudouin Contact Cosmogram. The replay uses DE441, Fabiola’s printed 13:13 local time on 11 June 1928 in Madrid (12:13 UT1 using the civil summer-time offset), and the Astro-Databank time of 16:25 local on 7 September 1930 in Laeken (15:25 UT1 using the same offset). Figure 127’s prose identifies groups without giving their numerical orbs. The separations below come from the reconstruction. [Ebertin, *Astrological Healing*, pp. 315–317, Figs. 126–127](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51) · [Baudouin birth data](https://www.astro.com/astro-databank/Baudouin%2C_King_of_Belgium) · [Madrid 1928 offset](https://www.timeanddate.com/time/change/spain?year=1928) · [Brussels 1930 offset](https://www.timeanddate.com/time/zone/belgium/brussels?year=1930)

| Fabiola | Baudouin | Full-zodiac contact | DE441 orb |
| --- | --- | --- | --- |
| Uranus | Mercury | Opposition | 0.26787° |
| Uranus | Mars | Square | 0.70295° |
| Venus | Sun | Square | 0.51217° |
| Jupiter | Venus | Opposition | 0.99539° |

The prose also groups Fabiola’s Pluto with Baudouin’s Jupiter and Uranus. Those cross-ring distances are 1.00996° and 1.46573° in the replay. An explicitly widened 1.5° comparison includes both.

### Figure 127’s Neptune group

For labels 3 and 4, the text groups Pluto, Neptune and Mars. The ring labels could not be reliably recovered from the available extract, so the replay checks both cross-ring assignments for each Neptune pairing. The nearest separation is **36.22841°** on the 90° dial. The same DE441 inputs therefore leave the Neptune group unresolved, even at the widened 1.5° orb. [Ebertin, *Astrological Healing*, pp. 315–317 and Fig. 127](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)

| Fabiola | Baudouin | Folded separation |
| --- | --- | --- |
| Mars | Neptune | 44.58043° |
| Neptune | Mars | 39.57908° |
| Pluto | Neptune | 42.24412° |
| Neptune | Pluto | 36.22841° |

## Soraya and Mohammad Reza Shah replay

Ebertin describes a Pluto–Sun/Venus picture in his discussion of Figure 125. With Soraya’s printed birth time of 13:13 in Esfahan and the disputed 23:40 time for the Shah attributed to Ebertin in Astro-Databank, both treated here as local mean time, DE441 places the Shah’s Pluto 1.73125° from Soraya’s Sun/Venus midpoint on the 90° dial. It appears with a 2° orb. The printed figure’s exact coordinates and orb could not be established from the text extract. [Ebertin, *Astrological Healing*, Figs. 122 and 125, pp. 310 and 313–314](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51) · [Birth-time source notes for the Shah](https://www.astro.com/astro-databank/Pahlavi%2C_Mohammed_Reza) · [Esfahan longitude](https://www.astro.com/astro-databank/Pahlavi%2C_Empress_Soraya)
