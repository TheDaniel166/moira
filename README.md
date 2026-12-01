# Moira

[![PyPI](https://img.shields.io/pypi/v/moira-astro?label=PyPI)](https://pypi.org/project/moira-astro/)
[![Python 3.10–3.15](https://img.shields.io/badge/Python-3.10%E2%80%933.15-blue)](https://pypi.org/project/moira-astro/#files)
[![MIT License](https://img.shields.io/badge/License-MIT-yellow)](https://github.com/TheDaniel166/moira/blob/main/LICENSE)

Moira is an open-source ephemeris and astrology engine for Python. It computes
planetary positions, charts, timing techniques, and sky events. A C++17 core
evaluates the ephemeris and numerical reductions, while Python exposes calculation
settings and result provenance. An optional REST server provides HTTP access to
the same engine.

**Moira 7.0.0 can calculate ordinary charts offline as soon as it is installed.**
The built-in planetary ephemeris covers approximately 1550–2650 CE and includes the
Sun, Moon, planets, and Pluto. Six asteroids and centaurs also ship with the package.
[Release notes](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/03_release/RELEASE_NOTES_7.0.0.md) · [Upgrade notes](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/03_release/COMPATIBILITY_NOTES_7.0.0.md)

## Install

```bash
python -m pip install --upgrade moira-astro
```

PyPI provides CPython 3.10–3.15 wheels for Windows x86-64, Linux x86-64, and macOS
on Intel and Apple silicon. The base package uses the Python standard library and
its compiled extension. Building from source requires CMake and a C++17 toolchain.
[PyPI files](https://pypi.org/project/moira-astro/#files)

This README documents the `7.0.0` major-release baseline.

## Calculate a chart

```python
from datetime import datetime, timezone

from moira import HouseSystem, Moira

engine = Moira()
when = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)

chart = engine.chart(when, bodies=["Sun", "Moon", "Mars", "Ceres"])
for name, position in chart.planets.items():
    print(f"{name:5s} {position.longitude:10.6f}°  {position.sign}")

houses = engine.houses(
    when,
    latitude=51.5074,
    longitude=-0.1278,
    system=HouseSystem.PLACIDUS,
)
print(f"London Ascendant {houses.asc:.6f}°")
print(f"Mars ephemeris   {chart.planets['Mars'].ephemeris}")
```

The chart returns geocentric tropical positions. The London coordinates are used
for the house calculation. Pass a timezone-aware datetime so the input instant is
explicit. [Python API reference](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/02_standards/API_REFERENCE.md)

On a fresh 7.0.0 install, importing Moira can print a missing-kernel warning.
The example still runs offline and prints `VSOP87+DE441` as the Mars ephemeris.

## Run the REST API

```bash
python -m pip install "moira-astro[server]"
python -m uvicorn moira_server:create_app --factory
```

Make a chart request after starting the server. The reply contains the positions
and a `computation_truth` object with the time scales, observer context, and
reduction stages used for the chart.

```bash
curl -sS http://127.0.0.1:8000/v1/chart \
  -H 'Content-Type: application/json' \
  -d '{"dt":"2000-01-01T12:00:00Z","bodies":["Sun","Moon","Mars","Ceres"]}'
```

The running server exposes its interactive docs at `/docs` and its schema at
`/openapi.json`. Set `MOIRA_SERVER_KERNEL_PATH` to select an external planetary SPK
for the server. [Interactive docs](http://127.0.0.1:8000/docs) · [REST API reference](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/02_services/REST_API_REFERENCE.md)

## What Moira calculates

| Area | Examples |
| --- | --- |
| **Ephemerides and charts** | Apparent and geometric positions, geocentric and topocentric views, fixed stars, lunar nodes, houses, aspects, midpoints, and aspect patterns |
| **Western astrology** | Sect, essential dignities, bounds, 512 lot definitions, transits, returns, progressions, primary directions, and Zodiacal Releasing |
| **Vedic astrology** | 12 admitted ayanamsha systems, nakshatras, divisional charts, Panchanga, Shadbala, yogas, and timing systems including Vimshottari and Kalachakra |
| **Locational astrology** | Astrocartography, Local Space, Geodetic calculations, paran contacts, and relationship maps |
| **Astronomical events** | Eclipses, occultations, rise and set, stations, heliacal visibility, and lunar phases |

The Vimshottari current-period query returns the active chain through Prāṇa by
default. Send `"levels": 6` in the JSON body of `POST /v1/dasha/vimshottari/current`
to include Deha. [Vimshottari calculation and depth rules](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/02_standards/DASHA_BACKEND_STANDARD.md)

## Ephemeris and data

### Planetary ephemeris

`Moira()` selects the compiled `VSOP87+DE441` provider. It uses VSOP87 with
corrections fitted to JPL DE441, with direct DE441 fits for the Moon and Pluto.
The state interval is JD(TDB) 2287184.5–2688976.5. Apparent positions near a coverage
boundary can require a nearby emission epoch. [Model, coverage, and provenance](https://github.com/TheDaniel166/moira/blob/v7.0.0/docs/builtin_ephemeris.md)

Use an explicit SPK to reproduce results from an earlier kernel-backed installation
or to access supported dates beyond the built-in interval. The constructor path
takes precedence over `MOIRA_KERNEL_PATH`.

```python
from moira import Moira

engine = Moira(kernel_path="/path/to/de441.bsp")
print(engine.get_kernel_status())
```

Direct-kernel products, including strict bounded eclipse evidence and DE440/DE441-qualified
osculating elements, require their admitted SPK and any ancillary data. Moira also
accepts the admitted short- and long-span IMCCE INPOP19a TDB planetary SPKs. Use
`moira-download-kernels --list` to inspect downloadable resources.
[JPL planetary SPKs](https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/)

### Small-Body Catalogs (Asteroids and Comets)

The wheel includes **Ceres, Pallas, Juno, Vesta, Chiron, and Pholus** for 1600–2500.
Install a separate catalog for additional asteroids and comets.

- **Asteroids.** 11,250 selected asteroids in 450 SPK shards, release `2026.11.24.1`.
- **Comets.** 497 comets in 20 SPK shards, release `2026.10.10.1`.

Keep the extracted manifest, checksums, shards, and metadata together in
`kernels/asteroids/` or `kernels/comets/` under `~/.moira/`, or in the corresponding
subdirectory of `MOIRA_KERNELS_DIR`. [Download the catalogs](https://moira-astro.com/ephemerides) · [Data provenance](https://github.com/TheDaniel166/moira/blob/v7.0.0/PROVENANCE.md)

```bash
python -m moira.small_body_catalog_release verify /path/to/extracted-catalog
```

## How calculations are documented

Moira calls its approach the **Light Box**. Supported results expose the calculation
choices that matter for interpreting or reproducing them, such as the ephemeris,
time scale, reference frame, selected corrections, or astrological policy. For
example, `POST /v1/chart/reduction` returns a structured account of the chart
reduction. The astronomical pipeline documents IAU 2006 precession and IAU 2000A
nutation (1358 luni-solar + 1056 planetary terms).
[Light Box doctrine](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/01_doctrines/01_LIGHT_BOX_DOCTRINE.md) · [Planetary reduction pipeline](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/02_standards/PLANETARY_REDUCTION_PIPELINE.md)

The 7.0.0 Windows integration audit compared **2,115,482 states across 13 ephemeris routes**
against the reference JPL DE441 SPK. Its largest sampled differences, rounded upward,
were **5.114 mm** in position and **0.000112 mm/s** in velocity. The astronomy and
astrology ledgers give evidence and tolerances for other calculations.
[Release audit](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/03_release/RELEASE_NOTES_7.0.0.md#validation) · [Astronomy validation](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/03_validation/VALIDATION_ASTRONOMY.md) · [Astrology validation](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/03_validation/VALIDATION_ASTROLOGY.md)

## Documentation and contributing

- [Documentation index](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/Home.md)
- [Migrating from Swiss Ephemeris](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/02_services/MIGRATING_FROM_SWISS_EPHEMERIS.md)
- [Light Box conformance and release evidence](https://github.com/TheDaniel166/moira/blob/v7.0.0/wiki/03_validation/LIGHT_BOX_CURRENT_STATUS.generated.md)
- [Changelog](https://github.com/TheDaniel166/moira/blob/main/CHANGELOG.md)
- [Contributor guide](https://github.com/TheDaniel166/moira/blob/main/CONTRIBUTING.md) · [Issue tracker](https://github.com/TheDaniel166/moira/issues)

Moira is released under the [MIT License](https://github.com/TheDaniel166/moira/blob/main/LICENSE).
