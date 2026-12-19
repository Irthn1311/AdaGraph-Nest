#pragma once

#include "types.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace nest {

inline double orient2d(const Vec2& a, const Vec2& b, const Vec2& p) {
    return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x);
}

inline double point_seg_dist2(const Vec2& p, const Vec2& a, const Vec2& b) {
    double dx = b.x - a.x;
    double dy = b.y - a.y;
    double px = p.x - a.x;
    double py = p.y - a.y;
    double proj = px * dx + py * dy;
    if (proj <= 0.0) return px * px + py * py;
    double len2 = dx * dx + dy * dy;
    if (proj >= len2) {
        double qx = p.x - b.x;
        double qy = p.y - b.y;
        return qx * qx + qy * qy;
    }
    double cr = dx * py - dy * px;
    return (cr * cr) / len2;
}

inline bool point_in_polygon(const Vec2& p, const std::vector<Vec2>& poly) {
    size_t n = poly.size();
    bool inside = false;
    for (size_t i = 0, j = n - 1; i < n; j = i++) {
        const Vec2& a = poly[j];
        const Vec2& b = poly[i];
        double miny = (a.y < b.y) ? a.y : b.y;
        double maxy = (a.y > b.y) ? a.y : b.y;
        if (p.y < miny || p.y > maxy) continue;
        double side = orient2d(a, b, p);
        if (side == 0.0 &&
            p.x >= std::min(a.x, b.x) && p.x <= std::max(a.x, b.x)) {
            return true;
        }
        if ((a.y > p.y) != (b.y > p.y)) {
            if ((side > 0.0) == (b.y > a.y)) inside = !inside;
        }
    }
    return inside;
}

inline bool web_point_in_seg_aabb(const Vec2& p, const Vec2& a, const Vec2& b) {
    return p.x >= std::min(a.x, b.x) - 1e-5 && p.x <= std::max(a.x, b.x) + 1e-5 &&
           p.y >= std::min(a.y, b.y) - 1e-5 && p.y <= std::max(a.y, b.y) + 1e-5;
}

// Guard matching the official web checker's ft() parallel-segment branch:
// When two edges are parallel (|cross| <= 1e-7) and an endpoint lies inside the
// other edge's AABB, the web checker flags a false intersection / gap violation.
inline bool web_parallel_clash(const Vec2& a, const Vec2& b, const Vec2& c, const Vec2& d) {
    double rx = b.x - a.x, ry = b.y - a.y;
    double ox = d.x - c.x, oy = d.y - c.y;
    if (std::fabs(rx * oy - ry * ox) > 1e-7) return false;
    return web_point_in_seg_aabb(a, c, d) || web_point_in_seg_aabb(b, c, d) ||
           web_point_in_seg_aabb(c, a, b) || web_point_in_seg_aabb(d, a, b);
}

inline bool segs_intersect(const Vec2& a, const Vec2& b, const Vec2& c, const Vec2& d) {
    if (std::max(a.x, b.x) < std::min(c.x, d.x) - 1e-5 || std::max(c.x, d.x) < std::min(a.x, b.x) - 1e-5) return false;
    if (std::max(a.y, b.y) < std::min(c.y, d.y) - 1e-5 || std::max(c.y, d.y) < std::min(a.y, b.y) - 1e-5) return false;
    if (web_parallel_clash(a, b, c, d)) return true;
    double o1 = orient2d(a, b, c);
    double o2 = orient2d(a, b, d);
    double o3 = orient2d(c, d, a);
    double o4 = orient2d(c, d, b);
    if (o1 * o2 <= 0.0 && o3 * o4 <= 0.0) {
        return true;
    }
    return false;
}

inline double seg_seg_dist2(const Vec2& a, const Vec2& b, const Vec2& c, const Vec2& d) {
    if (segs_intersect(a, b, c, d)) return 0.0;
    double d1 = point_seg_dist2(a, c, d);
    double d2 = point_seg_dist2(b, c, d);
    double d3 = point_seg_dist2(c, a, b);
    double d4 = point_seg_dist2(d, a, b);
    return std::min(std::min(d1, d2), std::min(d3, d4));
}

inline double point_poly_dist2(const Vec2& p, const std::vector<Vec2>& poly) {
    if (point_in_polygon(p, poly)) return 0.0;
    double best = std::numeric_limits<double>::infinity();
    size_t n = poly.size();
    for (size_t i = 0, j = n - 1; i < n; j = i++) {
        double d2 = point_seg_dist2(p, poly[j], poly[i]);
        if (d2 < best) best = d2;
    }
    return best;
}

inline double point_boundary_dist(const Vec2& p, const std::vector<Vec2>& poly) {
    double best = std::numeric_limits<double>::infinity();
    size_t n = poly.size();
    for (size_t i = 0, j = n - 1; i < n; j = i++) {
        double d2 = point_seg_dist2(p, poly[j], poly[i]);
        if (d2 < best) best = d2;
    }
    return std::sqrt(best);
}

constexpr size_t EDGE_CHUNK_SIZE = 8;

// Build surrogate inscribed disks in local coordinates (jagua-rs / Rocha style).
inline void build_surrogate_disks(PieceType& pt, int max_disks = 12) {
    pt.local_disks.clear();
    if (pt.is_circle) {
        pt.local_disks.push_back(Disk(0.0, 0.0, static_cast<double>(pt.radius)));
        return;
    }
    AABB box;
    for (const auto& v : pt.local_verts) box.expand(v);

    struct Cand { double x, y, r; };
    std::vector<Cand> cands;
    const int GRID = 18;
    double dx = box.width() / GRID;
    double dy = box.height() / GRID;
    cands.reserve(GRID * GRID);

    for (int gx = 0; gx < GRID; ++gx) {
        double x = box.min_x + (gx + 0.5) * dx;
        for (int gy = 0; gy < GRID; ++gy) {
            double y = box.min_y + (gy + 0.5) * dy;
            Vec2 p(x, y);
            if (!point_in_polygon(p, pt.local_verts)) continue;
            double r = point_boundary_dist(p, pt.local_verts);
            if (r > 1e-3) cands.push_back({x, y, r});
        }
    }

    // Fallback for very thin polygons: sample edge midpoints nudged inward
    if (cands.empty()) {
        Vec2 p(0.0, 0.0);
        if (point_in_polygon(p, pt.local_verts)) {
            double r = point_boundary_dist(p, pt.local_verts);
            pt.local_disks.push_back(Disk(0.0, 0.0, std::max(0.1, r)));
        }
        return;
    }

    std::sort(cands.begin(), cands.end(), [](const Cand& a, const Cand& b) {
        return a.r > b.r;
    });

    // Greedy selection: pick largest disks that are not mostly covered by chosen ones
    for (const auto& c : cands) {
        if (static_cast<int>(pt.local_disks.size()) >= max_disks) break;
        bool covered = false;
        for (const auto& d : pt.local_disks) {
            double dd = std::hypot(c.x - d.cx, c.y - d.cy);
            if (dd + 0.55 * c.r <= d.r) {
                covered = true;
                break;
            }
        }
        if (!covered) {
            pt.local_disks.push_back(Disk(c.x, c.y, c.r));
        }
    }
}

inline void transform_piece(const PieceType& pt, const Pose& pose, TransformedPiece& out) {
    out.type_index = pose.type_index;
    out.is_circle = pt.is_circle;
    out.radius = pt.is_circle ? static_cast<double>(pt.radius) : 0.0;
    out.bound_r = pt.bounding_radius;
    out.pose = pose;

    if (pt.is_circle) {
        out.cos_t = 1.0;
        out.sin_t = 0.0;
        out.verts.clear();
        out.edge_chunks.clear();
        out.box = AABB(pose.cx - out.radius, pose.cy - out.radius,
                       pose.cx + out.radius, pose.cy + out.radius);
        out.disks.resize(1);
        out.disks[0] = Disk(pose.cx, pose.cy, out.radius);
        return;
    }

    out.cos_t = std::cos(pose.theta);
    out.sin_t = std::sin(pose.theta);
    size_t nv = pt.local_verts.size();
    out.verts.resize(nv);
    AABB box;
    for (size_t i = 0; i < nv; ++i) {
        Vec2 w = rotate_cs(pt.local_verts[i], out.cos_t, out.sin_t);
        Vec2 p(pose.cx + w.x, pose.cy + w.y);
        out.verts[i] = p;
        box.expand(p);
    }
    out.box = box;

    // Build 8-edge chunk AABBs for fast narrowphase pruning
    size_t n_chunks = (nv + EDGE_CHUNK_SIZE - 1) / EDGE_CHUNK_SIZE;
    out.edge_chunks.resize(n_chunks);
    for (size_t c = 0; c < n_chunks; ++c) {
        size_t start = c * EDGE_CHUNK_SIZE;
        size_t end = std::min(nv, start + EDGE_CHUNK_SIZE);
        AABB cb;
        for (size_t i = start; i < end; ++i) {
            size_t pi = (i == 0) ? (nv - 1) : (i - 1);
            cb.expand(out.verts[pi]);
            cb.expand(out.verts[i]);
        }
        out.edge_chunks[c] = cb;
    }

    size_t nd = pt.local_disks.size();
    out.disks.resize(nd);
    for (size_t i = 0; i < nd; ++i) {
        const Disk& ld = pt.local_disks[i];
        Vec2 w = rotate_cs(Vec2(ld.cx, ld.cy), out.cos_t, out.sin_t);
        out.disks[i] = Disk(pose.cx + w.x, pose.cy + w.y, ld.r);
    }
}

// Fast translation of an already-rotated TransformedPiece by (dx, dy) — zero cos/sin, zero allocations.
inline void translate_piece(const TransformedPiece& base, double dx, double dy, TransformedPiece& out) {
    out.type_index = base.type_index;
    out.is_circle = base.is_circle;
    out.radius = base.radius;
    out.bound_r = base.bound_r;
    out.pose = base.pose;
    out.pose.cx += dx;
    out.pose.cy += dy;
    out.cos_t = base.cos_t;
    out.sin_t = base.sin_t;
    out.box = AABB(base.box.min_x + dx, base.box.min_y + dy,
                   base.box.max_x + dx, base.box.max_y + dy);

    size_t nv = base.verts.size();
    out.verts.resize(nv);
    for (size_t i = 0; i < nv; ++i) {
        out.verts[i] = Vec2(base.verts[i].x + dx, base.verts[i].y + dy);
    }
    size_t nc = base.edge_chunks.size();
    out.edge_chunks.resize(nc);
    for (size_t i = 0; i < nc; ++i) {
        const AABB& cb = base.edge_chunks[i];
        out.edge_chunks[i] = AABB(cb.min_x + dx, cb.min_y + dy, cb.max_x + dx, cb.max_y + dy);
    }
    size_t nd = base.disks.size();
    out.disks.resize(nd);
    for (size_t i = 0; i < nd; ++i) {
        out.disks[i] = Disk(base.disks[i].cx + dx, base.disks[i].cy + dy, base.disks[i].r);
    }
}

// Wall violation (0.0 if completely inside [margin, L-margin] x [margin, W-margin]).
inline double wall_violation(const TransformedPiece& tp, double L, double W, double margin) {
    double v = 0.0;
    if (tp.box.min_x < margin) v += (margin - tp.box.min_x);
    if (tp.box.min_y < margin) v += (margin - tp.box.min_y);
    if (tp.box.max_x > L - margin) v += (tp.box.max_x - (L - margin));
    if (tp.box.max_y > W - margin) v += (tp.box.max_y - (W - margin));
    return v;
}

// Fast exact boolean collision check (true iff min distance < req_gap).
inline bool pieces_collide(const TransformedPiece& a, const TransformedPiece& b, double req_gap) {
    if (!a.box.overlaps_gap(b.box, req_gap)) return false;

    // Bounding circle quick reject
    double sum_br = a.bound_r + b.bound_r + req_gap;
    double cd2 = dist2(Vec2(a.pose.cx, a.pose.cy), Vec2(b.pose.cx, b.pose.cy));
    if (cd2 >= sum_br * sum_br) return false;

    // Circle-Circle exact
    if (a.is_circle && b.is_circle) {
        double thr = a.radius + b.radius + req_gap;
        return cd2 < thr * thr;
    }

    // Circle-Polygon exact
    if (a.is_circle || b.is_circle) {
        const TransformedPiece& cir = a.is_circle ? a : b;
        const TransformedPiece& pol = a.is_circle ? b : a;
        double thr = cir.radius + req_gap;
        double d2 = point_poly_dist2(Vec2(cir.pose.cx, cir.pose.cy), pol.verts);
        return d2 < thr * thr;
    }

    // Surrogate inscribed-disk quick ACCEPT (if two inscribed disks violate req_gap, polygons definitely collide!)
    for (const auto& da : a.disks) {
        for (const auto& db : b.disks) {
            double thr = da.r + db.r + req_gap;
            double ddx = da.cx - db.cx;
            double ddy = da.cy - db.cy;
            if (ddx * ddx + ddy * ddy < thr * thr) return true;
        }
    }

    // Exact Polygon-Polygon narrowphase with 8-edge chunk AABB pruning
    if (point_in_polygon(a.verts[0], b.verts) || point_in_polygon(b.verts[0], a.verts)) {
        return true;
    }

    double thr2 = req_gap * req_gap;
    size_t na = a.verts.size();
    size_t nb = b.verts.size();
    for (size_t ca = 0; ca < a.edge_chunks.size(); ++ca) {
        if (!a.edge_chunks[ca].overlaps_gap(b.box, req_gap)) continue;
        size_t ia0 = ca * EDGE_CHUNK_SIZE;
        size_t ia1 = std::min(na, ia0 + EDGE_CHUNK_SIZE);
        for (size_t cb = 0; cb < b.edge_chunks.size(); ++cb) {
            if (!a.edge_chunks[ca].overlaps_gap(b.edge_chunks[cb], req_gap)) continue;
            size_t ib0 = cb * EDGE_CHUNK_SIZE;
            size_t ib1 = std::min(nb, ib0 + EDGE_CHUNK_SIZE);
            for (size_t i = ia0; i < ia1; ++i) {
                size_t pi = (i == 0) ? (na - 1) : (i - 1);
                const Vec2& p1 = a.verts[pi];
                const Vec2& p2 = a.verts[i];
                double ax0 = std::min(p1.x, p2.x) - req_gap;
                double ax1 = std::max(p1.x, p2.x) + req_gap;
                double ay0 = std::min(p1.y, p2.y) - req_gap;
                double ay1 = std::max(p1.y, p2.y) + req_gap;
                for (size_t j = ib0; j < ib1; ++j) {
                    size_t pj = (j == 0) ? (nb - 1) : (j - 1);
                    const Vec2& q1 = b.verts[pj];
                    const Vec2& q2 = b.verts[j];
                    if (std::max(q1.x, q2.x) <= ax0 || std::min(q1.x, q2.x) >= ax1 ||
                        std::max(q1.y, q2.y) <= ay0 || std::min(q1.y, q2.y) >= ay1) {
                        continue;
                    }
                    if (seg_seg_dist2(p1, p2, q1, q2) < thr2) return true;
                }
            }
        }
    }
    return false;
}

// Ultra-fast surrogate-only overlap proxy for screening candidate samples in Sparrow GLS.
// Uses only AABB + bounding circle + inscribed disks (no 89x89 edge-edge loop!).
inline double pair_fast_loss(const TransformedPiece& a, const TransformedPiece& b, double req_gap) {
    if (!a.box.overlaps_gap(b.box, req_gap)) return 0.0;

    double sum_br = a.bound_r + b.bound_r + req_gap;
    double cd2 = dist2(Vec2(a.pose.cx, a.pose.cy), Vec2(b.pose.cx, b.pose.cy));
    if (cd2 >= sum_br * sum_br) return 0.0;

    if (a.is_circle && b.is_circle) {
        double thr = a.radius + b.radius + req_gap;
        return (cd2 < thr * thr) ? (thr - std::sqrt(cd2)) : 0.0;
    }

    double disk_pen = 0.0;
    for (const auto& da : a.disks) {
        for (const auto& db : b.disks) {
            double thr = da.r + db.r + req_gap;
            double ddx = da.cx - db.cx;
            double ddy = da.cy - db.cy;
            double d2 = ddx * ddx + ddy * ddy;
            if (d2 < thr * thr) {
                double pen = thr - std::sqrt(d2);
                if (pen > disk_pen) disk_pen = pen;
            }
        }
    }
    if (disk_pen > 0.0) {
        double ox = std::min(a.box.max_x, b.box.max_x) - std::max(a.box.min_x, b.box.min_x) + req_gap;
        double oy = std::min(a.box.max_y, b.box.max_y) - std::max(a.box.min_y, b.box.min_y) + req_gap;
        return disk_pen + 0.05 * std::min(ox, oy);
    }

    // Small bbox-overlap tie-breaker for sharp corners not covered by inscribed disks
    double ox = std::min(a.box.max_x, b.box.max_x) - std::max(a.box.min_x, b.box.min_x) + req_gap;
    double oy = std::min(a.box.max_y, b.box.max_y) - std::max(a.box.min_y, b.box.min_y) + req_gap;
    return 0.02 * std::min(ox, oy);
}

// Continuous overlap/gap-violation loss for Sparrow-style Separator.
// Returns 0.0 iff exact distance >= req_gap.
// Returns > 0.0 proportional to penetration depth + gap deficit otherwise.
inline double pair_penetration_loss(const TransformedPiece& a, const TransformedPiece& b, double req_gap) {
    if (!a.box.overlaps_gap(b.box, req_gap)) return 0.0;

    double sum_br = a.bound_r + b.bound_r + req_gap;
    double cd2 = dist2(Vec2(a.pose.cx, a.pose.cy), Vec2(b.pose.cx, b.pose.cy));
    if (cd2 >= sum_br * sum_br) return 0.0;

    if (a.is_circle && b.is_circle) {
        double thr = a.radius + b.radius + req_gap;
        if (cd2 >= thr * thr) return 0.0;
        return thr - std::sqrt(cd2);
    }

    if (a.is_circle || b.is_circle) {
        const TransformedPiece& cir = a.is_circle ? a : b;
        const TransformedPiece& pol = a.is_circle ? b : a;
        Vec2 center(cir.pose.cx, cir.pose.cy);
        double thr = cir.radius + req_gap;
        if (point_in_polygon(center, pol.verts)) {
            return thr + point_boundary_dist(center, pol.verts);
        }
        double d2 = point_poly_dist2(center, pol.verts);
        if (d2 >= thr * thr) return 0.0;
        return thr - std::sqrt(d2);
    }

    // 1. Surrogate disk penetration (smooth, fast gradient signal for deep overlaps)
    double disk_pen = 0.0;
    for (const auto& da : a.disks) {
        for (const auto& db : b.disks) {
            double thr = da.r + db.r + req_gap;
            double ddx = da.cx - db.cx;
            double ddy = da.cy - db.cy;
            double d2 = ddx * ddx + ddy * ddy;
            if (d2 < thr * thr) {
                double pen = thr - std::sqrt(d2);
                if (pen > disk_pen) disk_pen = pen;
            }
        }
    }
    if (disk_pen > 0.0) {
        // Add a small bbox-overlap tie-breaker so sliding outward always improves loss
        double ox = std::min(a.box.max_x, b.box.max_x) - std::max(a.box.min_x, b.box.min_x) + req_gap;
        double oy = std::min(a.box.max_y, b.box.max_y) - std::max(a.box.min_y, b.box.min_y) + req_gap;
        return disk_pen + 0.05 * std::min(ox, oy);
    }

    // 2. Exact polygon-polygon narrowphase with 8-edge chunk AABB pruning
    if (point_in_polygon(a.verts[0], b.verts) || point_in_polygon(b.verts[0], a.verts)) {
        double ox = std::min(a.box.max_x, b.box.max_x) - std::max(a.box.min_x, b.box.min_x) + req_gap;
        double oy = std::min(a.box.max_y, b.box.max_y) - std::max(a.box.min_y, b.box.min_y) + req_gap;
        return req_gap + 0.5 * std::min(ox, oy);
    }

    double thr2 = req_gap * req_gap;
    double min_d2 = thr2;
    size_t na = a.verts.size();
    size_t nb = b.verts.size();
    for (size_t ca = 0; ca < a.edge_chunks.size(); ++ca) {
        if (!a.edge_chunks[ca].overlaps_gap(b.box, req_gap)) continue;
        size_t ia0 = ca * EDGE_CHUNK_SIZE;
        size_t ia1 = std::min(na, ia0 + EDGE_CHUNK_SIZE);
        for (size_t cb = 0; cb < b.edge_chunks.size(); ++cb) {
            if (!a.edge_chunks[ca].overlaps_gap(b.edge_chunks[cb], req_gap)) continue;
            size_t ib0 = cb * EDGE_CHUNK_SIZE;
            size_t ib1 = std::min(nb, ib0 + EDGE_CHUNK_SIZE);
            for (size_t i = ia0; i < ia1; ++i) {
                size_t pi = (i == 0) ? (na - 1) : (i - 1);
                const Vec2& p1 = a.verts[pi];
                const Vec2& p2 = a.verts[i];
                double ax0 = std::min(p1.x, p2.x) - req_gap;
                double ax1 = std::max(p1.x, p2.x) + req_gap;
                double ay0 = std::min(p1.y, p2.y) - req_gap;
                double ay1 = std::max(p1.y, p2.y) + req_gap;
                for (size_t j = ib0; j < ib1; ++j) {
                    size_t pj = (j == 0) ? (nb - 1) : (j - 1);
                    const Vec2& q1 = b.verts[pj];
                    const Vec2& q2 = b.verts[j];
                    if (std::max(q1.x, q2.x) <= ax0 || std::min(q1.x, q2.x) >= ax1 ||
                        std::max(q1.y, q2.y) <= ay0 || std::min(q1.y, q2.y) >= ay1) {
                        continue;
                    }
                    double d2 = seg_seg_dist2(p1, p2, q1, q2);
                    if (d2 < min_d2) {
                        min_d2 = d2;
                        if (min_d2 == 0.0) {
                            double ox = std::min(a.box.max_x, b.box.max_x) - std::max(a.box.min_x, b.box.min_x) + req_gap;
                            double oy = std::min(a.box.max_y, b.box.max_y) - std::max(a.box.min_y, b.box.min_y) + req_gap;
                            return req_gap + 0.15 * std::min(ox, oy);
                        }
                    }
                }
            }
        }
    }
    if (min_d2 < thr2) {
        return req_gap - std::sqrt(min_d2);
    }
    return 0.0;
}

// Fast uniform Spatial Grid for O(1)-amortized broadphase queries.
class SpatialGrid {
    double L_ = 6000.0;
    double W_ = 1500.0;
    double cell_ = 150.0;
    int nx_ = 1;
    int ny_ = 1;
    std::vector<std::vector<int>> cells_;
    std::vector<int> stamp_;
    int cur_stamp_ = 0;

    int clamp_x(double x) const {
        int gx = static_cast<int>(std::floor(x / cell_));
        if (gx < 0) return 0;
        if (gx >= nx_) return nx_ - 1;
        return gx;
    }
    int clamp_y(double y) const {
        int gy = static_cast<int>(std::floor(y / cell_));
        if (gy < 0) return 0;
        if (gy >= ny_) return ny_ - 1;
        return gy;
    }

public:
    void init(double L, double W, double cell_size, int max_items) {
        L_ = L;
        W_ = W;
        cell_ = std::max(30.0, cell_size);
        nx_ = std::max(1, static_cast<int>(std::ceil(L_ / cell_)));
        ny_ = std::max(1, static_cast<int>(std::ceil(W_ / cell_)));
        cells_.assign(nx_ * ny_, std::vector<int>());
        stamp_.assign(max_items, 0);
        cur_stamp_ = 0;
    }

    void clear() {
        for (auto& c : cells_) c.clear();
    }

    void insert(int id, const AABB& box, double pad) {
        int x0 = clamp_x(box.min_x - pad);
        int x1 = clamp_x(box.max_x + pad);
        int y0 = clamp_y(box.min_y - pad);
        int y1 = clamp_y(box.max_y + pad);
        for (int y = y0; y <= y1; ++y) {
            int row = y * nx_;
            for (int x = x0; x <= x1; ++x) {
                cells_[row + x].push_back(id);
            }
        }
    }

    void remove(int id, const AABB& box, double pad) {
        int x0 = clamp_x(box.min_x - pad);
        int x1 = clamp_x(box.max_x + pad);
        int y0 = clamp_y(box.min_y - pad);
        int y1 = clamp_y(box.max_y + pad);
        for (int y = y0; y <= y1; ++y) {
            int row = y * nx_;
            for (int x = x0; x <= x1; ++x) {
                auto& vec = cells_[row + x];
                for (size_t k = 0; k < vec.size(); ++k) {
                    if (vec[k] == id) {
                        vec[k] = vec.back();
                        vec.pop_back();
                        break;
                    }
                }
            }
        }
    }

    void query(const AABB& box, double pad, int ignore_id, std::vector<int>& out) {
        out.clear();
        ++cur_stamp_;
        if (cur_stamp_ == 0) {
            std::fill(stamp_.begin(), stamp_.end(), 0);
            cur_stamp_ = 1;
        }
        int x0 = clamp_x(box.min_x - pad);
        int x1 = clamp_x(box.max_x + pad);
        int y0 = clamp_y(box.min_y - pad);
        int y1 = clamp_y(box.max_y + pad);
        for (int y = y0; y <= y1; ++y) {
            int row = y * nx_;
            for (int x = x0; x <= x1; ++x) {
                for (int id : cells_[row + x]) {
                    if (id == ignore_id) continue;
                    if (stamp_[id] != cur_stamp_) {
                        stamp_[id] = cur_stamp_;
                        out.push_back(id);
                    }
                }
            }
        }
    }
};

} // namespace nest
