# Vedic changes in Moira 7.0.0

These notes supplement the [Moira 7.0.0 release notes](RELEASE_NOTES_7.0.0.md)
for 1 December 2026.

## Shadbala and Bhava Bala

- Śrīpati strength calculations now use the bhāva madhyas (house centers).
  The angular centers anchor planetary Dig Bala. Each house center
  determines its lord, directional class, and aspect target for Bhava Bala.
  [Shadbala standard](../02_standards/SHADBALA_BACKEND_STANDARD.md)
- Select sunrise-derived chart Hora with `ShadbalaPolicy(hora_mode="sunrise")`.
  The rule counts fixed hours from the preceding sunrise in UT1. Supply an
  IANA zone with `hora_timezone` to date the opening sunrise on the local
  civil calendar. The default date basis for derivation is local mean time.
  [Chart Hora](../02_standards/SHADBALA_BACKEND_STANDARD.md#chart-hora)
- The named `raman_graha_bhava_balas_1996` profile includes Raman's
  Saptavargaja, Ahargaṇa, Kranti, degree-based Drik Bala, and weighted
  Bhava Drishti. Sun and Moon carry a separate Chesta operand for
  Iṣṭa and Kaṣṭa Phala. Send the profile to the dated chart routes, or use
  `POST /v1/shadbala/raman/from-inputs` to replay supplied operands
  without a kernel and return the seven planetary and twelve house strengths.
  [Shadbala routes](../02_services/REST_API_REFERENCE.md#shadbala-routes)

The Standard Horoscope replay evaluates all six strengths for all seven
planets and all twelve house totals from Raman's printed inputs. The dated
DE441 projection agrees on all twelve house lords. Mercury shows the
largest difference, about 0.02935 rupa using unrounded totals. Subtracting
the displayed totals of 8.9489 and 8.9196 gives 0.0293 rupa. The projected
Chesta operands account for most of the difference. [Raman full-strength profile](../02_standards/SHADBALA_BACKEND_STANDARD.md#raman-full-strength-profile)

## Vimshottari

- An opt-in method follows BPHS 46.16 by timing the Moon's passage through
  the birth nakshatra. The Python facade exposes
  `Moira.vimshottari_dasha_by_nakshatra_time`. The REST route is
  `POST /v1/dasha/vimshottari/sequence/by-nakshatra-time`. The result
  includes lunar ingress and egress in JD UT1 and the period tree.
  [Rule and printed Mṛgaśiras example](../02_standards/DASHA_BACKEND_STANDARD.md#11-vimshottari-dasha)

## Python facade

- `Moira.vimshopaka_bala` scores one group and `Moira.vimshopaka_all`
  scores all four groups from supplied sidereal longitudes.
  `Moira.kuta_profiles` and `Moira.kp_profiles` expose the supported
  matching and Krishnamurti profile catalogues.
  [Python API reference](../02_standards/API_REFERENCE.md)

[Vedic compatibility notes](VEDIC_COMPATIBILITY_NOTES_NEXT.md)
