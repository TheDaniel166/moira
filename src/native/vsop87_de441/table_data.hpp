#pragma once

#include <cstddef>

namespace table_data {
struct VsopTerm {
    unsigned axis, degree;
    double amplitude, phase, frequency;
};

struct BodyTable {
    int target;
    double origin_jd;
    double width;
    std::size_t records;
    std::size_t polynomial_size;
    const VsopTerm* terms;
    std::size_t term_count;
    const double* anchors;
    const double* corrections;
};

constexpr std::size_t max_polynomial_size = 28;
extern const double start_jd;
extern const double end_jd;
extern const double emrat;
extern const double vsop_to_icrf[9];
extern const BodyTable tables[11];
}  // namespace table_data
