#pragma once

#include "geometry.hpp"
#include "json_io.hpp"
#include "preprocess.hpp"
#include "types.hpp"
#include "verifier.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <string>
#include <vector>

namespace nest {

struct SolveStats {
    int best_n = 0;
    double best_wa_mm2 = 0.0;
    double elapsed_seconds = 0.0;
    int blf_successes = 0;
    int gls_successes = 0;
    int verify_calls = 0;
    double total_verify_ms = 0.0;
    std::string stop_reason;
};

struct SolveResult {
    int n_kits = 0;
    std::vector<Pose> poses;
    std::string json_output = "{\"placements\":[]}";
    SolveStats stats;
};

class NestSolver {
    const Problem& prob_;
    std::mt19937_64 rng_;
    double req_gap_;
    double wall_margin_;
    double grid_cell_;

    using Clock = std::chrono::steady_clock;

    static double sec_since(Clock::time_point t0) {
        return std::chrono::duration<double>(Clock::now() - t0).count();
    }

    // Compute valid centroid range [min_cx, max_cx] x [min_cy, max_cy] for a piece at angle theta.
    bool valid_centroid_box(int type_idx, double theta,
                            double& min_cx, double& max_cx,
                            double& min_cy, double& max_cy,
                            double sheet_L = -1.0) const {
        double eff_L = (sheet_L > 0.0) ? sheet_L : static_cast<double>(prob_.L);
        const PieceType& pt = prob_.pieces[type_idx];
        if (pt.is_circle) {
            double r = static_cast<double>(pt.radius) + wall_margin_;
            min_cx = r; max_cx = eff_L - r;
            min_cy = r; max_cy = prob_.W - r;
            return (min_cx <= max_cx && min_cy <= max_cy);
        }
        double c = std::cos(theta);
        double s = std::sin(theta);
        double lx0 = 1e30, ly0 = 1e30, lx1 = -1e30, ly1 = -1e30;
        for (const auto& v : pt.local_verts) {
            double rx = c * v.x - s * v.y;
            double ry = s * v.x + c * v.y;
            if (rx < lx0) lx0 = rx;
            if (ry < ly0) ly0 = ry;
            if (rx > lx1) lx1 = rx;
            if (ry > ly1) ly1 = ry;
        }
        min_cx = wall_margin_ - lx0;
        max_cx = (eff_L - wall_margin_) - lx1;
        min_cy = wall_margin_ - ly0;
        max_cy = (prob_.W - wall_margin_) - ly1;
        return (min_cx <= max_cx && min_cy <= max_cy);
    }

    bool clamp_pose_to_sheet(Pose& pose, double sheet_L = -1.0) const {
        double x0, x1, y0, y1;
        if (!valid_centroid_box(pose.type_index, pose.theta, x0, x1, y0, y1, sheet_L)) return false;
        if (pose.cx < x0) pose.cx = x0;
        if (pose.cx > x1) pose.cx = x1;
        if (pose.cy < y0) pose.cy = y0;
        if (pose.cy > y1) pose.cy = y1;
        return true;
    }

    double rand_uniform(double a, double b) {
        std::uniform_real_distribution<double> dist(a, b);
        return dist(rng_);
    }

    int rand_int(int lo, int hi) {
        std::uniform_int_distribution<int> dist(lo, hi);
        return dist(rng_);
    }

    static void thin_anchors(std::vector<double>& anchors, double spacing) {
        std::sort(anchors.begin(), anchors.end());
        size_t retained = 0;
        for (double value : anchors) {
            if (retained == 0 || value - anchors[retained - 1] >= spacing) {
                anchors[retained++] = value;
            }
        }
        anchors.resize(retained);
    }

    const PairMotif* find_motif(int type_idx) const {
        for (const auto& m : prob_.motifs) {
            if (m.type_index == type_idx) return &m;
        }
        return nullptr;
    }

    // Check if candidate collides with any placed piece in spatial grid.
    bool collides_any(const TransformedPiece& cand,
                      const std::vector<TransformedPiece>& placed,
                      SpatialGrid& grid,
                      std::vector<int>& neigh,
                      int ignore_id = -1) const {
        if (wall_violation(cand, prob_.L, prob_.W, wall_margin_) > 0.0) return true;
        grid.query(cand.box, req_gap_, ignore_id, neigh);
        for (int idx : neigh) {
            if (pieces_collide(cand, placed[idx], req_gap_)) return true;
        }
        return false;
    }

    // Slide a valid placed piece tightly toward walls (left-first or down-first for concave pockets).
    void slide_bottom_left(TransformedPiece& tp,
                           const std::vector<TransformedPiece>& placed,
                           SpatialGrid& grid,
                           std::vector<int>& neigh,
                           int ignore_id,
                           bool fast_mode,
                           bool down_first,
                           Clock::time_point deadline) const {
        static const double STEPS_FULL[] = {32.0, 12.0, 4.0, 1.0, 0.25};
        static const double STEPS_FAST[] = {32.0, 8.0, 2.0};
        const double* steps = fast_mode ? STEPS_FAST : STEPS_FULL;
        int n_steps = fast_mode ? 3 : 5;
        int passes = fast_mode ? 1 : 2;

        TransformedPiece trial;
        auto slide_dir = [&](double dx, double dy) {
            while (Clock::now() < deadline) {
                translate_piece(tp, dx, dy, trial);
                if (!collides_any(trial, placed, grid, neigh, ignore_id)) {
                    tp.pose = trial.pose;
                    tp.box = trial.box;
                    tp.verts.swap(trial.verts);
                    tp.edge_chunks.swap(trial.edge_chunks);
                    tp.disks.swap(trial.disks);
                } else {
                    break;
                }
            }
        };

        for (int pass = 0; pass < passes; ++pass) {
            for (int si = 0; si < n_steps; ++si) {
                if (Clock::now() >= deadline) return;
                double st = steps[si];
                if (down_first) {
                    slide_dir(0.0, -st);
                    slide_dir(-st, 0.0);
                } else {
                    slide_dir(-st, 0.0);
                    slide_dir(0.0, -st);
                }
            }
        }
    }

    // Compact a valid layout tightly toward the left/bottom walls (time-bounded to 0.25s).
    void compact_layout_left(std::vector<Pose>& poses, double& out_max_x, Clock::time_point deadline) const {
        out_max_x = 0.0;
        if (poses.empty()) return;
        auto cap_deadline = std::min(deadline, Clock::now() + std::chrono::milliseconds(250));
        int n = static_cast<int>(poses.size());
        std::vector<TransformedPiece> placed(n);
        SpatialGrid grid;
        grid.init(prob_.L, prob_.W, grid_cell_, n + 4);
        for (int i = 0; i < n; ++i) {
            if (Clock::now() >= cap_deadline) {
                out_max_x = prob_.L;
                return;
            }
            transform_piece(prob_.pieces[poses[i].type_index], poses[i], placed[i]);
            grid.insert(i, placed[i].box, req_gap_);
        }
        std::vector<int> order(n);
        std::iota(order.begin(), order.end(), 0);
        std::sort(order.begin(), order.end(), [&](int a, int b) {
            const auto& first = placed[a].box;
            const auto& second = placed[b].box;
            double first_column = std::floor(first.min_x);
            double second_column = std::floor(second.min_x);
            if (first_column != second_column) return first_column < second_column;
            if (first.min_y != second.min_y) return first.min_y < second.min_y;
            return a < b;
        });

        std::vector<int> neigh;
        neigh.reserve(64);
        for (int idx : order) {
            if (Clock::now() >= cap_deadline) break;
            TransformedPiece cur = placed[idx];
            slide_bottom_left(cur, placed, grid, neigh, idx, true, false, cap_deadline);
            if (std::fabs(cur.pose.cx - placed[idx].pose.cx) > 1e-6 ||
                std::fabs(cur.pose.cy - placed[idx].pose.cy) > 1e-6) {
                grid.remove(idx, placed[idx].box, req_gap_);
                placed[idx] = cur;
                grid.insert(idx, placed[idx].box, req_gap_);
            }
        }
        for (int i = 0; i < n; ++i) {
            poses[i] = placed[i].pose;
            if (placed[i].box.max_x > out_max_x) out_max_x = placed[i].box.max_x;
        }
    }

    // -------------------------------------------------------------------------
    // Phase 1: Fast Bottom-Left-Fill (BLF) + Pairwise Motif Construction
    // -------------------------------------------------------------------------
    bool construct_blf(int target_k, int strategy, Clock::time_point deadline,
                       std::vector<Pose>& out_placed,
                       std::vector<int>& out_unplaced_types) {
        out_placed.clear();
        out_unplaced_types.clear();

        int total_items = target_k * prob_.kit_piece_count;
        std::vector<int> remaining(prob_.pieces.size(), 0);
        for (size_t t = 0; t < prob_.pieces.size(); ++t) {
            remaining[t] = target_k * prob_.pieces[t].quantity;
        }

        // Order piece types according to diverse strategies (v0.4: 8 strategies)
        int strat_mod = strategy % 8;
        std::vector<int> type_order(prob_.pieces.size());
        std::iota(type_order.begin(), type_order.end(), 0);
        if (strat_mod == 0 || strat_mod == 1) {
            std::sort(type_order.begin(), type_order.end(), [&](int a, int b) {
                return prob_.pieces[a].area > prob_.pieces[b].area;
            });
        } else if (strat_mod == 2) {
            std::sort(type_order.begin(), type_order.end(), [&](int a, int b) {
                return prob_.pieces[a].bounding_radius > prob_.pieces[b].bounding_radius;
            });
        } else if (strat_mod == 3) {
            // Total area per kit (quantity * area) descending
            std::sort(type_order.begin(), type_order.end(), [&](int a, int b) {
                return prob_.pieces[a].area * prob_.pieces[a].quantity >
                       prob_.pieces[b].area * prob_.pieces[b].quantity;
            });
        } else if (strat_mod == 4) {
            // Area-weighted strong jitter
            std::vector<double> key(prob_.pieces.size());
            for (size_t t = 0; t < prob_.pieces.size(); ++t) {
                key[t] = prob_.pieces[t].area * rand_uniform(0.50, 1.50);
            }
            std::sort(type_order.begin(), type_order.end(), [&](int a, int b) {
                return key[a] > key[b];
            });
        } else if (strat_mod == 5) {
            // Radius-weighted jitter
            std::vector<double> key(prob_.pieces.size());
            for (size_t t = 0; t < prob_.pieces.size(); ++t) {
                key[t] = prob_.pieces[t].bounding_radius * rand_uniform(0.65, 1.35);
            }
            std::sort(type_order.begin(), type_order.end(), [&](int a, int b) {
                return key[a] > key[b];
            });
        } else {
            // Gentle area-biased jitter (keeps big pieces early while exploring new combinations)
            std::vector<double> key(prob_.pieces.size());
            for (size_t t = 0; t < prob_.pieces.size(); ++t) {
                key[t] = prob_.pieces[t].area * rand_uniform(0.75, 1.25);
            }
            std::sort(type_order.begin(), type_order.end(), [&](int a, int b) {
                return key[a] > key[b];
            });
        }

        // Vary Y-tiebreak weight and slide direction across strategies (v0.6)
        static const double Y_WEIGHTS[8] = {0.12, 0.04, 0.05, 0.22, 0.08, 0.18, 0.01, 0.14};
        double y_weight = Y_WEIGHTS[strat_mod];
        bool down_first = (strat_mod == 2 || strat_mod == 5 || strat_mod == 7);
        bool prefer_top = (strat_mod == 4 || strat_mod == 6);

        SpatialGrid grid;
        grid.init(prob_.L, prob_.W, grid_cell_, total_items + 4);
        std::vector<TransformedPiece> placed;
        placed.reserve(total_items);
        std::vector<int> neigh;
        neigh.reserve(64);

        auto try_place_single = [&](int ti) -> bool {
            const PieceType& pt = prob_.pieces[ti];
            bool found = false;
            double best_score = 1e30;
            TransformedPiece best_tp;
            TransformedPiece cand;

            // Limit angles for speed during BLF (top 4 cardinal/OBB angles, or 6 on deeper strategies)
            size_t max_ang = std::min<size_t>(pt.candidate_angles.size(), (strat_mod <= 1 || strat_mod == 6) ? 4 : 6);

            // Build candidate X and Y anchor coordinates from sheet walls + placed AABBs
            std::vector<double> xs;
            std::vector<double> ys;
            xs.reserve(placed.size() + 32);
            ys.reserve(placed.size() + 16);
            xs.push_back(0.0);
            ys.push_back(0.0);

            double max_x_used = 0.0;
            for (const auto& pl : placed) {
                xs.push_back(pl.box.max_x + req_gap_);
                ys.push_back(pl.box.max_y + req_gap_);
                if (pl.box.max_x > max_x_used) max_x_used = pl.box.max_x;
            }
            // Add a few coarse X probes in case of concave pockets / gaps
            double step_x = std::max(80.0, pt.bounding_radius * 0.9);
            for (double gx = 0.0; gx <= std::min<double>(prob_.L, max_x_used + step_x); gx += step_x) {
                xs.push_back(gx);
            }

            thin_anchors(xs, 2.0);
            thin_anchors(ys, 2.0);

            // Cap anchor lists for high piece counts (keep BLF ultra-fast: 48x28)
            if (xs.size() > 48) {
                std::vector<double> sub;
                sub.reserve(48);
                for (size_t i = 0; i < 48; ++i) {
                    sub.push_back(xs[(i * (xs.size() - 1)) / 47]);
                }
                xs.swap(sub);
            }
            if (ys.size() > 28) {
                std::vector<double> sub;
                sub.reserve(28);
                for (size_t i = 0; i < 28; ++i) {
                    sub.push_back(ys[(i * (ys.size() - 1)) / 27]);
                }
                ys.swap(sub);
            }

            TransformedPiece rot_base;
            for (size_t ai = 0; ai < max_ang; ++ai) {
                if (Clock::now() >= deadline) break;
                double th = pt.candidate_angles[ai];
                double x0, x1, y0, y1;
                if (!valid_centroid_box(ti, th, x0, x1, y0, y1)) continue;

                // Rotate ONCE per angle, then only translate (cx, cy) inside the inner loop!
                transform_piece(pt, Pose(ti, 0.0, 0.0, th), rot_base);
                double off_x = -rot_base.box.min_x;
                double off_y = -rot_base.box.min_y;
                double bw = rot_base.box.width();
                double bh = rot_base.box.height();
                double top_y = std::max(0.0, static_cast<double>(prob_.W) - bh - wall_margin_);

                for (double ax : xs) {
                    if (Clock::now() >= deadline) break;
                    if (found && ax + bw > best_score) break;
                    double cx = ax + off_x;
                    if (cx < x0) cx = x0;
                    if (cx > x1) continue;

                    // Test all Y anchors PLUS top-wall flush anchor (reclaims wasted top edge!)
                    for (size_t yi = 0; yi <= ys.size(); ++yi) {
                        if (Clock::now() >= deadline) break;
                        double ay = (yi < ys.size()) ? ys[yi] : top_y;
                        double cy = ay + off_y;
                        if (cy < y0) cy = y0;
                        if (cy > y1) continue;

                        double max_x_est = rot_base.box.max_x + cx;
                        double max_y_est = rot_base.box.max_y + cy;
                        double sc = prefer_top
                            ? (max_x_est + y_weight * (prob_.W - (rot_base.box.min_y + cy)))
                            : (max_x_est + y_weight * max_y_est);
                        if (found && sc >= best_score) continue;

                        AABB est_box(rot_base.box.min_x + cx, rot_base.box.min_y + cy, max_x_est, max_y_est);
                        if (est_box.min_x < wall_margin_ || est_box.min_y < wall_margin_ ||
                            est_box.max_x > prob_.L - wall_margin_ || est_box.max_y > prob_.W - wall_margin_) {
                            continue;
                        }
                        grid.query(est_box, req_gap_, -1, neigh);
                        bool hit = false;
                        if (!neigh.empty()) {
                            bool any_aabb = false;
                            for (int idx : neigh) {
                                if (est_box.overlaps_gap(placed[idx].box, req_gap_)) {
                                    any_aabb = true;
                                    break;
                                }
                            }
                            if (any_aabb) {
                                translate_piece(rot_base, cx, cy, cand);
                                for (int idx : neigh) {
                                    if (pieces_collide(cand, placed[idx], req_gap_)) {
                                        hit = true;
                                        break;
                                    }
                                }
                            } else {
                                translate_piece(rot_base, cx, cy, cand);
                            }
                        } else {
                            translate_piece(rot_base, cx, cy, cand);
                        }
                        if (!hit) {
                            best_score = sc;
                            best_tp = cand;
                            found = true;
                            if (!prefer_top && yi < ys.size()) break; // Lowest Y for this X found
                        }
                    }
                }
            }

            if (found) {
                slide_bottom_left(best_tp, placed, grid, neigh, -1, false, down_first, deadline);
                int id = static_cast<int>(placed.size());
                grid.insert(id, best_tp.box, req_gap_);
                placed.push_back(best_tp);
                return true;
            }
            return false;
        };

        auto try_place_motif = [&](int ti, const PairMotif& m) -> bool {
            const PieceType& pt = prob_.pieces[ti];
            TransformedPiece t1, t2;
            transform_piece(pt, Pose(ti, 0.0, 0.0, m.theta1), t1);
            transform_piece(pt, Pose(ti, m.dx, m.dy, m.theta2), t2);
            AABB comb = t1.box;
            comb.expand(Vec2(t2.box.min_x, t2.box.min_y));
            comb.expand(Vec2(t2.box.max_x, t2.box.max_y));
            double off_x = -comb.min_x + wall_margin_;
            double off_y = -comb.min_y + wall_margin_;
            double pw = comb.width();
            double ph = comb.height();
            if (pw + 2 * wall_margin_ > prob_.L || ph + 2 * wall_margin_ > prob_.W) return false;

            std::vector<double> xs = {0.0};
            std::vector<double> ys = {0.0};
            for (const auto& pl : placed) {
                xs.push_back(pl.box.max_x + req_gap_);
                ys.push_back(pl.box.max_y + req_gap_);
            }
            thin_anchors(xs, 4.0);
            thin_anchors(ys, 4.0);

            for (double ax : xs) {
                if (ax + pw + wall_margin_ > prob_.L) break;
                for (double ay : ys) {
                    if (Clock::now() >= deadline) return false;
                    if (ay + ph + wall_margin_ > prob_.W) break;
                    double cx1 = ax + off_x;
                    double cy1 = ay + off_y;
                    transform_piece(pt, Pose(ti, cx1, cy1, m.theta1), t1);
                    if (collides_any(t1, placed, grid, neigh)) continue;
                    transform_piece(pt, Pose(ti, cx1 + m.dx, cy1 + m.dy, m.theta2), t2);
                    if (collides_any(t2, placed, grid, neigh)) continue;

                    int id1 = static_cast<int>(placed.size());
                    grid.insert(id1, t1.box, req_gap_);
                    placed.push_back(t1);
                    int id2 = static_cast<int>(placed.size());
                    grid.insert(id2, t2.box, req_gap_);
                    placed.push_back(t2);
                    return true;
                }
            }
            return false;
        };

        // Interleave placing copies of types in priority order (v0.4: also supports kit-by-kit on strat 7)
        bool use_motif = (strat_mod == 0 || strat_mod == 3 || strat_mod == 6);
        if (strat_mod == 7) {
            // Kit-by-kit interleaved placement (packs complete kits tightly together)
            for (int kit = 0; kit < target_k; ++kit) {
                for (int ti : type_order) {
                    int q = prob_.pieces[ti].quantity;
                    for (int c = 0; c < q; ++c) {
                        if (Clock::now() >= deadline) {
                            out_unplaced_types.push_back(ti);
                            remaining[ti]--;
                            continue;
                        }
                        if (try_place_single(ti)) {
                            remaining[ti]--;
                        } else {
                            out_unplaced_types.push_back(ti);
                            remaining[ti]--;
                        }
                    }
                }
            }
        } else {
            for (int ti : type_order) {
                while (remaining[ti] > 0) {
                    if (Clock::now() >= deadline) {
                        while (remaining[ti] > 0) {
                            out_unplaced_types.push_back(ti);
                            remaining[ti]--;
                        }
                        break;
                    }
                    if (use_motif && remaining[ti] >= 2) {
                        const PairMotif* m = find_motif(ti);
                        if (m != nullptr && try_place_motif(ti, *m)) {
                            remaining[ti] -= 2;
                            continue;
                        }
                    }
                    if (try_place_single(ti)) {
                        remaining[ti]--;
                    } else {
                        out_unplaced_types.push_back(ti);
                        remaining[ti]--;
                    }
                }
            }
        }

        out_placed.reserve(placed.size());
        for (const auto& pl : placed) out_placed.push_back(pl.pose);
        return out_unplaced_types.empty();
    }

    // -------------------------------------------------------------------------
    // Phase 2: Sparrow-Style Overlap-Minimization Separator + GLS + Warm LNS
    // -------------------------------------------------------------------------
    bool separate_gls(int target_k,
                      const std::vector<Pose>& seed_placed,
                      const std::vector<int>& missing_types,
                      double open_x_hint,
                      Clock::time_point deadline,
                      std::vector<Pose>& out_solution,
                      double strip_L = -1.0) {
        double eff_L = (strip_L > 0.0) ? strip_L : static_cast<double>(prob_.L);
        int N = static_cast<int>(seed_placed.size() + missing_types.size());
        if (N != target_k * prob_.kit_piece_count) return false;

        std::vector<TransformedPiece> items(N);
        SpatialGrid grid;
        grid.init(eff_L, prob_.W, grid_cell_, N + 4);
        std::vector<int> neigh;
        neigh.reserve(64);
        std::vector<int> affected;
        affected.reserve(128);

        // Flat symmetric GLS weight matrix (float, capped for memory safety)
        const bool use_weights = (N <= 1000);
        std::vector<float> weights(use_weights ? static_cast<size_t>(N) * N : 0, 1.0f);
        auto get_w = [&](int a, int b) -> float {
            return use_weights ? weights[static_cast<size_t>(a) * N + b] : 1.0f;
        };
        auto set_w = [&](int a, int b, float v) {
            if (use_weights) {
                weights[static_cast<size_t>(a) * N + b] = v;
                weights[static_cast<size_t>(b) * N + a] = v;
            }
        };

        auto eval_cand = [&](int ignore_id, const TransformedPiece& cand,
                             bool weighted, double cutoff,
                             double& raw_out) -> double {
            double wpen = wall_violation(cand, eff_L, prob_.W, wall_margin_);
            if (wpen > 0.0) {
                raw_out = wpen * 10.0;
                return wpen * 1000.0;
            }
            grid.query(cand.box, req_gap_, ignore_id, neigh);
            double wsum = 0.0;
            double rsum = 0.0;
            for (int j : neigh) {
                double e = pair_penetration_loss(cand, items[j], req_gap_);
                if (e > 0.0) {
                    rsum += e;
                    wsum += weighted ? (static_cast<double>(get_w(ignore_id, j)) * e) : e;
                    if (wsum >= cutoff) {
                        raw_out = rsum;
                        return wsum;
                    }
                }
            }
            raw_out = rsum;
            return wsum;
        };

        auto eval_cand_fast = [&](int ignore_id, const TransformedPiece& cand,
                                  bool weighted, double cutoff) -> double {
            double wpen = wall_violation(cand, eff_L, prob_.W, wall_margin_);
            if (wpen > 0.0) return wpen * 1000.0;
            grid.query(cand.box, req_gap_, ignore_id, neigh);
            double wsum = 0.0;
            for (int j : neigh) {
                double e = pair_fast_loss(cand, items[j], req_gap_);
                if (e > 0.0) {
                    wsum += weighted ? (static_cast<double>(get_w(ignore_id, j)) * e) : e;
                    if (wsum >= cutoff) return wsum;
                }
            }
            return wsum;
        };

        // 1. Place seed items first
        int count_placed = 0;
        for (const auto& p : seed_placed) {
            if (Clock::now() >= deadline) return false;
            Pose cp = p;
            if (!clamp_pose_to_sheet(cp, eff_L)) return false;
            transform_piece(prob_.pieces[cp.type_index], cp, items[count_placed]);
            grid.insert(count_placed, items[count_placed].box, req_gap_);
            count_placed++;
        }

        // 2. Drop missing items (largest first) biased toward open right zone if compacted
        std::vector<int> sorted_missing = missing_types;
        std::sort(sorted_missing.begin(), sorted_missing.end(), [&](int a, int b) {
            return prob_.pieces[a].area > prob_.pieces[b].area;
        });

        TransformedPiece cand;
        for (int ti : sorted_missing) {
            if (Clock::now() >= deadline) return false;
            const PieceType& pt = prob_.pieces[ti];
            double best_loss = 1e30;
            TransformedPiece best_tp;
            bool any_ok = false;

            for (int s = 0; s < 32; ++s) {
                double th = pt.candidate_angles[s % pt.candidate_angles.size()];
                double x0, x1, y0, y1;
                if (!valid_centroid_box(ti, th, x0, x1, y0, y1, eff_L)) continue;
                double cx;
                if (open_x_hint > 0.0 && open_x_hint < x1 && s < 20) {
                    double rx0 = std::max(x0, open_x_hint - 200.0);
                    cx = rand_uniform(rx0, x1);
                } else {
                    cx = rand_uniform(x0, x1);
                }
                double cy = rand_uniform(y0, y1);
                transform_piece(pt, Pose(ti, cx, cy, th), cand);
                double raw = 0.0;
                double loss = eval_cand(count_placed, cand, false, best_loss, raw);
                if (!any_ok || loss < best_loss) {
                    best_loss = loss;
                    best_tp = cand;
                    any_ok = true;
                    if (loss == 0.0) break;
                }
            }
            if (!any_ok) return false;
            items[count_placed] = best_tp;
            grid.insert(count_placed, items[count_placed].box, req_gap_);
            count_placed++;
        }

        // Incremental per-item raw loss tracking (O(deg) updates instead of O(N) full rescans!)
        std::vector<double> item_raw_loss(N, 0.0);
        double total_raw = 0.0;
        auto recompute_all_losses = [&]() -> double {
            double total = 0.0;
            for (int i = 0; i < N; ++i) {
                if (Clock::now() >= deadline) {
                    total_raw = std::numeric_limits<double>::infinity();
                    return total_raw;
                }
                double raw = 0.0;
                eval_cand(i, items[i], false, 1e30, raw);
                item_raw_loss[i] = raw;
                total += raw;
            }
            total_raw = 0.5 * total;
            return total_raw;
        };

        auto move_item = [&](int i, const TransformedPiece& next_tp) {
            affected.clear();
            grid.query(items[i].box, req_gap_, i, neigh);
            affected.insert(affected.end(), neigh.begin(), neigh.end());

            grid.remove(i, items[i].box, req_gap_);
            items[i] = next_tp;
            grid.insert(i, items[i].box, req_gap_);

            grid.query(items[i].box, req_gap_, i, neigh);
            affected.insert(affected.end(), neigh.begin(), neigh.end());
            affected.push_back(i);
            std::sort(affected.begin(), affected.end());
            affected.erase(std::unique(affected.begin(), affected.end()), affected.end());

            double delta = 0.0;
            for (int u : affected) {
                double old_r = item_raw_loss[u];
                double new_r = 0.0;
                eval_cand(u, items[u], false, 1e30, new_r);
                item_raw_loss[u] = new_r;
                delta += (new_r - old_r);
            }
            total_raw = std::max(0.0, total_raw + 0.5 * delta);
        };

        // Coordinate Descent continuous local refinement for (cx, cy, theta)
        auto local_refine = [&](int i, TransformedPiece& cur, double& cur_wloss) {
            const PieceType& pt = prob_.pieces[cur.type_index];
            double step_xy = std::max(12.0, std::min(80.0, pt.bounding_radius * 0.35));
            double step_th = pt.is_circle ? 0.0 : 0.16; // ~9 deg
            TransformedPiece trial;

            static const double DIRS[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
            for (int r = 0; r < 5 && cur_wloss > 0.0; ++r) {
                bool improved = false;
                for (int d = 0; d < 4; ++d) {
                    Pose p = cur.pose;
                    p.cx += DIRS[d][0] * step_xy;
                    p.cy += DIRS[d][1] * step_xy;
                    if (!clamp_pose_to_sheet(p, eff_L)) continue;
                    transform_piece(pt, p, trial);
                    double raw = 0.0;
                    double wl = eval_cand(i, trial, true, cur_wloss, raw);
                    if (wl < cur_wloss - 1e-9) {
                        cur = trial;
                        cur_wloss = wl;
                        improved = true;
                        if (cur_wloss == 0.0) return;
                    }
                }
                if (!pt.is_circle && step_th > 0.004) {
                    for (double sgn : {-1.0, 1.0}) {
                        Pose p = cur.pose;
                        p.theta = wrap_angle(p.theta + sgn * step_th);
                        if (!clamp_pose_to_sheet(p, eff_L)) continue;
                        transform_piece(pt, p, trial);
                        double raw = 0.0;
                        double wl = eval_cand(i, trial, true, cur_wloss, raw);
                        if (wl < cur_wloss - 1e-9) {
                            cur = trial;
                            cur_wloss = wl;
                            improved = true;
                            if (cur_wloss == 0.0) return;
                        }
                    }
                }
                if (!improved) {
                    step_xy *= 0.42;
                    step_th *= 0.45;
                }
            }
        };

        recompute_all_losses();
        double best_total_raw = total_raw;
        int stagnant_passes = 0;
        std::vector<int> colliding;
        colliding.reserve(N);

        while (Clock::now() < deadline) {
            if (total_raw <= 1e-12) {
                // Confirm exact zero overlap before returning
                if (recompute_all_losses() <= 1e-12) {
                    out_solution.resize(N);
                    for (int i = 0; i < N; ++i) out_solution[i] = items[i].pose;
                    return true;
                }
            }

            colliding.clear();
            for (int i = 0; i < N; ++i) {
                if (item_raw_loss[i] > 1e-12) colliding.push_back(i);
            }
            if (colliding.empty()) {
                total_raw = recompute_all_losses();
                if (total_raw <= 1e-12) continue;
                for (int i = 0; i < N; ++i) {
                    if (item_raw_loss[i] > 1e-12) colliding.push_back(i);
                }
            }
            std::shuffle(colliding.begin(), colliding.end(), rng_);

            for (int idx_pos = 0; idx_pos < static_cast<int>(colliding.size()); ++idx_pos) {
                if (Clock::now() >= deadline) break;
                int i = colliding[idx_pos];
                const PieceType& pt = prob_.pieces[items[i].type_index];

                double cur_raw = 0.0;
                double cur_wloss = eval_cand(i, items[i], true, 1e30, cur_raw);
                if (cur_raw <= 1e-12) {
                    item_raw_loss[i] = 0.0;
                    continue;
                }

                TransformedPiece best_tp = items[i];
                double best_wloss = cur_wloss;

                // Two-stage Sparrow screening (v0.3):
                // Screen 28 candidates with ultra-fast surrogate disks, then run exact narrowphase
                // only on the top 3 survivors! (10-15x faster on 89-vertex polygons!)
                struct Screened { double fast_score; Pose pose; };
                Screened top3[3] = {{1e30, Pose()}, {1e30, Pose()}, {1e30, Pose()}};
                int n_top = 0;

                auto offer_sample = [&](const Pose& p) {
                    transform_piece(pt, p, cand);
                    double worst_top = (n_top < 3) ? 1e30 : top3[2].fast_score;
                    double fs = eval_cand_fast(i, cand, true, worst_top);
                    if (n_top < 3 || fs < top3[2].fast_score) {
                        int slot = (n_top < 3) ? n_top++ : 2;
                        top3[slot] = {fs, p};
                        for (int k = slot; k > 0 && top3[k].fast_score < top3[k - 1].fast_score; --k) {
                            std::swap(top3[k], top3[k - 1]);
                        }
                    }
                };

                // 0. Vector-Push Separation (v0.5): push piece i directly away from colliding neighbors
                double push_x = 0.0, push_y = 0.0;
                grid.query(items[i].box, req_gap_, i, neigh);
                for (int j : neigh) {
                    double e = pair_penetration_loss(items[i], items[j], req_gap_);
                    if (e > 0.0) {
                        double dx = items[i].pose.cx - items[j].pose.cx;
                        double dy = items[i].pose.cy - items[j].pose.cy;
                        double len = std::hypot(dx, dy);
                        double w = static_cast<double>(get_w(i, j)) * e;
                        if (len > 1e-6) {
                            push_x += (dx / len) * w;
                            push_y += (dy / len) * w;
                        } else {
                            push_x += rand_uniform(-1.0, 1.0) * w;
                            push_y += rand_uniform(-1.0, 1.0) * w;
                        }
                    }
                }
                double plen = std::hypot(push_x, push_y);
                if (plen > 1e-9) {
                    double ux = push_x / plen;
                    double uy = push_y / plen;
                    static const double PUSH_STEPS[4] = {4.0, 14.0, 40.0, 95.0};
                    for (double ps : PUSH_STEPS) {
                        Pose p = items[i].pose;
                        p.cx += ux * ps;
                        p.cy += uy * ps;
                        if (clamp_pose_to_sheet(p, eff_L)) offer_sample(p);
                    }
                }

                // 1. Local neighborhood samples (tighter radius when near-feasible)
                double local_r = (cur_raw < 15.0)
                    ? std::max(18.0, pt.bounding_radius * 0.25)
                    : std::max(40.0, pt.bounding_radius * 0.8);
                for (int s = 0; s < 12; ++s) {
                    Pose p = items[i].pose;
                    p.cx += rand_uniform(-local_r, local_r);
                    p.cy += rand_uniform(-local_r, local_r);
                    if (!pt.is_circle) {
                        if (s < 6) {
                            // Prefer cardinal angles {0, 90, 180, 270} for tight packing & web checker compatibility
                            size_t cap = std::min<size_t>(4, pt.candidate_angles.size());
                            p.theta = pt.candidate_angles[rand_int(0, static_cast<int>(cap) - 1)];
                        } else if (s < 10) {
                            p.theta = pt.candidate_angles[rand_int(0, static_cast<int>(pt.candidate_angles.size()) - 1)];
                        }
                    }
                    if (!clamp_pose_to_sheet(p, eff_L)) continue;
                    offer_sample(p);
                }

                // 2. Global teleport samples across the sheet (escapes crowded regions)
                for (int s = 0; s < 12; ++s) {
                    size_t cap = std::min<size_t>(4, pt.candidate_angles.size());
                    double th = pt.is_circle ? 0.0
                        : ((s < 9) ? pt.candidate_angles[s % cap]
                                   : pt.candidate_angles[s % pt.candidate_angles.size()]);
                    double x0, x1, y0, y1;
                    if (!valid_centroid_box(items[i].type_index, th, x0, x1, y0, y1, eff_L)) continue;
                    Pose p(items[i].type_index, rand_uniform(x0, x1), rand_uniform(y0, y1), th);
                    offer_sample(p);
                }

                // Exact narrowphase evaluation only on the top 3 screened poses
                for (int k = 0; k < n_top && best_wloss > 0.0; ++k) {
                    transform_piece(pt, top3[k].pose, cand);
                    double raw = 0.0;
                    double wl = eval_cand(i, cand, true, best_wloss, raw);
                    if (wl < best_wloss) {
                        best_wloss = wl;
                        best_tp = cand;
                    }
                }

                // 3. Continuous coordinate descent refinement on best candidate
                if (best_wloss > 0.0) {
                    local_refine(i, best_tp, best_wloss);
                }

                if (best_wloss < cur_wloss - 1e-9) {
                    move_item(i, best_tp);
                    if (total_raw <= 1e-12) break;
                }
            }

            if (total_raw < best_total_raw - 1e-6) {
                best_total_raw = total_raw;
                stagnant_passes = 0;
            } else {
                stagnant_passes++;
                // GLS multiplicative weight update + decay (Sparrow §8.1)
                if (use_weights) {
                    double max_e = 0.0;
                    struct PairE { int a, b; double e; };
                    std::vector<PairE> bad_pairs;
                    for (int i = 0; i < N; ++i) {
                        if (Clock::now() >= deadline) return false;
                        if (item_raw_loss[i] <= 1e-12) continue;
                        grid.query(items[i].box, req_gap_, i, neigh);
                        for (int j : neigh) {
                            if (j <= i) continue;
                            double e = pair_penetration_loss(items[i], items[j], req_gap_);
                            if (e > 0.0) {
                                bad_pairs.push_back({i, j, e});
                                if (e > max_e) max_e = e;
                            }
                        }
                    }
                    // Decay existing weights slightly
                    for (auto& w : weights) {
                        if (w > 1.0f) w = std::max(1.0f, w * 0.94f);
                    }
                    if (max_e > 1e-9) {
                        for (const auto& pe : bad_pairs) {
                            float cur = get_w(pe.a, pe.b);
                            float factor = 1.0f + 0.55f * static_cast<float>(pe.e / max_e);
                            set_w(pe.a, pe.b, std::min(40.0f, cur * factor));
                        }
                    }
                }

                // Stagnation escape (v0.5): gentle swap or localized cluster nudge (preserves converged regions)
                if (stagnant_passes >= 6 && !colliding.empty()) {
                    stagnant_passes = 0;
                    if (rand_int(0, 1) == 0 && N >= 2) {
                        int a = colliding[rand_int(0, static_cast<int>(colliding.size()) - 1)];
                        int b = rand_int(0, N - 1);
                        if (a != b) {
                            Pose pa = items[a].pose;
                            Pose pb = items[b].pose;
                            Pose na(pa.type_index, pb.cx, pb.cy, pa.theta);
                            Pose nb(pb.type_index, pa.cx, pa.cy, pb.theta);
                            if (clamp_pose_to_sheet(na, eff_L) && clamp_pose_to_sheet(nb, eff_L)) {
                                TransformedPiece ta, tb;
                                transform_piece(prob_.pieces[na.type_index], na, ta);
                                transform_piece(prob_.pieces[nb.type_index], nb, tb);
                                move_item(a, ta);
                                move_item(b, tb);
                            }
                        }
                    } else {
                        // Gentle localized Ruin-and-Recreate around worst colliding piece
                        int pivot = colliding[0];
                        for (int c : colliding) {
                            if (item_raw_loss[c] > item_raw_loss[pivot]) pivot = c;
                        }
                        grid.query(items[pivot].box, req_gap_ + 120.0, pivot, neigh);
                        std::vector<int> cluster = {pivot};
                        std::shuffle(neigh.begin(), neigh.end(), rng_);
                        for (size_t k = 0; k < std::min<size_t>(neigh.size(), 2); ++k) {
                            cluster.push_back(neigh[k]);
                        }
                        for (int cid : cluster) {
                            const PieceType& pt = prob_.pieces[items[cid].type_index];
                            double best_l = 1e30;
                            TransformedPiece best_c = items[cid];
                            double rad = std::max(140.0, pt.bounding_radius * 1.2);
                            for (int s = 0; s < 16; ++s) {
                                size_t cap = std::min<size_t>(4, pt.candidate_angles.size());
                                double th = pt.is_circle ? 0.0 : pt.candidate_angles[s % cap];
                                Pose p = items[cid].pose;
                                p.theta = th;
                                if (s < 12) {
                                    p.cx += rand_uniform(-rad, rad);
                                    p.cy += rand_uniform(-rad, rad);
                                } else {
                                    double x0, x1, y0, y1;
                                    if (!valid_centroid_box(items[cid].type_index, th, x0, x1, y0, y1, eff_L)) continue;
                                    p.cx = rand_uniform(x0, x1);
                                    p.cy = rand_uniform(y0, y1);
                                }
                                if (!clamp_pose_to_sheet(p, eff_L)) continue;
                                transform_piece(pt, p, cand);
                                double raw = 0.0;
                                double wl = eval_cand(cid, cand, true, best_l, raw);
                                if (wl < best_l) {
                                    best_l = wl;
                                    best_c = cand;
                                    if (best_l == 0.0) break;
                                }
                            }
                            move_item(cid, best_c);
                        }
                    }
                    total_raw = recompute_all_losses();
                }
            }
        }
        return false;
    }

    // Sparrow-style Strip Compression: tighten a valid k-kit layout into a shorter strip L_cap
    // to free clean space on the right before inserting kit k+1.
    bool compress_layout_strip(int cur_k, std::vector<Pose>& poses, double& open_x,
                               double budget_sec, Clock::time_point hard_deadline) {
        if (cur_k <= 0 || poses.empty() || open_x <= prob_.L * 0.78) return false;
        double target_L = std::max(prob_.L * 0.75, open_x * 0.96);
        auto dl = std::min(hard_deadline, Clock::now() +
            std::chrono::milliseconds(static_cast<long long>(budget_sec * 1000.0)));
        std::vector<int> empty_missing;
        std::vector<Pose> compressed;
        if (separate_gls(cur_k, poses, empty_missing, 0.0, dl, compressed, target_L)) {
            poses = std::move(compressed);
            compact_layout_left(poses, open_x, hard_deadline);
            return true;
        }
        return false;
    }

    // Attempt to solve fixed target k within action_deadline.
    bool attempt_target(int target_k,
                        int best_n,
                        const std::vector<Pose>& compacted_best_poses,
                        double compacted_open_x,
                        int attempt_idx,
                        Clock::time_point action_deadline,
                        std::vector<Pose>& out_poses,
                        SolveStats& stats) {
        // 1. Try fast BLF burst (up to 3 diverse tries when hunting best_n + 1),
        //    picking the partial layout with the SMALLEST missing area as GLS seed!
        std::vector<Pose> best_blf_placed;
        std::vector<int> best_blf_missing;
        double best_missing_area = 1e30;
        double rem_now = std::chrono::duration<double>(action_deadline - Clock::now()).count();
        double blf_cap = (target_k * prob_.kit_piece_count > 250) ? 3.2 : 2.2;
        int n_blf_tries = (rem_now >= 8.0 && target_k == best_n + 1) ? 3
                        : ((rem_now >= 4.0 && target_k == best_n + 1) ? 2 : 1);

        for (int bt = 0; bt < n_blf_tries; ++bt) {
            if (Clock::now() >= action_deadline) break;
            double slice_left = std::chrono::duration<double>(action_deadline - Clock::now()).count();
            auto blf_deadline = std::min(action_deadline, Clock::now() + std::chrono::milliseconds(
                static_cast<long long>(std::min(blf_cap, std::max(0.4, slice_left * 0.35)) * 1000.0)
            ));
            std::vector<Pose> blf_placed;
            std::vector<int> blf_missing;
            int strat = (attempt_idx * 3 + bt) % 8;
            if (construct_blf(target_k, strat, blf_deadline, blf_placed, blf_missing)) {
                out_poses = std::move(blf_placed);
                stats.blf_successes++;
                return true;
            }
            double miss_area = 0.0;
            for (int ti : blf_missing) miss_area += prob_.pieces[ti].area;
            if (bt == 0 || miss_area < best_missing_area) {
                best_missing_area = miss_area;
                best_blf_placed.swap(blf_placed);
                best_blf_missing.swap(blf_missing);
            }
        }

        if (Clock::now() >= action_deadline) return false;

        // 2. Choose best starting point for Sparrow GLS Separator:
        //    Pre-compacted Warm-start vs Partial BLF.
        std::vector<Pose> seed;
        std::vector<int> missing;
        double open_x_hint = 0.0;
        bool use_warm = (best_n > 0 && target_k > best_n &&
                         (attempt_idx % 2 == 1 ||
                          static_cast<int>(best_blf_placed.size()) < static_cast<int>(compacted_best_poses.size())));
        if (use_warm) {
            seed = compacted_best_poses;
            open_x_hint = compacted_open_x;
            int add_kits = target_k - best_n;
            for (size_t t = 0; t < prob_.pieces.size(); ++t) {
                int cnt = add_kits * prob_.pieces[t].quantity;
                for (int c = 0; c < cnt; ++c) missing.push_back(static_cast<int>(t));
            }
        } else {
            seed = best_blf_placed;
            missing = best_blf_missing;
        }

        if (separate_gls(target_k, seed, missing, open_x_hint, action_deadline, out_poses)) {
            stats.gls_successes++;
            return true;
        }
        return false;
    }

    bool store_candidate(SolveResult& result, int target, std::vector<Pose>& poses,
                         Clock::time_point deadline, bool verbose) const {
        std::string raw = serialize_placements(prob_, poses, deadline);
        if (raw.empty()) return false;
        VerifyReport report = verify_json_output(prob_, raw, deadline);
        result.stats.verify_calls++;
        result.stats.total_verify_ms += report.elapsed_ms;
        if (!report.valid || report.n_kits != target || Clock::now() >= deadline) {
            if (verbose) std::cerr << "[NestCore] self-check miss for k=" << target << '\n';
            return false;
        }
        result.n_kits = target;
        result.poses = std::move(poses);
        result.json_output = std::move(raw);
        result.stats.best_n = target;
        result.stats.best_wa_mm2 = report.wa_mm2;
        return true;
    }

public:
    NestSolver(const Problem& prob, uint64_t seed)
        : prob_(prob),
          rng_(seed),
          req_gap_(prob.gap + SEARCH_GAP_MARGIN),
          wall_margin_(SEARCH_WALL_MARGIN) {
        // Pick adaptive spatial grid cell size from median bounding radius
        std::vector<double> rs;
        rs.reserve(prob.pieces.size());
        for (const auto& pt : prob.pieces) rs.push_back(pt.bounding_radius);
        std::sort(rs.begin(), rs.end());
        double med = rs.empty() ? 100.0 : rs[rs.size() / 2];
        grid_cell_ = std::max(60.0, std::min(260.0, med * 1.5));
    }

    SolveResult solve_exact(int target, Clock::time_point deadline) {
        SolveResult result;
        auto started = Clock::now();
        const std::vector<Pose> cold;
        int attempt = 0;
        while (target <= prob_.area_upper_bound && Clock::now() < deadline) {
            auto slice = std::min(deadline, Clock::now() + std::chrono::milliseconds(4500));
            std::vector<Pose> poses;
            if (attempt_target(target, 0, cold, 0.0, attempt++, slice, poses, result.stats)
                && store_candidate(result, target, poses, deadline, false)) {
                break;
            }
        }
        result.stats.stop_reason = result.n_kits > 0 ? "target_candidate" : "target_unfilled";
        result.stats.elapsed_seconds = sec_since(started);
        return result;
    }

    SolveResult solve_anytime(Clock::time_point hard_deadline, bool verbose = false) {
        auto started = Clock::now();

        SolveResult res;
        double sheet_area = static_cast<double>(prob_.L) * static_cast<double>(prob_.W);
        res.stats.best_wa_mm2 = sheet_area;

        int U = prob_.area_upper_bound;
        if (U <= 0) {
            res.stats.stop_reason = "upper_bound_zero";
            res.stats.elapsed_seconds = sec_since(started);
            return res;
        }

        // Exact-quota adaptive scan schedule
        int target = 1;
        int soft_miss = -1; // lowest k that failed so far (never a proof of infeasibility!)
        int adjacent_misses = 0;
        int action_id = 0;
        std::vector<Pose> compacted_best;
        double compacted_open_x = 0.0;
        int compressed_at_n = -1;

        while (Clock::now() < hard_deadline) {
            if (res.n_kits >= U) {
                res.stats.stop_reason = "reached_native_quota_limit";
                break;
            }
            if (target <= res.n_kits) target = res.n_kits + 1;
            if (target > U) target = U;

            double rem = std::chrono::duration<double>(hard_deadline - Clock::now()).count();
            if (rem < 0.25) {
                res.stats.stop_reason = "time_limit";
                break;
            }

            // Trigger Sparrow-style Strip Compression once when near-ceiling (util >= 72%) and stuck
            double cur_util = (res.n_kits * prob_.kit_area) / sheet_area;
            if (adjacent_misses == 2 && res.n_kits > 0 && compressed_at_n != res.n_kits &&
                cur_util >= 0.72 && rem > 4.0) {
                compressed_at_n = res.n_kits;
                double before_x = compacted_open_x;
                if (compress_layout_strip(res.n_kits, compacted_best, compacted_open_x,
                                          std::min(1.8, rem * 0.15), hard_deadline)) {
                    if (verbose) {
                        std::cerr << "[NestCore] COMPRESS n=" << res.n_kits
                                  << " max_x: " << before_x << " -> " << compacted_open_x << " mm\n";
                    }
                }
            }

            // Allocate time slice per target attempt (v0.5/v0.6.2: long continuous GLS horizon when near ceiling!)
            double slice = (target == res.n_kits + 1)
                ? std::min(rem, (adjacent_misses >= 3) ? 28.0 : (4.0 * (1.0 + 1.25 * adjacent_misses)))
                : std::min(rem, 4.5);
            auto action_deadline = std::min(hard_deadline, Clock::now() +
                std::chrono::milliseconds(static_cast<long long>(slice * 1000.0)));

            std::vector<Pose> cand_poses;
            bool ok = attempt_target(target, res.n_kits, compacted_best, compacted_open_x, action_id, action_deadline, cand_poses, res.stats);
            action_id++;

            if (ok && store_candidate(res, target, cand_poses, hard_deadline, verbose)) {
                compacted_best = res.poses;
                compact_layout_left(compacted_best, compacted_open_x, hard_deadline);
                adjacent_misses = 0;
                if (soft_miss != -1 && res.n_kits >= soft_miss) soft_miss = -1;
                int step = std::min(4, std::max(1, (U - res.n_kits + 2) / 3));
                if (soft_miss != -1) {
                    step = std::min(step, std::max(1, (soft_miss - res.n_kits) / 2));
                }
                target = std::min(U, res.n_kits + step);
            } else {
                if (target > res.n_kits + 1) {
                    soft_miss = target;
                    target = res.n_kits + (target - res.n_kits) / 2;
                    adjacent_misses = 0;
                } else {
                    adjacent_misses = std::min(6, adjacent_misses + 1);
                }
            }
        }

        if (res.stats.stop_reason.empty()) {
            res.stats.stop_reason = (res.n_kits >= U) ? "reached_native_quota_limit" : "time_limit";
        }
        res.stats.elapsed_seconds = sec_since(started);
        return res;
    }
};

} // namespace nest
