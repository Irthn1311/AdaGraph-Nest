#include "geometry.hpp"
#include "json_io.hpp"
#include "preprocess.hpp"
#include "search.hpp"
#include "types.hpp"
#include "verifier.hpp"

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>

static void print_usage() {
    std::cerr << "Usage: nest_solver <input.json> [--time SECONDS] [--seed N] [--out FILE] [--svg FILE] [--web-out FILE] [--quiet]\n"
              << "       nest_solver --verify <input.json> <output.json>\n";
}

int main(int argc, char** argv) {
    if (argc < 2) {
        print_usage();
        return 1;
    }

    // Standalone fast verifier mode
    if (std::string(argv[1]) == "--verify") {
        if (argc < 4) {
            print_usage();
            return 1;
        }
        try {
            nest::Problem prob = nest::parse_problem_file(argv[2]);
            std::ifstream ifs(argv[3], std::ios::binary);
            if (!ifs) {
                std::cerr << "Cannot open output file: " << argv[3] << "\n";
                return 2;
            }
            std::ostringstream oss;
            oss << ifs.rdbuf();
            nest::VerifyReport rep = nest::verify_json_output(prob, oss.str());
            std::cout << "{\"valid\":" << (rep.valid ? "true" : "false")
                      << ",\"n\":" << rep.n_kits
                      << ",\"wa_mm2\":" << std::fixed << std::setprecision(6) << rep.wa_mm2
                      << ",\"utilization\":" << rep.utilization
                      << ",\"elapsed_ms\":" << rep.elapsed_ms
                      << ",\"error\":\"" << nest::json_escape(rep.error) << "\"}\n";
            return rep.valid ? 0 : 1;
        } catch (const std::exception& e) {
            std::cerr << "Verifier error: " << e.what() << "\n";
            return 2;
        }
    }

    std::string input_path = argv[1];
    std::string out_path;
    std::string web_out_path;
    std::string svg_path;
    double time_limit = 115.0;
    uint64_t seed = 42;
    bool verbose = true;

    for (int i = 2; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--time" && i + 1 < argc) {
            time_limit = std::atof(argv[++i]);
        } else if (arg == "--seed" && i + 1 < argc) {
            seed = static_cast<uint64_t>(std::strtoull(argv[++i], nullptr, 10));
        } else if (arg == "--out" && i + 1 < argc) {
            out_path = argv[++i];
        } else if (arg == "--web-out" && i + 1 < argc) {
            web_out_path = argv[++i];
        } else if (arg == "--svg" && i + 1 < argc) {
            svg_path = argv[++i];
        } else if (arg == "--quiet") {
            verbose = false;
        } else if (arg == "--help" || arg == "-h") {
            print_usage();
            return 0;
        } else {
            std::cerr << "Unknown argument: " << arg << "\n";
            print_usage();
            return 1;
        }
    }

    try {
        nest::Problem prob = nest::parse_problem_file(input_path);
        nest::preprocess_problem(prob);

        if (verbose) {
            std::cerr << "[NestCore] Loaded " << input_path
                      << " | types=" << prob.pieces.size()
                      << " kit_pieces=" << prob.kit_piece_count
                      << " kit_area=" << (prob.kit_area / 1e6) << " m2"
                      << " U=" << prob.area_upper_bound
                      << " motifs=" << prob.motifs.size() << "\n";
        }

        nest::NestSolver solver(prob, seed);
        nest::SolveResult res = solver.solve_anytime(time_limit, verbose);

        if (!out_path.empty()) {
            std::ofstream ofs(out_path, std::ios::binary);
            if (!ofs) {
                std::cerr << "Cannot write output file: " << out_path << "\n";
                return 2;
            }
            ofs << res.json_output;
        } else {
            std::cout << res.json_output;
        }

        if (!web_out_path.empty()) {
            size_t slash = input_path.find_last_of("/\\");
            std::string fname = (slash == std::string::npos) ? input_path : input_path.substr(slash + 1);
            std::ofstream wofs(web_out_path, std::ios::binary);
            if (wofs) {
                wofs << nest::serialize_placements_for_web(prob, res.poses, fname);
            }
        }

        if (!svg_path.empty()) {
            nest::export_svg(prob, res.poses, res.n_kits, svg_path);
        }

        if (verbose) {
            std::cerr << "[NestCore] DONE n=" << res.n_kits << "/" << prob.area_upper_bound
                      << " WA=" << (res.stats.best_wa_mm2 / 1e6) << " m2"
                      << " elapsed=" << res.stats.elapsed_seconds << "s"
                      << " blf=" << res.stats.blf_successes
                      << " gls=" << res.stats.gls_successes
                      << " verifies=" << res.stats.verify_calls
                      << " (" << res.stats.total_verify_ms << "ms)"
                      << " stop=" << res.stats.stop_reason << "\n";
        }
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "[NestCore] FATAL: " << e.what() << "\n";
        return 2;
    }
}
