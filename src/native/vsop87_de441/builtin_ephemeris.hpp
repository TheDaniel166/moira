#pragma once

namespace moira::native::builtin_ephemeris {

// Supply two-part TDB in days. Output is ICRF km and km/TDB-day.
// The return status is 0 success, 1 unsupported route, 2 outside coverage,
// or 3 for a nonfinite date.
int state(int center, int target, double jd, double offset, double* output);
void bounds(double* start_end);

}  // namespace moira::native::builtin_ephemeris
