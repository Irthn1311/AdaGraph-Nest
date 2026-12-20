#pragma once

#include "geometry.hpp"
#include "types.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <vector>

namespace nest {

inline void add_unique_angle(std::vector<double>& angles, double theta, double tol = 0.025) {
    double a = wrap_angle(theta);
    for (double ex : angles) {
        double d = std::fabs(a - ex);
        d = std::min(d, TAU - d);
        if (d < tol) return;
    }
    angles.push_back(a);
}

inline double rotated_bbox_area(const std::vector<Vec2>& local_verts, double theta) {
    double c = std::cos(theta);
    double s = std::sin(theta);
    double min_x = 1e30, min_y = 1e30, max_x = -1e30, max_y = -1e30;
    for (const auto& v : local_verts) {
        double rx = c * v.x - s * v.y;
        double ry = s * v.x + c * v.y;
        if (rx < min_x) min_x = rx;
        if (ry < min_y) min_y = ry;
        if (rx > max_x) max_x = rx;
        if (ry > max_y) max_y = ry;
    }
    return (max_x - min_x) * (max_y - min_y);
}

inline void build_candidate_angles(PieceType& pt) {
    pt.candidate_angles.clear();
    if (pt.is_circle) {
        pt.candidate_angles.push_back(0.0);
        return;
    }

    // 1. Find longest edges and minimum-area bounding box (OBB) orientation
    struct EdgeInfo { double len2; double ang; };
    std::vector<EdgeInfo> edges;
    size_t n = pt.local_verts.size();
    edges.reserve(n);

    double cardinal_area = std::min(
        rotated_bbox_area(pt.local_verts, 0.0),
        rotated_bbox_area(pt.local_verts, 0.5 * PI)
    );
    double best_obb_area = cardinal_area;
    double best_obb_angle = 0.0;

    for (size_t i = 0; i < n; ++i) {
        const Vec2& a = pt.local_verts[i];
        const Vec2& b = pt.local_verts[(i + 1) % n];
        double dx = b.x - a.x;
        double dy = b.y - a.y;
        double l2 = dx * dx + dy * dy;
        if (l2 < 1e-9) continue;
        double ang = std::atan2(dy, dx);
        edges.push_back({l2, ang});
    }

    std::sort(edges.begin(), edges.end(), [](const EdgeInfo& a, const EdgeInfo& b) {
        return a.len2 > b.len2;
    });

    // Test OBB alignment on top 24 longest edges
    size_t check_n = std::min<size_t>(edges.size(), 24);
    for (size_t i = 0; i < check_n; ++i) {
        double cand = wrap_angle(-edges[i].ang);
        double area = rotated_bbox_area(pt.local_verts, cand);
        if (area < best_obb_area - 1e-6) {
            best_obb_area = area;
            best_obb_angle = cand;
        }
    }

    // v0.6.2: If the piece is strongly slanted (OBB saves > 15% bbox area vs cardinal),
    // put OBB angles FIRST; otherwise keep cardinal angles first for axis-aligned garments.
    if (best_obb_area < 0.85 * cardinal_area) {
        add_unique_angle(pt.candidate_angles, best_obb_angle);
        add_unique_angle(pt.candidate_angles, best_obb_angle + 0.5 * PI);
        add_unique_angle(pt.candidate_angles, best_obb_angle + PI);
        add_unique_angle(pt.candidate_angles, best_obb_angle + 1.5 * PI);
        add_unique_angle(pt.candidate_angles, 0.0);
        add_unique_angle(pt.candidate_angles, 0.5 * PI);
        add_unique_angle(pt.candidate_angles, PI);
        add_unique_angle(pt.candidate_angles, 1.5 * PI);
    } else {
        add_unique_angle(pt.candidate_angles, 0.0);
        add_unique_angle(pt.candidate_angles, 0.5 * PI);
        add_unique_angle(pt.candidate_angles, PI);
        add_unique_angle(pt.candidate_angles, 1.5 * PI);
        add_unique_angle(pt.candidate_angles, best_obb_angle);
        add_unique_angle(pt.candidate_angles, best_obb_angle + PI);
        add_unique_angle(pt.candidate_angles, best_obb_angle + 0.5 * PI);
        add_unique_angle(pt.candidate_angles, best_obb_angle + 1.5 * PI);
    }

    // Add alignment of top 2 longest edges (cap at 12 angles total)
    for (size_t i = 0; i < std::min<size_t>(edges.size(), 2); ++i) {
        if (pt.candidate_angles.size() >= 12) break;
        double a = wrap_angle(-edges[i].ang);
        add_unique_angle(pt.candidate_angles, a);
        if (pt.candidate_angles.size() < 12) add_unique_angle(pt.candidate_angles, a + PI);
    }
}

// Discover tight 180-degree interlocked pairs (Elkeran 2013 / Costa 2009).
inline bool discover_pair_motifs(Problem& prob, std::chrono::steady_clock::time_point deadline) {
    prob.motifs.clear();
    const double req_gap = prob.gap + SEARCH_GAP_MARGIN;

    for (size_t t = 0; t < prob.pieces.size(); ++t) {
        if (std::chrono::steady_clock::now() >= deadline) return false;
        const PieceType& pt = prob.pieces[t];
        if (pt.is_circle) continue;
        if (pt.quantity < 2 && prob.area_upper_bound < 2) continue;

        PairMotif best_m;
        best_m.type_index = static_cast<int>(t);
        best_m.density_gain = 0.0;

        size_t n_ang = std::min<size_t>(pt.candidate_angles.size(), 2);
        for (size_t ai = 0; ai < n_ang; ++ai) {
            double th1 = pt.candidate_angles[ai];
            double th2 = wrap_angle(th1 + PI);

            TransformedPiece tp1, tp2;
            transform_piece(pt, Pose(static_cast<int>(t), 0.0, 0.0, th1), tp1);
            double single_area = tp1.box.width() * tp1.box.height();
            if (single_area <= 1e-6) continue;

            // Sample 16 ray directions and binary-search exact contact distance
            double max_dist = 2.0 * pt.bounding_radius + req_gap + 10.0;
            for (int d = 0; d < 16; ++d) {
                if (std::chrono::steady_clock::now() >= deadline) return false;
                double dir = (TAU * d) / 16.0;
                double ux = std::cos(dir);
                double uy = std::sin(dir);

                double lo = 0.0;
                double hi = max_dist;
                for (int it = 0; it < 14; ++it) {
                    double mid = 0.5 * (lo + hi);
                    transform_piece(pt, Pose(static_cast<int>(t), mid * ux, mid * uy, th2), tp2);
                    if (pieces_collide(tp1, tp2, req_gap)) {
                        lo = mid;
                    } else {
                        hi = mid;
                    }
                }
                double dx = hi * ux;
                double dy = hi * uy;
                transform_piece(pt, Pose(static_cast<int>(t), dx, dy, th2), tp2);

                AABB comb = tp1.box;
                comb.expand(Vec2(tp2.box.min_x, tp2.box.min_y));
                comb.expand(Vec2(tp2.box.max_x, tp2.box.max_y));
                double pair_area = comb.width() * comb.height();
                double gain = 1.0 - (pair_area / (2.0 * single_area));
                if (gain > best_m.density_gain) {
                    best_m.theta1 = th1;
                    best_m.theta2 = th2;
                    best_m.dx = dx;
                    best_m.dy = dy;
                    best_m.density_gain = gain;
                }
            }
        }

        // Keep motif only if it saves >= 10% bounding-box area
        if (best_m.density_gain >= 0.10) {
            prob.motifs.push_back(best_m);
        }
    }
    return true;
}

inline bool preprocess_problem(Problem& prob, std::chrono::steady_clock::time_point deadline) {
    for (auto& pt : prob.pieces) {
        if (std::chrono::steady_clock::now() >= deadline) return false;
        build_surrogate_disks(pt, 12);
        build_candidate_angles(pt);
    }
    return discover_pair_motifs(prob, deadline);
}

} // namespace nest
