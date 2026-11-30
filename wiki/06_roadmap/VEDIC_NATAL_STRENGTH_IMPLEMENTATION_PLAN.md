# Vedic natal strength implementation plan

**Baseline** `0ac5ca70` on engine `main`, with the planetary Śrīpati Dig Bala correction.

**Delivery scope** The implemented Raman profile includes a supplied-input
calculation and a labeled reader-backed projection. The
[Shadbala standard](../02_standards/SHADBALA_BACKEND_STANDARD.md) records
their source evidence and dated reconstruction choices.

The plan covers the engine, Python facade, and REST. The three phases each have a source gate and an acceptance case. Start with the shared house geometry, then resolve Hora for dated charts, then use both in a named Raman profile. [Current Shadbala standard](../02_standards/SHADBALA_BACKEND_STANDARD.md)

## Phase 1. Correct Śrīpati Bhava Bala

**Source gate.** Use Raman, *Graha and Bhava Balas* (1996 printing), Chapter IX §§124–128 and Example 58 to establish how the madhya's sign determines the lord. Collate all twelve printed lords and the center inputs they depend on. Record differences between the introductory angles, later chapter inputs, and the dated chart. Example 58 also inherits earlier planetary totals, so use a fixed, independently checked planet-strength vector to isolate this correction. [Chapter IX and Example 58](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=97)

**Implementation.** Share strength reference-point selection between planetary `dig_bala` and `_bhava_madhya_sidereal` in `moira/shadbala.py`. Use all twelve `HouseCusps.house_centers` when present, otherwise use supplied cusps and then the existing equal-house fallback. Convert the tropical values to the chart's sidereal frame once. Use the same madhya to select the house lord and compute Bhava Dig Bala and Bhava Drishti. The house placement API uses sandhis for Śrīpati boundaries. This phase uses the existing Bhava aspect formula.

**Acceptance.**

- On the printed inputs, independently check all twelve madhyas and lords. For a fixed planetary result, check each lord's inherited piṇḍa, the three house components, the total, and the rank. Keep the printed lord assignment separate from any inherited arithmetic errata.
- Reproduce the dated 16 October 1918 DE441 chart with true Raman ayanāṃśa. The current sandhi-versus-center control changes ten lord assignments. Check all twelve center-based results, including the two whose lords agree, through direct Python, the chart facade, and `/v1/shadbala/chart/bhava` and `/v1/shadbala/chart/full`.
- Cover the 0°/360° wrap and the two legacy reference paths. Retain the published seven-planet Dig Bala regression and Śrīpati placement tests. Start with `test_shadbala.py`, `test_shadbala_source_repairs.py`, `test_sripati_houses.py`, and the Shadbala service and route suites.

## Phase 2. Resolve and disclose chart Hora

**Source gate.** Verify the opening weekday lord, the order of the seven lords, and the elapsed-hour basis against Raman's Horabala rules and Example 31. The worked value is the ninth Hora on Wednesday, which awards the Moon 60 Sha. Pin the ownership of exact hour joins and the next sunrise, and document any clock convention the example leaves open. [Hora rules](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=55) · [Example 31](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=58)

**Implementation.** Add a named sunrise-derived mode to the existing chart Shadbala policy in Python and REST. Preserve the existing explicit-lord and omitted workflows and make omission visible in the applied result. An explicit lord takes precedence. A conflicting supplied context raises the existing context error. Have the facade and REST service call one resolver for the effective lord and companion immutable `ShadbalaContext`. Reuse the context's preceding sunrise and next sunrise on the same UT1 clock as the chart.

The opening Hora follows the **local weekday of the owning sunrise**. Resolve it from a declared local date basis, using a supplied zone for civil dating and a documented local mean time basis for the historical replay. Keep this seed separate from the current civil-UTC Vara award. Review the equal-hour helper before reuse because its weekday currently comes from the unshifted Julian date. Report whether Hora was omitted, supplied, or derived, and expose the effective lord and the sunrise and weekday basis used for derivation. If a requested derivation lacks adequate solar or local-date evidence, return the established context error.

**Acceptance.**

- Replay the printed Wednesday and ninth-Hora case. In the dated DE441 chart, check the Moon's change from **5.482136** to **6.482136** rupas and the resulting change at the **6.0** threshold. Verify the same applied evidence and result in Python and REST.
- Test sunrise, both sides of an hourly join, the after-midnight period owned by the preceding sunrise, and an observer whose sunrise has different UTC and local dates. Cover missing solar anchors, explicit override, conflicting context, and legacy omission. Compare the full response with the individual chart, profile, condition, network, and Bhava responses.
- Use a separate planetary-war fixture because Hora enters the pre-war strength aggregate. Verify conserved credits and debits, result validation, and the legacy Muhurta Lagna path that consumes Shadbala.

## Phase 3. Add an opt-in Raman natal Shadbala profile

**Source gate.** Give the full calculation its own identity, distinct from the existing `saptavargaja_profile=raman_1996` scale. Collate the six strength components from the 1996 printing before coding. Freeze the printed sidereal positions, angular centers, time and calendar operands, declinations, and the raw Chesta longitudes. Record printed values and independently recomputed values wherever they differ. Examples 14–15, 35, 49–52 and 53–57 cover the principal component and total checks. Example 56 gives 537.02 Sha for Mercury, which converts to about 8.95 rupas. [Dig Bala](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=37) · [Kala Bala](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=67) · [Chesta Bala](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=83) · [Drik Bala and the total](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=87)

**Implementation.**

- Add the directed, degree-based Drik curve with its special arcs and source rules for planetary nature. Share the angular calculation with the profile's Bhava Drishti. Keep the two aggregations distinct and verify Chapter IX's house weights and signs against Example 59. [Chapter VIII](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=87) · [Chapter IX](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=102)
- Resolve Raman's Ahargaṇa year and month lords, Ayana declination convention, and five-planet Chesta inputs as explicit parts of the profile. Carry Chesta's contribution to the six-strength total separately from the luminary Chesta operand used in Iṣṭa and Kaṣṭa Phala. Check natural strength constants, sufficiency thresholds, and planetary-war conventions against the selected source and record any retained Moira convention. Use the Phase 2 Hora resolver for the dated profile. [Calendar rules](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=45) · [Luminary Chesta and Phala](https://astrojyotish.info/pdf/graha-bhava-balas.pdf#page=106)
- Route the selected policy through the computation, validator, canonical result, and applied-policy receipt. Use the same accepted result for chart, profile, condition, network, Bhava, and full responses. Retain the current Shadbala policy as the default. Legacy Saptavargaja selection retains its component-level meaning.
- Admit the supplied-input calculation from its printed operands first. For dated execution, use DE441 for the astronomical quantities it supplies and document how each historical input is derived or supplied. A dated profile with outstanding historical inputs can report the affected results as unavailable or expose a separately labeled modern projection. Reserve a full dated Raman parity claim for an admitted derivation of every required input and convention.

**Acceptance.**

- Independently reconstruct all **42 directed planetary aspects**, all **42 component scores** across the seven planets, the seven totals and conversions, and selected house and Phala cases. Check arc boundaries, Moon and Mercury nature rules, and the distinct Bhava weighting. Use precision derived from the source inputs and record each unresolved discrepancy.
- Replay the Standard Horoscope from the raw printed inputs through the named profile. Rerun the dated DE441 chart and attribute the residuals to the ephemeris, time, sidereal frame, or a declared reconstruction choice. Include a separate source-backed war fixture and validate the resulting ledger.
- Exercise policy-aware validation, legacy compatibility and Python/REST parity. The main owners are `moira/shadbala.py`, `moira/_shadbala_components.py`, `moira/shadbala_context.py`, `moira/_facade_vedic.py`, and the Shadbala REST models, services, and serializers. Record the admitted scope in the [Shadbala standard](../02_standards/SHADBALA_BACKEND_STANDARD.md), [Python API](../02_standards/API_REFERENCE.md#shadbala), and [REST API](../02_services/REST_API_REFERENCE.md#shadbala-routes).

## Completion

For each phase, record the edition, input and policy conventions, source and DE441 evidence, focused regression results, and the scope covered by Python and REST. The natal-strength pass is complete when the geometry correction and Hora behavior are verified and the named profile's printed and dated coverage can be stated precisely. The [Vedic work register](VEDIC_REMAINING_WORK_REGISTER.md#ved-024-refinement-todo) continues to track the deferred religious-calendar work.
