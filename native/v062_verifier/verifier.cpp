// Fixed-point clearance filter for the R0.7 research verifier. ABI v1.
#include <algorithm>
#include <cstddef>
#include <cstdint>

#if defined(_WIN32)
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C" __attribute__((visibility("default")))
#endif

namespace {
using Int = std::int64_t;
using Wide = __int128;
using UnsignedWide = unsigned __int128;

struct Point { Int x; Int y; };
static_assert(sizeof(Point) == 16 && offsetof(Point, y) == 8);

struct Box { Int left, bottom, right, top; };

bool supported(const Point* points, std::uint32_t count) {
    if (!points || (count != 1 && (count < 3 || count > 256))) {
        return false;
    }
    for (std::uint32_t i = 0; i < count; ++i) {
        if (points[i].x < -1 || points[i].x > 6000000001LL ||
            points[i].y < -1 || points[i].y > 1500000001LL) {
            return false;
        }
    }
    return true;
}

Box bounds(Point a, Point b) {
    return {std::min(a.x, b.x), std::min(a.y, b.y), std::max(a.x, b.x), std::max(a.y, b.y)};
}

bool separated(Box a, Box b, Int gap) {
    return b.left - a.right >= gap || a.left - b.right >= gap ||
           b.bottom - a.top >= gap || a.bottom - b.top >= gap;
}

Wide dot(Int ax, Int ay, Int bx, Int by) {
    return Wide(ax) * bx + Wide(ay) * by;
}

Wide orientation(Point a, Point b, Point p) {
    return Wide(b.x - a.x) * (p.y - a.y) - Wide(b.y - a.y) * (p.x - a.x);
}

UnsignedWide square(Wide value) {
    const auto magnitude = UnsignedWide(value < 0 ? -value : value);
    return magnitude * magnitude;
}

bool point_clear(Point p, Point a, Point b, UnsignedWide gap_sq) {
    const Int dx = b.x - a.x, dy = b.y - a.y;
    const Int x = p.x - a.x, y = p.y - a.y;
    const Wide projection = dot(x, y, dx, dy);
    if (projection <= 0) {
        return UnsignedWide(dot(x, y, x, y)) >= gap_sq;
    }
    const Wide length_sq = dot(dx, dy, dx, dy);
    if (projection >= length_sq) {
        const Int end_x = p.x - b.x, end_y = p.y - b.y;
        return UnsignedWide(dot(end_x, end_y, end_x, end_y)) >= gap_sq;
    }
    return square(orientation(a, b, p)) >= gap_sq * UnsignedWide(length_sq);
}

bool opposite_or_zero(Wide a, Wide b) {
    return a == 0 || b == 0 || (a < 0) != (b < 0);
}

bool edges_clear(Point a, Point b, Point c, Point d, Box ab, Box cd,
                 Int gap, UnsignedWide gap_sq) {
    if (separated(ab, cd, gap)) {
        return true;
    }
    if (!separated(ab, cd, 1) &&
        opposite_or_zero(orientation(a, b, c), orientation(a, b, d)) &&
        opposite_or_zero(orientation(c, d, a), orientation(c, d, b))) {
        return false;
    }
    return point_clear(a, c, d, gap_sq) && point_clear(b, c, d, gap_sq) &&
           point_clear(c, a, b, gap_sq) && point_clear(d, a, b, gap_sq);
}

bool contains(Point p, const Point* ring, std::uint32_t count) {
    // Even-odd winding, usable for rounded closed walks including collapsed edges.
    bool inside = false;
    for (std::uint32_t i = 0, j = count - 1; i < count; j = i++) {
        const Point a = ring[j], b = ring[i];
        if (p.y < std::min(a.y, b.y) || p.y > std::max(a.y, b.y)) {
            continue;
        }
        const Wide side = orientation(a, b, p);
        if (side == 0 && std::min(a.x, b.x) <= p.x && p.x <= std::max(a.x, b.x)) {
            return true;
        }
        if ((a.y > p.y) != (b.y > p.y) && (side > 0) == (b.y > a.y)) {
            inside = !inside;
        }
    }
    return inside;
}

bool disk_clear(Point p, const Point* ring, std::uint32_t count, Int gap, UnsignedWide gap_sq) {
    if (contains(p, ring, count)) {
        return false;
    }
    const Box center = bounds(p, p);
    for (std::uint32_t i = 0, j = count - 1; i < count; j = i++) {
        const Point a = ring[j], b = ring[i];
        if (!separated(center, bounds(a, b), gap) && !point_clear(p, a, b, gap_sq)) {
            return false;
        }
    }
    return true;
}

bool polygons_clear(const Point* first, std::uint32_t n, const Point* second, std::uint32_t m,
                    Int gap, UnsignedWide gap_sq) {
    if (contains(first[0], second, m) || contains(second[0], first, n)) {
        return false;
    }
    Box boxes[256];
    for (std::uint32_t i = 0, j = m - 1; i < m; j = i++) {
        boxes[i] = bounds(second[j], second[i]);
    }
    for (std::uint32_t i = 0, j = n - 1; i < n; j = i++) {
        const Point a = first[j], b = first[i];
        const Box ab = bounds(a, b);
        for (std::uint32_t k = 0, l = m - 1; k < m; l = k++) {
            if (!edges_clear(a, b, second[l], second[k], ab, boxes[k], gap, gap_sq)) {
                return false;
            }
        }
    }
    return true;
}
}  // namespace

EXPORT std::uint32_t agn_v062_verifier_abi() noexcept {
    return 1;
}

// A 1 is a separation certificate. A 0 requests the exact Python pair check.
// Arrays are caller-owned and must each contain at least count Point records.
EXPORT int agn_v062_pair_clear(const Point* first, std::uint32_t n, const Point* second,
                               std::uint32_t m, Int gap) noexcept {
    // For these caps, |cross| <= 2*(6000000002)*(1500000002) and both squared
    // products in point_clear fit unsigned 128 bits. Dots fit signed 128 bits.
    if (gap <= 0 || gap > 1501000004LL || !supported(first, n) || !supported(second, m)) {
        return 0;
    }
    const auto gap_sq = square(gap);
    if (n == 1 && m == 1) {
        return point_clear(first[0], second[0], second[0], gap_sq);
    }
    if (n == 1) {
        return disk_clear(first[0], second, m, gap, gap_sq);
    }
    if (m == 1) {
        return disk_clear(second[0], first, n, gap, gap_sq);
    }
    return polygons_clear(first, n, second, m, gap, gap_sq);
}
