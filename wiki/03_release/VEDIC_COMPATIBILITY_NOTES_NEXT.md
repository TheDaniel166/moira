# Vedic compatibility in Moira 7.0.0

Use this guide alongside the [Moira 7.0.0 compatibility notes](COMPATIBILITY_NOTES_7.0.0.md)
when upgrading from an earlier version.

## Recalculate stored Śrīpati strengths

Recompute stored Śrīpati Shadbala and Bhava Bala results and any rankings or
interpretations derived from them. Planetary Dig Bala measures from the
angular bhāva madhyas. Bhava Bala takes the lord and directional class from
the center's sign and evaluates aspects at the center's longitude. Śrīpati
planet-to-house placement still uses the sandhis (house boundaries).
[Shadbala standard](../02_standards/SHADBALA_BACKEND_STANDARD.md)

## Select the Hora and Raman policies explicitly

The default Moira Shadbala profile uses an explicitly supplied Hora lord
when available. To derive it when omitted, use `hora_mode="sunrise"`. The
named `raman_graha_bhava_balas_1996` profile derives Hora when omitted.
Set `hora_timezone` to an IANA zone to use the civil date of the opening
sunrise. The REST policy receipt includes the applied profile, Hora status,
and derived Hora evidence when available.
[Shadbala routes](../02_services/REST_API_REFERENCE.md#shadbala-routes)

When comparing Raman results, keep the input basis with the totals. The
supplied route evaluates historical operands with
`raman_input_basis="supplied"`. Dated chart requests use
`raman_input_basis="reader_osculating_projection"` and project the
operands from the serving ephemeris reader. The Sun's and Moon's
`phala_chesta_bala` values are separate from the Chesta included in their
six-strength totals. [Raman full-strength profile](../02_standards/SHADBALA_BACKEND_STANDARD.md#raman-full-strength-profile)

## Select elapsed-time Vimshottari explicitly

Existing Vimshottari sequence, current-period, and birth-balance operations
use the Moon's angular progress. To use the elapsed-time calculation, call
`vimshottari_by_nakshatra_time` with a birth JD UT1 or
`Moira.vimshottari_dasha_by_nakshatra_time` with an aware birth datetime.
For REST, use `POST /v1/dasha/vimshottari/sequence/by-nakshatra-time` and
read its `sequence` member as the period tree. Keep the reported
`birth_balance_method`, ingress and egress, and year basis with stored
results. The REST period's `start_utc` is null outside the supported
civil datetime range. [Vimshottari REST contract](../02_services/REST_API_REFERENCE.md#vimshottari-period-starts)

[Vedic release notes](VEDIC_RELEASE_NOTES_NEXT.md)
