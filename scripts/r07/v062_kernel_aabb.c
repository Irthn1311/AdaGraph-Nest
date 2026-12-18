#include <stddef.h>

#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

EXPORT int agn_aabb_abi(void) {
    return 1;
}

/* Same binary64 operations and ordering as the D6 proxy broad phase.
   Callers must compile with contraction and fast-math disabled. */
EXPORT size_t agn_aabb_scan(const double *boxes, const double *query,
                            size_t start, size_t stop, size_t skip,
                            double gap_squared, size_t *hits) {
    size_t count = 0;
    for (size_t j = start; j < stop; ++j) {
        if (j == skip) {
            continue;
        }
        const double *b = boxes + 4 * j;
        double dx = query[0] - b[2];
        const double opposite_x = b[0] - query[2];
        if (opposite_x > dx) {
            dx = opposite_x;
        }
        if (dx < 0.0) {
            dx = 0.0;
        }
        double dy = query[1] - b[3];
        const double opposite_y = b[1] - query[3];
        if (opposite_y > dy) {
            dy = opposite_y;
        }
        if (dy < 0.0) {
            dy = 0.0;
        }
        if (dx * dx + dy * dy < gap_squared) {
            hits[count++] = j;
        }
    }
    return count;
}
