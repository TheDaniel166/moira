# Release Notes - Moira 7.0.0

**Release date** 1 December 2026.

## Offline planetary ephemeris

`Moira()` now selects a compiled C++ VSOP87 ephemeris corrected against JPL
DE441. The built-in planetary states cover about 1550 to 2650, the DE440 span.
The Sun, Moon, planets, and Pluto are available for offline charts without a
planetary kernel download. The Moon and Pluto use direct DE441 fits. The
planetary state interval runs from TDB JD 2287184.5 through 2688976.5.
[Built-in planetary ephemeris](../../docs/builtin_ephemeris.md)

## Optional kernels and asteroid coverage

Use `kernel_path` or `MOIRA_KERNEL_PATH` to select JPL DE441 or either official
short- or long-span IMCCE INPOP19a TDB planetary SPK. The wheel includes Ceres,
Pallas, Juno, Vesta, Chiron, and Pholus for 1600–2500. External catalogs
supply positions for additional asteroids.
[Compatibility notes](COMPATIBILITY_NOTES_7.0.0.md)

## Other changes

The release also includes birth-moment paran contacts, expanded fixed-direction
and relationship astrocartography, additional Geodetic and Local Space
calculations, and new Vedic timing and placement options.
[Full changelog](../../CHANGELOG.md)

## Validation

The Windows integration audit compared 2,115,482 states across 13 routes with
JPL DE441. The largest sampled differences were 5.114 mm in position and
0.000112 mm/s in velocity when rounded upward. The offline chart smoke test
exercised all six bundled asteroids with network access and external kernels
blocked.
