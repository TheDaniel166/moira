#include "builtin_ephemeris.hpp"
#include "table_data.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstring>

namespace moira::native::builtin_ephemeris {
namespace {
using State = std::array<double, 6>;
using namespace table_data;
constexpr double j2000 = 2451545.0;
constexpr double millennial_days = 365250.0;
constexpr double au_km = 149597870.7;

const BodyTable* find_table(int target) {
    for (const auto& table : tables) {
        if (table.target == target) {
            return &table;
        }
    }
    return nullptr;
}

#include "grouped_data.hpp"

State raw(const BodyTable& table, double epoch, double offset) {
    const double primary_days = epoch - j2000;
    const double days = primary_days + offset;
    const double offset_estimate = days - primary_days;
    const double day_tail = (primary_days - (days - offset_estimate)) + (offset - offset_estimate);
    const double time = days / millennial_days;
    const double time_tail = (std::fma(-time, millennial_days, days) + day_tail) / millennial_days;
    std::array<double, 6> powers{1.0};
    for (std::size_t degree = 1; degree < powers.size(); ++degree) {
        powers[degree] = powers[degree - 1] * time;
    }
    State result{};
    State sum_tail{};
    auto accumulate = [&](std::size_t index, double addition) {
        const double adjusted = addition - sum_tail[index];
        const double next = result[index] + adjusted;
        sum_tail[index] = (next - result[index]) - adjusted;
        result[index] = next;
    };
    // The input frequencies are grouped by exact binary equality. The
    // double-double time representation is shared with the original series.
    const Series& series = series_by_target[table.target];
    unsigned entry = 0;
    for (unsigned index = 0; index < series.size; ++index) {
        const Group& group = series.groups[index];
        const double angle = group.frequency * time;
        const double tail = std::fma(group.frequency, time, -angle) + group.frequency*time_tail;
        const double c0 = std::cos(angle);
        const double s0 = std::sin(angle);
        const double cosine = std::fma(-s0, tail, c0);
        const double sine = std::fma(c0, tail, s0);
        for (; entry < group.end; ++entry) {
            const Weight& term = series.weights[entry];
            const double value = term.cosine*cosine + term.sine*sine;
            const double rate = group.frequency*(term.sine*cosine - term.cosine*sine);
            accumulate(term.axis, powers[term.degree]*value);
            double derivative = powers[term.degree]*rate;
            if (term.degree != 0) {
                derivative += term.degree*powers[term.degree-1]*value;
            }
            accumulate(3+term.axis, derivative);
        }
    }
    for (std::size_t axis = 3; axis < result.size(); ++axis) {
        result[axis] /= millennial_days;
    }
    return result;
}

State rotate_and_scale(const State& state) {
    State transformed{};
    for (std::size_t index = 0; index < state.size(); ++index) {
        const std::size_t start = (index / 3) * 3;
        const std::size_t row = (index % 3) * 3;
        for (std::size_t col = 0; col < 3; ++col) {
            transformed[index] += vsop_to_icrf[row + col] * state[start + col];
        }
        transformed[index] *= au_km;
    }
    return transformed;
}

State sun_state(double epoch, double offset);

State fitted_uncached(const BodyTable& table, double epoch, double offset) {
    const double width = table.width;
    const double since_origin = (epoch - table.origin_jd) + offset;
    auto index = std::min(static_cast<std::size_t>(since_origin / width), table.records - 1);
    double record_start = table.origin_jd + index * width;
    // Rounding the first part can move a small split epoch across a record
    // boundary. Decide on the two-part time relative to the candidate record.
    if (index > 0 && (epoch - record_start) + offset < 0.0) {
        --index;
        record_start -= width;
    } else if (index + 1 < table.records && (epoch - (record_start + width)) + offset >= 0.0) {
        ++index;
        record_start += width;
    }
    const double fraction = std::clamp(((epoch - record_start) + offset) / width, 0.0, 1.0);
    const double u = 2.0 * fraction - 1.0;
    const double envelope = 1.0 - u * u;
    std::array<double, max_polynomial_size> basis{1.0, u};
    std::array<double, max_polynomial_size> slopes{0.0, 1.0};
    for (std::size_t degree = 2; degree < table.polynomial_size; ++degree) {
        basis[degree] = 2.0 * u * basis[degree - 1] - basis[degree - 2];
        slopes[degree] = 2.0 * basis[degree - 1] + 2.0 * u * slopes[degree - 1] - slopes[degree - 2];
    }
    State result{};
    if (table.term_count != 0) {
        result = table.target == 10 ? sun_state(epoch, offset)
                                    : rotate_and_scale(raw(table, epoch, offset));
        if (table.target < 9) {
            const State raw_sun = sun_state(epoch, offset);
            for (std::size_t i = 0; i < result.size(); ++i) {
                result[i] += raw_sun[i];
            }
        }
    }
    const double* left = table.anchors + index * 6;
    const double* right = left + 6;
    const double* coefficients = table.corrections + index * 3 * table.polynomial_size;
    for (std::size_t axis = 0; axis < 3; ++axis) {
        const double delta = right[axis] - left[axis];
        const double m = left[axis + 3] * width;
        const double n = right[axis + 3] * width;
        const double a = 3.0 * delta - 2.0 * m - n;
        const double b = -2.0 * delta + m + n;
        double value = 0.0;
        double slope_u = 0.0;
        for (std::size_t degree = 0; degree < table.polynomial_size; ++degree) {
            const double coefficient = coefficients[axis * table.polynomial_size + degree];
            value += coefficient * basis[degree];
            slope_u += coefficient * slopes[degree];
        }
        result[axis] += left[axis] + fraction * (m + fraction * (a + fraction * b))
            + envelope * envelope * value;
        result[axis + 3] += (m + fraction * (2.0 * a + 3.0 * fraction * b)
            + 2.0 * envelope * (envelope * slope_u - 4.0 * u * value)) / width;
    }
    return result;
}

// Keep each thread's evaluations independent. Exact two-part keys avoid
// blending epochs across an interpolation record boundary.
struct RecentStates {
    struct Entry { double epoch, offset; State state; };
    std::array<Entry, 16> entries{};
    std::size_t count = 0;
    std::size_t next = 0;

    template <class Evaluate>
    State fetch(double epoch, double offset, Evaluate evaluate) {
        for (std::size_t i = 0; i < count; ++i) {
            const Entry& item = entries[i];
            if (std::memcmp(&item.epoch, &epoch, sizeof(epoch)) == 0
                    && std::memcmp(&item.offset, &offset, sizeof(offset)) == 0) {
                return item.state;
            }
        }
        const State state = evaluate();
        entries[next] = {epoch, offset, state};
        next = (next+1) % entries.size();
        count = std::min(count+1, entries.size());
        return state;
    }
};

State sun_state(double epoch, double offset) {
    thread_local RecentStates states;
    return states.fetch(epoch, offset, [&] {
        return rotate_and_scale(raw(*find_table(10), epoch, offset));
    });
}

State fitted(const BodyTable& table, double epoch, double offset) {
    thread_local std::array<RecentStates, 11> states;
    const std::size_t index = table.target == 301 ? 0 : table.target;
    return states[index].fetch(epoch, offset, [&] {
        return fitted_uncached(table, epoch, offset);
    });
}

bool supported(int center, int target) {
    return (center == 0 && target >= 1 && target <= 10)
        || (center == 3 && (target == 301 || target == 399))
        || (center == 399 && target == 301)
        || (center == 1 && target == 199)
        || (center == 2 && target == 299);
}
}  // namespace

void bounds(double* start_end) {
    start_end[0] = start_jd;
    start_end[1] = end_jd;
}

int state(int center, int target, double jd, double offset, double* output) {
    if (!std::isfinite(jd) || !std::isfinite(offset)) {
        return 3;
    }
    if (!supported(center, target)) {
        return 1;
    }
    if (!((jd - start_jd) + offset >= 0.0 && (jd - end_jd) + offset <= 0.0)) {
        return 2;
    }
    State result{};
    if ((center == 1 && target == 199) || (center == 2 && target == 299)) {
        // Mercury and Venus system centers coincide with their planet centers.
    } else if (center == 3 || center == 399) {
        result = fitted(*find_table(301), jd, offset);
        if (center == 3) {
            const double share = (target == 301 ? emrat : -1.0) / (1.0 + emrat);
            for (double& value : result) {
                value *= share;
            }
        }
    } else {
        result = fitted(*find_table(target), jd, offset);
    }
    std::copy(result.begin(), result.end(), output);
    return 0;
}
}  // namespace moira::native::builtin_ephemeris
