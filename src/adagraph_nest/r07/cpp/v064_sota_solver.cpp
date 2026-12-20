// V064 build of Khoa's v4 (50c7c0ff95f9b6023bbba9d335c9624dae92ed65),
// derived from lequoccuong's C++20 solver (780cc68dcac6e5a1c6560562c5b6e6a44742e7a4).
// Search predicates use doubles and a clearance margin. Admission is performed
// by the independent Python verifier on the serialized contest bytes.
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <mutex>
#include <numbers>
#include <numeric>
#include <random>
#include <sstream>
#include <stdexcept>
#include <streambuf>
#include <string>
#include <thread>
#include <unordered_map>
#include <variant>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
using Time = Clock::time_point;
constexpr double gap = 1.002, strict_gap = 1.001, wall = 0.001, cell = 128;
constexpr double tau = 2 * std::numbers::pi;
constexpr int pose_limit = 40000; // Bound proposal size and in-memory work.
using Rng = std::mt19937_64;

enum class GlsMode { Legacy, Metr, Sparrow };
enum class SwapMode { Random, Smart };
enum class MoveMode { Legacy, Fits };
struct SearchOptions {
    GlsMode gls = GlsMode::Legacy;
    SwapMode swap = SwapMode::Random;
    MoveMode move = MoveMode::Legacy;
};

struct Phase {
    Clock::duration elapsed{};
    std::uint64_t calls = 0;
};

class PhaseTimer {
    Phase* phase;
    Time started;
public:
    explicit PhaseTimer(Phase* phase) : PhaseTimer(phase, phase ? Clock::now() : Time{}) {}
    PhaseTimer(Phase* phase, Time started) : phase(phase), started(started) {}
    PhaseTimer(const PhaseTimer&) = delete;
    PhaseTimer& operator=(const PhaseTimer&) = delete;
    ~PhaseTimer() { finish(); }

    void finish() noexcept {
        if (!phase) return;
        phase->elapsed += Clock::now() - started;
        ++phase->calls;
        phase = nullptr;
    }
};

struct WorkerProfile {
    Phase tile, interleave, compact, optimize, strip_build, repair_setup, repair_sweeps, strip_compress, offer;
};

struct WriteProfile {
    Phase total, serialization, flush_or_close;
    Clock::duration started_after{};
    int n = 0;
    std::size_t poses = 0;
    std::uint64_t bytes = 0;
    bool success = false;
};

struct TeamProfile {
    Phase input_read, problem_setup, seed_import, motif_preparation, search;
    std::vector<WorkerProfile> workers;
    // Worker proposal updates are protected by the incumbent mutex.
    std::uint64_t retained_updates = 0, quota_increases = 0;
    std::size_t max_poses = 0;
    Clock::duration first_update{}, last_update{};
    WriteProfile first, previous, final_stdout;
};

std::uint64_t pair_key(int a, int b) {
    const int lo = std::min(a, b);
    const int hi = std::max(a, b);
    return (std::uint64_t(std::uint32_t(lo)) << 32) | std::uint64_t(std::uint32_t(hi));
}

double uniform(Rng& rng, double low, double high) {
    return low + (high - low) * std::generate_canonical<double, 53>(rng);
}

struct Json {
    using Array = std::vector<Json>;
    using Object = std::map<std::string, Json>;
    std::variant<double, std::string, Array, Object> value;

    double number() const { return std::get<double>(value); }
    const Array& array() const { return std::get<Array>(value); }
    const Object& object() const { return std::get<Object>(value); }
    const Json& at(const char* key) const { return object().at(key); }
};

class Parser {
    const std::string& input;
    std::size_t pos = 0;
    void space() {
        pos = input.find_first_not_of(" \t\r\n", pos);
        if (pos == std::string::npos) pos = input.size();
    }
    bool take(char c) {
        space();
        if (pos == input.size() || input[pos] != c) return false;
        ++pos;
        return true;
    }
    void expect(char c) {
        if (!take(c)) throw std::runtime_error("invalid input JSON");
    }
    std::string string() {
        expect('"');
        std::string result;
        while (pos < input.size()) {
            char c = input[pos++];
            if (c == '"') return result;
            if (c == '\\') {
                if (pos == input.size()) break;
                char escape = input[pos++];
                if (escape == 'u') {
                    unsigned code = 0;
                    for (int i = 0; i < 4; ++i) {
                        if (pos == input.size()) throw std::runtime_error("short Unicode escape");
                        int digit = input[pos++];
                        if (digit >= '0' && digit <= '9') digit -= '0';
                        else if (digit >= 'a' && digit <= 'f') digit -= 'a' - 10;
                        else if (digit >= 'A' && digit <= 'F') digit -= 'A' - 10;
                        else throw std::runtime_error("invalid Unicode escape");
                        code = 16 * code + digit;
                    }
                    // Only ASCII object keys are interpreted by the solver.
                    c = code < 128 ? char(code) : '?';
                } else {
                    c = escape;
                }
            }
            result += c;
        }
        throw std::runtime_error("unterminated string");
    }
    Json value(int depth) {
        if (depth > 16) throw std::runtime_error("input nesting limit");
        if (take('{')) {
            Json::Object object;
            if (!take('}')) {
                do {
                    auto key = string();
                    expect(':');
                    if (!object.emplace(key, value(depth + 1)).second)
                        throw std::runtime_error("duplicate input key");
                } while (take(','));
                expect('}');
            }
            return {std::move(object)};
        }
        if (take('[')) {
            Json::Array array;
            if (!take(']')) {
                do array.push_back(value(depth + 1)); while (take(','));
                expect(']');
            }
            return {std::move(array)};
        }
        space();
        if (pos < input.size() && input[pos] == '"') return {string()};
        const char* start = input.c_str() + pos;
        char* end = nullptr;
        double result = std::strtod(start, &end);
        if (end == start || !std::isfinite(result)) throw std::runtime_error("invalid input number");
        pos += end - start;
        return {result};
    }
public:
    explicit Parser(const std::string& text) : input(text) {}
    Json parse() {
        auto root = value(0);
        space();
        if (pos != input.size()) throw std::runtime_error("trailing input");
        return root;
    }
};

struct Point {
    double x, y;
    Point operator+(Point p) const { return {x + p.x, y + p.y}; }
    Point operator-(Point p) const { return {x - p.x, y - p.y}; }
    Point operator*(double s) const { return {x * s, y * s}; }
};
double dot(Point a, Point b) { return a.x * b.x + a.y * b.y; }
double cross(Point a, Point b) { return a.x * b.y - a.y * b.x; }
double square(double x) { return x * x; }
double norm2(Point p) { return dot(p, p); }

struct Box {
    double left, bottom, right, top;
    double width() const { return right - left; }
    double height() const { return top - bottom; }
    Box shifted(Point d) const { return {left + d.x, bottom + d.y, right + d.x, top + d.y}; }
};
Box edge_box(Point a, Point b) {
    return {std::min(a.x,b.x), std::min(a.y,b.y), std::max(a.x,b.x), std::max(a.y,b.y)};
}
Box bounds(const std::vector<Point>& points) {
    Box b = edge_box(points.front(), points.front());
    for (Point p : points) {
        b.left = std::min(b.left, p.x);
        b.right = std::max(b.right, p.x);
        b.bottom = std::min(b.bottom, p.y);
        b.top = std::max(b.top, p.y);
    }
    return b;
}
double box_distance2(const Box& a, const Box& b) {
    return square(std::max({0.0, a.left-b.right, b.left-a.right})) +
           square(std::max({0.0, a.bottom-b.top, b.bottom-a.top}));
}

struct Pole { Point center; double radius; };
struct Edge { Point a, b; Box box; };
struct Shape {
    double theta, radius;
    Box box;
    std::vector<Point> vertices;
    std::vector<Edge> edges;
    std::vector<Pole> poles;
};
struct Motif {
    int first, second;
    Point offset;
    Box box;
};
struct Piece {
    int quantity;
    double radius, area;
    std::vector<Point> vertices;
    std::vector<Pole> poles;
    std::vector<Shape> angles;
    std::vector<Motif> motifs;
};

double wrap(double theta) {
    theta = std::fmod(theta, tau);
    if (theta < 0) theta += tau;
    // Near-tau values would otherwise round out of range in fixed precision.
    return theta >= tau - 1e-12 ? 0 : theta;
}
Shape rotate(const Piece& piece, double theta) {
    Shape s{theta, piece.radius, {}, {}, {}, {}};
    const double c = std::cos(theta), t = std::sin(theta);
    const auto transform = [=](Point p) { return Point{c*p.x-t*p.y, t*p.x+c*p.y}; };
    for (Pole p : piece.poles) s.poles.push_back({transform(p.center), p.radius});
    if (piece.radius) {
        double r = piece.radius;
        s.box = {-r, -r, r, r};
    } else {
        for (Point p : piece.vertices) s.vertices.push_back(transform(p));
        s.box = bounds(s.vertices);
        for (std::size_t i = 0; i < s.vertices.size(); ++i) {
            Point a = s.vertices[i], b = s.vertices[(i+1)%s.vertices.size()];
            s.edges.push_back({a,b,edge_box(a,b)});
        }
        std::sort(s.edges.begin(), s.edges.end(), [](const Edge& a, const Edge& b) {
            return a.box.left < b.box.left;
        });
    }
    return s;
}

bool inside(Point p, const std::vector<Point>& vertices) {
    bool result = false;
    for (std::size_t i = 0, j = vertices.size()-1; i < vertices.size(); j = i++) {
        Point a = vertices[i], b = vertices[j];
        if ((a.y > p.y) != (b.y > p.y) &&
            p.x < (b.x-a.x)*(p.y-a.y)/(b.y-a.y)+a.x) result = !result;
    }
    return result;
}
double point_segment2(Point p, Point a, Point b) {
    Point d = b-a;
    return norm2(p-a-d*std::clamp(dot(p-a,d)/norm2(d), 0.0, 1.0));
}
bool intersects(Point a, Point b, Point c, Point d) {
    const auto opposite = [](double x, double y) {
        return (x <= 0 && y >= 0) || (y <= 0 && x >= 0);
    };
    return opposite(cross(b-a,c-a), cross(b-a,d-a)) &&
           opposite(cross(d-c,a-c), cross(d-c,b-c));
}

void prepare(Piece& p) {
    if (p.radius) {
        p.poles.push_back({{0,0}, p.radius});
        p.angles.push_back(rotate(p, 0));
        return;
    }
    const Box b = bounds(p.vertices);
    std::vector<Pole> samples;
    for (int ix = 0; ix < 12; ++ix) for (int iy = 0; iy < 12; ++iy) {
        Point pt{b.left+b.width()*(ix+0.5)/12, b.bottom+b.height()*(iy+0.5)/12};
        if (!inside(pt, p.vertices)) continue;
        double d = std::numeric_limits<double>::infinity();
        for (std::size_t i = 0; i < p.vertices.size(); ++i)
            d = std::min(d, point_segment2(pt, p.vertices[i], p.vertices[(i+1)%p.vertices.size()]));
        samples.push_back({pt,std::sqrt(d)});
    }
    // If a thin polygon misses the regular grid, sample just inside its edges.
    if (samples.empty()) {
        for (std::size_t i = 0; i < p.vertices.size(); ++i) {
            Point a = p.vertices[i], b = p.vertices[(i+1)%p.vertices.size()], d = b-a;
            Point inward{-d.y,d.x};
            Point pt = (a+b)*0.5 + inward*(1e-5/std::sqrt(norm2(d)));
            if (!inside(pt, p.vertices)) continue;
            double distance = std::numeric_limits<double>::infinity();
            for (std::size_t j = 0; j < p.vertices.size(); ++j)
                distance = std::min(distance, point_segment2(pt, p.vertices[j], p.vertices[(j+1)%p.vertices.size()]));
            samples.push_back({pt,std::sqrt(distance)});
        }
    }
    while (!samples.empty() && p.poles.size() < 8) {
        auto best = std::max_element(samples.begin(), samples.end(), [](Pole a, Pole b) {
            return a.radius < b.radius;
        });
        Pole pole = *best;
        p.poles.push_back(pole);
        samples.erase(best);
        std::erase_if(samples, [&](Pole other) {
            return norm2(pole.center-other.center) < square(pole.radius*0.6);
        });
    }

    auto add_axes = [&](double axis) {
        for (int i = 0; i < 4; ++i) {
            double theta = wrap(axis+i*tau/4);
            if (std::none_of(p.angles.begin(),p.angles.end(),[=](const Shape& s) {
                return std::abs(std::remainder(s.theta-theta,tau)) < 1e-6;
            })) p.angles.push_back(rotate(p,theta));
        }
    };
    add_axes(0);
    std::vector<std::pair<double,double>> edges;
    double min_height = std::numeric_limits<double>::infinity(), min_axis = 0;
    for (std::size_t i = 0; i < p.vertices.size(); ++i) {
        Point d = p.vertices[(i+1)%p.vertices.size()]-p.vertices[i];
        double axis = -std::atan2(d.y,d.x);
        edges.emplace_back(norm2(d),axis);
        double low = 0, high = 0;
        for (Point pt : p.vertices) {
            double y = std::sin(axis)*pt.x+std::cos(axis)*pt.y;
            low = std::min(low,y);
            high = std::max(high,y);
        }
        if (high-low < min_height) {
            min_height = high-low;
            min_axis = axis;
        }
    }
    std::sort(edges.rbegin(), edges.rend());
    add_axes(edges[0].second);
    add_axes(edges[1].second);
    add_axes(min_axis);
}

struct Problem {
    double length, width, kit_area = 0;
    int kit_size = 0, upper = 0;
    std::vector<Piece> pieces;
};
Problem read_problem(const Json& input) {
    double length = input.at("L").number(), width = input.at("W").number();
    if (length != 6000 || width != 1500) throw std::runtime_error("invalid sheet size");
    Problem p{length, width, 0, 0, 0, {}};
    for (const auto& record : input.at("pieces").array()) {
        double quantity = record.at("quantity").number();
        if (quantity < 1 || quantity > 40 || std::floor(quantity) != quantity)
            throw std::runtime_error("invalid quantity");
        Piece piece{int(quantity), 0, 0, {}, {}, {}, {}};
        if (record.object().contains("radius")) {
            piece.radius = record.at("radius").number();
            if (piece.radius < 1 || std::floor(piece.radius) != piece.radius)
                throw std::runtime_error("invalid radius");
            piece.area = std::numbers::pi*square(piece.radius);
        } else {
            for (const Json& vertex : record.at("vertices").array()) {
                if (vertex.array().size() != 2) throw std::runtime_error("invalid vertex");
                piece.vertices.push_back({vertex.array()[0].number(),vertex.array()[1].number()});
            }
            if (piece.vertices.size() < 3 || piece.vertices.size() > 256)
                throw std::runtime_error("invalid vertex count");
            Point origin = piece.vertices.front();
            for (Point& pt : piece.vertices) pt = pt-origin;
            for (std::size_t i = 0; i < piece.vertices.size(); ++i)
                piece.area += cross(piece.vertices[i],piece.vertices[(i+1)%piece.vertices.size()])/2;
        }
        if (!(piece.area > 0)) throw std::runtime_error("invalid area");
        p.kit_size += piece.quantity;
        p.kit_area += piece.quantity*piece.area;
        p.pieces.push_back(std::move(piece));
    }
    if (p.pieces.empty() || p.pieces.size() > 30 || p.kit_size > 40)
        throw std::runtime_error("invalid kit size");
    p.upper = int(std::min(double(pose_limit/p.kit_size), std::floor(length*width/p.kit_area)));
    if (p.upper > 0) for (Piece& piece : p.pieces) {
        // Two vertices farther apart than the sheet diagonal cannot fit.
        if (std::any_of(piece.vertices.begin(),piece.vertices.end(),[&](Point v) {
            return norm2(v)>square(length)+square(width);
        })) {
            p.upper = 0;
            break;
        }
        prepare(piece);
    }
    return p;
}

double admission_headroom(const Problem& p, double seconds) {
    std::size_t vertices_per_kit = 0;
    for (const Piece& piece : p.pieces)
        vertices_per_kit += piece.quantity*piece.vertices.size();
    // Dense layouts with many vertices can take longer to verify than to
    // construct. Return early on those inputs so the exact-byte verifier can
    // use the time saved inside the wrapper's original outer deadline.
    const double estimated_vertices = 0.75*p.upper*vertices_per_kit;
    return std::clamp((estimated_vertices-18000)*0.0005,0.0,0.60*seconds);
}

// Orientations in the catalog are immutable. Continuous rotations are kept
// in a separate per-placement buffer only when they are actually used.
struct Placement {
    int type;
    Point anchor;
    const Shape* catalog;
    Shape rotated{};
    const Shape& shape() const { return catalog ? *catalog : rotated; }
    Box box() const { return shape().box.shifted(anchor); }
};
using Layout = std::vector<Placement>;

Placement at(int type, const Shape& shape, double left, double bottom) {
    return {type,{left-shape.box.left,bottom-shape.box.bottom},&shape,{}};
}

bool within(const Box& b, double length, double width) {
    constexpr double tolerance = 1e-9;
    return b.left >= wall-tolerance && b.bottom >= wall-tolerance &&
           b.right <= length-wall+tolerance && b.top <= width-wall+tolerance;
}

// Returns a distance capped at clearance. Zero includes crossing and containment.
double distance(const Placement& a, const Placement& b, double clearance) {
    const Shape& s = a.shape();
    const Shape& t = b.shape();
    if (box_distance2(a.box(),b.box()) >= square(clearance)) return clearance;
    Point offset = b.anchor-a.anchor;
    if (s.radius && t.radius) return std::max(0.0,std::sqrt(norm2(offset))-s.radius-t.radius);
    if (t.radius) return distance(b,a,clearance);
    if (s.radius) {
        Point center = offset*(-1);
        if (inside(center,t.vertices)) return 0;
        double best = square(s.radius+clearance);
        Box point{center.x,center.y,center.x,center.y};
        for (const Edge& edge : t.edges) {
            if (box_distance2(point,edge.box) < best)
                best = std::min(best,point_segment2(center,edge.a,edge.b));
        }
        return std::max(0.0,std::sqrt(best)-s.radius);
    }
    double best = square(clearance);
    for (const Edge& f : t.edges) {
        Box fb = f.box.shifted(offset);
        if (box_distance2(s.box,fb) >= best) continue;
        Point c = f.a+offset, d = f.b+offset;
        for (const Edge& e : s.edges) {
            if (e.box.left >= fb.right+clearance) break;
            double boxes = box_distance2(e.box,fb);
            if (boxes >= best) continue;
            if (boxes == 0 && intersects(e.a,e.b,c,d)) return 0;
            best = std::min({best,point_segment2(c,e.a,e.b),point_segment2(d,e.a,e.b),
                             point_segment2(e.a,c,d),point_segment2(e.b,c,d)});
            if (best == 0) return 0;
        }
    }
    if (inside(offset,s.vertices) || inside(offset*(-1),t.vertices)) return 0;
    return std::sqrt(best);
}

void prepare_motifs(Problem& p, Time end) {
    std::vector<int> eligible;
    for (int i = 0; i < int(p.pieces.size()); ++i)
        if (p.pieces[i].quantity >= 2 && !p.pieces[i].radius) eligible.push_back(i);
    std::stable_sort(eligible.begin(),eligible.end(),[&](int a, int b) {
        return p.pieces[a].area > p.pieces[b].area;
    });
    if (eligible.size() > 2) eligible.resize(2);
    for (int type : eligible) {
        Piece& piece = p.pieces[type];
        for (int first = 0; first < 2; ++first) {
            // The first four catalog entries are the cardinal rotations.
            int second = first+2;
            const Shape& s = piece.angles[first];
            const Shape& t = piece.angles[second];
            Placement a = at(type,s,0,0);
            const double w = s.box.width(), h = s.box.height();
            double best_area = 1.98*w*h;
            Motif best{};
            for (int axis = 0; axis < 2; ++axis) {
                for (int level = -6; level <= 6; ++level) {
                    if (Clock::now() >= end) return;
                    const double cross_shift = level*(axis == 0 ? h : w)/8;
                    auto place = [&](double shift) {
                        return at(type,t,axis == 0 ? shift : cross_shift,
                                         axis == 0 ? cross_shift : shift);
                    };
                    double low = 0, high = (axis == 0 ? w : h)+gap+0.01;
                    if (distance(a,place(low),gap) >= gap) {
                        high = low;
                    } else {
                        for (int step = 0; step < 12; ++step) {
                            double middle = (low+high)/2;
                            if (distance(a,place(middle),gap) < gap) low = middle;
                            else high = middle;
                        }
                    }
                    Placement b = place(high);
                    Box ab = a.box(), bb = b.box();
                    Box combined{std::min(ab.left,bb.left),std::min(ab.bottom,bb.bottom),
                                 std::max(ab.right,bb.right),std::max(ab.top,bb.top)};
                    double area = combined.width()*combined.height();
                    if (area < best_area && combined.width() <= p.length-2*wall &&
                        combined.height() <= p.width-2*wall && distance(a,b,gap) >= gap) {
                        best_area = area;
                        best = {first,second,b.anchor-a.anchor,combined.shifted(a.anchor*(-1))};
                    }
                }
            }
            if (best_area < 1.98*w*h) piece.motifs.push_back(best);
        }
    }
}

class Grid {
    int nx, ny;
    std::vector<std::vector<int>> cells;
    std::vector<unsigned> marks;
    unsigned generation = 0;
    template<class F> void visit(Box b, double padding, F fn) const {
        auto coord = [](double x, int n) { return int(std::clamp(std::floor(x/cell),0.0,double(n-1))); };
        for (int x = coord(b.left-padding,nx); x <= coord(b.right+padding,nx); ++x)
            for (int y = coord(b.bottom-padding,ny); y <= coord(b.top+padding,ny); ++y)
                fn(x*ny+y);
    }
public:
    Grid(double length, double width)
        : nx(int(length/cell)+1), ny(int(width/cell)+1), cells(nx*ny) {}
    void add(int id, Box b) {
        if (int(marks.size()) <= id) marks.resize(id+1);
        visit(b,0,[&](int i) { cells[i].push_back(id); });
    }
    void remove(int id, Box b) {
        visit(b,0,[&](int i) { std::erase(cells[i],id); });
    }
    template<class F> void query(Box b, double padding, F fn) {
        if (++generation == 0) {
            std::fill(marks.begin(),marks.end(),0);
            ++generation;
        }
        bool keep_going = true;
        visit(b,padding,[&](int i) {
            if (!keep_going) return;
            for (int id : cells[i]) {
                if (marks[id] == generation) continue;
                marks[id] = generation;
                if (!fn(id)) {
                    keep_going = false;
                    break;
                }
            }
        });
    }
};

void compact_layout(const Problem& p, Layout& layout, Time end, Phase* profile) {
    PhaseTimer timer(profile);
    if (layout.empty() || Clock::now() >= end) return;
    Grid grid(p.length,p.width);
    std::vector<int> ids(layout.size());
    std::iota(ids.begin(),ids.end(),0);
    for (int id : ids) {
        if (Clock::now() >= end) return;
        grid.add(id,layout[id].box());
    }
    // An initial left pass, then two rounds of down and left.
    for (int pass = 0; pass < 5 && Clock::now() < end; ++pass) {
        const bool left = pass % 2 == 0;
        auto leading = [left](Box b) { return left ? b.left : b.bottom; };
        std::sort(ids.begin(),ids.end(),[&](int a, int b) {
            return leading(layout[a].box()) < leading(layout[b].box());
        });
        for (int id : ids) {
            if (Clock::now() >= end) return;
            Placement& pose = layout[id];
            const Box original = pose.box();
            double high = leading(original)-wall;
            if (high <= 0.05) continue;
            Placement trial = pose;
            auto clear_at = [&](double shift) {
                trial.anchor = pose.anchor-(left ? Point{shift,0} : Point{0,shift});
                Box b = trial.box();
                bool clear = within(b,p.length,p.width);
                if (clear) grid.query(b,gap,[&](int j) {
                    return clear = id == j || distance(trial,layout[j],gap) >= gap-1e-9;
                });
                return clear;
            };
            if (!clear_at(0)) continue;
            double low = 0;
            if (clear_at(high)) {
                low = high;
            } else {
                // Free intervals can be disjoint. Keep the endpoint checked
                // against the current layout whenever a probe succeeds.
                for (int step = 0; step < 12 && high-low > 0.05 && Clock::now() < end; ++step) {
                    double middle = (low+high)/2;
                    if (clear_at(middle)) low = middle;
                    else high = middle;
                }
            }
            if (low > 0) {
                grid.remove(id,original);
                pose.anchor = pose.anchor-(left ? Point{low,0} : Point{0,low});
                grid.add(id,pose.box());
            }
        }
    }
}

bool strict_check_all(const Problem& p, const Layout& layout, int kits, Time end) {
    if (layout.size() != std::size_t(kits*p.kit_size)) return false;
    std::vector<int> counts(p.pieces.size());
    Grid grid(p.length,p.width);
    for (int i = 0; i < int(layout.size()); ++i) {
        if (Clock::now() >= end) return false;
        const Placement& pose = layout[i];
        ++counts[pose.type];
        Box box = pose.box();
        if (!within(box,p.length,p.width)) return false;
        bool clear = true;
        grid.query(box,strict_gap,[&](int j) {
            return clear = distance(pose,layout[j],strict_gap) >= strict_gap;
        });
        if (!clear) return false;
        grid.add(i,box);
    }
    for (std::size_t i = 0; i < counts.size(); ++i)
        if (counts[i] != kits*p.pieces[i].quantity) return false;
    return true;
}

class Builder {
    const Problem& p;
    double length;
    Grid grid;
    Time end;
    int mode;
public:
    Layout layout;
    double span = 0;

    Builder(const Problem& problem, double limit, Time end, int mode)
        : p(problem), length(limit), grid(limit,problem.width), end(end), mode(mode) {}

    void insert(Placement pose) {
        const Box b = pose.box();
        span = std::max(span,b.right);
        grid.add(int(layout.size()),b);
        layout.push_back(std::move(pose));
    }

    void compact(Phase* profile) {
        compact_layout(p,layout,std::min(end,Clock::now()+std::chrono::milliseconds(90)),profile);
        grid = Grid(length,p.width);
        span = 0;
        for (int id = 0; id < int(layout.size()); ++id) {
            Box b = layout[id].box();
            grid.add(id,b);
            span = std::max(span,b.right);
        }
    }

    bool place(int type, bool paired = false) {
        if (Clock::now() >= end) return false;
        const Piece& piece = p.pieces[type];
        double best_score = std::numeric_limits<double>::infinity();
        Placement best{};
        const Motif* best_motif = nullptr;
        const std::size_t options = paired ? piece.motifs.size() : piece.angles.size();
        for (std::size_t i = 0; i < options; ++i) {
            const Motif* motif = paired ? &piece.motifs[i] : nullptr;
            const Shape& shape = piece.angles[motif ? motif->first : i];
            const Box footprint = motif ? motif->box : shape.box;
            const double width = footprint.width(), height = footprint.height();
            const double max_x = length-wall-width, max_y = p.width-wall-height;
            if (max_x < wall || max_y < wall || width > best_score) continue;
            std::vector<double> levels{wall,max_y};
            // Bounding-box contacts supply skyline levels. A few vertex
            // contacts give concavities additional opportunities.
            for (const Placement& neighbor : layout) {
                Box b = neighbor.box();
                if (b.left > best_score || b.left > length) continue;
                levels.insert(levels.end(),{b.top+gap,b.bottom-height-gap,b.bottom,b.top-height});
                if (mode % 3 == 2 && !neighbor.shape().vertices.empty()) {
                    for (std::size_t i = 0; i < neighbor.shape().vertices.size();
                         i += std::max<std::size_t>(1,neighbor.shape().vertices.size()/4)) {
                        const auto vertex = neighbor.shape().vertices[i]+neighbor.anchor;
                        levels.push_back(vertex.y-height/2);
                    }
                }
            }
            std::sort(levels.begin(),levels.end());
            std::erase_if(levels,[=](double y) { return y < wall || y > max_y; });
            levels.erase(std::unique(levels.begin(),levels.end(),[](double a,double b) {
                return b-a < 0.03;
            }),levels.end());
            const std::size_t limit = mode % 3 == 2 ? 24 : 16;
            if (levels.size() > limit) {
                std::vector<double> sampled;
                for (std::size_t i = 0; i < limit; ++i)
                    sampled.push_back(levels[i*(levels.size()-1)/(limit-1)]);
                levels.swap(sampled);
            }
            for (double y : levels) {
                if (Clock::now() >= end) return false;
                const double bias = y * (mode % 3 == 1 ? 0.10 : 0.016);
                double x = wall, last_blocked = -1;
                int probes = 0;
                auto anchored = [&](double left) {
                    return Placement{type,{left-footprint.left,y-footprint.bottom},&shape,{}};
                };
                auto obstacle = [&](double left) {
                    Placement candidate = anchored(left);
                    double right = left;
                    bool pocket = false;
                    Placement partner{};
                    if (motif) partner = {type,candidate.anchor+motif->offset,&piece.angles[motif->second],{}};
                    grid.query(footprint.shifted(candidate.anchor),gap,[&](int j) {
                        if (distance(candidate,layout[j],gap) < gap-1e-9 ||
                            (motif && distance(partner,layout[j],gap) < gap-1e-9)) {
                            Box b = layout[j].box();
                            right = std::max(right,b.right+gap);
                            pocket |= width < 0.65*b.width();
                        }
                        return true;
                    });
                    return std::pair{right,pocket};
                };
                while (x <= max_x+1e-9 && x+width+bias < best_score) {
                    if (Clock::now() >= end) return false;
                    auto [next,pocket] = obstacle(x);
                    if (next > x) {
                        last_blocked = x;
                        const double probe_x = x+std::max(10.0,width*0.28);
                        if (pocket && probes < 6 && probe_x < next) {
                            ++probes;
                            x = probe_x;
                            continue;
                        }
                        probes = 0;
                        x = next;
                        continue;
                    }
                    // Refinement preserves a feasible endpoint even when
                    // the free intervals along this line are non-monotone.
                    if (last_blocked >= 0 && mode % 3 != 1) {
                        for (int j = 0; j < 8 && x-last_blocked > 0.05; ++j) {
                            double middle = (x+last_blocked)/2;
                            if (obstacle(middle).first > middle) last_blocked = middle;
                            else x = middle;
                        }
                    }
                    best = anchored(x);
                    best_motif = motif;
                    best_score = x+width+bias;
                    break;
                }
            }
        }
        if (!std::isfinite(best_score)) return false;
        if (best_motif)
            insert({type,best.anchor+best_motif->offset,&piece.angles[best_motif->second],{}});
        insert(std::move(best));
        return true;
    }
};

std::vector<int> order(const Problem& p, int mode, Rng& rng) {
    std::vector<int> types(p.pieces.size());
    std::iota(types.begin(),types.end(),0);
    if (mode % 5 == 4) {
        std::shuffle(types.begin(),types.end(),rng);
    } else {
        const auto key = [&](int type) {
            const Piece& piece = p.pieces[type];
            const Box b = piece.angles.front().box;
            switch (mode % 5) {
                case 1: return std::max(b.width(),b.height());
                case 2: return -piece.area;
                case 3: return (b.width()*b.height()-piece.area) * std::sqrt(piece.area);
                default: return piece.area;
            }
        };
        std::stable_sort(types.begin(),types.end(),[&](int a,int b) { return key(a)>key(b); });
    }
    return types;
}

bool add_kits(Builder& builder, const Problem& p, const std::vector<int>& types, int kits,
              int mode, const std::atomic<int>* incumbent_kits = nullptr) {
    const bool paired = mode % 4 >= 2;
    // Give the precomputed pairs first access to the sheet in motif lanes.
    auto add_type = [&](int type) {
        int remaining = kits*p.pieces[type].quantity;
        while (remaining > 0) {
            if (incumbent_kits && *incumbent_kits >= kits) return false;
            if (paired && remaining >= 2 && !p.pieces[type].motifs.empty() && builder.place(type,true)) {
                remaining -= 2;
                continue;
            }
            if (!builder.place(type)) return false;
            --remaining;
        }
        return true;
    };
    if (paired) for (int type : types)
        if (!p.pieces[type].motifs.empty() && !add_type(type)) return false;
    for (int type : types)
        if ((!paired || p.pieces[type].motifs.empty()) && !add_type(type)) return false;
    return true;
}

void write_layout(std::ostream& os, int kits, const Layout& layout) {
    os << "{\"n\":" << kits << ",\"poses\":[" << std::fixed << std::setprecision(12);
    bool first = true;
    for (const Placement& pose : layout) {
        if (!first) os << ',';
        first = false;
        os << "{\"type_index\":" << pose.type << ",\"x\":" << pose.anchor.x
           << ",\"y\":" << pose.anchor.y << ",\"theta\":" << pose.shape().theta << '}';
    }
    os << "]}\n";
}

// Count the native JSON bytes passed to the stream buffer without retaining a
// second serialized layout. A text-mode sink may translate the final newline.
class CountingBuffer : public std::streambuf {
    std::streambuf& sink;
    std::uint64_t bytes = 0;
protected:
    std::streamsize xsputn(const char* data, std::streamsize size) override {
        const auto written = sink.sputn(data,size);
        bytes += std::uint64_t(written);
        return written;
    }
    int_type overflow(int_type ch) override {
        if (traits_type::eq_int_type(ch,traits_type::eof())) return traits_type::not_eof(ch);
        const auto written = sink.sputc(traits_type::to_char_type(ch));
        if (!traits_type::eq_int_type(written,traits_type::eof())) ++bytes;
        return written;
    }
    int sync() override { return sink.pubsync(); }
public:
    explicit CountingBuffer(std::streambuf& sink) : sink(sink) {}
    std::uint64_t size() const { return bytes; }
};

PhaseTimer begin_write(WriteProfile* profile, Time start, int kits, const Layout& layout) {
    const auto now = profile ? Clock::now() : Time{};
    if (profile) {
        profile->started_after = now-start;
        profile->n = kits;
        profile->poses = layout.size();
    }
    return PhaseTimer(profile ? &profile->total : nullptr,now);
}

void write_profiled_layout(std::ostream& os, int kits, const Layout& layout, WriteProfile* profile) {
    if (!profile || !os) {
        write_layout(os,kits,layout);
        return;
    }
    PhaseTimer timer(&profile->serialization);
    CountingBuffer counted(*os.rdbuf());
    std::ostream writer(&counted);
    writer.imbue(os.getloc());
    writer.flags(os.flags());
    write_layout(writer,kits,layout);
    profile->bytes = counted.size();
    if (!writer) os.setstate(std::ios::badbit);
}

void close_layout(std::ofstream& out, WriteProfile* profile) {
    PhaseTimer timer(profile ? &profile->flush_or_close : nullptr);
    out.close();
}

Layout read_seed_layout(const Problem& p, const std::string& path, int& seed_kits) {
    std::ifstream file(path, std::ios::binary);
    if (!file) throw std::runtime_error("cannot open seed layout");
    constexpr std::size_t max_seed_bytes = 8u << 20;
    std::string text(max_seed_bytes, '\0');
    file.read(text.data(), std::streamsize(text.size()));
    text.resize(std::size_t(file.gcount()));
    if (file.peek() != std::ifstream::traits_type::eof())
        throw std::runtime_error("seed layout exceeds byte limit");
    const Json root = Parser(text).parse();
    const double n_val = root.at("n").number();
    if (!std::isfinite(n_val) || n_val < 0 || std::floor(n_val) != n_val ||
        n_val > double(pose_limit / p.kit_size))
        throw std::runtime_error("invalid seed kit count");
    const int k = int(n_val);
    const auto& poses_json = root.at("poses").array();
    if (k == 0) {
        if (!poses_json.empty()) throw std::runtime_error("seed pose count mismatch");
        seed_kits = 0;
        return {};
    }
    if (poses_json.size() != std::size_t(k * p.kit_size))
        throw std::runtime_error("seed pose count mismatch");
    std::vector<int> counts(p.pieces.size(), 0);
    Layout layout;
    layout.reserve(poses_json.size());
    for (const Json& item : poses_json) {
        const double t_val = item.at("type_index").number();
        if (!std::isfinite(t_val) || std::floor(t_val) != t_val || t_val < 0 ||
            t_val >= double(p.pieces.size()))
            throw std::runtime_error("invalid seed type_index");
        const int type = int(t_val);
        const double x = item.at("x").number();
        const double y = item.at("y").number();
        const double theta = item.at("theta").number();
        if (!std::isfinite(x) || !std::isfinite(y) || !std::isfinite(theta))
            throw std::runtime_error("non-finite seed pose");
        const Piece& piece = p.pieces[type];
        if (piece.radius && theta != 0.0)
            throw std::runtime_error("disk seed angle must be zero");
        const double w = piece.radius ? 0.0 : wrap(theta);
        const Shape* matched = nullptr;
        for (const Shape& s : piece.angles) {
            if (std::abs(std::remainder(s.theta - w, tau)) < 1e-9) {
                matched = &s;
                break;
            }
        }
        Placement pose{};
        pose.type = type;
        pose.anchor = {x, y};
        if (matched) {
            pose.catalog = matched;
        } else {
            pose.catalog = nullptr;
            pose.rotated = rotate(piece, w);
        }
        ++counts[type];
        layout.push_back(std::move(pose));
    }
    for (std::size_t t = 0; t < p.pieces.size(); ++t) {
        if (counts[t] != k * p.pieces[t].quantity)
            throw std::runtime_error("seed per-type count mismatch");
    }
    seed_kits = k;
    return layout;
}

class Incumbent {
    const Problem& p;
    Time start, end;
    std::string checkpoint, first_proposal;
    std::mutex mutex;
    Layout best, previous;
    double best_span = std::numeric_limits<double>::infinity();
    int previous_k = 0;
    int seed_kits = 0;
    bool first_attempted = false;
    TeamProfile* profile;

    // Publish at most one file. A terminated process can leave a temporary file,
    // but only a completed write followed by rename creates the proposal path.
    void save_first(int k) {
        if (first_proposal.empty() || first_attempted) return;
        first_attempted = true;
        auto* write = profile ? &profile->first : nullptr;
        auto timer = begin_write(write,start,k,best);
        const std::string temp = first_proposal + ".tmp";
        std::ofstream out(temp, std::ios::binary | std::ios::trunc);
        if (out) write_profiled_layout(out,k,best,write);
        close_layout(out,write);
        std::error_code error;
        if (out) {
            std::filesystem::rename(temp,first_proposal,error);
            if (!error) {
                if (write) write->success = true;
                return;
            }
        }
        std::filesystem::remove(temp,error);
    }

    void write_stdout(int k, const Layout& layout) {
        auto* write = profile ? &profile->final_stdout : nullptr;
        auto timer = begin_write(write,start,k,layout);
        write_profiled_layout(std::cout,k,layout,write);
        if (write) {
            PhaseTimer flush(&write->flush_or_close);
            std::cout.flush();
            write->success = bool(std::cout);
        }
    }

public:
    std::atomic<int> kits{0};
    Incumbent(const Problem& p, Time start, Time end, std::string checkpoint, std::string first_proposal,
              TeamProfile* profile)
        : p(p), start(start), end(end), checkpoint(std::move(checkpoint)),
          first_proposal(std::move(first_proposal)), profile(profile) {}

    void report_workers(std::size_t count) {
        std::lock_guard lock(mutex);
        std::cerr << "{\"event\":\"team_workers\",\"effective_threads\":" << count << "}\n";
    }

    void seed(int k, Layout initial) {
        double span = 0;
        for (const Placement& pose : initial) span = std::max(span, pose.box().right);
        std::lock_guard lock(mutex);
        best = std::move(initial);
        best_span = span;
        seed_kits = k;
        kits = k;
    }

    void offer(int k, const Layout& layout, WorkerProfile* worker_profile) {
        PhaseTimer timer(worker_profile ? &worker_profile->offer : nullptr);
        if (k <= seed_kits || k < kits || !strict_check_all(p,layout,k,end)) return;
        double span = 0;
        for (const Placement& pose : layout) span = std::max(span,pose.box().right);
        std::lock_guard lock(mutex);
        if (Clock::now() >= end || k <= seed_kits || k < kits || (k == kits && span >= best_span)) return;
        if (k > kits) {
            if (profile) ++profile->quota_increases;
            if (kits > seed_kits) {
                previous_k = kits;
                previous = std::move(best);
            }
            std::cerr << "{\"n\":" << k << ",\"seconds\":"
                      << std::chrono::duration<double>(Clock::now()-start).count() << "}\n";
        }
        best = layout;
        best_span = span;
        kits = k;
        if (profile) {
            const auto elapsed = Clock::now()-start;
            if (++profile->retained_updates == 1) profile->first_update = elapsed;
            profile->last_update = elapsed;
            profile->max_poses = std::max(profile->max_poses,layout.size());
        }
        save_first(k);
    }

    std::pair<int,Layout> snapshot() {
        std::lock_guard lock(mutex);
        return {kits,best};
    }

    void emit() {
        if (kits <= seed_kits) {
            write_stdout(0,{});
            return;
        }
        write_stdout(kits,best);
        if (!checkpoint.empty() && previous_k > seed_kits) {
            auto* write = profile ? &profile->previous : nullptr;
            auto timer = begin_write(write,start,previous_k,previous);
            std::ofstream fallback(checkpoint);
            write_profiled_layout(fallback,previous_k,previous,write);
            if (write) {
                close_layout(fallback,write);
                write->success = bool(fallback);
            }
        }
    }
};

void tile(const Problem& p, int block_k, const std::vector<int>& types,
          int mode, Time end, Incumbent& incumbent, WorkerProfile* profile) {
    PhaseTimer timer(profile ? &profile->tile : nullptr);
    auto* compact = profile ? &profile->compact : nullptr;
    Builder block(p,p.length,end,mode);
    if (!add_kits(block,p,types,block_k,mode)) return;
    block.compact(compact);
    double period = block.span-wall+gap;
    double length = p.length-2*wall+gap;
    int copies = std::min(int(length/period),p.upper/block_k);
    if (copies <= 0) return;
    Builder sheet(p,p.length,end,mode);
    for (int n = 0; n < copies; ++n) {
        for (Placement pose : block.layout) {
            if (Clock::now() >= end) break;
            pose.anchor.x += n*period;
            sheet.insert(std::move(pose));
        }
        if (Clock::now() >= end) return;
    }
    int k = copies*block_k;
    sheet.compact(compact);
    incumbent.offer(k,sheet.layout,profile);
    while (k < p.upper && add_kits(sheet,p,types,1,mode)) {
        sheet.compact(compact);
        incumbent.offer(++k,sheet.layout,profile);
    }
}

void interleave(const Problem& p, const std::vector<int>& types, int mode,
                Time end, Incumbent& incumbent, WorkerProfile* profile) {
    PhaseTimer timer(profile ? &profile->interleave : nullptr);
    auto* compact = profile ? &profile->compact : nullptr;
    int target = std::min(p.upper,std::max(2,incumbent.kits.load()+1));
    // Batched types interleave kits; a progressive kit pass retains a
    // checkpoint when a target fails partway through.
    for (int attempt = 0; attempt < 3 && Clock::now() < end; ++attempt) {
        Builder builder(p,p.length,end,mode);
        if (add_kits(builder,p,types,target,mode)) {
            builder.compact(compact);
            incumbent.offer(target,builder.layout,profile);
            while (target < p.upper && add_kits(builder,p,types,1,mode)) {
                builder.compact(compact);
                incumbent.offer(++target,builder.layout,profile);
            }
            return;
        }
        if (target <= incumbent.kits || target == 1) break;
        target = std::max(1, (target+incumbent.kits.load())/2);
    }
}

struct PoleContact {
    double depth = 0;
    Point delta{0,0};
};

PoleContact pole_contact(const Placement& a, const Placement& b) {
    PoleContact contact;
    const Point offset = a.anchor-b.anchor;
    for (const Pole& x : a.shape().poles) for (const Pole& y : b.shape().poles) {
        Point delta = offset+(x.center-y.center);
        double reach = x.radius+y.radius+gap, separation2 = norm2(delta);
        if (reach > contact.depth && separation2 < square(reach-contact.depth))
            contact = {reach-std::sqrt(separation2),delta};
    }
    return contact;
}

double pair_penalty_boxes(const Placement& a, const Box& x, const Placement& b, const Box& y) {
    const double box_sep2 = box_distance2(x,y);
    if (box_sep2 >= square(gap)) return 0;
    // Poles are contained in their pieces. An overlap beyond the clearance
    // term establishes intersection without scanning polygon edges.
    double depth = box_sep2 == 0 ? pole_contact(a,b).depth : 0;
    if (depth <= gap+1e-9) {
        double d = distance(a,b,gap);
        if (d >= gap-1e-9) return 0;
        if (d > 0) return square(gap-d);
        depth = gap;
    }
    double intersection = std::max(0.0,std::min(x.right,y.right)-std::max(x.left,y.left)) *
                          std::max(0.0,std::min(x.top,y.top)-std::max(x.bottom,y.bottom));
    return square(depth) + 0.04*intersection;
}

double pair_penalty(const Placement& a, const Placement& b) {
    return pair_penalty_boxes(a, a.box(), b, b.box());
}

double wall_penalty(Box b, double length, double width) {
    return 10 * (square(std::max(0.0,wall-b.left)) + square(std::max(0.0,wall-b.bottom)) +
                 square(std::max(0.0,b.right-length+wall)) + square(std::max(0.0,b.top-width+wall)));
}

void clamp_to_sheet(Placement& pose, double length, double width) {
    Box b = pose.box();
    if (b.width() <= length-2*wall)
        pose.anchor.x += std::clamp(0.0,wall-b.left,length-wall-b.right);
    if (b.height() <= width-2*wall)
        pose.anchor.y += std::clamp(0.0,wall-b.bottom,width-wall-b.top);
}

class Repair {
    const Problem& p;
    Grid grid;
    std::unordered_map<std::uint64_t, double> weights;
    double length;
    Rng& rng;
    SearchOptions options;
    std::vector<int> area_order;
    std::vector<Box> boxes;

    Point repulsion(int id) {
        const Placement& pose = layout[id];
        const Box b = boxes[id];
        Point push{std::max(0.0,wall-b.left)-std::max(0.0,b.right-length+wall),
                   std::max(0.0,wall-b.bottom)-std::max(0.0,b.top-p.width+wall)};
        Point sum{0,0};
        double total_weight = 0;
        grid.query(b,gap,[&](int j) {
            if (j == id) return true;
            const Placement& other = layout[j];
            const Box c = boxes[j];
            if (box_distance2(b,c) >= square(gap)) return true;
            const PoleContact contact = pole_contact(pose,other);
            double depth = contact.depth;
            Point delta = contact.delta;
            if (depth <= gap+1e-9) {
                double d = distance(pose,other,gap);
                if (d >= gap-1e-9) return true;
                delta = {(b.left+b.right-c.left-c.right)/2,(b.bottom+b.top-c.bottom-c.top)/2};
                double x = std::min(b.right-c.left,c.right-b.left);
                double y = std::min(b.top-c.bottom,c.top-b.bottom);
                depth = d > 0 ? gap-d : gap+std::clamp(std::min(x,y),0.0,30.0);
            }
            double magnitude = std::sqrt(norm2(delta));
            Point direction = magnitude > 1e-9 ? delta*(1/magnitude) : Point{id < j ? -1.0 : 1.0,0};
            auto found = weights.find(pair_key(id,j));
            double weight = found == weights.end() ? 1.0 : found->second;
            sum = sum+direction*(weight*depth);
            total_weight += weight;
            return true;
        });
        return push+sum*(1/std::max(1.0,total_weight));
    }

public:
    Layout layout;
    Repair(const Problem& p, double length, Rng& rng, Layout source, SearchOptions options = {})
        : p(p), grid(p.length,p.width), length(length), rng(rng), options(options), layout(std::move(source)) {
        boxes.reserve(layout.size());
        for (int i = 0; i < int(layout.size()); ++i) {
            const Box b = layout[i].box();
            boxes.push_back(b);
            grid.add(i,b);
        }
        rebuild_area_order();
    }

    void rebuild_area_order() {
        area_order.resize(layout.size());
        std::iota(area_order.begin(), area_order.end(), 0);
        std::stable_sort(area_order.begin(), area_order.end(), [&](int a, int b) {
            return p.pieces[layout[a].type].area > p.pieces[layout[b].type].area;
        });
    }

    double cost(int id, const Placement& pose, int ignore = -1,
                double cutoff = std::numeric_limits<double>::infinity()) {
        const Box b = pose.box();
        double result = wall_penalty(b,length,p.width);
        if (result >= cutoff) return result;
        grid.query(b,gap,[&](int j) {
            if (j == id || j == ignore) return true;
            double penalty = pair_penalty_boxes(pose,b,layout[j],boxes[j]);
            if (penalty > 0) {
                const auto found = weights.find(pair_key(id,j));
                result += penalty * (found == weights.end() ? 1.0 : found->second);
                if (result >= cutoff) return false;
            }
            return true;
        });
        return result;
    }

    double unweighted_cost(int id) {
        const Box b = boxes[id];
        double result = wall_penalty(b,length,p.width);
        grid.query(b,gap,[&](int j) {
            if (j == id) return true;
            result += pair_penalty_boxes(layout[id],b,layout[j],boxes[j]);
            return true;
        });
        return result;
    }

    void restore_layout(const Layout& src) {
        layout = src;
        grid = Grid(p.length,p.width);
        boxes.clear();
        boxes.reserve(layout.size());
        for (int i = 0; i < int(layout.size()); ++i) {
            clamp_to_sheet(layout[i],length,p.width);
            const Box b = layout[i].box();
            boxes.push_back(b);
            grid.add(i,b);
        }
    }

    void update_gls_weights(const std::vector<int>& conflicts) {
        if (options.gls == GlsMode::Legacy) {
            for (int id : conflicts) {
                const Placement& pose = layout[id];
                const Box b = boxes[id];
                grid.query(b, gap, [&](int j) {
                    if (j == id || !(id < j)) return true;
                    if (pair_penalty_boxes(pose, b, layout[j], boxes[j]) > 0.0) {
                        weights.try_emplace(pair_key(id, j), 1.0).first->second += 1.0;
                    }
                    return true;
                });
            }
            return;
        }
        std::unordered_map<std::uint64_t, double> active;
        double e_max = 0.0;
        for (int id : conflicts) {
            const Placement& pose = layout[id];
            const Box b = boxes[id];
            grid.query(b, gap, [&](int j) {
                if (j == id) return true;
                const std::uint64_t key = pair_key(id, j);
                if (active.contains(key)) return true;
                const double penalty = pair_penalty_boxes(pose, b, layout[j], boxes[j]);
                if (penalty > 0.0) {
                    active.emplace(key, penalty);
                    if (penalty > e_max) e_max = penalty;
                }
                return true;
            });
        }
        if (options.gls == GlsMode::Metr) {
            if (e_max > 0.0) {
                for (const auto& [key, penalty] : active) {
                    auto& w = weights.try_emplace(key, 1.0).first->second;
                    w = std::min(64.0, w + penalty / e_max);
                }
            }
            return;
        }
        // GlsMode::Sparrow
        for (auto it = weights.begin(); it != weights.end(); ) {
            if (!active.contains(it->first)) {
                it->second = std::max(1.0, 0.90 * it->second);
                if (it->second <= 1.0 + 1e-6) {
                    it = weights.erase(it);
                    continue;
                }
            }
            ++it;
        }
        if (e_max > 0.0) {
            for (const auto& [key, penalty] : active) {
                auto& w = weights.try_emplace(key, 1.0).first->second;
                w = std::min(64.0, w * (1.0 + 0.5 * penalty / e_max));
            }
        }
    }

    void decay_weights() {
        if (options.gls == GlsMode::Sparrow) return;
        const double factor = options.gls == GlsMode::Metr ? 0.95 : 0.875;
        for (auto& entry : weights)
            entry.second = std::max(1.0, entry.second * factor);
        std::erase_if(weights, [](const auto& entry) { return entry.second <= 1.0 + 1e-6; });
    }

    void soft_decay_weights(double factor) {
        for (auto& entry : weights)
            entry.second = std::max(1.0, entry.second * factor);
        std::erase_if(weights, [](const auto& entry) { return entry.second <= 1.0 + 1e-6; });
    }

    void update(int id, Placement pose) {
        grid.remove(id,boxes[id]);
        const Box b = pose.box();
        grid.add(id,b);
        boxes[id] = b;
        layout[id] = std::move(pose);
    }

    bool append(int type, Time end, const std::atomic<int>& incumbent_kits, int target) {
        const auto& angles = p.pieces[type].angles;
        int id = int(layout.size());
        Placement best{};
        double score = std::numeric_limits<double>::infinity();
        for (int trial = 0; trial < 96 && Clock::now() < end && incumbent_kits < target; ++trial) {
            const Shape& shape = angles[rng()%angles.size()];
            double x = uniform(rng,wall,p.length-wall-shape.box.width());
            double y = uniform(rng,wall,p.width-wall-shape.box.height());
            if (trial % 4 == 0 && !layout.empty()) {
                Box neighbor = boxes[rng()%layout.size()];
                x = neighbor.right+gap;
                y = neighbor.bottom;
            }
            Placement test = at(type,shape,x,y);
            clamp_to_sheet(test,length,p.width);
            double energy = cost(id,test,-1,score);
            if (energy < score) {
                best = std::move(test);
                score = energy;
                if (score == 0) break;
            }
        }
        if (!std::isfinite(score)) return false;
        const Box b = best.box();
        grid.add(id,b);
        boxes.push_back(b);
        layout.push_back(std::move(best));
        return true;
    }

    void disrupt_cluster(const std::vector<int>& conflicts, Time end,
                         const std::atomic<int>& incumbent_kits, int target) {
        if (conflicts.empty()) return;
        std::vector<std::pair<double, int>> ranked;
        ranked.reserve(conflicts.size());
        for (int id : conflicts) ranked.emplace_back(unweighted_cost(id), id);
        std::sort(ranked.begin(), ranked.end(), [](const auto& a, const auto& b) {
            return a.first > b.first;
        });
        const int target_count = std::min<int>(6, int(ranked.size()));
        std::vector<int> selected;
        selected.reserve(target_count + 2);
        auto already_selected = [&](int id) {
            return std::find(selected.begin(), selected.end(), id) != selected.end();
        };
        for (int i = 0; i < target_count; ++i) selected.push_back(ranked[i].second);
        int extra_added = 0;
        for (int i = 0; i < target_count && extra_added < 2; ++i) {
            const int id = selected[i];
            const Box b = boxes[id];
            grid.query(b, gap, [&](int j) {
                if (extra_added >= 2) return false;
                if (j != id && !already_selected(j) && pair_penalty_boxes(layout[id], b, layout[j], boxes[j]) > 0.0) {
                    selected.push_back(j);
                    ++extra_added;
                }
                return true;
            });
        }
        for (int id : selected) {
            if (Clock::now() >= end || incumbent_kits >= target) break;
            const int type = layout[id].type;
            const auto& angles = p.pieces[type].angles;
            const std::size_t cardinal_count = std::min<std::size_t>(4, angles.size());
            Placement best = layout[id];
            double best_score = std::numeric_limits<double>::infinity();
            for (int trial = 0; trial < 16 && Clock::now() < end && incumbent_kits < target; ++trial) {
                const Shape& shape = (rng() % 4 != 0)
                    ? angles[rng() % cardinal_count]
                    : angles[rng() % angles.size()];
                const double w = shape.box.width(), h = shape.box.height();
                const double max_x = std::max(wall, length - wall - w);
                const double max_y = std::max(wall, p.width - wall - h);
                double x = uniform(rng, wall, max_x);
                double y = uniform(rng, wall, max_y);
                if (trial % 4 == 0 && layout.size() > 1) {
                    int nb_id = int(rng() % layout.size());
                    if (nb_id != id) {
                        const Box& nb = boxes[nb_id];
                        switch (trial % 16) {
                            case 0: x = nb.right + gap; y = nb.bottom; break;
                            case 4: x = nb.left - w - gap; y = nb.bottom; break;
                            case 8: x = nb.left; y = nb.top + gap; break;
                            default: x = nb.left; y = nb.bottom - h - gap; break;
                        }
                    }
                }
                Placement test = at(type, shape, x, y);
                clamp_to_sheet(test, length, p.width);
                double energy = cost(id, test);
                if (energy < best_score) {
                    best = std::move(test);
                    best_score = energy;
                    if (best_score == 0) break;
                }
            }
            if (std::isfinite(best_score)) update(id, std::move(best));
        }
        soft_decay_weights(0.85);
    }

    void move(int id, double current, int sweep, Time end) {
        Placement best = layout[id];
        double score = current;
        const auto& piece = p.pieces[best.type];
        const Point push = repulsion(id);
        for (double factor : {0.35,0.75,1.15,1.6}) {
            if (Clock::now() >= end) return;
            Placement test = layout[id];
            test.anchor = test.anchor+push*factor;
            clamp_to_sheet(test,length,p.width);
            double energy = cost(id,test,-1,score);
            if (energy < score) {
                best = std::move(test);
                score = energy;
            }
        }
        if (score == 0) {
            update(id,std::move(best));
            return;
        }
        Placement annealed{};
        const double temperature = 32*std::exp2(-sweep/90.0);
        bool accept_uphill = false;
        if (options.move == MoveMode::Fits) {
            // 1. FITS / LS-DT Contact-Line Snapping
            const Box cur_box = boxes[id];
            std::vector<int> colliding_nb, nearby_nb;
            grid.query(cur_box, gap + 40.0, [&](int j) {
                if (j == id) return true;
                if (pair_penalty_boxes(layout[id], cur_box, layout[j], boxes[j]) > 0.0) {
                    colliding_nb.push_back(j);
                } else if (nearby_nb.size() < 12) {
                    nearby_nb.push_back(j);
                }
                return true;
            });
            std::vector<int> neighbors;
            neighbors.reserve(6);
            for (int j : colliding_nb) {
                if (neighbors.size() >= 6) break;
                neighbors.push_back(j);
            }
            for (int j : nearby_nb) {
                if (neighbors.size() >= 6) break;
                neighbors.push_back(j);
            }
            const std::size_t cardinal_count = std::min<std::size_t>(4, piece.angles.size());
            std::vector<Placement> orient_bases;
            orient_bases.reserve(3);
            orient_bases.push_back(layout[id]);
            if (!piece.radius && cardinal_count > 1) {
                const double cur_theta = layout[id].shape().theta;
                const std::size_t start_idx = rng() % cardinal_count;
                for (std::size_t k = 0; k < cardinal_count && orient_bases.size() < 3; ++k) {
                    const Shape& s = piece.angles[(start_idx + k) % cardinal_count];
                    if (std::abs(std::remainder(s.theta - cur_theta, tau)) > 1e-6) {
                        orient_bases.push_back(Placement{best.type, {0, 0}, &s, {}});
                    }
                }
            }
            auto place_at = [&](const Placement& tmpl, double lx, double by) -> Placement {
                Placement cand = tmpl;
                const Box& sb = cand.shape().box;
                cand.anchor = {lx - sb.left, by - sb.bottom};
                clamp_to_sheet(cand, length, p.width);
                return cand;
            };
            bool stop_snap = false;
            for (const Placement& tmpl : orient_bases) {
                if (stop_snap || Clock::now() >= end) break;
                const Box& sb = tmpl.shape().box;
                const double w = sb.width(), h = sb.height();
                const double current_x = cur_box.left, current_y = cur_box.bottom;
                auto try_cand = [&](double lx, double by) -> bool {
                    if (Clock::now() >= end) {
                        stop_snap = true;
                        return true;
                    }
                    Placement test = place_at(tmpl, lx, by);
                    double energy = cost(id, test);
                    if (energy < score) {
                        best = std::move(test);
                        score = energy;
                        if (score == 0) {
                            stop_snap = true;
                            return true;
                        }
                    }
                    return false;
                };
                for (int j : neighbors) {
                    const Box& nb = boxes[j];
                    if (try_cand(nb.right + gap, current_y)) break;
                    if (try_cand(nb.left - w - gap, current_y)) break;
                    if (try_cand(current_x, nb.top + gap)) break;
                    if (try_cand(current_x, nb.bottom - h - gap)) break;
                }
                if (stop_snap) break;
                if (try_cand(wall, current_y)) break;
                if (try_cand(length - wall - w, current_y)) break;
                if (try_cand(current_x, wall)) break;
                if (try_cand(current_x, p.width - wall - h)) break;
            }
            if (score == 0) {
                update(id, std::move(best));
                return;
            }
            // 2. Cardinal-First Local/Global Sampling (16 trials)
            const std::array<double, 6> steps{0.5, 2.0, 8.0, 24.0, 64.0, 140.0};
            const int anneal_trial = int(rng() % 16);
            for (int trial = 0; trial < 16 && Clock::now() < end; ++trial) {
                Placement test = layout[id];
                const Box original = cur_box;
                bool rotated_trial = false;
                if (!piece.radius && (trial % 4 == 2 || trial % 4 == 3)) {
                    rotated_trial = true;
                    if (rng() % 4 != 0) {
                        test.catalog = &piece.angles[rng() % cardinal_count];
                        test.rotated = {};
                    } else if (rng() % 2 == 0) {
                        test.catalog = &piece.angles[rng() % piece.angles.size()];
                        test.rotated = {};
                    } else {
                        test.catalog = nullptr;
                        test.rotated = rotate(piece, wrap(layout[id].shape().theta + uniform(rng, -0.25, 0.25)));
                    }
                }
                if (rotated_trial) {
                    Box changed = test.box();
                    test.anchor = test.anchor + Point{
                        (original.left + original.right - changed.left - changed.right) / 2,
                        (original.bottom + original.top - changed.bottom - changed.top) / 2
                    };
                }
                if (trial % 8 == 7) {
                    Box b = test.box();
                    test.anchor = test.anchor + Point{
                        uniform(rng, wall, std::max(wall, length - wall - b.width())) - b.left,
                        uniform(rng, wall, std::max(wall, p.width - wall - b.height())) - b.bottom
                    };
                } else {
                    double step = steps[(trial + rng()) % steps.size()];
                    test.anchor = test.anchor + Point{uniform(rng, -step, step), uniform(rng, -step, step)};
                }
                clamp_to_sheet(test, length, p.width);
                double energy = cost(id, test);
                if (energy < score) {
                    best = std::move(test);
                    score = energy;
                    if (score == 0) break;
                } else if (trial == anneal_trial && energy > current &&
                           uniform(rng, 0, 1) < std::exp((current - energy) / temperature)) {
                    annealed = std::move(test);
                    accept_uphill = true;
                }
            }
            // 3. Sparrow Coordinate Polish (arXiv:2509.13329v1 Alg. 7)
            if (score > 0 && score < current && Clock::now() < end) {
                for (double step : {6.0, 2.0, 0.6, 0.15}) {
                    if (score == 0 || Clock::now() >= end) break;
                    const std::array<Point, 4> dirs{{{step, 0.0}, {-step, 0.0}, {0.0, step}, {0.0, -step}}};
                    for (Point d : dirs) {
                        if (Clock::now() >= end) break;
                        Placement test = best;
                        test.anchor = test.anchor + d;
                        clamp_to_sheet(test, length, p.width);
                        double energy = cost(id, test);
                        if (energy < score) {
                            best = std::move(test);
                            score = energy;
                            if (score == 0) break;
                        }
                    }
                }
            }
        } else {
            const std::array<double,8> steps{0.1,0.5,1.5,4,12,30,70,160};
            const int anneal_trial = int(rng()%24);
            for (int trial = 0; trial < 24 && Clock::now() < end; ++trial) {
                Placement test = layout[id];
                Box original = boxes[id];
                if (!piece.radius && trial % 5 == 2) {
                    test.catalog = nullptr;
                    test.rotated = rotate(piece,wrap(layout[id].shape().theta+uniform(rng,-0.25,0.25)));
                } else if (trial % 5 == 3) {
                    test.catalog = &piece.angles[rng()%piece.angles.size()];
                    test.rotated = {};
                }
                if (trial % 5 >= 2) {
                    Box changed = test.box();
                    test.anchor = test.anchor+Point{(original.left+original.right-changed.left-changed.right)/2,
                                                   (original.bottom+original.top-changed.bottom-changed.top)/2};
                }
                double step = steps[(trial+rng())%steps.size()];
                if (trial % 7 == 6) {
                    Box b = test.box();
                    test.anchor = test.anchor+Point{uniform(rng,wall,p.length-wall-b.width())-b.left,
                                                   uniform(rng,wall,p.width-wall-b.height())-b.bottom};
                } else {
                    test.anchor = test.anchor+Point{uniform(rng,-step,step),uniform(rng,-step,step)};
                }
                clamp_to_sheet(test,length,p.width);
                double energy = (trial == anneal_trial) ? cost(id,test) : cost(id,test,-1,score);
                if (energy < score) {
                    best = std::move(test);
                    score = energy;
                    if (score == 0) break;
                } else if (trial == anneal_trial && energy > current &&
                           uniform(rng,0,1) < std::exp((current-energy)/temperature)) {
                    annealed = std::move(test);
                    accept_uphill = true;
                }
            }
            if (score > 0 && score < 4.0 && Clock::now() < end) {
                for (double step : {1.2, 0.3}) {
                    if (score == 0 || Clock::now() >= end) break;
                    const std::array<Point, 4> dirs{{{step, 0.0}, {-step, 0.0}, {0.0, step}, {0.0, -step}}};
                    for (Point d : dirs) {
                        if (Clock::now() >= end) break;
                        Placement test = best;
                        test.anchor = test.anchor + d;
                        clamp_to_sheet(test, length, p.width);
                        double energy = cost(id, test, -1, score);
                        if (energy < score) {
                            best = std::move(test);
                            score = energy;
                            if (score == 0) break;
                        }
                    }
                }
            }
        }
        if (score < current) {
            update(id,std::move(best));
        } else if (accept_uphill) {
            update(id,std::move(annealed));
        } else if (sweep > 0 && layout.size() > 1) {
            int other = -1;
            if (options.swap == SwapMode::Smart) {
                if (rng() % 2 == 0) {
                    std::vector<int> blockers;
                    const Box id_box = boxes[id];
                    grid.query(id_box, gap, [&](int j) {
                        if (j != id && pair_penalty_boxes(layout[id], id_box, layout[j], boxes[j]) > 0.0)
                            blockers.push_back(j);
                        return true;
                    });
                    if (!blockers.empty())
                        other = blockers[rng() % blockers.size()];
                }
                if (other < 0) {
                    if (area_order.size() != layout.size()) rebuild_area_order();
                    std::vector<int> candidates;
                    const std::size_t top_n = std::max<std::size_t>(1, (area_order.size() * 35 + 99) / 100);
                    const double id_area = p.pieces[layout[id].type].area;
                    if (rng() % 2 == 0) {
                        for (std::size_t idx = 0; idx < top_n && idx < area_order.size(); ++idx) {
                            const int j = area_order[idx];
                            if (j != id) candidates.push_back(j);
                        }
                    } else {
                        for (int j = 0; j < int(layout.size()); ++j) {
                            if (j == id) continue;
                            const double ratio = p.pieces[layout[j].type].area / id_area;
                            if (ratio >= 0.4 && ratio <= 2.5) candidates.push_back(j);
                        }
                    }
                    other = !candidates.empty() ? candidates[rng() % candidates.size()]
                                                : int(rng() % layout.size());
                }
            } else {
                other = int(rng() % layout.size());
            }
            if (other == id) return;
            Placement a = layout[id], b = layout[other];
            const Box x = boxes[id], y = boxes[other];
            Point shift{(y.left+y.right-x.left-x.right)/2,(y.bottom+y.top-x.bottom-x.top)/2};
            a.anchor = a.anchor+shift;
            b.anchor = b.anchor-shift;
            clamp_to_sheet(a,length,p.width);
            clamp_to_sheet(b,length,p.width);
            // The old mutual penalty is counted once in this comparison.
            double old = cost(id,layout[id],other)+cost(other,layout[other],id);
            double mutual = pair_penalty_boxes(layout[id],x,layout[other],y);
            const auto found = weights.find(pair_key(id,other));
            double weight = found == weights.end() ? 1.0 : found->second;
            auto eval_pair = [&](const Placement& pa, const Placement& pb) {
                return cost(id,pa,other)+cost(other,pb,id)+weight*pair_penalty(pa,pb);
            };
            double next = eval_pair(a,b);
            if (options.swap == SwapMode::Smart) {
                auto rotate_90 = [&](Placement pose) -> Placement {
                    const Piece& pc = p.pieces[pose.type];
                    if (pc.radius) return pose;
                    const Box orig = pose.box();
                    const double target_theta = wrap(pose.shape().theta + tau / 4.0);
                    const Shape* matched = nullptr;
                    for (const Shape& s : pc.angles) {
                        if (std::abs(std::remainder(s.theta - target_theta, tau)) < 1e-6) {
                            matched = &s;
                            break;
                        }
                    }
                    if (matched) {
                        pose.catalog = matched;
                        pose.rotated = {};
                    } else {
                        pose.catalog = nullptr;
                        pose.rotated = rotate(pc, target_theta);
                    }
                    const Box changed = pose.box();
                    pose.anchor = pose.anchor + Point{
                        (orig.left + orig.right - changed.left - changed.right) / 2,
                        (orig.bottom + orig.top - changed.bottom - changed.top) / 2
                    };
                    clamp_to_sheet(pose, length, p.width);
                    return pose;
                };
                const bool diff_aspect = (x.width() - x.height()) * (y.width() - y.height()) < 0.0;
                const bool elongated = x.width() > x.height() * 1.15 || x.height() > x.width() * 1.15 ||
                                       y.width() > y.height() * 1.15 || y.height() > y.width() * 1.15;
                if (diff_aspect || elongated) {
                    if (!p.pieces[layout[id].type].radius) {
                        Placement ra = rotate_90(a);
                        const double cand = eval_pair(ra, b);
                        if (cand < next) {
                            next = cand;
                            a = std::move(ra);
                        }
                    }
                    if (!p.pieces[layout[other].type].radius) {
                        Placement rb = rotate_90(b);
                        const double cand = eval_pair(a, rb);
                        if (cand < next) {
                            next = cand;
                            b = std::move(rb);
                        }
                    }
                }
            }
            if (next < old+weight*mutual) {
                update(id,std::move(a));
                update(other,std::move(b));
            }
        }
    }

    void compress(double target, Phase* profile) {
        PhaseTimer timer(profile);
        double ratio = target/length;
        length = target;
        for (int i = 0; i < int(layout.size()); ++i) {
            Placement pose = layout[i];
            double left = boxes[i].left;
            pose.anchor.x -= (left-wall)*(1-ratio);
            clamp_to_sheet(pose,length,p.width);
            update(i,std::move(pose));
        }
    }
};

void optimize(const Problem& p, int worker, Rng& rng, Time end, Incumbent& incumbent, SearchOptions options,
              WorkerProfile* profile) {
    PhaseTimer timer(profile ? &profile->optimize : nullptr);
    auto* compact = profile ? &profile->compact : nullptr;
    auto* compress = profile ? &profile->strip_compress : nullptr;
    for (int restart = 0; Clock::now() < end; ++restart) {
        auto [base,source] = incumbent.snapshot();
        int k = base+1;
        if (k > p.upper) return;
        int mode = worker+restart;
        auto types = order(p,mode,rng);
        double width_factor = 1.0;
        // Try compressing a complete, slightly oversize strip on alternate
        // restarts. Other restarts insert the missing kit into the incumbent.
        if (mode % 3 == 1 && k < 100) {
            PhaseTimer strip_timer(profile ? &profile->strip_build : nullptr);
            double strip_length = p.length*(1.05+0.05*(mode%4));
            auto strip_end = std::min(end,Clock::now()+std::chrono::milliseconds(350));
            Builder strip(p,strip_length,strip_end,mode);
            if (add_kits(strip,p,types,k,mode,&incumbent.kits)) {
                width_factor = std::max(1.0, (strip.span+wall)/p.length);
                source = std::move(strip.layout);
            }
        }
        if (incumbent.kits >= k) continue;
        if (source.size() < std::size_t(k*p.kit_size))
            compact_layout(p,source,std::min(end,Clock::now()+std::chrono::milliseconds(90)),compact);
        if (incumbent.kits >= k) continue;
        PhaseTimer setup(profile ? &profile->repair_setup : nullptr);
        Repair repair(p,p.length*width_factor,rng,std::move(source),options);
        if (repair.layout.size() < std::size_t(k*p.kit_size)) {
            for (int type : types) {
                for (int i = 0; i < p.pieces[type].quantity && incumbent.kits < k; ++i) {
                    if (repair.append(type,end,incumbent.kits,k)) continue;
                    if (incumbent.kits < k) return;
                    break;
                }
                if (incumbent.kits >= k) break;
            }
            repair.rebuild_area_order();
        }
        setup.finish();
        double effective_length = p.length*width_factor;
        int stagnant = 0;
        const int max_sweeps = options.move == MoveMode::Fits ? 1400 : 900;
        Layout best_near_layout;
        double best_near_energy = std::numeric_limits<double>::infinity();
        int kicks_used = 0;
        PhaseTimer sweeps(profile ? &profile->repair_sweeps : nullptr);
        for (int sweep = 0; sweep < max_sweeps && stagnant < 22 && Clock::now() < end && incumbent.kits < k; ++sweep) {
            std::vector<int> conflicts;
            double unweighted_energy = 0.0;
            for (int i = 0; i < int(repair.layout.size()) && Clock::now() < end && incumbent.kits < k; ++i) {
                if (repair.cost(i,repair.layout[i],-1,1e-18) > 0) {
                    conflicts.push_back(i);
                    if (options.move == MoveMode::Fits)
                        unweighted_energy += repair.unweighted_cost(i);
                }
            }
            if (incumbent.kits >= k) break;
            if (conflicts.empty()) {
                if (effective_length <= p.length) {
                    compact_layout(p,repair.layout,std::min(end-std::chrono::milliseconds(15),
                                                             Clock::now()+std::chrono::milliseconds(90)),compact);
                    incumbent.offer(k,repair.layout,profile);
                    break;
                }
                effective_length = std::max(p.length, effective_length*0.992);
                repair.compress(effective_length,compress);
                best_near_energy = std::numeric_limits<double>::infinity();
                best_near_layout.clear();
                continue;
            }
            if (options.move == MoveMode::Fits && unweighted_energy < best_near_energy) {
                best_near_energy = unweighted_energy;
                best_near_layout = repair.layout;
            }
            std::shuffle(conflicts.begin(),conflicts.end(),rng);
            bool moved = false;
            for (int id : conflicts) {
                if (Clock::now() >= end) return;
                if (incumbent.kits >= k) break;
                double before = repair.cost(id,repair.layout[id]);
                if (before <= 0) continue;
                repair.move(id,before,sweep,rng()%2 ? end : std::min(end,Clock::now()+std::chrono::milliseconds(15)));
                moved |= repair.cost(id,repair.layout[id]) < before;
            }
            if (incumbent.kits >= k) break;
            stagnant = moved ? 0 : stagnant+1;
            if (options.move == MoveMode::Fits && stagnant >= 18 && kicks_used < 4 &&
                Clock::now() < end && incumbent.kits < k) {
                if (std::isfinite(best_near_energy) && !best_near_layout.empty()) {
                    repair.restore_layout(best_near_layout);
                    conflicts.clear();
                    for (int i = 0; i < int(repair.layout.size()) && Clock::now() < end && incumbent.kits < k; ++i)
                        if (repair.cost(i,repair.layout[i]) > 0) conflicts.push_back(i);
                }
                if (!conflicts.empty() && Clock::now() < end && incumbent.kits < k)
                    repair.disrupt_cluster(conflicts, end, incumbent.kits, k);
                stagnant = 0;
                ++kicks_used;
                continue;
            }
            if (sweep%40 == 39) repair.decay_weights();
            if (stagnant || sweep%5 == 4)
                repair.update_gls_weights(conflicts);
            if (sweep%24 == 23) {
                effective_length = std::max(p.length,effective_length*0.994);
                if (effective_length == p.length) {
                    repair.compress(effective_length/0.998,compress);
                }
                repair.compress(effective_length,compress);
                best_near_energy = std::numeric_limits<double>::infinity();
                best_near_layout.clear();
            }
        }
    }
}

auto elapsed_us(Clock::duration duration) {
    return std::chrono::duration_cast<std::chrono::microseconds>(duration).count();
}

void append_phase(std::ostream& out, const char* name, const Phase& phase) {
    out << '"' << name << "\":{\"calls\":" << phase.calls << ",\"elapsed_us\":" << elapsed_us(phase.elapsed) << '}';
}

void append_write(std::ostream& out, const WriteProfile& write) {
    if (!write.total.calls) {
        out << "null";
        return;
    }
    out << "{\"n\":" << write.n << ",\"poses\":" << write.poses << ",\"bytes\":" << write.bytes
        << ",\"started_us\":" << elapsed_us(write.started_after) << ",\"total_us\":" << elapsed_us(write.total.elapsed)
        << ",\"serialization_us\":" << elapsed_us(write.serialization.elapsed)
        << ",\"flush_or_close_us\":" << elapsed_us(write.flush_or_close.elapsed)
        << ",\"success\":" << (write.success ? "true" : "false") << '}';
}

void emit_phase_profile(const TeamProfile& profile, std::size_t input_bytes, double search_seconds,
                        Clock::duration wall_through_output) {
    const auto budget = std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::duration<double>(search_seconds));
    std::ostringstream out;
    out << "{\"event\":\"team_phase_profile\",\"schema_version\":1,\"clock\":\"steady_clock\""
        << ",\"search_budget_us\":" << budget.count()
        << ",\"wall_through_output_us\":" << elapsed_us(wall_through_output)
        << ",\"input_bytes\":" << input_bytes << ",\"phases\":{";
    append_phase(out,"input_read",profile.input_read);
    constexpr struct {
        const char* name;
        Phase TeamProfile::*phase;
    } main_phases[] = {
        {"problem_setup", &TeamProfile::problem_setup}, {"seed_import", &TeamProfile::seed_import},
        {"motif_preparation", &TeamProfile::motif_preparation}, {"search_wall", &TeamProfile::search},
    };
    for (const auto& [name, phase] : main_phases) {
        out << ',';
        append_phase(out,name,profile.*phase);
    }
    // Workers own their counters exclusively, and have all joined by here.
    constexpr struct {
        const char* name;
        Phase WorkerProfile::*phase;
    } worker_phases[] = {
        {"tile", &WorkerProfile::tile}, {"interleave", &WorkerProfile::interleave}, {"compact", &WorkerProfile::compact},
        {"optimize", &WorkerProfile::optimize}, {"strip_build", &WorkerProfile::strip_build},
        {"repair_setup", &WorkerProfile::repair_setup}, {"repair_sweeps", &WorkerProfile::repair_sweeps},
        {"strip_compress", &WorkerProfile::strip_compress}, {"offer", &WorkerProfile::offer},
    };
    for (const auto& [name, phase] : worker_phases) {
        Phase total;
        for (const auto& worker : profile.workers) {
            total.elapsed += (worker.*phase).elapsed;
            total.calls += (worker.*phase).calls;
        }
        out << ',';
        append_phase(out,name,total);
    }
    out << "},\"native_proposals\":{\"retained_updates\":" << profile.retained_updates
        << ",\"quota_increases\":" << profile.quota_increases << ",\"max_poses\":" << profile.max_poses
        << ",\"first_update_us\":";
    if (profile.retained_updates) out << elapsed_us(profile.first_update);
    else out << "null";
    out << ",\"last_update_us\":";
    if (profile.retained_updates) out << elapsed_us(profile.last_update);
    else out << "null";
    out << "},\"writes\":{\"first\":";
    append_write(out,profile.first);
    out << ",\"previous\":";
    append_write(out,profile.previous);
    out << ",\"final_stdout\":";
    append_write(out,profile.final_stdout);
    out << "}}\n";
    std::cerr << out.str();
}

} // namespace

int main(int argc, char** argv) {
    try {
        if (argc < 2 || argc%2 != 0)
            throw std::runtime_error("usage: v064_sota_solver input.json --seconds N --seed N [--threads N] [--max-k N] [--gls-mode legacy|metr|sparrow] [--swap-mode random|smart] [--move-mode legacy|fits] [--seed-layout PATH] [--first-proposal PATH] [--admission-headroom on|off] [--profile-phases on|off]");
        double seconds = 3;
        std::uint64_t seed = 0;
        int threads = std::clamp(int(std::thread::hardware_concurrency()),1,8), max_k = pose_limit;
        std::string checkpoint, seed_layout_path, first_proposal;
        bool reserve_admission = true;
        bool profile_phases = false;
        SearchOptions options{};
        for (int i = 2; i < argc; i += 2) {
            std::string flag = argv[i];
            if (flag == "--seconds") seconds = std::stod(argv[i+1]);
            else if (flag == "--seed") seed = std::stoull(argv[i+1]);
            else if (flag == "--threads") threads = std::stoi(argv[i+1]);
            else if (flag == "--max-k") max_k = std::stoi(argv[i+1]);
            else if (flag == "--checkpoint") checkpoint = argv[i+1];
            else if (flag == "--first-proposal") first_proposal = argv[i+1];
            else if (flag == "--seed-layout") seed_layout_path = argv[i+1];
            else if (flag == "--admission-headroom") {
                const std::string val = argv[i+1];
                if (val != "on" && val != "off") throw std::runtime_error("invalid --admission-headroom: " + val);
                reserve_admission = val == "on";
            } else if (flag == "--profile-phases") {
                const std::string val = argv[i+1];
                if (val != "on" && val != "off") throw std::runtime_error("invalid --profile-phases: " + val);
                profile_phases = val == "on";
            }
            else if (flag == "--gls-mode") {
                std::string val = argv[i+1];
                if (val == "legacy") options.gls = GlsMode::Legacy;
                else if (val == "metr") options.gls = GlsMode::Metr;
                else if (val == "sparrow") options.gls = GlsMode::Sparrow;
                else throw std::runtime_error("invalid --gls-mode: " + val);
            } else if (flag == "--swap-mode") {
                std::string val = argv[i+1];
                if (val == "random") options.swap = SwapMode::Random;
                else if (val == "smart") options.swap = SwapMode::Smart;
                else throw std::runtime_error("invalid --swap-mode: " + val);
            } else if (flag == "--move-mode") {
                std::string val = argv[i+1];
                if (val == "legacy") options.move = MoveMode::Legacy;
                else if (val == "fits") options.move = MoveMode::Fits;
                else throw std::runtime_error("invalid --move-mode: " + val);
            } else throw std::runtime_error("unknown option " + flag);
        }
        if (!(seconds > 0) || !std::isfinite(seconds) || seconds > 86400 ||
            threads < 1 || threads > 64 || max_k < 1)
            throw std::runtime_error("invalid time, threads or quota");
        TeamProfile measurements;
        TeamProfile* profile = profile_phases ? &measurements : nullptr;
        const auto start = Clock::now();
        auto from_start = [&](double time) {
            return start+std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(time));
        };
        PhaseTimer read(profile ? &profile->input_read : nullptr,start);
        std::ifstream file(argv[1],std::ios::binary);
        if (!file) throw std::runtime_error("cannot open input");
        std::string input(1<<20,'\0');
        file.read(input.data(),input.size());
        input.resize(file.gcount());
        if (file.peek() != std::ifstream::traits_type::eof())
            throw std::runtime_error("input exceeds byte limit");
        read.finish();
        PhaseTimer setup(profile ? &profile->problem_setup : nullptr);
        Problem p = read_problem(Parser(input).parse());
        p.upper = std::min(p.upper,max_k);
        const double search_seconds = reserve_admission && !checkpoint.empty()
            ? seconds-admission_headroom(p,seconds) : seconds;
        const auto end = from_start(search_seconds);
        Incumbent incumbent(p,start,end,checkpoint,first_proposal,profile);
        setup.finish();
        std::cerr << "{\"event\":\"team_search\",\"search_seconds\":" << search_seconds << "}\n";
        bool seeded = false;
        if (!seed_layout_path.empty()) {
            PhaseTimer load_seed(profile ? &profile->seed_import : nullptr);
            int seed_k = 0;
            Layout seed_layout = read_seed_layout(p, seed_layout_path, seed_k);
            if (seed_k > 0) {
                incumbent.seed(seed_k, std::move(seed_layout));
                seeded = true;
                std::cerr << "{\"event\":\"team_seed_loaded\",\"n\":" << seed_k << "}\n";
            }
        }
        PhaseTimer search(profile ? &profile->search : nullptr);
        if (p.upper > 0 && incumbent.kits < p.upper && Clock::now() < end) {
            std::vector<std::jthread> workers;
            if (profile) profile->workers.resize(threads);
            if (seeded) {
                for (int worker = 0; worker < threads; ++worker) {
                    workers.emplace_back([&,worker] {
                        Rng rng(seed+0x9e3779b97f4a7c15ULL*worker);
                        auto* phases = profile ? &profile->workers[worker] : nullptr;
                        optimize(p,worker,rng,end,incumbent,options,phases);
                    });
                }
            } else {
                const Time initial_end = options.move == MoveMode::Fits
                    ? from_start(std::min(0.6, seconds * 0.08))
                    : from_start(std::min(0.95, seconds * 0.15));
                PhaseTimer motif(profile ? &profile->motif_preparation : nullptr);
                prepare_motifs(p,std::min(initial_end,Clock::now()+std::chrono::milliseconds(35)));
                motif.finish();
                for (int worker = 0; worker < threads; ++worker) {
                    workers.emplace_back([&,worker] {
                        Rng rng(seed+0x9e3779b97f4a7c15ULL*worker);
                        auto* phases = profile ? &profile->workers[worker] : nullptr;
                        auto types = order(p,worker,rng);
                        tile(p,1+worker%2,types,worker,initial_end,incumbent,phases);
                        if (incumbent.kits < p.upper) interleave(p,types,worker,initial_end,incumbent,phases);
                        if (incumbent.kits < p.upper) {
                            // Keep one lane on clean constructions while other
                            // workers attempt repairs of the shared incumbent.
                            if (worker == 0 || threads == 1) {
                                Time construction_end = options.move == MoveMode::Fits
                                    ? from_start(std::min(2.5, search_seconds * 0.12))
                                    : from_start(search_seconds*(threads == 1 ? 0.38 : 0.80));
                                int stagnant_modes = 0;
                                for (int mode = threads; Clock::now() < construction_end && incumbent.kits < p.upper; ++mode) {
                                    const int before_kits = incumbent.kits.load();
                                    auto alternate = order(p,mode,rng);
                                    Time slice = std::min(construction_end,Clock::now()+std::chrono::milliseconds(275));
                                    if (mode % 3 == 0) interleave(p,alternate,mode,slice,incumbent,phases);
                                    else tile(p,1+mode%2,alternate,mode,slice,incumbent,phases);
                                    if (options.move == MoveMode::Fits) {
                                        if (incumbent.kits.load() > before_kits) stagnant_modes = 0;
                                        else if (++stagnant_modes >= 3) break;
                                    }
                                }
                            }
                            optimize(p,worker,rng,end,incumbent,options,phases);
                        }
                    });
                }
            }
            incumbent.report_workers(workers.size());
        } else incumbent.report_workers(0);
        search.finish();
        incumbent.emit();
        if (profile) emit_phase_profile(*profile,input.size(),search_seconds,Clock::now()-start);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 2;
    }
}
