#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

namespace nest {

constexpr double PI = 3.141592653589793238462643383279502884;
constexpr double TAU = 2.0 * PI;

// Safety margins for search vs official checker (checker epsilon = 1e-6 mm)
constexpr double CHECKER_EPS = 1e-6;
constexpr double SEARCH_GAP_MARGIN = 0.002;   // 1.002 mm during search
constexpr double SEARCH_WALL_MARGIN = 0.0005; // 0.0005 mm inset from sheet walls

struct Vec2 {
    double x;
    double y;

    Vec2() : x(0.0), y(0.0) {}
    Vec2(double x_, double y_) : x(x_), y(y_) {}

    Vec2 operator+(const Vec2& o) const { return Vec2(x + o.x, y + o.y); }
    Vec2 operator-(const Vec2& o) const { return Vec2(x - o.x, y - o.y); }
    Vec2 operator*(double s) const { return Vec2(x * s, y * s); }

    double dot(const Vec2& o) const { return x * o.x + y * o.y; }
    double cross(const Vec2& o) const { return x * o.y - y * o.x; }
    double norm2() const { return x * x + y * y; }
    double norm() const { return std::sqrt(x * x + y * y); }
};

inline double dist2(const Vec2& a, const Vec2& b) {
    double dx = a.x - b.x;
    double dy = a.y - b.y;
    return dx * dx + dy * dy;
}

inline double dist(const Vec2& a, const Vec2& b) {
    return std::sqrt(dist2(a, b));
}

inline Vec2 rotate_cs(const Vec2& v, double c, double s) {
    return Vec2(c * v.x - s * v.y, s * v.x + c * v.y);
}

inline double wrap_angle(double theta) {
    double t = std::fmod(theta, TAU);
    if (t < 0.0) t += TAU;
    if (t >= TAU) t = 0.0;
    return t;
}

struct AABB {
    double min_x, min_y, max_x, max_y;

    AABB()
        : min_x(std::numeric_limits<double>::infinity()),
          min_y(std::numeric_limits<double>::infinity()),
          max_x(-std::numeric_limits<double>::infinity()),
          max_y(-std::numeric_limits<double>::infinity()) {}

    AABB(double x0, double y0, double x1, double y1)
        : min_x(x0), min_y(y0), max_x(x1), max_y(y1) {}

    double width() const { return max_x - min_x; }
    double height() const { return max_y - min_y; }

    void expand(const Vec2& p) {
        if (p.x < min_x) min_x = p.x;
        if (p.y < min_y) min_y = p.y;
        if (p.x > max_x) max_x = p.x;
        if (p.y > max_y) max_y = p.y;
    }

    bool overlaps_gap(const AABB& o, double gap) const {
        return !(max_x + gap <= o.min_x || o.max_x + gap <= min_x ||
                 max_y + gap <= o.min_y || o.max_y + gap <= min_y);
    }
};

struct Disk {
    double cx;
    double cy;
    double r;
    Disk() : cx(0.0), cy(0.0), r(0.0) {}
    Disk(double x_, double y_, double r_) : cx(x_), cy(y_), r(r_) {}
};

struct PieceType {
    std::string id;
    int quantity = 1;
    bool is_circle = false;
    int radius = 0;
    std::vector<Vec2> vertices;    // Original input vertices (CCW)
    Vec2 centroid;                 // Vertex mean (for rigid transform anchor)
    std::vector<Vec2> local_verts; // vertices[i] - centroid
    double area = 0.0;
    double bounding_radius = 0.0;

    // Populated by geometry / preprocess
    std::vector<Disk> local_disks;       // Surrogate inscribed disks in local coords
    std::vector<double> candidate_angles; // Priority angles in [0, 2*PI)
};

struct PairMotif {
    int type_index = -1;
    double theta1 = 0.0;
    double theta2 = PI;
    double dx = 0.0; // relative centroid offset of piece 2 from piece 1
    double dy = 0.0;
    double density_gain = 0.0; // > 0 means tighter than 2 separate bboxes
};

struct Problem {
    int L = 6000;
    int W = 1500;
    double gap = 1.0;
    std::vector<PieceType> pieces;
    double kit_area = 0.0;
    int kit_piece_count = 0;
    int area_upper_bound = 0;
    std::vector<PairMotif> motifs;
};

struct Pose {
    int type_index = 0;
    double cx = 0.0;
    double cy = 0.0;
    double theta = 0.0;

    Pose() = default;
    Pose(int t, double x, double y, double th)
        : type_index(t), cx(x), cy(y), theta(wrap_angle(th)) {}
};

struct TransformedPiece {
    int type_index = 0;
    bool is_circle = false;
    double radius = 0.0;
    double bound_r = 0.0;
    Pose pose;
    double cos_t = 1.0;
    double sin_t = 0.0;
    AABB box;
    std::vector<Vec2> verts;
    std::vector<AABB> edge_chunks; // AABB per 8-edge chunk for fast narrowphase pruning
    std::vector<Disk> disks;
};

} // namespace nest
