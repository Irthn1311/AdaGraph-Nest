#include "irregular/direct_trigonometry/separator.hpp"
#include "packingsolver/irregular/instance_builder.hpp"
#include "packingsolver/irregular/solution_builder.hpp"

#include <nlohmann/json.hpp>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iostream>
#include <memory>
#include <random>
#include <stdexcept>
#include <string>

namespace {
using namespace packingsolver::irregular;
using Json = nlohmann::json;
using Clock = std::chrono::steady_clock;

double seconds(Clock::time_point from)
{
    return std::chrono::duration<double>(Clock::now() - from).count();
}

void write_certificate(const Solution& solution, const char* path)
{
    std::ofstream out(path);
    solution.write(out);
    out.close();
    if (!out)
        throw std::runtime_error("could not write certificate");
}

Solution read_seed(const Instance& target)
{
    SolutionBuilder builder(target);
    builder.read("seed.json");
    Solution source = builder.build();
    if (source.number_of_bins() != 1 || source.bin(0).bin_type_id != 0
            || source.number_of_items() == 0 || source.full())
        throw std::invalid_argument("expected one partial movable seed");
    for (packingsolver::ItemTypeId id = 0; id < target.number_of_item_types(); ++id) {
        if (source.item_copies(id) >= target.item_type(id).copies)
            throw std::invalid_argument("seed exceeds its per-type partial quota");
    }
    for (const auto& item: source.bin(0).items) {
        if (item.is_fixed() || item.mirror)
            throw std::invalid_argument("expected movable non-mirrored seed records");
    }
    return source;
}

bool exact_quota(const Instance& target, const Solution& solution)
{
    if (solution.number_of_bins() != 1 || !solution.full())
        return false;
    for (packingsolver::ItemTypeId id = 0; id < target.number_of_item_types(); ++id) {
        if (solution.item_copies(id) != target.item_type(id).copies)
            return false;
    }
    return true;
}

Instance build_target(InstanceBuilder builder, const Json& quantities, int target_k)
{
    for (size_t id = 0; id < quantities.size(); ++id)
        builder.set_item_type_copies(id, quantities.at(id).get<int64_t>() * target_k);
    return builder.build();
}

void pair_guard(const Json& quantities, int target_k, uint64_t pair_limit)
{
    uint64_t count = 0;
    for (const auto& element: quantities) {
        const auto quantity = element.get<int64_t>();
        if (quantity <= 0 || quantity > 4000 || count + quantity > 4000)
            throw std::invalid_argument("per-kit quantity exceeds the pair guard");
        count += quantity;
    }
    if (count == 0 || target_k < 1 || target_k > 4000 || count * target_k > 4000)
        throw std::invalid_argument("target exceeds the native piece cap");
    count *= target_k;
    // 16-byte Entry, 8-byte snapshot entries plus vector growth and
    // transient snapshot replacement. This is an allowance, not an RSS cap.
    if (48 * count * (count + 1) / 2 > pair_limit)
        throw std::invalid_argument("target exceeds the pair-memory allowance");
}

Json prepare(const Json& request)
{
    const auto start = Clock::now();
    const auto& quantities = request.at("quantities");
    const auto limit = request.at("pair_limit").get<uint64_t>();
    const bool cache = request.at("cache_template").get<bool>();
    InstanceBuilder base;
    double read_seconds = 0;
    if (cache) {
        const auto begin = Clock::now();
        base.read("template.json");
        read_seconds = seconds(begin);
    }
    Json rows = Json::array();
    for (const auto& value: request.at("targets")) {
        const auto target_k = value.get<int>();
        pair_guard(quantities, target_k, limit);
        const auto begin = Clock::now();
        InstanceBuilder fresh;
        if (!cache)
            fresh.read("template.json");
        const double parse_seconds = cache ? 0 : seconds(begin);
        const auto build_start = Clock::now();
        const auto target = build_target(cache ? base : fresh, quantities, target_k);
        rows.push_back({{"target_k", target_k}, {"items", target.number_of_items()},
            {"parse_seconds", parse_seconds}, {"build_seconds", seconds(build_start)}});
    }
    return {{"template_read_seconds", read_seconds}, {"targets", rows},
        {"total_seconds", seconds(start)}};
}

Json search(const Json& request)
{
    auto start = Clock::now();
    const auto& quantities = request.at("quantities");
    const auto k = request.at("target_k").get<int>();
    pair_guard(quantities, k, request.at("pair_limit").get<uint64_t>());
    const auto slices = request.at("slices").get<int>();
    const auto total = request.at("seconds").get<double>();
    if (slices < 1 || slices > 64 || !std::isfinite(total) || total <= 0 || total > 3600)
        throw std::invalid_argument("invalid native search budget");
    InstanceBuilder base;
    base.read("template.json");
    const double template_seconds = seconds(start);
    const auto target = build_target(std::move(base), quantities, k);
    if (target.objective() != packingsolver::Objective::Feasibility
            || target.number_of_bins() != 1 || !target.bin_type(0).fixed_items.empty()
            || target.number_of_item_types() != static_cast<int64_t>(quantities.size()))
        throw std::invalid_argument("expected an unlocked one-bin target");
    const double target_seconds = seconds(start) - template_seconds;
    const bool persistent = request.at("persistent").get<bool>();
    const auto base_seed = request.at("seed").get<uint64_t>();
    const auto read_start = Clock::now();
    const Solution source = request.at("import").get<bool>() ? read_seed(target) : Solution(target);
    const double seed_read_seconds = seconds(read_start);

    SeparatorParameters parameters;
    parameters.number_of_workers = 1;
    std::mt19937_64 generator(base_seed);
    std::unique_ptr<Separator> separator;
    Json rows = Json::array();
    bool candidate = false;
    for (int i = 0; i < slices && seconds(start) < total; ++i) {
        const auto slice_start = Clock::now();
        const double slice_budget = std::min(total / slices, total - seconds(start));
        optimizationtools::Timer timer;
        timer.set_time_limit(slice_budget);
        const bool fresh = !separator || !persistent;
        double constructor_seconds = 0;
        double import_seconds = 0;
        std::unique_ptr<Solution> initialized;
        if (fresh) {
            separator.reset(); // Do not overlap allocations from two searches.
            generator.seed(base_seed + i);
            const auto construct_start = Clock::now();
            separator = std::make_unique<Separator>(target, parameters, generator);
            constructor_seconds = seconds(construct_start);
            const auto import_start = Clock::now();
            separator->set_solution(source, timer);
            import_seconds = seconds(import_start);
            if (i == 0 && source.number_of_items() != 0)
                initialized = std::make_unique<Solution>(separator->solution());
        }
        const auto search_start = Clock::now();
        const auto starting_loss = separator->total_loss();
        bool separated = !timer.needs_to_end() && separator->separate_initial(timer);
        int disruptions = 0;
        while (!separated && disruptions < 4096 && !timer.needs_to_end()) {
            const auto reference_loss = separator->total_loss();
            separator->disrupt();
            separated = separator->separate(timer, reference_loss);
            ++disruptions;
        }
        const double search_seconds = seconds(search_start);
        const Solution solution = separator->solution();
        candidate = separated && exact_quota(target, solution);
        if (candidate)
            write_certificate(solution, "certificate.json");
        if (initialized)
            write_certificate(*initialized, "initial.json");
        rows.push_back({{"index", i}, {"fresh", fresh}, {"slice_budget_seconds", slice_budget},
            {"constructor_seconds", constructor_seconds}, {"initialize_seconds", import_seconds},
            {"search_seconds", search_seconds}, {"elapsed_seconds", seconds(slice_start)},
            {"starting_loss", starting_loss}, {"ending_loss", separator->total_loss()},
            {"evaluations_total", separator->number_of_evaluations()},
            {"disruptions", disruptions}, {"candidate", candidate}});
        if (candidate)
            break;
    }
    return {{"template_read_seconds", template_seconds}, {"target_build_seconds", target_seconds},
        {"seed_read_seconds", seed_read_seconds}, {"submitted_seed_poses", source.number_of_items()},
        {"pieces", target.number_of_items()}, {"slices", rows}, {"candidate", candidate},
        {"total_seconds", seconds(start)}};
}
}  // namespace

int main()
{
    try {
        std::ifstream in("request.json");
        const Json request = Json::parse(in);
        const auto operation = request.at("operation").get<std::string>();
        Json result;
        if (operation == "search")
            result = search(request);
        else if (operation == "prepare")
            result = prepare(request);
        else
            throw std::invalid_argument("unknown operation");
        std::cout << result.dump() << '\n';
        return std::cout ? 0 : 1;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
