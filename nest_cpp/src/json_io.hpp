#pragma once

#include "types.hpp"

#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace nest {

struct JsonValue {
    enum Type { NUL, BOOL, NUM, STR, ARR, OBJ } type = NUL;
    bool bval = false;
    double nval = 0.0;
    std::string sval;
    std::vector<JsonValue> arr;
    std::map<std::string, JsonValue> obj;

    const JsonValue& at(const std::string& k) const {
        auto it = obj.find(k);
        if (it == obj.end()) throw std::runtime_error("Missing JSON key: " + k);
        return it->second;
    }
    bool has(const std::string& k) const { return obj.find(k) != obj.end(); }
};

class JsonParser {
    const std::string& s_;
    size_t i_ = 0;

    void skip_ws() {
        while (i_ < s_.size() && std::isspace(static_cast<unsigned char>(s_[i_]))) ++i_;
    }

    char peek() {
        skip_ws();
        if (i_ >= s_.size()) throw std::runtime_error("Unexpected end of JSON");
        return s_[i_];
    }

    std::string parse_string() {
        if (s_[i_] != '"') throw std::runtime_error("Expected '\"'");
        ++i_;
        std::string out;
        while (i_ < s_.size()) {
            char c = s_[i_++];
            if (c == '"') return out;
            if (c == '\\') {
                if (i_ >= s_.size()) throw std::runtime_error("Bad escape in JSON string");
                char e = s_[i_++];
                switch (e) {
                    case '"': out.push_back('"'); break;
                    case '\\': out.push_back('\\'); break;
                    case '/': out.push_back('/'); break;
                    case 'b': out.push_back('\b'); break;
                    case 'f': out.push_back('\f'); break;
                    case 'n': out.push_back('\n'); break;
                    case 'r': out.push_back('\r'); break;
                    case 't': out.push_back('\t'); break;
                    default: out.push_back(e); break;
                }
            } else {
                out.push_back(c);
            }
        }
        throw std::runtime_error("Unterminated JSON string");
    }

    double parse_number() {
        size_t start = i_;
        if (s_[i_] == '-') ++i_;
        while (i_ < s_.size() && (std::isdigit(static_cast<unsigned char>(s_[i_])) ||
                                  s_[i_] == '.' || s_[i_] == 'e' || s_[i_] == 'E' ||
                                  s_[i_] == '+' || s_[i_] == '-')) {
            ++i_;
        }
        std::string tok = s_.substr(start, i_ - start);
        char* endp = nullptr;
        double val = std::strtod(tok.c_str(), &endp);
        if (endp == tok.c_str() || !std::isfinite(val)) {
            throw std::runtime_error("Invalid JSON number: " + tok);
        }
        return val;
    }

public:
    explicit JsonParser(const std::string& s) : s_(s) {}

    JsonValue parse() {
        char c = peek();
        JsonValue v;
        if (c == '{') {
            v.type = JsonValue::OBJ;
            ++i_;
            if (peek() == '}') { ++i_; return v; }
            while (true) {
                if (peek() != '"') throw std::runtime_error("Expected object key");
                std::string k = parse_string();
                if (peek() != ':') throw std::runtime_error("Expected ':'");
                ++i_;
                v.obj[k] = parse();
                char nxt = peek();
                if (nxt == ',') { ++i_; continue; }
                if (nxt == '}') { ++i_; break; }
                throw std::runtime_error("Expected ',' or '}'");
            }
        } else if (c == '[') {
            v.type = JsonValue::ARR;
            ++i_;
            if (peek() == ']') { ++i_; return v; }
            while (true) {
                v.arr.push_back(parse());
                char nxt = peek();
                if (nxt == ',') { ++i_; continue; }
                if (nxt == ']') { ++i_; break; }
                throw std::runtime_error("Expected ',' or ']'");
            }
        } else if (c == '"') {
            v.type = JsonValue::STR;
            v.sval = parse_string();
        } else if (c == 't' && s_.compare(i_, 4, "true") == 0) {
            v.type = JsonValue::BOOL; v.bval = true; i_ += 4;
        } else if (c == 'f' && s_.compare(i_, 5, "false") == 0) {
            v.type = JsonValue::BOOL; v.bval = false; i_ += 5;
        } else if (c == 'n' && s_.compare(i_, 4, "null") == 0) {
            v.type = JsonValue::NUL; i_ += 4;
        } else {
            v.type = JsonValue::NUM;
            v.nval = parse_number();
        }
        return v;
    }
};

inline double polygon_area_ccw(const std::vector<Vec2>& pts) {
    double a = 0.0;
    size_t n = pts.size();
    for (size_t i = 0; i < n; ++i) {
        const Vec2& p = pts[i];
        const Vec2& q = pts[(i + 1) % n];
        a += p.x * q.y - p.y * q.x;
    }
    return 0.5 * a;
}

inline Problem parse_problem_string(const std::string& content) {
    JsonParser parser(content);
    JsonValue root = parser.parse();
    if (root.type != JsonValue::OBJ) throw std::runtime_error("Input root must be a JSON object");

    Problem prob;
    prob.L = static_cast<int>(std::llround(root.at("L").nval));
    prob.W = static_cast<int>(std::llround(root.at("W").nval));
    prob.gap = 1.0;

    const auto& pcs = root.at("pieces").arr;
    prob.pieces.reserve(pcs.size());
    prob.kit_area = 0.0;
    prob.kit_piece_count = 0;

    for (const auto& rec : pcs) {
        PieceType pt;
        pt.id = rec.at("id").sval;
        pt.quantity = static_cast<int>(std::llround(rec.at("quantity").nval));
        if (rec.has("radius")) {
            pt.is_circle = true;
            pt.radius = static_cast<int>(std::llround(rec.at("radius").nval));
            pt.centroid = Vec2(0.0, 0.0);
            pt.area = PI * static_cast<double>(pt.radius) * static_cast<double>(pt.radius);
            pt.bounding_radius = static_cast<double>(pt.radius);
        } else {
            pt.is_circle = false;
            const auto& vs = rec.at("vertices").arr;
            pt.vertices.reserve(vs.size());
            double sx = 0.0, sy = 0.0;
            for (const auto& p : vs) {
                Vec2 v(p.arr[0].nval, p.arr[1].nval);
                pt.vertices.push_back(v);
                sx += v.x;
                sy += v.y;
            }
            pt.centroid = Vec2(sx / pt.vertices.size(), sy / pt.vertices.size());
            pt.local_verts.reserve(pt.vertices.size());
            double max_r2 = 0.0;
            for (const auto& v : pt.vertices) {
                Vec2 lv = v - pt.centroid;
                pt.local_verts.push_back(lv);
                double r2 = lv.norm2();
                if (r2 > max_r2) max_r2 = r2;
            }
            pt.bounding_radius = std::sqrt(max_r2);
            pt.area = std::fabs(polygon_area_ccw(pt.vertices));
        }
        prob.kit_area += pt.quantity * pt.area;
        prob.kit_piece_count += pt.quantity;
        prob.pieces.push_back(pt);
    }

    double sheet_area = static_cast<double>(prob.L) * static_cast<double>(prob.W);
    prob.area_upper_bound = (prob.kit_area > 0.0)
        ? static_cast<int>(std::floor((sheet_area + 1e-6) / prob.kit_area))
        : 0;
    return prob;
}

inline Problem parse_problem_file(const std::string& path) {
    std::ifstream ifs(path, std::ios::binary);
    if (!ifs) throw std::runtime_error("Cannot open input file: " + path);
    std::ostringstream oss;
    oss << ifs.rdbuf();
    return parse_problem_string(oss.str());
}

inline std::string json_escape(const std::string& s) {
    std::string out;
    out.reserve(s.size() + 2);
    for (char c : s) {
        if (c == '"' || c == '\\') { out.push_back('\\'); out.push_back(c); }
        else out.push_back(c);
    }
    return out;
}

// Serialize complete kits to exact contest JSON format (>= 10 decimal places).
inline std::string serialize_placements(const Problem& prob, const std::vector<Pose>& poses) {
    std::vector<std::vector<Pose>> by_type(prob.pieces.size());
    for (const auto& p : poses) {
        if (p.type_index < 0 || p.type_index >= static_cast<int>(prob.pieces.size())) {
            throw std::runtime_error("Invalid pose type_index");
        }
        by_type[p.type_index].push_back(p);
    }

    int kit_count = 0;
    if (!prob.pieces.empty()) {
        kit_count = static_cast<int>(by_type[0].size()) / prob.pieces[0].quantity;
        for (size_t t = 0; t < prob.pieces.size(); ++t) {
            if (static_cast<int>(by_type[t].size()) != kit_count * prob.pieces[t].quantity) {
                throw std::runtime_error("Incomplete kit count in serialize_placements");
            }
        }
    }

    std::string out;
    out.reserve(poses.size() * 256 + 32);
    out += "{\"placements\":[";
    char buf[64];
    bool first_rec = true;
    for (int s_idx = 0; s_idx < kit_count; ++s_idx) {
        int set_id = s_idx + 1;
        for (size_t t = 0; t < prob.pieces.size(); ++t) {
            const auto& pt = prob.pieces[t];
            const std::string escaped_id = json_escape(pt.id);
            size_t base = static_cast<size_t>(s_idx) * pt.quantity;
            for (int q = 0; q < pt.quantity; ++q) {
                const Pose& pose = by_type[t][base + q];
                if (!first_rec) out.push_back(',');
                first_rec = false;

                std::snprintf(buf, sizeof(buf), "{\"set_id\":%d,\"piece_id\":\"", set_id);
                out += buf;
                out += escaped_id;
                if (pt.is_circle) {
                    std::snprintf(buf, sizeof(buf), "\",\"center\":[%.10f,%.10f]}", pose.cx, pose.cy);
                    out += buf;
                } else {
                    out += "\",\"vertices\":[";
                    double c = std::cos(pose.theta);
                    double s = std::sin(pose.theta);
                    for (size_t vi = 0; vi < pt.local_verts.size(); ++vi) {
                        if (vi > 0) out.push_back(',');
                        Vec2 w = rotate_cs(pt.local_verts[vi], c, s);
                        std::snprintf(buf, sizeof(buf), "[%.10f,%.10f]", pose.cx + w.x, pose.cy + w.y);
                        out += buf;
                    }
                    out += "]}";
                }
            }
        }
    }
    out += "]}";
    return out;
}

inline std::string web_display_code(size_t index) {
    size_t t = index + 1;
    std::string out;
    while (t > 0) {
        t--;
        out.insert(out.begin(), static_cast<char>('A' + (t % 26)));
        t /= 26;
    }
    return out;
}

inline Vec2 polygon_area_centroid(const std::vector<Vec2>& pts) {
    double t = 0.0, cx = 0.0, cy = 0.0;
    size_t n = pts.size();
    for (size_t i = 0; i < n; ++i) {
        const Vec2& a = pts[i];
        const Vec2& b = pts[(i + 1) % n];
        double cr = a.x * b.y - b.x * a.y;
        t += cr;
        cx += (a.x + b.x) * cr;
        cy += (a.y + b.y) * cr;
    }
    if (std::fabs(t) < 1e-12) return Vec2(0.0, 0.0);
    return Vec2(cx / (3.0 * t), cy / (3.0 * t));
}

// Serialize placements with piece_ref, A1/A2 display codes, AND exact web rotation/x/y
// (supports both cardinal and arbitrary continuous angles [0, 360) on the official web demo).
inline std::string serialize_placements_for_web(const Problem& prob, const std::vector<Pose>& poses,
                                                const std::string& input_filename) {
    std::vector<std::vector<Pose>> by_type(prob.pieces.size());
    for (const auto& p : poses) by_type[p.type_index].push_back(p);
    int kit_count = prob.pieces.empty() ? 0
        : static_cast<int>(by_type[0].size()) / prob.pieces[0].quantity;

    // Precompute web demo's area centroid (gx, gy) and bounding radius around it
    std::vector<Vec2> area_g(prob.pieces.size());
    std::vector<double> area_r(prob.pieces.size(), 0.0);
    for (size_t t = 0; t < prob.pieces.size(); ++t) {
        const auto& pt = prob.pieces[t];
        if (!pt.is_circle) {
            area_g[t] = polygon_area_centroid(pt.vertices);
            double mr = 0.0;
            for (const auto& v : pt.vertices) {
                double d = std::hypot(v.x - area_g[t].x, v.y - area_g[t].y);
                if (d > mr) mr = d;
            }
            area_r[t] = mr;
        }
    }

    std::string out;
    out.reserve(poses.size() * 320 + 32);
    out += "{\"placements\":[";
    char buf[128];
    bool first_rec = true;
    for (int s_idx = 0; s_idx < kit_count; ++s_idx) {
        int set_id = s_idx + 1;
        for (size_t t = 0; t < prob.pieces.size(); ++t) {
            const auto& pt = prob.pieces[t];
            std::string code = web_display_code(t);
            std::string ref = json_escape(input_filename + "::" + code);
            size_t base = static_cast<size_t>(s_idx) * pt.quantity;
            for (int q = 0; q < pt.quantity; ++q) {
                const Pose& pose = by_type[t][base + q];
                if (!first_rec) out.push_back(',');
                first_rec = false;

                std::snprintf(buf, sizeof(buf), "{\"set_id\":%d,\"piece_ref\":\"", set_id);
                out += buf;
                out += ref;
                std::snprintf(buf, sizeof(buf), "\",\"piece_id\":\"%s%d", code.c_str(), q + 1);
                out += buf;
                if (pt.is_circle) {
                    std::snprintf(buf, sizeof(buf), "\",\"center\":[%.10f,%.10f]}", pose.cx, pose.cy);
                    out += buf;
                } else {
                    double deg = wrap_angle(pose.theta) * (180.0 / PI);
                    if (deg >= 360.0 - 1e-9) deg = 0.0;
                    double c = std::cos(pose.theta);
                    double s = std::sin(pose.theta);
                    // World position of area centroid G_world = pose.c + Rot(theta) * (area_g - vertex_mean)
                    Vec2 dg = rotate_cs(area_g[t] - pt.centroid, c, s);
                    double wx = (pose.cx + dg.x) - area_r[t];
                    double wy = (pose.cy + dg.y) - area_r[t];
                    std::snprintf(buf, sizeof(buf), "\",\"rotation\":%.10f,\"x\":%.10f,\"y\":%.10f,\"vertices\":[",
                                  deg, wx, wy);
                    out += buf;
                    for (size_t vi = 0; vi < pt.local_verts.size(); ++vi) {
                        if (vi > 0) out.push_back(',');
                        Vec2 w = rotate_cs(pt.local_verts[vi], c, s);
                        std::snprintf(buf, sizeof(buf), "[%.10f,%.10f]", pose.cx + w.x, pose.cy + w.y);
                        out += buf;
                    }
                    out += "]}";
                }
            }
        }
    }
    out += "]}";
    return out;
}

inline void export_svg(const Problem& prob, const std::vector<Pose>& poses,
                       int n_kits, const std::string& path) {
    std::ofstream ofs(path, std::ios::binary);
    if (!ofs) return;

    static const char* COLORS[] = {
        "#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6",
        "#06b6d4", "#ec4899", "#84cc16", "#f97316", "#6366f1"
    };

    double sheet_area = static_cast<double>(prob.L) * static_cast<double>(prob.W);
    double util = (sheet_area > 0.0) ? (100.0 * n_kits * prob.kit_area / sheet_area) : 0.0;

    ofs << std::fixed << std::setprecision(2);
    ofs << "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"-20 -60 "
        << (prob.L + 40) << " " << (prob.W + 80) << "\" width=\"1200\" height=\"320\">\n";
    ofs << "<rect x=\"-20\" y=\"-60\" width=\"" << (prob.L + 40) << "\" height=\"" << (prob.W + 80)
        << "\" fill=\"#0f172a\"/>\n";
    ofs << "<text x=\"0\" y=\"-18\" fill=\"#f8fafc\" font-family=\"monospace\" font-size=\"36\">"
        << "NestCore C++ | Kits: " << n_kits << " / U=" << prob.area_upper_bound
        << " | Util: " << util << "% | WA: " << ((sheet_area - n_kits * prob.kit_area) / 1e6) << " m2"
        << "</text>\n";
    ofs << "<rect x=\"0\" y=\"0\" width=\"" << prob.L << "\" height=\"" << prob.W
        << "\" fill=\"#1e293b\" stroke=\"#94a3b8\" stroke-width=\"4\"/>\n";

    std::vector<int> seen(prob.pieces.size(), 0);
    for (const auto& pose : poses) {
        const auto& pt = prob.pieces[pose.type_index];
        int set_idx = seen[pose.type_index]++ / pt.quantity;
        const char* col = COLORS[set_idx % 10];
        if (pt.is_circle) {
            double sy = prob.W - pose.cy;
            ofs << "<circle cx=\"" << pose.cx << "\" cy=\"" << sy << "\" r=\"" << pt.radius
                << "\" fill=\"" << col << "\" fill-opacity=\"0.65\" stroke=\"#f8fafc\" stroke-width=\"1.5\"/>\n";
        } else {
            double c = std::cos(pose.theta);
            double s = std::sin(pose.theta);
            ofs << "<polygon points=\"";
            for (size_t i = 0; i < pt.local_verts.size(); ++i) {
                Vec2 w = rotate_cs(pt.local_verts[i], c, s);
                if (i > 0) ofs << ' ';
                ofs << (pose.cx + w.x) << ',' << (prob.W - (pose.cy + w.y));
            }
            ofs << "\" fill=\"" << col << "\" fill-opacity=\"0.65\" stroke=\"#f8fafc\" stroke-width=\"1.5\"/>\n";
        }
    }
    ofs << "</svg>\n";
}

} // namespace nest
