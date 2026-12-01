# Compatibility Notes - Moira 7.0.0

## Select a planetary ephemeris explicitly

A bare `Moira()` now uses the built-in ephemeris. Existing installations that
relied on automatic discovery of an installed planetary kernel should pass its
path as `Moira(kernel_path=...)` or set `MOIRA_KERNEL_PATH`. The constructor
argument takes priority. Use the same explicit kernel when reproducing results
from an earlier kernel-backed installation. Result provenance identifies the
built-in ephemeris as `VSOP87+DE441`.
[Provider selection](../../docs/builtin_ephemeris.md)

## Date range and kernel-qualified calculations

The built-in states cover about 1550–2650. Apparent positions near the lower
boundary can also need coverage at a nearby light-time emission epoch. Select
DE441 explicitly for supported dates outside the built-in interval. Strict
bounded eclipse evidence, kernel-qualified orbital elements, and other
direct-kernel products require the SPK and ancillary resources admitted for
that product.

## Bundled asteroid coverage

The wheel now includes a six-body catalog covering Ceres, Pallas, Juno, Vesta,
Chiron, and Pholus from 1600 to 2500. Install an external catalog for other
asteroid positions. Admitted INPOP19a planetary kernels and DE-based small-body
catalogs use separate readers.
[Small-body installation](../../README.md#small-body-catalogs-asteroids-and-comets)
