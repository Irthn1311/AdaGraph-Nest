// Correctness-only bridge to PackingSolver's pinned, internal local_search API.
#include "irregular/local_search.hpp"
#include "packingsolver/irregular/instance_builder.hpp"
#include "packingsolver/irregular/solution_builder.hpp"

#include <exception>
#include <fstream>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>

int main(int argc, char** argv)
{
    using namespace packingsolver::irregular;
    if (argc != 4) {
        std::cerr << "usage: v061_warm_probe TARGET SEED_CERT OUTPUT_CERT\n";
        return 2;
    }
    try {
        InstanceBuilder target_builder;
        target_builder.read(argv[1]);
        const Instance target = target_builder.build();
        if (target.objective() != packingsolver::Objective::Feasibility
                || target.number_of_bins() != 1
                || !target.bin_type(0).fixed_items.empty()) {
            throw std::invalid_argument("expected one unlocked feasibility bin");
        }

        // Bind the movable certificate to the target. Keep the instance
        // alive through search, solution-pool read and serialization.
        SolutionBuilder seed_builder(target);
        seed_builder.read(argv[2]);
        const Solution seed = seed_builder.build();
        if (seed.number_of_bins() != 1 || seed.number_of_items() == 0 || seed.full()) {
            throw std::invalid_argument("expected a nonempty partial seed");
        }
        for (packingsolver::ItemTypeId id = 0; id < target.number_of_item_types(); ++id) {
            if (seed.item_copies(id) >= target.item_type(id).copies)
                throw std::invalid_argument("expected missing copies of each type");
        }

        std::mt19937_64 rng(0);
        LocalSearchParameters params;
        params.engine = LocalSearchEngine::DirectTrigonometry;
        params.verbosity_level = 0;
        params.timer.set_time_limit(1.0);
        params.maximum_number_of_moves = 20000;
        params.separator_parameters.number_of_workers = 1;
        // Observe initialization separately with the same seed and RNG.
        // The resulting layout can overlap and is diagnostic only.
        {
            std::mt19937_64 diagnostic_rng(0);
            Separator diagnostic(target, params.separator_parameters, diagnostic_rng);
            diagnostic.set_solution(seed, params.timer);
            std::ofstream initialized(std::string(argv[3]) + ".initial.json");
            diagnostic.solution().write(initialized);
            initialized.close();
            if (!initialized)
                throw std::runtime_error("could not write initialization diagnostic");
        }
        auto result = local_search(target, rng, &seed, params);
        const Solution& best = result.solution_pool.best();
        if (!best.full()) {
            std::cerr << "no complete native target\n";
            return 3;
        }
        std::ofstream certificate(argv[3]);
        best.write(certificate);
        certificate.close();
        if (!certificate)
            throw std::runtime_error("could not write native certificate");
        return 0;
    } catch (const std::exception& exc) {
        std::cerr << exc.what() << '\n';
        return 1;
    }
}
