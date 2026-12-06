# Ebertin’s natal cosmogram

Use the [Contact Cosmogram](ebertin-contact-cosmogram.md) to compare natal charts and overlay supplied transit or directed positions on concentric 90° rings.

Use the [Structural Picture](ebertin-structural-picture.md) to see each factor’s natal aspects and the midpoint axes it contacts.

`moira.ebertin_cosmogram` builds a frozen `EbertinCosmogram` from natal tropical longitudes in degrees. The canonical factors are the ten planets from Sun through Pluto, `Asc`, `MC` and one ascending lunar node. Use the available positions and omit unavailable ones. Supply `True Node` or `Mean Node` when the convention is known, or `North Node` for a printed position whose convention is unspecified. If the input includes more than one node, select its key with `node=`. The result records that key.

The inner ring is the full zodiac with 0° Cancer at the top. The outer ring is longitude modulo 90°, with its zero at the top. Both scales increase counterclockwise. The chart form omits intermediate house cusps and inner aspect lines. The result retains every selected position independently of the contact lists. [Ebertin’s *Die Arbeitsmethode*](https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12) · [Ebertin in *Kosmopathie*, pp. 112–115](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=138)

The principal contacts are 0°, 45°, 90°, 135° and 180°. Contacts retain the actual angle and orb from the full zodiac. A half-sum is computed on the full zodiac before projection, with both antipodal endpoints retained. For exactly opposite operands both endpoints are equally valid. A third factor on either endpoint is a direct contact. A third factor in one of the other principal aspects to the axis is an indirect contact. [Ebertin’s *Combination of Stellar Influences*, supplement, pp. 229–231](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)

An optional `declinations` mapping accepts signed equatorial degrees for the same factors. The result preserves the signs and reports parallels and contraparallels. The companion midpoint contacts use the disc’s shared north/south scale, where each factor is placed at its absolute declination and half-sums are taken on that scale. Supply declinations in one common frame. [Ebertin’s declination form in *Die Arbeitsmethode*](https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12) · [Ebertin’s *Astrological Healing*, Fig. 134](https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51)

The result’s `declination_equator_policy` records Moira’s convention for exact zero. Two equatorial factors form a parallel. A pair with exactly one equatorial factor is unclassified even when it falls within the declination orb.

## Orb policy

| Field | Default | Basis |
| --- | --- | --- |
| `aspect_orb_deg` | 1° | Ebertin’s later working method. Earlier publications use wider limits. |
| `midpoint_orb_deg` | 1°30′ | Ebertin’s precise midpoint work in the *Combination* supplement, p. 231. |
| `declination_orb_deg` | 1° | Moira’s general parallel default, also used for the declination disc’s midpoint contacts. |

The three limits are included in the result. Boundaries are inclusive and evaluated on the supplied numerical values before output rounding. Use `Fraction` to preserve an exact transcription in degrees and minutes. [Ebertin’s later orb discussion](https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12) · [Ebertin’s precise midpoint limit](https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library)

The aspect and midpoint orbs must each be less than 22°30′. At that limit two adjacent longitude aspect ranges would share a boundary.

```python
from fractions import Fraction

from moira import EbertinOrbPolicy, ebertin_cosmogram

cosmogram = ebertin_cosmogram(
    {
        "Sun": Fraction(65, 2),
        "Moon": 258 + Fraction(47, 60),
        "Venus": 78 + Fraction(6, 60),
    },
    orb_policy=EbertinOrbPolicy(aspect_orb_deg=1, midpoint_orb_deg=Fraction(3, 2)),
)
```

## Fehling worked example

The regression fixture transcribes all 13 positions in Ebertin’s April 22, 1924 plate. It verifies the folded Venus–Moon–Jupiter–Uranus grouping, the Sun’s position across the dial and the 14′ Mars–Saturn square. Venus opposite Moon is 41′ from exact. Venus square Uranus is 1°50′ from exact and appears in the aspect list with an explicitly widened policy. The test uses 2°30′ to admit all the contacts discussed around the grouping. The plate gives no specific orb, birth time, location, node convention or signed declinations, so the fixture uses the printed longitudes. [Fehling’s plate and description, Fig. 3](https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=141)
