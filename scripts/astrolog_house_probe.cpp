// Drive Astrolog's ComputeHouses() with supplied chart angles and no ephemeris.
#include "astrolog.h"
#include <cstdio>
#include <cstring>

#if defined(SWISS) || defined(PLACALC) || !defined(MATRIX)
#error Build the probe with MATRIX and without SWISS or PLACALC.
#endif

int main() {
    char system[16];
    double armc, obliquity, latitude, ascendant, midheaven;
    while (std::scanf("%15s %lf %lf %lf %lf %lf", system, &armc, &obliquity,
                      &latitude, &ascendant, &midheaven) == 6) {
        int nativeSystem;
        if (std::strcmp(system, "SP") == 0) {
            nativeSystem = hsSripati;
        } else if (std::strcmp(system, "PSD") == 0) {
            nativeSystem = hsSineDelta;
        } else if (std::strcmp(system, "PSR") == 0) {
            nativeSystem = hsSineRatio;
        } else {
            return 2;
        }
        is.RA = armc;
        is.OB = obliquity;
        ciCore.lat = latitude;
        is.Asc = ascendant;
        is.MC = midheaven;
        ComputeHouses(nativeSystem);
        if (is.nHouseSystem != nativeSystem) {
            return 3;
        }
        for (int i = 1; i <= 12; ++i) {
            std::printf("%.17g%s", chouse[i], i == 12 ? "\n" : " ");
        }
    }
    return std::feof(stdin) ? 0 : 4;
}
