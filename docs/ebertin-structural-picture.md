# Ebertin’s Structural Picture

`moira.ebertin_structural_picture` turns tropical natal longitudes into a frozen `EbertinStructuralPicture`. Each supplied factor gets one structural element with its full-zodiac position, its position on the 90° dial, its aspects to other factors, and the midpoint axes it contacts. Together these elements form the *Strukturbild*. Ebertin’s example E/4 places Mars at the head of its own group and writes the two half-sums around it. [Ebertin, *The Combination of Stellar Influences*, Appendix I, pp. 229–231, E/2–E/7](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)

- **Aspects** appear in both factors’ elements. The structural rows include sextiles and trines alongside the five hard aspects, following Ebertin’s Goethe example. The embedded `cosmogram` retains its usual hard-aspect results. [Ebertin, *The Combination of Stellar Influences*, pp. 13–15](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)
- **Midpoint contacts** follow the natal cosmogram’s 45° steps. Conjunctions and oppositions to the recorded midpoint are direct contacts with the axis. Semisquares, squares, and sesquiquadrates are indirect. The result retains the actual angle and both ends of the midpoint axis. [Ebertin, *The Combination of Stellar Influences*, Fig. 5 and Appendix I](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)
- **Orbs** use the supplied `EbertinOrbPolicy`. The defaults are 1° for aspects and 1°30′ for half-sums. These inclusive cutoffs are evaluated before rounding, and rows list the tightest contacts first. If two aspects are equally near under a wider orb policy, the hard aspect takes precedence over a sextile or trine. [Ebertin’s later working method](https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12) · [Precise half-sum limits in Appendix I](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)
- **Interpretation notes** can be supplied by the caller. An aspect key names a pair. A midpoint key names the focus followed by the two factors of the half-sum. Reversing the pair leaves its key unchanged. `Node` works for any selected ascending lunar node, and the calculated element retains the actual node name. The result exposes `reference_key` for subsequent lookup as well. [Ebertin’s explanation of notes beside the structural elements](https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12)

Moira reads each selected longitude once. The embedded natal cosmogram, aspect rows and midpoint ordering use that same set of exact values.

```python
from fractions import Fraction

from moira import ebertin_structural_picture

picture = ebertin_structural_picture(
    {
        "Moon": 95 + Fraction(51, 60),
        "Uranus": 153 + Fraction(46, 60),
        "North Node": 211 + Fraction(51, 60),
    },
    notes={("Uranus", "Moon", "Node"): "Figure 2 example"},
)
uranus = next(element for element in picture.elements if element.focus.name == "Uranus")
branch, = uranus.midpoint_contacts
print(branch.reference_key, branch.contact.orb_deg, branch.contact.is_direct)
```

## Worked examples

**Fausto Coppi, E/3 and E/4.** Ebertin names Mars directly on Sun/Pluto and indirectly on Moon/MC. The DE441 replay uses the ten planets and Midheaven for 15 September 1919 at longitude 8°38′ E. The published certificate time of 21:30 local corresponds to 19:30 UT1. The 21:26 scenario comes from a secondary transcription and is included to show how the Midheaven affects the row. Both recover the named contacts. The available source text gives the geometry but does not establish the exact numbers printed on the diagrams. [Ebertin, Appendix I](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library) · [21:30 birth data](https://www.astrotheme.com/astrology/Fausto_Coppi) · [21:26 report](https://www.astro.com/forarch/pdf/1303153848.pdf#page=16) · [Italian civil time in 1919](https://www.timeanddate.com/time/zone/italy/rome?year=1918)

| Mars contact | Full-zodiac angle | Orb at 21:26 | Orb at 21:30 |
| --- | --- | --- | --- |
| Sun/Pluto | 0° | 0.16648° | 0.16686° |
| Moon/MC | 135° | 0.10498° | 0.38566° |
| Saturn/MC | 90° | Outside the 1°30′ orb | 1.28865° |

**Goethe.** Treating Goethe’s reported noon on 28 August 1749 as Frankfurt mean solar time, DE441 reproduces the Venus–Jupiter opposition, Venus–Neptune sextile, and Jupiter–Neptune trine used together in Ebertin’s reading. The calculated orbs are 0.44319°, 0.19243°, and 0.63562°, respectively. [Ebertin, pp. 14–15](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library) · [Goethe’s reported birth time](https://guide.freies-deutsches-hochstift.de/en/mediaguide/goethe-house/2-obergeschoss/sogenanntes-geburtszimmer/)
