#include "json_io.hpp"
#include "preprocess.hpp"
#include "search.hpp"

#include <chrono>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

namespace {

std::uint64_t unsigned_argument(const std::string& text) {
    if (text.empty() || text.find_first_not_of("0123456789") != std::string::npos) {
        throw std::runtime_error("Expected an unsigned decimal argument");
    }
    return std::stoull(text);
}

} // namespace

int main(int argc, char** argv) {
    using Clock = std::chrono::steady_clock;
    const auto started = Clock::now();
    if ((argc != 6 && argc != 8) || std::string(argv[2]) != "--time" ||
        std::string(argv[4]) != "--seed" || (argc == 8 && std::string(argv[6]) != "--target-k")) {
        std::cerr << "Usage: nestcore-v064 STAGED_INPUT --time SECONDS --seed UINT64 [--target-k K]\n";
        return 2;
    }
    try {
        size_t consumed = 0;
        const std::string seconds_arg = argv[3];
        const double seconds = std::stod(seconds_arg, &consumed);
        const double representable = std::chrono::duration<double>(Clock::time_point::max() - started).count();
        if (consumed != seconds_arg.size() || !std::isfinite(seconds) ||
            seconds <= 0.0 || seconds >= representable / 2) {
            throw std::runtime_error("Invalid search duration");
        }
        const auto deadline = started + std::chrono::duration_cast<Clock::duration>(
            std::chrono::duration<double>(seconds));
        const auto seed = unsigned_argument(argv[5]);
        const auto quota = argc == 8 ? unsigned_argument(argv[7]) : 0;
        if (argc == 8 && (quota == 0 || quota > static_cast<std::uint64_t>(std::numeric_limits<int>::max()))) {
            throw std::runtime_error("Invalid exact target");
        }

        nest::Problem problem = nest::parse_problem_file(argv[1]);
        nest::SolveResult result;
        if (problem.area_upper_bound <= 0 || quota > static_cast<std::uint64_t>(problem.area_upper_bound)) {
            result.stats.stop_reason = "native_quota_limit";
        } else if (nest::preprocess_problem(problem, deadline)) {
            nest::NestSolver search(problem, seed);
            result = quota != 0 ? search.solve_exact(static_cast<int>(quota), deadline) : search.solve_anytime(deadline);
        } else {
            result.stats.stop_reason = "preprocessing_cutoff";
        }

        std::cout << result.json_output << std::flush;
        if (!std::cout) return 2;
        std::cerr << "[NestCore] proposal_n=" << result.n_kits
                  << " native_limit=" << problem.area_upper_bound
                  << " blf=" << result.stats.blf_successes
                  << " gls=" << result.stats.gls_successes
                  << " self_checks=" << result.stats.verify_calls
                  << " stop=" << result.stats.stop_reason << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "[NestCore] " << error.what() << '\n';
        return 2;
    }
}
