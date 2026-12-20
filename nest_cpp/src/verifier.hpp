#pragma once

#include "geometry.hpp"
#include "json_io.hpp"
#include "types.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <map>
#include <string>
#include <vector>

namespace nest {

struct VerifyReport {
    bool valid = false;
    int n_kits = 0;
    double wa_mm2 = 0.0;
    double utilization = 0.0;
    double elapsed_ms = 0.0;
    std::string error;
};

// Approximate self-check for the native search. R0.7 admission is external.
// - Parse serialized JSON placements
// - Check complete kit quotas per set_id
// - Least-squares rigid fit (mean + complex rotation), residual <= 1e-6 mm
// - Wall checks on fitted solid within [-1e-6, L+1e-6] x [-1e-6, W+1e-6]
// - Pairwise solid Euclidean gap >= 1.0 - 1e-6 mm (sweep-and-prune + exact)
inline VerifyReport verify_json_output(const Problem& prob, const std::string& raw_json,
                                       std::chrono::steady_clock::time_point deadline) {
    auto t0 = std::chrono::steady_clock::now();
    VerifyReport rep;
    double sheet_area = static_cast<double>(prob.L) * static_cast<double>(prob.W);
    rep.wa_mm2 = sheet_area;

    auto finish = [&](bool ok, int n, const std::string& err) {
        auto t1 = std::chrono::steady_clock::now();
        rep.elapsed_ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
        rep.valid = ok;
        rep.n_kits = ok ? n : 0;
        rep.wa_mm2 = sheet_area - rep.n_kits * prob.kit_area;
        rep.utilization = (sheet_area > 0.0) ? (rep.n_kits * prob.kit_area / sheet_area) : 0.0;
        rep.error = err;
        return rep;
    };

    JsonValue root;
    try {
        JsonParser parser(raw_json);
        root = parser.parse();
    } catch (const std::exception& e) {
        return finish(false, 0, std::string("JSON parse error: ") + e.what());
    }

    if (root.type != JsonValue::OBJ || !root.has("placements") ||
        root.at("placements").type != JsonValue::ARR) {
        return finish(false, 0, "Expected JSON object with placements array");
    }

    std::map<std::string, int> id_to_type;
    for (size_t i = 0; i < prob.pieces.size(); ++i) {
        id_to_type[prob.pieces[i].id] = static_cast<int>(i);
    }

    struct Solid {
        bool is_circle = false;
        double radius = 0.0;
        Vec2 center;
        std::vector<Vec2> verts;
        AABB box;
    };

    const auto& recs = root.at("placements").arr;
    std::vector<Solid> solids;
    solids.reserve(recs.size());
    std::map<int, std::vector<int>> set_counts;

    const double EPS = CHECKER_EPS;
    const double GAP_MIN = prob.gap - EPS;
    const double GAP_MIN2 = GAP_MIN * GAP_MIN;

    for (size_t idx = 0; idx < recs.size(); ++idx) {
        if (std::chrono::steady_clock::now() >= deadline) return finish(false, 0, "self-check cutoff");
        const auto& r = recs[idx];
        if (r.type != JsonValue::OBJ || !r.has("set_id") || !r.has("piece_id")) {
            return finish(false, 0, "Missing set_id or piece_id");
        }
        int set_id = static_cast<int>(std::llround(r.at("set_id").nval));
        const std::string& pid = r.at("piece_id").sval;
        auto it = id_to_type.find(pid);
        if (it == id_to_type.end()) {
            return finish(false, 0, "Unknown piece_id: " + pid);
        }
        int ti = it->second;
        const PieceType& pt = prob.pieces[ti];

        auto& cnts = set_counts[set_id];
        if (cnts.empty()) cnts.assign(prob.pieces.size(), 0);
        cnts[ti]++;
        if (cnts[ti] > pt.quantity) {
            return finish(false, 0, "Kit exceeds quota for piece " + pid);
        }

        Solid s;
        if (pt.is_circle) {
            if (!r.has("center") || r.at("center").arr.size() != 2) {
                return finish(false, 0, "Invalid circle center");
            }
            s.is_circle = true;
            s.radius = static_cast<double>(pt.radius);
            s.center = Vec2(r.at("center").arr[0].nval, r.at("center").arr[1].nval);
            s.box = AABB(s.center.x - s.radius, s.center.y - s.radius,
                         s.center.x + s.radius, s.center.y + s.radius);
        } else {
            if (!r.has("vertices") || r.at("vertices").arr.size() != pt.vertices.size()) {
                return finish(false, 0, "Wrong vertex count for piece " + pid);
            }
            const auto& arr = r.at("vertices").arr;
            size_t m = arr.size();
            std::vector<Vec2> sub(m);
            double qx = 0.0, qy = 0.0;
            for (size_t k = 0; k < m; ++k) {
                sub[k] = Vec2(arr[k].arr[0].nval, arr[k].arr[1].nval);
                qx += sub[k].x;
                qy += sub[k].y;
            }
            qx /= m;
            qy /= m;

            double u = 0.0, v = 0.0;
            for (size_t k = 0; k < m; ++k) {
                const Vec2& loc = pt.local_verts[k];
                u += loc.x * sub[k].x + loc.y * sub[k].y;
                v += loc.x * sub[k].y - loc.y * sub[k].x;
            }
            double norm = std::hypot(u, v);
            if (norm <= 0.0) {
                return finish(false, 0, "Degenerate rigid fit");
            }
            double c = u / norm;
            double sn = v / norm;

            s.verts.resize(m);
            for (size_t k = 0; k < m; ++k) {
                Vec2 rot = rotate_cs(pt.local_verts[k], c, sn);
                Vec2 fit(qx + rot.x, qy + rot.y);
                if (dist2(fit, sub[k]) > EPS * EPS) {
                    return finish(false, 0, "Rigid fit residual exceeds epsilon");
                }
                s.verts[k] = fit;
                s.box.expand(fit);
            }
        }

        // Wall check on fitted solid
        if (s.box.min_x < -EPS || s.box.min_y < -EPS ||
            s.box.max_x > prob.L + EPS || s.box.max_y > prob.W + EPS) {
            return finish(false, 0, "Placement outside sheet wall tolerance");
        }
        solids.push_back(std::move(s));
    }

    // Check every kit is complete
    for (const auto& kv : set_counts) {
        for (size_t t = 0; t < prob.pieces.size(); ++t) {
            if (kv.second[t] != prob.pieces[t].quantity) {
                return finish(false, 0, "Incomplete kit");
            }
        }
    }

    // Sweep-and-prune on X-axis + exact gap check
    std::vector<size_t> order(solids.size());
    for (size_t i = 0; i < solids.size(); ++i) order[i] = i;
    std::sort(order.begin(), order.end(), [&](size_t a, size_t b) {
        return solids[a].box.min_x < solids[b].box.min_x;
    });

    for (size_t i = 0; i < order.size(); ++i) {
        if (std::chrono::steady_clock::now() >= deadline) return finish(false, 0, "self-check cutoff");
        const Solid& a = solids[order[i]];
        for (size_t j = i + 1; j < order.size(); ++j) {
            const Solid& b = solids[order[j]];
            if (b.box.min_x - a.box.max_x >= GAP_MIN) break;
            if (a.box.min_y - b.box.max_y >= GAP_MIN || b.box.min_y - a.box.max_y >= GAP_MIN) {
                continue;
            }

            bool bad = false;
            if (a.is_circle && b.is_circle) {
                double thr = a.radius + b.radius + GAP_MIN;
                bad = dist2(a.center, b.center) < thr * thr;
            } else if (a.is_circle || b.is_circle) {
                const Solid& cir = a.is_circle ? a : b;
                const Solid& pol = a.is_circle ? b : a;
                double thr = cir.radius + GAP_MIN;
                bad = point_poly_dist2(cir.center, pol.verts) < thr * thr;
            } else {
                if (point_in_polygon(a.verts[0], b.verts) || point_in_polygon(b.verts[0], a.verts)) {
                    bad = true;
                } else {
                    size_t na = a.verts.size();
                    size_t nb = b.verts.size();
                    for (size_t ei = 0, pi = na - 1; ei < na && !bad; pi = ei++) {
                        const Vec2& p1 = a.verts[pi];
                        const Vec2& p2 = a.verts[ei];
                        double ax0 = std::min(p1.x, p2.x) - GAP_MIN;
                        double ax1 = std::max(p1.x, p2.x) + GAP_MIN;
                        double ay0 = std::min(p1.y, p2.y) - GAP_MIN;
                        double ay1 = std::max(p1.y, p2.y) + GAP_MIN;
                        for (size_t ej = 0, pj = nb - 1; ej < nb; pj = ej++) {
                            const Vec2& q1 = b.verts[pj];
                            const Vec2& q2 = b.verts[ej];
                            if (std::max(q1.x, q2.x) <= ax0 || std::min(q1.x, q2.x) >= ax1 ||
                                std::max(q1.y, q2.y) <= ay0 || std::min(q1.y, q2.y) >= ay1) {
                                continue;
                            }
                            if (seg_seg_dist2(p1, p2, q1, q2) < GAP_MIN2) {
                                bad = true;
                                break;
                            }
                        }
                    }
                }
            }
            if (bad) {
                return finish(false, 0, "Pairwise gap violation below 1 - epsilon");
            }
        }
    }

    return finish(true, static_cast<int>(set_counts.size()), "");
}

} // namespace nest
