#pragma once

#include "types.hpp"

#include <cctype>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

namespace nest {

constexpr size_t MAX_WIRE_BYTES = 8u << 20;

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

    unsigned hex_unit() {
        unsigned value = 0;
        for (int digit = 0; digit < 4; ++digit) {
            if (i_ == s_.size()) throw std::runtime_error("Short Unicode escape");
            char c = s_[i_++];
            value <<= 4;
            if (c >= '0' && c <= '9') value |= c - '0';
            else if (c >= 'a' && c <= 'f') value |= c - 'a' + 10;
            else if (c >= 'A' && c <= 'F') value |= c - 'A' + 10;
            else throw std::runtime_error("Invalid Unicode escape");
        }
        return value;
    }

    void append_unicode(std::string& out) {
        unsigned cp = hex_unit();
        if (cp >= 0xd800 && cp <= 0xdbff) {
            if (s_.compare(i_, 2, "\\u") != 0) throw std::runtime_error("Missing low surrogate");
            i_ += 2;
            unsigned low = hex_unit();
            if (low < 0xdc00 || low > 0xdfff) throw std::runtime_error("Invalid low surrogate");
            cp = 0x10000 + ((cp - 0xd800) << 10) + (low - 0xdc00);
        } else if (cp >= 0xdc00 && cp <= 0xdfff) {
            throw std::runtime_error("Unpaired low surrogate");
        }
        if (cp <= 0x7f) {
            out.push_back(static_cast<char>(cp));
        } else {
            if (cp <= 0x7ff) {
                out.push_back(static_cast<char>(0xc0 | (cp >> 6)));
            } else {
                if (cp <= 0xffff) {
                    out.push_back(static_cast<char>(0xe0 | (cp >> 12)));
                } else {
                    out.push_back(static_cast<char>(0xf0 | (cp >> 18)));
                    out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3f)));
                }
                out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3f)));
                // The low continuation byte is shared with the two-byte form.
            }
            out.push_back(static_cast<char>(0x80 | (cp & 0x3f)));
        }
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
                    case 'u': append_unicode(out); break;
                    default: throw std::runtime_error("Unknown JSON escape");
                }
            } else {
                if (static_cast<unsigned char>(c) < 0x20) throw std::runtime_error("Unescaped control");
                out.push_back(c);
            }
        }
        throw std::runtime_error("Unterminated JSON string");
    }

    void digits() {
        size_t start = i_;
        while (i_ < s_.size() && s_[i_] >= '0' && s_[i_] <= '9') ++i_;
        if (i_ == start) throw std::runtime_error("Expected decimal digits");
    }

    double parse_number() {
        size_t start = i_;
        if (s_[i_] == '-') ++i_;
        if (i_ < s_.size() && s_[i_] == '0') ++i_;
        else digits();
        if (i_ < s_.size() && s_[i_] == '.') {
            ++i_;
            digits();
        }
        if (i_ < s_.size() && (s_[i_] == 'e' || s_[i_] == 'E')) {
            ++i_;
            if (i_ < s_.size() && (s_[i_] == '+' || s_[i_] == '-')) ++i_;
            digits();
        }
        std::string tok = s_.substr(start, i_ - start);
        char* endp = nullptr;
        double val = std::strtod(tok.c_str(), &endp);
        if (endp != tok.c_str() + tok.size() || !std::isfinite(val)) {
            throw std::runtime_error("Invalid JSON number");
        }
        return val;
    }

    JsonValue value(unsigned depth) {
        if (depth > 8) throw std::runtime_error("JSON nesting limit");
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
                JsonValue member = value(depth + 1);
                if (!v.obj.emplace(k, std::move(member)).second) {
                    throw std::runtime_error("Duplicate JSON key");
                }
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
                v.arr.push_back(value(depth + 1));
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

public:
    explicit JsonParser(const std::string& s) : s_(s) {}

    JsonValue parse() {
        JsonValue root = value(0);
        skip_ws();
        if (i_ != s_.size()) throw std::runtime_error("Trailing JSON data");
        return root;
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

inline int json_int(const JsonValue& value, int low, int high) {
    if (value.type != JsonValue::NUM || value.nval < low || value.nval > high ||
        value.nval != std::trunc(value.nval)) {
        throw std::runtime_error("Expected an integer in range");
    }
    return static_cast<int>(value.nval);
}

inline Vec2 json_point(const JsonValue& value, double max_abs) {
    if (value.type != JsonValue::ARR || value.arr.size() != 2 ||
        value.arr[0].type != JsonValue::NUM || value.arr[1].type != JsonValue::NUM ||
        std::fabs(value.arr[0].nval) > max_abs || std::fabs(value.arr[1].nval) > max_abs) {
        throw std::runtime_error("Expected a bounded numeric coordinate pair");
    }
    return {value.arr[0].nval, value.arr[1].nval};
}

inline Problem parse_problem_string(const std::string& content) {
    JsonParser parser(content);
    JsonValue root = parser.parse();
    if (root.type != JsonValue::OBJ || root.obj.size() != 3) throw std::runtime_error("Expected L, W and pieces");

    Problem prob;
    prob.L = json_int(root.at("L"), 6000, 6000);
    prob.W = json_int(root.at("W"), 1500, 1500);
    prob.gap = 1.0;

    const auto& pieces = root.at("pieces");
    const auto& pcs = pieces.arr;
    if (pieces.type != JsonValue::ARR || pcs.empty() || pcs.size() > 30) {
        throw std::runtime_error("Expected 1 to 30 piece types");
    }
    prob.pieces.reserve(pcs.size());
    prob.kit_area = 0.0;
    prob.kit_piece_count = 0;

    std::map<std::string, bool> seen;
    for (const auto& rec : pcs) {
        PieceType pt;
        const auto& id = rec.at("id");
        if (rec.type != JsonValue::OBJ || rec.obj.size() != 3 || id.type != JsonValue::STR ||
            id.sval.empty() || !seen.emplace(id.sval, true).second) {
            throw std::runtime_error("Expected unique piece IDs and one shape per type");
        }
        pt.id = id.sval;
        pt.quantity = json_int(rec.at("quantity"), 1, 40 - prob.kit_piece_count);
        if (rec.has("radius")) {
            pt.is_circle = true;
            pt.radius = json_int(rec.at("radius"), 1, prob.L + prob.W);
            pt.centroid = Vec2(0.0, 0.0);
            pt.area = PI * static_cast<double>(pt.radius) * static_cast<double>(pt.radius);
            pt.bounding_radius = static_cast<double>(pt.radius);
        } else {
            pt.is_circle = false;
            const auto& vertices = rec.at("vertices");
            const auto& vs = vertices.arr;
            if (vertices.type != JsonValue::ARR || vs.size() < 3 || vs.size() > 256) {
                throw std::runtime_error("Expected 3 to 256 polygon vertices");
            }
            pt.vertices.reserve(vs.size());
            double sx = 0.0, sy = 0.0;
            for (const auto& p : vs) {
                Vec2 v = json_point(p, prob.L + prob.W);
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
        prob.pieces.push_back(std::move(pt));
    }

    double sheet_area = static_cast<double>(prob.L) * static_cast<double>(prob.W);
    // Every encoded record exceeds 32 bytes. Clamp before narrowing the
    // heuristic quotient, which can exceed int for very small polygon areas.
    const auto output_upper = MAX_WIRE_BYTES / (32 * prob.kit_piece_count);
    prob.area_upper_bound = (prob.kit_area > 0.0)
        ? static_cast<int>(std::min<double>(output_upper, std::floor((sheet_area + 1e-6) / prob.kit_area)))
        : 0;
    return prob;
}

inline Problem parse_problem_file(const std::string& path) {
    std::ifstream ifs(path, std::ios::binary | std::ios::ate);
    if (!ifs) throw std::runtime_error("Cannot open staged input");
    std::streamoff size = ifs.tellg();
    if (size <= 0 || size > static_cast<std::streamoff>(MAX_WIRE_BYTES)) {
        throw std::runtime_error("Staged input exceeds byte limit");
    }
    std::string content(static_cast<size_t>(size), '\0');
    if (!ifs.seekg(0) || !ifs.read(&content[0], size)) throw std::runtime_error("Cannot read staged input");
    return parse_problem_string(content);
}

inline std::string json_escape(const std::string& s) {
    std::string out;
    out.reserve(s.size() + 2);
    static const char hex[] = "0123456789abcdef";
    for (unsigned char c : s) {
        if (c == '"' || c == '\\') {
            out.push_back('\\');
            out.push_back(static_cast<char>(c));
        } else if (c < 0x20) {
            out += "\\u00";
            out.push_back(hex[c >> 4]);
            out.push_back(hex[c & 0xf]);
        } else {
            out.push_back(static_cast<char>(c));
        }
    }
    return out;
}

// Serialize complete kits to exact contest JSON format (>= 10 decimal places).
inline std::string serialize_placements(const Problem& prob, const std::vector<Pose>& poses,
                                        std::chrono::steady_clock::time_point deadline) {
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
    out.reserve(std::min(MAX_WIRE_BYTES, poses.size() * 256 + 32));
    out += "{\"placements\":[";
    char buf[128];
    bool first_rec = true;
    for (int s_idx = 0; s_idx < kit_count; ++s_idx) {
        int set_id = s_idx + 1;
        for (size_t t = 0; t < prob.pieces.size(); ++t) {
            const auto& pt = prob.pieces[t];
            const std::string escaped_id = json_escape(pt.id);
            size_t base = static_cast<size_t>(s_idx) * pt.quantity;
            for (int q = 0; q < pt.quantity; ++q) {
                if (std::chrono::steady_clock::now() >= deadline) return {};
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
                if (out.size() + 2 > MAX_WIRE_BYTES) return {};
            }
        }
    }
    out += "]}";
    return out;
}

} // namespace nest
